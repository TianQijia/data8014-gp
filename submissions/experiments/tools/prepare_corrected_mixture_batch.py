"""Build frozen, disjoint corrected-mixture host partitions without starting jobs."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import random
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OLD_SHA = '8dd97cccd6984a4a5833e8c60e2485f8af8dfcfd9f7148af1a18005f80085212'
OLD_LEDGER_SHA = 'e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8'
OLD_PLAN_SHA = '6b80a272f1fa02d45edf9348cc3dff037670fd85aa06276e396456f429f96718'
SOURCE = '4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2'
COMMIT = 'c9fc5e7d0a5b19a74f47f644710c76d611700bb3'
COUNTS = (0, 41, 82, 164, 410, 819, 1359, 1638, 2048, 2731, 3277, 4096)
SEEDS = (102, 103, 104)
CHECKPOINTS = {102:'4c6b234b34574f3c2c60afff47fea784318b069c927eee2828b0be92d02d4bb7',103:'37031560e4063e9f7946cc33b20cd5d813c3f990d6571c9788ea0711c8eaba47',104:'fd2cedbd0f5952926620d03fe19b1f06613551d9730573b7df691763fc93d823'}
TOKENS = {102:192697317,103:192697465,104:192698235}
RUNTIME = ['3.12.4','2.8.0+cu126','12.6','NVIDIA GeForce RTX 3090']
HELPERS = ('run_2d_condition_batch.py','research10_state_runner.py','run_narrow_context_worker.py','late_c_probe.py')
BASE = 'configs/state-segment_reset_2d-30000.json'


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def verify(path, expected):
    if sha(path) != expected:
        raise ValueError(f'Hash mismatch: {path}')


def relative(path):
    if not isinstance(path,str) or '\\' in path or any(x in ('','.','..') for x in path.split('/')) or PurePosixPath(path).is_absolute():
        raise ValueError('Unsafe relative path')
    return path


def expected_jobs():
    return {f'corrected-late-{n:04d}-state-{s}' for n in COUNTS[1:] for s in SEEDS}


def validate_hosts(hosts):
    if set(hosts) != {'research10','research20','research25'}:
        raise ValueError('Expected three authorized hosts')
    jobs = []
    for host, spec in hosts.items():
        if not isinstance(spec.get('jobs'),list) or not spec['jobs'] or len(set(spec['jobs'])) != len(spec['jobs']):
            raise ValueError('Invalid job list')
        if (spec.get('runtime') != RUNTIME or type(spec.get('max_parallel')) is not int or not 1 <= spec['max_parallel'] <= 8
            or spec.get('driver') != ('580.126.20' if host == 'research25' else '550.54.15')
            or not re.fullmatch(r'/[A-Za-z0-9_./-]+',spec.get('remote_root',''))
            or not re.fullmatch(r'/[A-Za-z0-9_./-]+',spec.get('python',''))
            or not re.fullmatch(r'[A-Za-z0-9_-]+',spec.get('tmux_session',''))
            or any(x in ('.','..') for k in ('remote_root','python') for x in spec[k].split('/'))):
            raise ValueError('Invalid host specification: ' + host)
        jobs.extend(spec['jobs'])
    if len(jobs) != 33 or len(set(jobs)) != 33 or set(jobs) != expected_jobs():
        raise ValueError('Job partition must contain each positive dose and seed exactly once')
    if [len(hosts[h]['jobs']) for h in ('research10','research20','research25')] != [14,5,14]:
        raise ValueError('Host allocation differs from authorized 14/5/14')


def validate_data(path, info, late_rows):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    if len(rows) != 8192 or sum('C' in row['program'][1:] for row in rows) != late_rows:
        raise ValueError('Training row count or late-C dose mismatch')
    values = []
    for row in rows:
        m, length = len(row['input']), len(row['program'])
        values.append({'total':(length+1)*m+2*length+3, 'supervised':length*(m+1),
                       'answer':m+1, 'auxiliary':(length-1)*(m+1)})
    for seed in SEEDS:
        indices = list(range(8192)); random.Random(seed+468).shuffle(indices); prefix = indices[:6144]
        actual = {key:468*sum(v[key] for v in values)+sum(values[i][key] for i in prefix) for key in values[0]}
        actual['prefix_index_sha256'] = hashlib.sha256(json.dumps(prefix,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
        if actual != info['expected_tokens'][str(seed)]:
            raise ValueError('Independent token budget mismatch')


def prepare(args):
    cfg, meta, hosts = read(args.config), read(args.generated / 'corrected-mixture.json'), read(args.host_spec)['hosts']
    validate_hosts(hosts)
    verify(args.old_reference, OLD_SHA)
    reference = read(args.old_reference)
    if reference['old_accepted_sha256'] != OLD_LEDGER_SHA or reference['old_results']['plan_sha256'] != OLD_PLAN_SHA:
        raise ValueError('Old reference lineage mismatch')
    verify(args.frozen_batch / 'control/plan.json', OLD_PLAN_SHA)
    old = read(args.frozen_batch / 'control/plan.json')
    if old['source_commit'] != COMMIT or old['training_source_sha256'] != SOURCE or old['training_steps'] != 30000:
        raise ValueError('Frozen source identity mismatch')
    if (cfg['late_counts'] != list(COUNTS) or cfg['model_seeds'] != list(SEEDS) or meta['schema'] != 'corrected-mixture-v1'
        or meta['config_sha256'] != sha(args.config) or set(meta['arms']) != {f'corrected-late-{n:04d}' for n in COUNTS}):
        raise ValueError('Corrected design mismatch')
    sources = {k:(args.frozen_batch / k,v) for k,v in old['files'].items() if k.startswith('code/')}
    sources.update({f'control/{h}':(args.frozen_batch / 'control' / h, old['files'][f'control/{h}']) for h in HELPERS})
    source_manifest = {k.removeprefix('code/'):v for k,(_,v) in sources.items() if k.startswith('code/') and ((k.removeprefix('code/').startswith(('src/','scripts/','configs/')) and k.endswith(('.py','.json','.sh'))) or k in ('code/pyproject.toml','code/uv.lock'))}
    if hashlib.sha256(json.dumps(source_manifest,sort_keys=True).encode()).hexdigest() != SOURCE:
        raise ValueError('Frozen source file manifest fingerprint mismatch')
    for path in old['evaluation_files'].values():
        sources[path] = (args.fresh if path.startswith('fresh-panel/') else args.source / Path(path).name,old['files'][path])
    for n in COUNTS:
        arm = f'corrected-late-{n:04d}'; info = meta['arms'][arm]
        if info['late_rows'] != n or info['fraction_p'] != n/8192 or set(info['expected_tokens']) != set(map(str,SEEDS)):
            raise ValueError('Mixture arm identity mismatch')
        for filename,key,hashkey in [('train_narrow.jsonl','training_data','training_data_sha256'),('manifest.json','training_manifest','training_manifest_sha256')]:
            rel = relative(info[key]); sources[f'mixtures/{arm}/data/{filename}'] = (args.generated / rel,info[hashkey])
        validate_data(args.generated / relative(info['training_data']), info, n)
        manifest = read(args.generated / relative(info['training_manifest']))
        if manifest['files']['train_narrow.jsonl']['sha256'] != info['training_data_sha256']:
            raise ValueError('Training manifest mismatch')
    for path, expected in sources.values(): verify(path,expected)
    zero = meta['arms']['corrected-late-0000']
    verify(args.source / 'train_narrow.jsonl', zero['training_data_sha256'])
    verify(args.source / 'manifest.json', zero['training_manifest_sha256'])
    base = read(args.frozen_batch / 'code' / BASE)
    if base['model']['position_encoding'] != 'segment_reset_2d' or base['training']['max_steps'] != 30000 or base['training']['batch_size'] != 128 or base['training']['precision'] != 'bfloat16':
        raise ValueError('Frozen configuration mismatch')
    # Check trusted historical checkpoints on CPU, including complete resume state.
    import importlib.util
    import torch
    formatting_spec = importlib.util.spec_from_file_location('_corrected_frozen_formatting', args.frozen_batch / 'code/src/data8014/formatting.py')
    formatting = importlib.util.module_from_spec(formatting_spec)
    formatting_spec.loader.exec_module(formatting)
    for seed in SEEDS:
        cp = args.old_baseline_backup / f'jobs/late-c-0000-state-{seed}/training/last.pt'
        verify(cp,CHECKPOINTS[seed]); data = torch.load(cp,map_location='cpu',weights_only=False)
        expected_config = json.loads(json.dumps(base)); expected_config['training']['seed'] = seed
        fields = {'condition':'state','config':expected_config,'step':30000,'epoch':468,'offset':6144,'tokens':TOKENS[seed],
                  'source_sha256':SOURCE,'data_sha256':zero['training_data_sha256'],'data_manifest_sha256':zero['training_manifest_sha256'],
                  'device_type':'cuda','batching_backend':'cached','vocabulary':list(formatting.VOCAB)}
        if any(data.get(k) != v for k,v in fields.items()) or any(data.get(k) is None for k in ('model','optimizer','python_rng','numpy_rng','torch_rng','cuda_rng','vocabulary')):
            raise ValueError(f'Historical baseline checkpoint mismatch: {seed}')
    if args.output.exists(): raise FileExistsError(args.output)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.corrected-prepare-',dir=args.output.parent))
    try:
        commit = subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
        partitions = {}
        for host, spec in hosts.items():
            root = temp / host; (root / 'control').mkdir(parents=True); (root / 'jobs').mkdir()
            for rel,(source,pin) in sources.items():
                dest = root / rel; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,dest); verify(dest,pin)
            shutil.copyfile(args.generated / 'corrected-mixture.json',root / 'control/corrected-mixture.json')
            shutil.copyfile(args.config,root / 'control/design.json')
            specs = {}
            for job in spec['jobs']:
                match = re.fullmatch(r'(corrected-late-\d{4})-state-(102|103|104)',job)
                arm,seed = match.group(1),int(match.group(2))
                specs[job] = {'arm':arm,'condition':'state','seed':seed,'config':'code/'+BASE,'data':f'mixtures/{arm}/data/train_narrow.jsonl','probe':True}
            files = {p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
            plan = {'schema':'corrected-mixture-batch-v1','source_commit':COMMIT,'orchestration_commit':commit,
                    'orchestration_script_sha256':sha(Path(__file__)),'jobs':spec['jobs'],'job_specs':specs,'training_steps':30000,
                    'runtime':spec['runtime'],'driver':spec['driver'],'max_parallel':spec['max_parallel'],'max_attempts':32,
                    'evaluation_files':old['evaluation_files'],'training_source_sha256':SOURCE,'broad_data_sha256':old['broad_data_sha256'],'files':files}
            write(root / 'control/plan.json',plan)
            partitions[host] = {k:spec[k] for k in ('jobs','runtime','driver','max_parallel','remote_root','python','tmux_session')}
            partitions[host]['plan_sha256'] = sha(root / 'control/plan.json')
        global_plan = {'schema':'corrected-mixture-partitions-v1','old_accepted_sha256':OLD_SHA,'old_ledger_sha256':OLD_LEDGER_SHA,
                       'old_reference':reference,'baseline_checkpoints':CHECKPOINTS,'mixture_sha256':sha(args.generated / 'corrected-mixture.json'),
                       'frozen_plan_sha256':OLD_PLAN_SHA,'frozen_source_commit':COMMIT,'frozen_source_sha256':SOURCE,
                       'orchestration_commit':commit,'host_spec_sha256':sha(args.host_spec),'partitions':partitions,
                       'transport_note':'Create jobs/ after any files-only archive extraction before controller check/start.'}
        write(temp / 'global-plan.json',global_plan); temp.rename(args.output)
        return sha(args.output / 'global-plan.json')
    finally:
        if temp.exists(): shutil.rmtree(temp)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('config','generated','frozen-batch','source','fresh','old-reference','old-baseline-backup','host-spec','output'):
        parser.add_argument('--'+name,required=True,type=Path)
    print(prepare(parser.parse_args()))
