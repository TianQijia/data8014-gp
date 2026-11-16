#!/usr/bin/env python3
"""Independently accept the full register replication and aggregate cohorts.

Requires trusted checkpoint files: torch.load uses pickle. Never run on untrusted inputs.
No GPU or training is used. Output is created only after the entire grid passes.
"""
import argparse
import hashlib
import importlib.util
import json
import platform
from pathlib import Path
import statistics
import sys
from datetime import datetime
import torch

ROOT = Path(__file__).resolve().parents[3]
HISTORICAL = ROOT / 'submissions/experiments/results/local/register-programs-20261113'
ANALYZER = HISTORICAL / 'tools/analyze_registers.py'
PLAN = ROOT / 'configs/register-six-seed-replication-20261114.json'
# Frozen prior to launch; independent of the current mutable helper file.
LAUNCH_CONTROLLER_SHA256 = '43bab961eacc63b666fd232278d861c93f6409071181efdfcf3102847be98125'
LAUNCH_PLAN_SHA256 = '72a546fabcb10a4e0ca122e50111278e9198cc38f4fcc71ad14f6089cf271ef1'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def inventory(root):
    result = {}
    for folder in ('src', 'scripts', 'configs'):
        for p in sorted((root / folder).rglob('*')):
            if p.is_symlink(): raise ValueError('symlink in source snapshot')
            if p.is_file() and p.suffix in ('.py', '.json', '.sh'): result[p.relative_to(root).as_posix()] = sha(p)
    for f in ('pyproject.toml', 'uv.lock'):
        if (root / f).is_file(): result[f] = sha(root/f)
    return result


def fingerprint(files): return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def desc(values):
    return {'n': len(values), 'mean': statistics.mean(values), 'sample_sd': statistics.stdev(values) if len(values)>1 else None,
            'min': min(values), 'max': max(values)}


def stats(rows):
    out = {}
    for cohort, seeds in [('discovery', range(42,45)), ('replication', range(45,51)), ('pooled', range(42,51))]:
        out[cohort] = {}
        for split in ('test_heldout', 'test_seen', 'test_atomic'):
            out[cohort][split] = {}
            by = {(r['seed'], r['condition']): r for r in rows if r['seed'] in seeds and r['split'] == split}
            for metric in ('answer_exact_match', 'length_balanced_function_macro_answer_em'):
                entry = {}
                for c in ('direct', 'filler', 'state'):
                    values = [100*by[(s,c)][metric] for s in seeds]
                    entry[c] = {'per_seed_pp': dict(zip(map(str,seeds), values)), **desc(values)}
                for base in ('direct', 'filler'):
                    values = [100*(by[(s,'state')][metric]-by[(s,base)][metric]) for s in seeds]
                    entry['state_minus_'+base] = {'per_seed_pp': dict(zip(map(str,seeds), values)), **desc(values)}
                out[cohort][split][metric] = entry
    return out



def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.utcoffset() is None: raise ValueError('timestamp must include timezone')
    return result


def check_gate_timing(training_finished, validation_started, validation_finished, test_started):
    if any(training_finished[k] > min(validation_started[k]) for k in training_finished):
        raise ValueError('validation started before training completed')
    if min(test_started) < max(validation_finished):
        raise ValueError('test started before global validation completion')


def verify_completion(batch, name, stage, plan, profile):
    marker = read(batch/'done'/name/(stage+'.json'))
    if marker['task'] != name or marker['stage'] != stage or not marker['files']:
        raise ValueError('completion marker identity mismatch')
    if stage == 'train':
        required = {f'runs/{name}/{x}' for x in ('initial.pt','final.pt','run.json','training_summary.json','training_log.jsonl')}
    else:
        required = {f'evaluations/{name}/{stage}/summary.json', f'evaluations/{name}/{stage}/predictions.jsonl', f'runs/{name}/final.pt'}
    if set(marker['files']) != required: raise ValueError('completion marker required files mismatch')
    for relative, digest in marker['files'].items():
        path = Path(relative)
        if path.is_absolute() or '..' in path.parts or sha(batch/path) != digest:
            raise ValueError('completion marker artifact mismatch')
    attempts = batch/'intents'/name/stage
    intents = sorted(p for p in attempts.glob('*.json') if len(p.stem)==4 and p.stem.isdigit())
    if not intents: raise ValueError('missing launch intent')
    all_intents = [read(path) for path in intents]
    for intent in all_intents:
        cmd=intent['command']
        if (intent['task'] != name or intent['stage'] != stage or
            intent['source_sha256'] != plan['source_sha256'] or intent['manifest_sha256'] != plan['manifest_sha256'] or
            intent['config_sha256'] != plan['training_config_sha256'] or intent['runtime_profile'] != profile or
            intent['controller_sha256'] != LAUNCH_CONTROLLER_SHA256 or intent['plan_sha256'] != LAUNCH_PLAN_SHA256 or
            intent['cuda_visible_devices'] != profile['gpu_uuid'] or '--device' not in cmd or cmd[cmd.index('--device')+1] != 'cuda:0'):
            raise ValueError('launch intent/runtime/pin mismatch')
        if stage != 'train':
            if ('--split' not in cmd or cmd[cmd.index('--split')+1] != stage or '--batch-size' not in cmd or
                cmd[cmd.index('--batch-size')+1] != '32' or '--max-examples' in cmd or
                (stage == 'test_heldout' and '--allow-heldout' not in cmd)):
                raise ValueError('evaluation command mismatch')
    result_path=intents[-1].with_name(intents[-1].stem+'.result.json')
    result=read(result_path)
    if result['returncode'] != 0: raise ValueError('latest attempt did not succeed')
    started = [timestamp(intent['utc']) for intent in all_intents]
    finished = timestamp(result['finished_utc'])
    if finished < started[-1]: raise ValueError('attempt finished before launch')
    return {'intent_sha256':sha(intents[-1]), 'result_sha256':sha(result_path),
            'all_started_utc':[x.isoformat() for x in started], 'successful_finished_utc':finished.isoformat()}



def accept(batch, dataset, output):
    if sha(ANALYZER) != 'f161a78f569f9069b8ee9fcb8f5b029e4a50f2687be6f1d7917da08c845d2b34': raise ValueError('historical analyzer hash mismatch')
    if sha(PLAN) != LAUNCH_PLAN_SHA256: raise ValueError('local plan pin mismatch')
    plan = read(PLAN)
    batch_plan = read(batch/'plan.json')
    if batch_plan != {'sha256': LAUNCH_PLAN_SHA256, 'plan': plan}: raise ValueError('batch plan pin mismatch')
    manifest_path = dataset/'manifest.json'; manifest = read(manifest_path)
    if sha(manifest_path) != plan['manifest_sha256']: raise ValueError('manifest mismatch')
    for name, entry in manifest['files'].items():
        if Path(name).name != name or sha(dataset/name) != entry['sha256']: raise ValueError('data mismatch')
    config = read(ROOT/plan['training_config'])
    if sha(ROOT/plan['training_config']) != plan['training_config_sha256']: raise ValueError('config pin mismatch')
    for name, digest in manifest['source_sha256'].items():
        if sha(ROOT/'src/data8014'/name) != digest: raise ValueError('local oracle/formatting differs from pinned data source')
    spec = importlib.util.spec_from_file_location('register_analyzer', ANALYZER)
    analyzer = importlib.util.module_from_spec(spec); spec.loader.exec_module(analyzer)
    results = []; evidence = []; expected_inventory = None
    training_finished = {}; validation_started = {}; validation_finished = []; test_started = []
    splits = plan['validation_splits'] + plan['test_splits']
    for seed in plan['seeds']:
        reference = None
        profile = read(batch/'seed-profiles'/(str(seed)+'.json'))
        for condition in plan['conditions']:
            name = f'seed{seed}-{condition}'; run = batch/'runs'/name
            attempt_evidence = {stage:verify_completion(batch, name, stage, plan, profile) for stage in ['train']+splits}
            training_finished[name] = timestamp(attempt_evidence['train']['successful_finished_utc'])
            validation_started[name] = [timestamp(t) for sp in plan['validation_splits'] for t in attempt_evidence[sp]['all_started_utc']]
            validation_finished.extend(timestamp(attempt_evidence[sp]['successful_finished_utc']) for sp in plan['validation_splits'])
            test_started.extend(timestamp(t) for sp in plan['test_splits'] for t in attempt_evidence[sp]['all_started_utc'])
            record = read(run/'run.json'); summary = read(run/'training_summary.json'); binding = record['binding']; expected_config = dict(config, seed=seed)
            files = inventory(run/'source_snapshot')
            if len(files) != 84 or fingerprint(files) != plan['source_sha256'] or files != record['provenance']['source_files']:
                raise ValueError(f'{name}: source snapshot closure mismatch')
            if expected_inventory is None: expected_inventory = files
            if files != expected_inventory: raise ValueError(f'{name}: source inventory differs')
            if (record['parameters'] != 848128 or record['dtype'] != 'float32' or record['run_type'] != 'research' or
                binding['config'] != expected_config or binding['condition'] != condition or
                binding['source_sha256'] != plan['source_sha256'] or binding['manifest_sha256'] != plan['manifest_sha256'] or
                record['provenance']['source_sha256'] != plan['source_sha256'] or record['dataset_manifest'] != manifest or
                summary['step'] != 12000): raise ValueError(f'{name}: run binding mismatch')
            initial = torch.load(run/'initial.pt', map_location='cpu', weights_only=False)
            final = torch.load(run/'final.pt', map_location='cpu', weights_only=False)
            for ckpt, step in ((initial,0), (final,12000)):
                if ckpt['step'] != step or ckpt['binding'] != binding or not all(k in ckpt for k in ('model','optimizer','rng')):
                    raise ValueError(f'{name}: checkpoint binding/step/state mismatch')
            if any(sha(ROOT/path) != files[path] for path in ('src/data8014/register_model.py', 'src/data8014/model.py')):
                raise ValueError('local model source differs from frozen source')
            sys.path.insert(0, str(ROOT/'src'))
            from data8014.register_model import RegisterDecoder
            model = RegisterDecoder(expected_config['model'])
            if sum(p.numel() for p in model.parameters()) != 848128: raise ValueError('model parameter count mismatch')
            for cp in (initial, final):
                weights = cp['model']
                if not all(isinstance(v, torch.Tensor) and torch.is_floating_point(v) and bool(torch.isfinite(v).all()) for v in weights.values()):
                    raise ValueError('checkpoint contains nonfinite or nonfloating tensors')
                if sum(v.numel() for v in weights.values()) != 848128: raise ValueError('checkpoint parameter count mismatch')
                model.load_state_dict(weights, strict=True)
            if reference is None: reference = initial['model']
            elif reference.keys() != initial['model'].keys() or any(not torch.equal(reference[k], initial['model'][k]) for k in reference):
                raise ValueError(f'{name}: initial tensors differ within seed')
            del initial, final
            evidence.append({'seed': seed, 'condition': condition, 'initial_sha256': sha(run/'initial.pt'),
                             'final_sha256': sha(run/'final.pt'), 'run_sha256': sha(run/'run.json'),
                             'training_summary_sha256': sha(run/'training_summary.json'), 'source_inventory': files, 'runtime_profile':profile, 'attempts':attempt_evidence,
                             'run_audit': {'dtype':record['dtype'], 'parameters':record['parameters'],
                               **{key:summary.get(key) for key in ('training_target_tokens', 'training_input_tokens', 'training_seconds',
                                   'validation_seconds', 'whole_process_seconds', 'cuda_peak_allocated_bytes', 'cuda_peak_reserved_bytes',
                                   'sampled_device_memory_bytes', 'cpu_rss_bytes')},
                               'measurement_scope':'Training seconds are cumulative loop time including checkpoint I/O. Validation and whole-process seconds and torch allocator peaks apply to the final invocation, including resume when applicable. Device-wide peak and CPU RSS are unmeasured; no throughput benchmark is implied.'}})
            for split in splits:
                entry = {'directory': str(batch/'evaluations'/name/split), 'run_directory': str(run), 'seed': seed,
                         'condition': condition, 'split': split, 'kind': 'research'}
                verified = analyzer.verify_entry(entry, dataset, manifest, plan['manifest_sha256'])
                if verified['subset']: raise ValueError(f'{name}/{split}: subset')
                m = verified['metrics']
                results.append({'cohort':'replication', 'seed': seed, 'condition':condition, 'split':split,
                                'answer_exact_match':m['answer_exact_match'], 'length_balanced_function_macro_answer_em':m['length_balanced_function_macro_answer_em'],
                                'evidence': verified['evidence']})
    if len(results) != 90 or len(evidence) != 18: raise ValueError('incomplete replication grid')
    check_gate_timing(training_finished, validation_started, validation_finished, test_started)
    old_path = HISTORICAL/'test-results.json'
    if sha(old_path) != '9ff78009c9f85886aa9e23c43b954d761d8ea4737db43294887d0faf5e9bd63c': raise ValueError('historical compact summary hash mismatch')
    old = read(old_path)
    for item in old['runs']:
        if item['seed'] not in plan['discovery_seeds'] or item['condition'] not in plan['conditions'] or item['split'] not in plan['test_splits'] or item['subset']:
            raise ValueError('unexpected historical compact summary entry')
        m=item['metrics']
        results.append({'cohort':'discovery_published_summary', 'seed':item['seed'], 'condition':item['condition'], 'split':item['split'],
                        'answer_exact_match':m['answer_exact_match'], 'length_balanced_function_macro_answer_em':m['length_balanced_function_macro_answer_em'], 'evidence':item['evidence']})
    keys={(r['seed'],r['condition'],r['split']) for r in results if r['split'] in plan['test_splits']}
    expected={(s,c,sp) for s in range(42,51) for c in plan['conditions'] for sp in plan['test_splits']}
    if keys != expected or len([r for r in results if r['split'] in plan['test_splits']]) != len(expected): raise ValueError('incomplete or duplicate pooled grid')
    obj = {'schema_version':1, 'plan_sha256':sha(PLAN), 'analyzer_sha256':sha(ANALYZER), 'acceptor_sha256':sha(__file__),
           'manifest_sha256':sha(manifest_path), 'launch_controller_sha256':LAUNCH_CONTROLLER_SHA256,
           'launch_plan_sha256':LAUNCH_PLAN_SHA256, 'latest_validation_finished_utc':max(validation_finished).isoformat(),
           'first_test_started_utc':min(test_started).isoformat(), 'historical_summary_sha256':sha(old_path), 'historical_scope':'Published compact summary; historical checkpoints and predictions not reaccepted here. Seed 42 informed configuration selection.',
           'acceptance_runtime':{'python':platform.python_version(), 'torch':torch.__version__, 'cuda_build':torch.version.cuda, 'device':'CPU'},
           'new_scope':'18 trusted checkpoint pairs and all 90 evaluations independently checked; function IDs from hash-pinned data, not recomputed signatures.',
           'rows':results, 'descriptive_percentage_points':stats(results), 'checkpoint_evidence':evidence}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x',encoding='utf-8',newline='\n') as f: json.dump(obj,f,indent=2,sort_keys=True); f.write('\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--batch',type=Path,required=True); p.add_argument('--dataset',type=Path,required=True); p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); accept(a.batch.resolve(),a.dataset.resolve(),a.output.resolve())

if __name__ == '__main__': main()
