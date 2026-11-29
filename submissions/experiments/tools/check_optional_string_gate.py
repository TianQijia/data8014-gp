"""Independently rescore the two validation panels for one optional string model."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from data8014.analysis import _load_evaluation, sha256
from data8014.evaluate import score_output, summarize
from data8014.formal_gate import THRESHOLDS
from data8014.formatting import EOS, VOCAB, decode, prompt_ids, target_ids
from data8014.task import INPUT_LENGTHS, audit_templates, execute


def validate_tokens(row, condition):
    ids = row['generated_token_ids']
    if not ids or any(type(i) is not int or i < 0 or i >= len(VOCAB) for i in ids):
        raise ValueError('Empty output or invalid generated token ID')
    limit = min(len(target_ids(row, condition)[0]) + 4, 128 - len(prompt_ids(row)) + 1)
    if len(ids) > limit or EOS in ids[:-1] or (ids[-1] != EOS and len(ids) != limit):
        raise ValueError('Impossible EOS position or generation length')
    return bool(ids[-1] == EOS)


def full_prefix(metrics, directory=None):
    backend = metrics.get('inference_backend', {})
    base = metrics.get('generation', {}).get('method') == 'greedy' and metrics.get('batch_size') == 64
    recorded = (backend.get('requested') == 'full_prefix' and backend.get('effective') == 'full_prefix'
                and backend.get('selection', {}).get('kv_cache') is False
                and backend.get('selection', {}).get('cuda_graph') is False
                and metrics.get('source_sha256') != '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b')
    # The pinned F0 evaluator predates KV/cache support. Verify its entire
    # source closure and actual CLI/data/checkpoint before accepting that fact.
    historical_f0 = False
    if base and 'inference_backend' not in metrics:
        try:
            files = metrics['source_files']
            source_sha = '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b'
            if (metrics['source_sha256'] != source_sha or
                hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest() != source_sha or
                files['src/data8014/evaluate.py'] != 'd1c0ac7df53f7477a1c97ec5cceafe582cbc7bdf207440bde9c9cffac0e16899' or
                metrics['training_source_sha256'] != source_sha or metrics['training_seed'] not in (11, 23, 37) or
                metrics['data_manifest_sha256'] != '6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07' or
                metrics['generation'] != {'method': 'greedy', 'extra_tokens': 4}):
                return False
            command = metrics['command']
            if (not isinstance(command, list) or len(command) != 12 or
                command[2::2] != ['--checkpoint', '--data', '--output', '--device', '--batch-size'] or
                command[9] != 'cuda' or command[11] != '64' or
                Path(command[0]).name.lower() not in ('python', 'python3', 'python.exe') or not Path(command[0]).is_file()):
                return False
            script = Path(command[1]).resolve(strict=True)
            if script.name != 'evaluate.py' or script.parent.name != 'scripts':
                return False
            root = script.parent.parent
            actual = {}
            for folder in ('src', 'scripts', 'configs'):
                for path in sorted((root / folder).rglob('*')):
                    if path.is_file() and path.suffix in ('.py', '.json', '.sh'):
                        actual[path.relative_to(root).as_posix()] = sha256(path)
            for name in ('pyproject.toml', 'uv.lock'):
                if (root / name).is_file():
                    actual[name] = sha256(root / name)
            if actual != files:
                return False
            if (sha256(command[3]) != metrics['checkpoint_sha256'] or sha256(command[5]) != metrics['data_sha256'] or
                sha256(Path(command[5]).parent / 'manifest.json') != metrics['data_manifest_sha256'] or
                (directory is not None and Path(command[7]).resolve() != Path(directory).resolve())):
                return False
            historical_f0 = True
        except (KeyError, TypeError, ValueError, OSError):
            return False
    return base and (recorded or historical_f0)


def check_panel(directory, condition, seed, label, expected_data, checkpoint, manifest_sha):
    rows, provenance = _load_evaluation(directory, condition, seed, label)
    if provenance['data_sha256'] != expected_data or provenance['checkpoint_sha256'] != checkpoint:
        raise ValueError('Validation data or checkpoint differs')
    metrics = json.loads((Path(directory) / 'metrics.json').read_text(encoding='utf-8'))
    if (not full_prefix(metrics, directory) or
            provenance['data_manifest_sha256'] != manifest_sha):
        raise ValueError('Validation evaluator or manifest differs')
    cells = defaultdict(set)
    allowed = {i for i, token in enumerate(VOCAB) if token in tuple('abcd|#')}
    for row in rows:
        if execute(row['input'], row['program']) != row['states'] or row['states'][-1] != row['answer']:
            raise ValueError('Oracle mismatch')
        ids = row['generated_token_ids']
        ended = validate_tokens(row, condition)
        content = ids[:-1] if ended else ids
        score = score_output(row, decode(content), condition, terminated=ended,
                             invalid_token=any(i not in allowed for i in content))
        if any(row.get(key) != value for key, value in score.items()):
            raise ValueError('Independent token rescore differs')
        cells[(row['program'], row['length'])].add(row['input'])
    templates = audit_templates()['narrow' if label == 'validation_seen' else 'broad']
    if set(cells) != {(program, length) for program in templates for length in INPUT_LENGTHS} or any(len(v) < 32 for v in cells.values()):
        raise ValueError('Validation panel coverage incomplete')
    return summarize(rows), provenance


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', required=True)
    p.add_argument('--checkpoint', required=True)
    p.add_argument('--condition', choices=('direct', 'state', 'filler'), required=True)
    p.add_argument('--seed', type=int, choices=(11, 23, 37, 102, 103, 104), required=True)
    p.add_argument('--split', choices=('broad', 'narrow'), required=True)
    p.add_argument('--seen', required=True)
    p.add_argument('--broad', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    manifest = json.loads(Path(a.manifest).read_text(encoding='utf-8'))
    manifest_sha = sha256(a.manifest)
    expected_manifest = ('6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07'
                         if a.seed in (11, 23, 37) else 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8')
    if manifest_sha != expected_manifest or (a.seed in (11, 23, 37) and a.split != 'broad'):
        raise ValueError('Unexpected original manifest')
    ck = sha256(a.checkpoint)
    seen, ssrc = check_panel(a.seen, a.condition, a.seed, 'validation_seen', manifest['files']['validation_seen.jsonl']['sha256'], ck, manifest_sha)
    broad, bsrc = check_panel(a.broad, a.condition, a.seed, 'validation_broad', manifest['files']['validation_broad.jsonl']['sha256'], ck, manifest_sha)
    for k in ('training_data_sha256', 'training_source_sha256', 'training_config_sha256', 'training_step', 'training_max_steps', 'evaluation_source_sha256'):
        if ssrc[k] != bsrc[k]:
            raise ValueError(f'Validation evaluation identity differs: {k}')
    if ssrc['training_data_sha256'] != manifest['files'][f'train_{a.split}.jsonl']['sha256']:
        raise ValueError('Training split differs')
    t = THRESHOLDS
    one = seen['single_step']
    checks = {'single_step_overall': one['overall']['answer_exact_match'] >= t['single_step_overall_min'],
              'each_single_primitive': all(one['by_primitive'][op]['answer_exact_match'] >= t['each_single_primitive_min'] for op in 'RTC'),
              'seen_overall': seen['answer_exact_match'] >= t['seen_overall_min'],
              'each_program_length': all(seen['by_program_length'][str(n)]['answer_exact_match'] >= t['each_program_length_min'] for n in range(1, 5)),
              'broad_seen_overall': broad['answer_exact_match'] >= t['broad_seen_overall_min'],
              'each_broad_program_length': all(broad['by_program_length'][str(n)]['answer_exact_match'] >= t['each_broad_program_length_min'] for n in range(1, 5))}
    report = {'schema': 'optional-string-validation-v1', 'seed': a.seed, 'condition': a.condition, 'split': a.split,
              'checkpoint_sha256': ck, 'thresholds': t, 'checks': checks,
              'shared_seen_pass': all(list(checks.values())[:4]), 'all_six_pass': all(checks.values()),
              'broad_validation_scope': 'includes programs excluded from Narrow training' if a.split == 'narrow' else 'all Broad validation programs are trained templates',
              'seen': seen, 'broad': broad, 'sources': {'seen': ssrc, 'broad': bsrc},
              'rescore': 'each generated token sequence independently scored; exact executor gold checked',
              'gate_source_sha256': sha256(__file__), 'command': sys.argv}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(json.dumps({'checks': checks, 'all_six_pass': report['all_six_pass']}))


if __name__ == '__main__':
    main()
