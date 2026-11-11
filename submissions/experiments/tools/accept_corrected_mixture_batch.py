"""Independently accept corrected-mixture outputs against the frozen source."""
import argparse
from collections import Counter
import hashlib
import importlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from prepare_corrected_mixture_batch import (SOURCE, COMMIT, OLD_SHA, OLD_PLAN_SHA, RUNTIME,
    COUNTS, SEEDS, BASE, expected_jobs, sha, relative, validate_data, validate_hosts)



def digest(payload):
    return hashlib.sha256(payload).hexdigest()

def require(record, expected, context):
    for key, value in expected.items():
        if record.get(key) != value:
            raise ValueError(f"{context}: {key} differs")

def save(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"Existing artifact differs: {path.name}")
    else:
        with path.open("xb") as handle:
            handle.write(payload)

def rescore(payload, rows, condition):
    predictions = [json.loads(line) for line in payload.splitlines()]
    for row, pred in zip(rows, predictions, strict=True):
        require(pred, {**row, "condition": condition}, "prediction input binding")
        ids = pred["generated_token_ids"]
        if not isinstance(ids, list) or not ids or any(type(i) is not int or not 0 <= i < len(formatting.VOCAB) for i in ids):
            raise ValueError("Invalid generated token IDs")
        terminated = ids[-1] == formatting.EOS
        content = ids[:-1] if terminated else ids
        target, _ = formatting.target_ids(row, condition)
        limit = min(len(target) + 4, 129 - len(formatting.prompt_ids(row)))
        if formatting.EOS in content or len(ids) > limit or (not terminated and len(ids) != limit):
            raise ValueError("Invalid EOS placement or generation length")
        invalid = any(formatting.VOCAB[i] not in "abcd|#" for i in content)
        require(pred, evaluate.score_output(row, formatting.decode(content), condition,
                                            terminated=terminated, invalid_token=invalid), "token-based scoring")
    return evaluate.summarize(predictions)

def _file_sha(path):
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()

def _transfer_record(path, relative, observed, received, error):
    # The private partial and a separate record remain available for diagnosis.
    record = {"relative": relative, "expected": observed, "received": received,
              "error": error, "partial_file": path.name}
    save(path.with_suffix(path.suffix + ".json"),
         (json.dumps(record, indent=2, ensure_ascii=True) + "\n").encode("utf-8"))

def backup(args, relative, expected=None):
    if (not re.fullmatch(r"[A-Za-z0-9_./-]+", relative)
            or relative.startswith("/") or any(part in ("", ".", "..") for part in relative.split("/"))
            or not re.fullmatch(r"/[A-Za-z0-9_./-]+", args.remote_root)
            or any(part in (".", "..") for part in args.remote_root.split("/"))
            or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", args.host)):
        raise ValueError("Unsafe remote backup path or host")
    remote_path = args.remote_root.rstrip("/") + "/" + relative
    remote = shlex.quote(remote_path)
    inventory = getattr(args, "remote_hashes", None)
    if inventory is not None:
        if relative not in inventory:
            raise ValueError(f"Remote inventory missing {relative}")
        observed = inventory[relative]["sha256"]
    else:
        observed = subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", args.host, "sha256sum -- " + remote], timeout=40).decode().split()[0]
    if not re.fullmatch(r"[0-9a-f]{64}", observed):
        raise ValueError("Invalid remote SHA")
    if expected is not None and observed != expected:
        raise ValueError(f"Remote SHA differs for {relative}")
    path = args.backup / relative
    if path.exists():
        payload = path.read_bytes()
        if digest(payload) != observed or (inventory is not None and len(payload) != inventory[relative]["bytes"]):
            raise ValueError(f"Previously saved bytes differ for {relative}; existing file preserved")
        return payload
    if inventory is None and not relative.endswith((".jsonl", ".pt")):
        payload = subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", args.host, "cat -- " + remote], timeout=180)
        if digest(payload) != observed:
            conflict = args.backup / "transfer-conflicts" / (digest(payload) + ".bin")
            save(conflict, payload)
            save(conflict.with_suffix(".json"),
                 (json.dumps({"relative": relative, "expected": observed, "received": digest(payload)},
                             indent=2) + "\n").encode())
            raise ValueError(f"Downloaded bytes differ for {relative}")
        save(path, payload)
        return payload

    partial_dir = args.backup / "transfer-partials"
    partial_dir.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix="transfer-", suffix=".partial", dir=partial_dir)
    os.close(descriptor)
    partial = Path(name)
    try:
        subprocess.run(["scp", "-q", "-C", "-o", "BatchMode=yes", f"{args.host}:{remote_path}", str(partial)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=600)
        received = _file_sha(partial)
        if received != observed or (inventory is not None and partial.stat().st_size != inventory[relative]["bytes"]):
            raise ValueError(f"Downloaded SHA or size differs for {relative}")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Same-filesystem hard link publishes complete bytes atomically and cannot overwrite.
        try:
            os.link(partial, path)
        except FileExistsError:
            if _file_sha(path) != observed:
                raise ValueError(f"Concurrent backup differs for {relative}; existing file preserved")
        partial.unlink()
        return path.read_bytes()
    except Exception as error:
        received = _file_sha(partial) if partial.exists() else None
        _transfer_record(partial, relative, observed, received,
                         f"{type(error).__name__}: {error}")
        raise

def accept_job(args, plan, plan_sha, panels, job, info):
    spec = plan["job_specs"][job]
    result_path = f"jobs/{job}/result.json"
    payload = backup(args, result_path)
    if job in getattr(args, "previously_completed_results", {}):
        if digest(payload) != args.previously_completed_results[job]:
            raise ValueError("Previously completed result changed")
    result = json.loads(payload)
    expected = {"job": job, "attempt": info["attempt"], "arm": spec["arm"], "seed": spec["seed"],
                "condition": spec["condition"], "plan_sha256": plan_sha, "runtime": plan["runtime"],
                "step": plan["training_steps"], "recovery": info.get("recovery"),
                "vocabulary": list(formatting.VOCAB)}
    reference = "reference_checkpoint" in spec
    if reference:
        checkpoint = spec["reference_checkpoint"]
        expected.update(checkpoint=checkpoint, checkpoint_sha256=plan["files"][checkpoint],
                        source_sha256=spec["reference_source_sha256"], config=spec["reference_config"],
                        data_sha256=plan["broad_data_sha256"], data_manifest_sha256=spec["reference_manifest_sha256"],
                        training_status=None)
    else:
        checkpoint = f"jobs/{job}/training/last.pt"
        config_bytes = (args.plan.parent.parent / spec["config"]).read_bytes()
        if digest(config_bytes) != plan["files"][spec["config"]]:
            raise ValueError("Local frozen model configuration differs")
        config = json.loads(config_bytes)
        config["training"]["seed"] = spec["seed"]
        manifest = str(Path(spec["data"]).with_name("manifest.json").as_posix())
        train_status = json.loads(backup(args, f"jobs/{job}/training/status.json"))
        require(train_status, {"status": "completed", "step": plan["training_steps"],
                               "condition": spec["condition"]}, "Training status")
        expected.update(checkpoint=checkpoint, source_sha256=plan["training_source_sha256"], config=config,
                        data_sha256=plan["files"][spec["data"]], data_manifest_sha256=plan["files"][manifest],
                        batching_backend="cached", training_status=train_status)
    require(result, expected, "Completed job provenance")
    backup(args, checkpoint, result["checkpoint_sha256"])
    if set(result["evaluations"]) != set(panels):
        raise ValueError("Completed job has different panels")
    scores, prediction_sha = {}, {}
    prefix = f"jobs/{job}/attempt-{result['attempt']}/"
    natural = None
    for panel, (test_bytes, rows) in panels.items():
        evaluation = result["evaluations"][panel]
        expected_file = prefix + f"{panel}.jsonl"
        require(evaluation, {"file": expected_file, "data_sha256": digest(test_bytes)}, "Evaluation binding")
        prediction_sha[panel] = evaluation["predictions_sha256"]
        predictions = backup(args, expected_file, prediction_sha[panel])
        metrics = rescore(predictions, rows, spec["condition"])
        if metrics != evaluation["metrics"]:
            raise ValueError(f"Score mismatch for {job}/{panel}")
        scores[panel] = metrics["answer_exact_match"]
        if reference and not math.isclose(scores[panel], spec["reference_em"][panel], rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"Previously accepted broad reference score differs for {job}/{panel}")
        if panel == "heldout":
            natural = predictions
    summary = None
    if spec.get("probe"):
        probe_files = result["probe"]
        local_bytes = {}
        for name in ("predictions.jsonl", "summary.json"):
            path = prefix + "c-probe/" + name
            require(probe_files[name], {"file": path}, "Probe binding")
            local_bytes[name] = backup(args, path, probe_files[name]["sha256"])
        summary = json.loads(local_bytes["summary.json"])
        require(summary["model"], {"checkpoint_sha256": result["checkpoint_sha256"], "seed": spec["seed"],
                                   "training_step": plan["training_steps"],
                                   "variant": result["config"]["model"]["position_encoding"],
                                   "config_sha256": digest(canonical(result["config"])),
                                   "training_source_sha256": result["source_sha256"],
                                   "training_data_manifest_sha256": result["data_manifest_sha256"]}, "Probe model binding")
        data, rows = panels["heldout"]
        recomputed = describe(data, rows, build_probes(rows, task, formatting), local_bytes["predictions.jsonl"],
                              formatting, natural)
        require(summary, recomputed, "Independent C probe rescore")
    row = {"job": job, "arm": spec["arm"], "condition": spec["condition"], "seed": spec["seed"],
           "origin": "reference" if reference else "trained", "position_encoding": result["config"]["model"]["position_encoding"],
           "scores": scores, "probe": summary, "checkpoint_sha256": result["checkpoint_sha256"],
           "result_sha256": digest(payload), "prediction_sha256": prediction_sha,
           "evaluation_rows": sum(len(panel[1]) for panel in panels.values()),
           "training_tokens": None if reference else result["training_status"]["tokens"],
           "training_elapsed_seconds": None if reference else result["training_status"]["elapsed_seconds"],
           "preemptions": info["preemptions"]}
    print(f"Accepted {job}", flush=True)
    return row

def health(args, session):
    if not isinstance(session,str) or not session or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in session):
        raise ValueError('Invalid tmux session')
    stop=shlex.quote(args.remote_root + '/control/STOP')
    cmd = f"if test -e {stop}; then echo stop; else echo clear; fi; if tmux has-session -t {shlex.quote(session)} 2>/dev/null; then echo alive; else echo missing; fi"
    lines=subprocess.check_output(['ssh','-o','BatchMode=yes',args.host,cmd],timeout=40).decode().splitlines()
    if len(lines)!=2 or lines[0] not in ('stop','clear') or lines[1] not in ('alive','missing'):
        raise ValueError('Unexpected remote health response')
    return lines[0]=='stop', lines[1]=='alive'

REMOTE_INVENTORY = r"""
import hashlib,json,os,stat,sys
root=os.path.realpath(sys.argv[1])
if root != sys.argv[1].rstrip('/'): raise ValueError('root is not canonical')
if os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('STOP present')
rootstat=os.stat(root)
if rootstat.st_uid != os.getuid(): raise ValueError('root owner differs from SSH user')
def fail(error): raise error
files={}
for base,dirs,names in os.walk(root,followlinks=False,onerror=fail):
    for name in dirs:
        path=os.path.join(base,name)
        if not stat.S_ISDIR(os.lstat(path).st_mode): raise ValueError('non-directory or symlink')
    for name in names:
        path=os.path.join(base,name); before=os.lstat(path)
        if not stat.S_ISREG(before.st_mode): raise ValueError('non-regular file or symlink')
        rel=os.path.relpath(path,root).replace(os.sep,'/')
        if rel=='control/STOP': raise ValueError('STOP present')
        h=hashlib.sha256()
        with open(path,'rb') as handle:
            for block in iter(lambda:handle.read(1048576),b''): h.update(block)
        after=os.lstat(path)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError('file changed during hashing')
        files[rel]={'bytes':before.st_size,'sha256':h.hexdigest()}
print(json.dumps({'root':root,'root_device':rootstat.st_dev,'root_inode':rootstat.st_ino,'uid':os.getuid(),'files':files},sort_keys=True,separators=(',',':')))
"""

def remote_inventory(args, plan_sha):
    command=' '.join(map(shlex.quote,(args.python,'-c',REMOTE_INVENTORY,args.remote_root)))
    payload=subprocess.check_output(['ssh','-o','BatchMode=yes',args.host,command],timeout=600)
    inventory=json.loads(payload)
    if (inventory.get('root')!=args.remote_root.rstrip('/') or type(inventory.get('uid')) is not int
            or type(inventory.get('root_device')) is not int or type(inventory.get('root_inode')) is not int):
        raise ValueError('Remote inventory identity differs')
    files=inventory.get('files')
    if not isinstance(files,dict) or files.get('control/plan.json',{}).get('sha256')!=plan_sha or 'control/STOP' in files:
        raise ValueError('Remote inventory plan or STOP differs')
    for relative,entry in files.items():
        relative_path(relative)
        if (type(entry.get('bytes')) is not int or entry['bytes']<0 or not isinstance(entry.get('sha256'),str)
                or len(entry['sha256'])!=64 or any(c not in '0123456789abcdef' for c in entry['sha256'])):
            raise ValueError('Malformed remote inventory entry')
    return inventory

def reuse_frozen(args, relative, pin):
    entry=args.remote_hashes.get(relative)
    if entry is None or entry['sha256']!=pin: raise ValueError(f'Remote frozen file differs: {relative}')
    local=(args.plan.parent.parent / relative).read_bytes()
    if digest(local)!=pin or len(local)!=entry['bytes']: raise ValueError(f'Local frozen file differs: {relative}')
    save(args.backup/relative,local)

def require_stable_inventory(initial, final):
    if initial!=final: raise ValueError('Remote completed inventory changed during acceptance')

def relative_path(value):
    return relative(value)


def load_frozen(root, plan):
    """Verify the entire frozen source before importing a uniquely named package."""
    files = plan['files']
    source_files = {k.removeprefix('code/'):v for k,v in files.items() if k.startswith('code/') and
                    ((k.removeprefix('code/').startswith(('src/','scripts/','configs/')) and k.endswith(('.py','.json','.sh')))
                     or k in ('code/pyproject.toml','code/uv.lock'))}
    if digest(json.dumps(source_files,sort_keys=True).encode()) != SOURCE:
        raise ValueError('Frozen source fingerprint mismatch')
    for name, pin in files.items():
        relative_path(name)
        if sha(root/name) != pin: raise ValueError('Local frozen bytes differ: '+name)
    global task, formatting, evaluate, build_probes, canonical, describe
    name = '_corrected_frozen_data8014'
    path = root/'code/src/data8014'
    spec = importlib.util.spec_from_file_location(name, path/'__init__.py',submodule_search_locations=[str(path)])
    package = importlib.util.module_from_spec(spec); sys.modules[name] = package; spec.loader.exec_module(package)
    task = importlib.import_module(name+'.task'); formatting = importlib.import_module(name+'.formatting')
    evaluate = importlib.import_module(name+'.evaluate')
    probe_name = '_corrected_frozen_late_c_probe'
    probe_spec = importlib.util.spec_from_file_location(probe_name,root/'control/late_c_probe.py')
    probe = importlib.util.module_from_spec(probe_spec); sys.modules[probe_name] = probe; probe_spec.loader.exec_module(probe)
    build_probes, canonical, describe = probe.build_probes, probe.canonical, probe.describe


def panels_for(args, plan):
    panels = {}
    for label, path in plan['evaluation_files'].items():
        payload = backup(args,path,plan['files'][path]); rows = [json.loads(line) for line in payload.splitlines()]
        if len(rows) != {'seen':24192,'heldout':15552,'fresh':15552}[label] or len({r['id'] for r in rows}) != len(rows):
            raise ValueError('Evaluation panel identity differs')
        for row in rows:
            states = task.execute(row['input'],row['program'])
            require(row,{'states':states,'answer':states[-1]},'Executor truth')
        panels[label] = payload,rows
    if set(panels) != {'seen','heldout','fresh'}: raise ValueError('Evaluation panels incomplete')
    return panels


def check_checkpoint(args, plan, job, row, mixture):
    import torch
    spec = plan['job_specs'][job]
    path = args.backup/'jobs'/job/'training/last.pt'
    if sha(path) != row['checkpoint_sha256']: raise ValueError('Checkpoint hash differs')
    checkpoint = torch.load(path,map_location='cpu',weights_only=False)
    config = json.loads((args.plan.parent.parent/spec['config']).read_bytes()); config['training']['seed'] = spec['seed']
    manifest = str(PurePosixPath(spec['data']).with_name('manifest.json'))
    budget = mixture['arms'][spec['arm']]['expected_tokens'][str(spec['seed'])]
    require(checkpoint, {'config':config,'condition':'state','step':30000,'epoch':468,'offset':6144,
                         'tokens':budget['total'],'source_sha256':SOURCE,'data_sha256':plan['files'][spec['data']],
                         'data_manifest_sha256':plan['files'][manifest], 'batching_backend':'cached',
                         'device_type':'cuda','vocabulary':list(formatting.VOCAB)},'Checkpoint')
    if row['training_tokens'] != budget['total'] or row['position_encoding'] != 'segment_reset_2d':
        raise ValueError('Training token budget or encoding differs')
    optimizer = checkpoint.get('optimizer')
    if (not isinstance(checkpoint.get('model'),dict) or not checkpoint['model'] or not isinstance(optimizer,dict)
        or not optimizer.get('state') or not optimizer.get('param_groups')): raise ValueError('Missing model or optimizer')
    for key in ('python_rng','numpy_rng'):
        if not isinstance(checkpoint.get(key),tuple) or not checkpoint[key]: raise ValueError('Missing RNG: '+key)
    if not isinstance(checkpoint.get('torch_rng'),torch.Tensor) or not checkpoint['torch_rng'].numel(): raise ValueError('Missing torch RNG')
    rng = checkpoint.get('cuda_rng')
    if not isinstance(rng,(list,tuple)) or not rng or any(not isinstance(r,torch.Tensor) or not r.numel() for r in rng):
        raise ValueError('Missing CUDA RNG')
    if row['evaluation_rows'] != 55296 or any(row['probe'][key]['eligible_rows'] != 15521 for key in ('gold_prefix','natural')):
        raise ValueError('Evaluation or probe count differs')
    row['expected_tokens'] = budget
    row['checkpoint_resume'] = {'epoch':468,'offset':6144,'step':30000,'optimizer_saved':True,'rng_saved':True}


def accept(global_path, backup_root, output, global_sha, old_reference):
    if sha(global_path) != global_sha: raise ValueError('Global plan hash differs')
    if sha(old_reference) != OLD_SHA: raise ValueError('Old reference hash differs')
    global_plan = json.loads(global_path.read_bytes())
    require(global_plan,{'schema':'corrected-mixture-partitions-v1','old_accepted_sha256':OLD_SHA,
                         'frozen_plan_sha256':OLD_PLAN_SHA,'frozen_source_commit':COMMIT,'frozen_source_sha256':SOURCE},'Global plan')
    hosts = global_plan['partitions']; validate_hosts(hosts)
    if global_plan['old_reference'] != json.loads(old_reference.read_bytes()):
        raise ValueError('Embedded old reference differs from pinned ledger')
    results=[]; inventories={}; mixture=None; work=[]
    for host, entry in hosts.items():
        plan_path=global_path.parent/host/'control/plan.json'
        if sha(plan_path) != entry['plan_sha256']: raise ValueError('Plan hash differs')
        plan=json.loads(plan_path.read_bytes())
        require(plan,{'schema':'corrected-mixture-batch-v1','source_commit':COMMIT,'training_source_sha256':SOURCE,
                      'training_steps':30000,'runtime':RUNTIME,'jobs':entry['jobs'],'max_parallel':entry['max_parallel'],
                      'max_attempts':32},'Host plan')
        if set(plan['job_specs']) != set(entry['jobs']): raise ValueError('Job specifications differ')
        for job,spec in plan['job_specs'].items():
            match=re.fullmatch(r'(corrected-late-\d{4})-state-(102|103|104)',job)
            arm,seed=match.group(1),int(match.group(2))
            require(spec,{'arm':arm,'condition':'state','seed':seed,'config':'code/'+BASE,
                          'data':f'mixtures/{arm}/data/train_narrow.jsonl','probe':True},'Job specification')
            if 'reference_checkpoint' in spec: raise ValueError('Unexpected reference evaluation')
        args=SimpleNamespace(host=host,remote_root=entry['remote_root'],backup=backup_root/host,plan=plan_path,python=entry['python'])
        inventory=remote_inventory(args,entry['plan_sha256']); inventories[host]=inventory; args.remote_hashes=inventory['files']
        if backup(args,'control/plan.json',entry['plan_sha256']) != plan_path.read_bytes(): raise ValueError('Remote plan differs')
        stop,alive=health(args,entry['tmux_session'])
        if stop: raise ValueError('Remote STOP is present')
        status=json.loads(backup(args,'control/status.json'))
        require(status,{'plan_sha256':entry['plan_sha256'],'stop_requested':False},'Status')
        if set(status['jobs']) != set(entry['jobs']) or any(i['status'] != 'completed' for i in status['jobs'].values()):
            raise ValueError(f'{host} is not complete; tmux alive={alive}')
        for path,pin in plan['files'].items(): reuse_frozen(args,path,pin)
        load_frozen(plan_path.parent.parent,plan)
        metadata=backup(args,'control/corrected-mixture.json',global_plan['mixture_sha256']); current=json.loads(metadata)
        if mixture is not None and mixture != current: raise ValueError('Mixtures differ between hosts')
        mixture=current
        if mixture['schema'] != 'corrected-mixture-v1': raise ValueError('Mixture schema differs')
        if set(mixture['arms']) != {f'corrected-late-{n:04d}' for n in COUNTS}: raise ValueError('Mixture arms differ')
        for n in COUNTS:
            arm=f'corrected-late-{n:04d}'; info=mixture['arms'][arm]
            data=f'mixtures/{arm}/data/train_narrow.jsonl'; manifest=f'mixtures/{arm}/data/manifest.json'
            if info['late_rows'] != n or info['fraction_p'] != n/8192: raise ValueError('Mixture dose differs')
            if plan['files'][data] != info['training_data_sha256'] or plan['files'][manifest] != info['training_manifest_sha256']:
                raise ValueError('Training data or manifest plan binding differs')
            path=plan_path.parent.parent/data
            if json.loads((plan_path.parent.parent/manifest).read_bytes())['files']['train_narrow.jsonl']['sha256'] != info['training_data_sha256']:
                raise ValueError('Training manifest binding differs')
            validate_data(path,info,n)
        panels=panels_for(args,plan)
        for job in plan['jobs']:
            row=accept_job(args,plan,entry['plan_sha256'],panels,job,status['jobs'][job])
            check_checkpoint(args,plan,job,row,mixture); results.append(row)
        work.append((args,plan))
    if len(results)!=33 or {r['job'] for r in results} != expected_jobs(): raise ValueError('Incomplete matrix')
    for args,plan in work:
        if health(args,hosts[args.host]['tmux_session'])[0]: raise ValueError('Remote STOP appeared during acceptance')
        require_stable_inventory(inventories[args.host],remote_inventory(args,sha(args.plan)))
        save(args.backup/'completed-inventory.json',(json.dumps(inventories[args.host],sort_keys=True,indent=2)+'\n').encode())
    accepted={'schema':'corrected-mixture-accepted-v1','old_reference_sha256':OLD_SHA,
              'old_reference':global_plan['old_reference'],'mixture':mixture,'results':results,
              'plans':{host:e['plan_sha256'] for host,e in hosts.items()},
              'completed_inventory_sha256':{host:digest((json.dumps(inv,sort_keys=True,indent=2)+'\n').encode()) for host,inv in inventories.items()},
              'acceptance_script_sha256':sha(Path(__file__))}
    save(output,(json.dumps(accepted,indent=2,allow_nan=False)+'\n').encode())
    return accepted


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('global-plan','backup','output','old-reference'): parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--global-sha',required=True)
    args=parser.parse_args(); accept(args.global_plan,args.backup,args.output,args.global_sha,args.old_reference)
