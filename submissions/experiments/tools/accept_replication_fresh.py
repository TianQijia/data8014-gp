"""Back up and independently score the eight saved V2 fresh evaluations.

Only downloads from research10 and reads verified local training archives. Never
starts inference, trains, deserializes checkpoints or mutates a controller.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import sys
import tarfile

from build_replication_panel import executor, read_original_data, read_json
from position_replication_report import rejudge_rows
from sync_state_seed_stream import verify_archive

REPO = Path(__file__).resolve().parents[3]
PROTOCOL_SHA = '07dd8e6b45ee0e253e114fade585c7c76136a0dc0156bb277deedf504302f182'
BASELINE_PREFLIGHT_SHA = 'bd16e4356021a7cfcc6e441ff232d0e6d331a34d2e3fc8c4e0513878f58eea04'
REMOTE = PurePosixPath('/var/tmp/ysfeng-data8014-pe-replication-20261110-v2')
SEEDS = [102, 103, 104]
VARIANT = 'segment_reset_2d'

sys.path.insert(0, str(REPO / 'src'))
from data8014 import evaluate, formatting  # noqa: E402


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def require_fields(actual, expected, label):
    for key, value in expected.items():
        if key not in actual or type(actual[key]) is not type(value) or actual[key] != value:
            raise ValueError(f'{label}: field {key} differs')


def pinned(path, sha):
    payload = path.read_bytes()
    if digest(payload) != sha:
        raise ValueError(f'Pinned bytes differ: {path.name}')
    return payload


def save_new(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('xb') as handle:
            handle.write(payload)
    except FileExistsError:
        if path.read_bytes() != payload:
            raise ValueError(f'Conflicting backup preserved: {path.name}')


def remote_read(*args):
    command = ' '.join(shlex.quote(str(arg)) for arg in args)
    return subprocess.run(['ssh', 'research10', command], capture_output=True,
                          check=True, timeout=120).stdout


def download(relative, destination, expected_sha=None):
    remote = REMOTE / relative
    server_sha = remote_read('sha256sum', '--', remote).decode('ascii').split()[0]
    if expected_sha is not None and server_sha != expected_sha:
        raise ValueError(f'Published digest differs from remote file: {relative}')
    local = destination / relative
    payload = local.read_bytes() if local.exists() else remote_read('cat', '--', remote)
    if digest(payload) != server_sha:
        raise ValueError(f'Backup checksum failed: {relative}')
    save_new(local, payload)
    return payload


def validate_panel(args, protocol):
    fresh = protocol['fresh_panel']
    manifest = read_json(pinned(args.panel / 'panel-manifest.json', fresh['manifest_sha256']))
    payload = pinned(args.panel / 'test_heldout.jsonl', fresh['sha256'])
    rows = [read_json(line) for line in payload.splitlines()]
    original, old_inputs, hashes = read_original_data(args.original_data)
    require_fields(manifest, {'row_count': 15552, 'unique_input_clusters': 13824,
                              'unique_input_strings': 13824, 'original_files_sha256': hashes,
                              'original_manifest_sha256': protocol['manifest_sha256']}, 'panel manifest')
    if len(rows) != 15552 or len({r['id'] for r in rows}) != len(rows) or len(old_inputs) != 70695:
        raise ValueError('Panel or original input counts differ')
    task = executor()
    clusters = {}
    preserved = ('function_id', 'program', 'length', 'program_length', 'weight', 'split')
    for row, old in zip(rows, original['test_heldout.jsonl'], strict=True):
        require_fields(row, {key: old[key] for key in preserved}, 'original row layout')
        sample = f"fresh-pe-r2-s{manifest['seed']}:{old['sample_id']}"
        require_fields(row, {'id': f"{sample}:{row['program']}", 'sample_id': sample}, 'panel row identity')
        value = row['input']
        key = (row['function_id'], row['length'], sample)
        if (len(value) != row['length'] or value in old_inputs
                or clusters.setdefault(key, value) != value):
            raise ValueError('Panel input overlap, length or alias mismatch')
        states = task.execute(value, row['program'])
        require_fields(row, {'states': states, 'answer': states[-1],
                             'stratum': task.intervention_stratum(value, row['program'])}, 'executor truth')
    if len(clusters) != 13824 or len(set(clusters.values())) != 13824:
        raise ValueError('Panel cluster count or uniqueness differs')
    return rows, len(clusters), hashes


def rejudge_predictions(payload, rows, max_seq_len):
    predictions = [read_json(line) for line in payload.splitlines()]
    rejudge_rows(predictions, formatting)
    for row, prediction in zip(rows, predictions, strict=True):
        require_fields(prediction, {**row, 'condition': 'state'}, 'prediction row binding')
        ids = prediction['generated_token_ids']
        limit = min(row['length'] * len(row['program']) + len(row['program']) + 4,
                    max_seq_len - len(formatting.prompt_ids(row)) + 1)
        terminated = ids[-1] == formatting.EOS
        if len(ids) > limit or (not terminated and len(ids) != limit):
            raise ValueError('Generated token length disagrees with fixed decoding limit')
        content = ids[:-1] if terminated else ids
        invalid_token = any(formatting.VOCAB[index] not in 'abcd|#' for index in content)
        scored = evaluate.score_output(row, formatting.decode(content), 'state',
                                       terminated=terminated, invalid_token=invalid_token)
        require_fields(prediction, scored, 'token-based State diagnostics')
    return evaluate.summarize(predictions)


def accept_model(archive_path, archive_sha, member_count, binding, fresh_bytes, rows, clusters, protocol, hashes):
    metrics_bytes, prediction_bytes = fresh_bytes
    seed, variant = binding['seed'], binding['variant']
    verify = verify_archive(archive_path, {'archive_bytes': archive_path.stat().st_size,
                                          'archive_sha256': archive_sha})
    if verify != member_count:
        raise ValueError('Verified archive member count differs')
    run = f'state-seed{seed}' if variant == 'learned_absolute' else VARIANT
    with tarfile.open(archive_path, 'r:gz') as archive:
        def member(path):
            with archive.extractfile(path) as handle:
                return handle.read()

        checkpoint = digest(member(f'runs/{run}/last.pt'))
        if checkpoint != binding['checkpoint_sha256']:
            raise ValueError('Archived checkpoint SHA differs')
        run_meta = read_json(member(f'runs/{run}/run.json'))
        config = read_json((REPO / 'configs/formal-30000-candidate.json').read_bytes())
        config['training']['seed'] = seed
        if variant == VARIANT:
            config['model']['position_encoding'] = variant
        train_sha = hashes['train_broad.jsonl']
        require_fields(run_meta, {'config': config, 'seed': seed, 'git_revision': binding['revision'],
                                  'source_sha256': binding['source'], 'data_sha256': train_sha,
                                  'condition': 'state', 'data_manifest_sha256': protocol['manifest_sha256'],
                                  'vocabulary': list(formatting.VOCAB)}, 'archived training run')
        tokens = 192385846 if seed == 101 else protocol['training_tokens_by_seed'][str(seed)]
        require_fields(read_json(member(f'runs/{run}/status.json')),
                       {'status': 'completed', 'step': 30000, 'max_steps': 30000, 'tokens': tokens}, 'archived training status')
        # New models keep their fresh bytes inside the verified run archive.
        if variant == VARIANT and seed in SEEDS:
            directory = f'evaluations/{run}/fresh_heldout'
            metrics_bytes, prediction_bytes = (member(f'{directory}/{name}')
                                                for name in ('metrics.json', 'predictions.jsonl'))

    require_fields(binding, {'metrics_sha256': digest(metrics_bytes),
                             'predictions_sha256': digest(prediction_bytes)}, 'evaluation file digests')
    del config['training']['seed']
    config_sha = digest(json.dumps(config, sort_keys=True, separators=(',', ':')).encode())
    metrics = read_json(metrics_bytes)
    fresh = protocol['fresh_panel']
    require_fields(metrics, {'schema': 'state-position-replication-panel-evaluation-v1',
                             'status': 'completed', 'condition': 'state', 'seed': seed, 'variant': variant,
                             'training_step': 30000, 'training_max_steps': 30000, 'training_seed': seed,
                             'checkpoint_sha256': checkpoint, 'training_config_sha256': config_sha,
                             'training_data_sha256': train_sha, 'training_data_manifest_sha256': protocol['manifest_sha256'],
                             'training_source_sha256': binding['source'], 'source_sha256': binding['source'],
                             'code_revision': binding['revision'], 'code_status': '',
                             'panel_manifest_sha256': fresh['manifest_sha256'], 'data_sha256': fresh['sha256'],
                             'predictions_sha256': binding['predictions_sha256'],
                             'tool_sha256': protocol['helper_sha256']['evaluate_replication_panel.py'],
                             'device': 'cuda', 'batch_size': 64, 'python_version': protocol['runtime']['python'],
                             'torch_version': protocol['runtime']['torch'],
                             'generation': {'method': 'greedy', 'extra_tokens': 4}}, 'fresh metrics binding')
    rescored = rejudge_predictions(prediction_bytes, rows, config['model']['max_seq_len'])
    if rescored != metrics['metrics'] or not math.isclose(rescored['weight_sum'], 1.0, abs_tol=1e-12):
        raise ValueError('Recomputed weighted metrics differ')
    return {'seed': seed, 'variant': variant, 'checkpoint_sha256': checkpoint, 'archive_sha256': archive_sha,
            'archive_members_verified': verify, 'metrics_sha256': binding['metrics_sha256'],
            'predictions_sha256': binding['predictions_sha256'], 'training_config_sha256': config_sha,
            'source_revision': binding['revision'], 'source_sha256': binding['source'],
            'n_rows': len(rows), 'n_input_clusters': clusters, 'weight_sum': rescored['weight_sum'],
            'fresh_answer_exact_match': rescored['answer_exact_match'],
            'fresh_format_valid_rate': rescored['format_valid_rate'], 'fresh_eos_rate': rescored['eos_rate']}


def accept(args):
    protocol = read_json(pinned(REPO / 'configs/state-position-replication-20261110-v2.json', PROTOCOL_SHA))
    status = read_json((args.sync / 'status.json').read_bytes())
    require_fields(status, {'protocol_sha256': PROTOCOL_SHA, 'completed_seeds': SEEDS,
                            'archives_verified_seeds': SEEDS, 'backup_errors': {}}, 'sync status')
    require_fields(status['progress'], {'status': 'training_complete_acceptance_pending'}, 'controller status')
    index_bytes = download('post-evaluations.json', args.backup)
    index = read_json(index_bytes)
    require_fields(index, {'schema': 'state-position-replication-post-evaluations-v1',
                           'protocol_sha256': PROTOCOL_SHA,
                           'status': 'wrapper_outputs_complete_semantic_acceptance_pending'}, 'post-evaluation index')
    fresh_files = []
    for plan, bound in zip(protocol['post_evaluations'], index['evaluations'], strict=True):
        require_fields(bound, plan, 'planned post-evaluation')
        fresh_files.append(tuple(download(f"{plan['output']}/{name}", args.backup, bound[key])
                                 for name, key in [('metrics.json', 'metrics_sha256'),
                                                   ('predictions.jsonl', 'predictions_sha256')]))
    # Verify the index again after fetching every bound payload.
    download('post-evaluations.json', args.backup, digest(index_bytes))
    rows, clusters, hashes = validate_panel(args, protocol)
    preflight = read_json(pinned(args.backup / 'baseline-token-preflight.json', BASELINE_PREFLIGHT_SHA))
    models = []
    for bound, payloads, evidence in zip(index['evaluations'], fresh_files, preflight['baseline_checkpoints'], strict=True):
        require_fields(evidence, {key: bound[key] for key in ('seed', 'variant', 'checkpoint', 'checkpoint_sha256')},
                       'pinned baseline archive preflight')
        path = (args.absolute_backups / f"seed-{bound['seed']}.tar.gz" if bound['variant'] == 'learned_absolute'
                else args.discovery_2d_archive)
        models.append(accept_model(path, evidence['archive_sha256'], evidence['archive_members_verified'],
                                   bound, payloads, rows, clusters, protocol, hashes))
    for seed in SEEDS:
        result = read_json((args.sync / 'results' / f'seed-{seed}.json').read_bytes())
        require_fields(result, {'seed': seed, 'variant': VARIANT, 'protocol_sha256': PROTOCOL_SHA,
                                'source_revision': protocol['source_revision'],
                                'source_sha256': protocol['source_sha256']}, 'synced new-model result')
        bound = {**result['fresh_evaluation'], 'seed': seed, 'variant': VARIANT,
                 'checkpoint_sha256': result['checkpoint_sha256'], 'revision': result['source_revision'],
                 'source': result['source_sha256']}
        archive = result['archive']
        models.append(accept_model(args.backup / f'seed-{seed}.tar.gz', archive['sha256'], archive['verified_members'],
                                   bound, (None, None), rows, clusters, protocol, hashes))
    return {'schema': 'state-position-replication-fresh-acceptance-v1', 'status': 'accepted',
            'protocol_sha256': PROTOCOL_SHA, 'panel_sha256': protocol['fresh_panel']['sha256'],
            'panel_manifest_sha256': protocol['fresh_panel']['manifest_sha256'],
            'post_evaluations_index_sha256': digest(index_bytes), 'n_rows': len(rows),
            'n_input_clusters': clusters, 'models': models,
            'total_prediction_rows_rescored': len(rows) * len(models),
            'scope': 'Independent local archive, checkpoint binding, panel truth, and saved-token scoring verification.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('backup', 'panel', 'sync', 'original-data', 'absolute-backups', 'discovery-2d-archive'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    result = accept(args)
    encoded = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    save_new(args.backup / 'fresh-semantic-acceptance.json', encoded)
    print(encoded.decode(), end='')


if __name__ == '__main__':
    main()
