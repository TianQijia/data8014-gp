"""Package only new position-ablation artifacts, preserving and identifying original bytes."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY=Path('runs/register-position-ablation/20261113')
EXCLUDED={'.run.lock','.DS_Store'};EXCLUDED_PARTS={'__pycache__','versions-scratch'};EXCLUDED_SUFFIXES={'.pyc','.pdf','.tmp'}
WIN=re.compile(rb'(?i)[A-Z]:[\\/]+Users[\\/]+[^\\/\s"\x27,}]+')
UNIX=re.compile(rb'/(?:home|Users)/[^/\s"\x27,}]+')
SECRET=re.compile(rb'(?i)(?:gh[pousr]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|authorization\s*:\s*Bearer\s+\S+|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
EMAIL=re.compile(rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
TEXT={'.txt','.json','.jsonl','.log','.md','.py','.toml','.csv','.yaml','.yml','.sh'}


def sha(data):return hashlib.sha256(data).hexdigest()
def ok(p):return p.is_file() and p.name not in EXCLUDED and not set(p.parts)&EXCLUDED_PARTS and p.suffix.lower() not in EXCLUDED_SUFFIXES
def files(path):return sorted(p for p in path.rglob('*') if ok(p))
def sanitized(path,data):
    changes=[]
    if path.suffix.lower() in TEXT:
        if WIN.search(data) or UNIX.search(data):
            if path.name not in ('invocation.json','invocation-records.json','runtime-environment.json','position-comparison.json'):
                raise ValueError(f'unexpected private path: {path.relative_to(ROOT)}')
            data=WIN.sub(b'<REDACTED_USER_ROOT>',data);data=UNIX.sub(b'<REDACTED_USER_ROOT>',data)
            changes.append('replace machine-specific user-root prefix while retaining path suffix')
        if SECRET.search(data) or EMAIL.search(data):raise ValueError(f'credential/email signature requires review: {path.relative_to(ROOT)}')
    elif WIN.search(data) or UNIX.search(data) or SECRET.search(data):raise ValueError(f'private signature in binary: {path.relative_to(ROOT)}')
    if 'source_snapshot' in path.parts and changes:raise ValueError('source snapshot may not be changed')
    return data,changes


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-dir',required=True);a=p.parse_args();study=ROOT/STUDY
    protocol=study/'frozen-protocol.json';diag=study/'diagnostics';probe_plan=diag/'gold-prefix-plan.json'
    plan=json.loads(probe_plan.read_text(encoding='utf-8'))
    if sha((diag/'gold_prefix_probe.py').read_bytes())!=plan['algorithm_sha256']:raise ValueError('frozen probe source mismatch')
    if not (diag/'saved-prediction-diagnostics.json').is_file() or not (study/'analysis/position-comparison.json').is_file():raise ValueError('analyses incomplete')
    for seed in (42,43,44):
        for encoding in ('2d','absolute'):
            directory=diag/'probe'/f'seed{seed}-{encoding}';summary=json.loads((directory/'summary.json').read_text(encoding='utf-8'))
            if summary['seed']!=seed or summary['encoding']!=encoding or summary['panel_count']!=2048 or summary['plan_sha256']!=sha(probe_plan.read_bytes()) or summary['per_example_sha256']!=sha((directory/'per-example.jsonl').read_bytes()):raise ValueError('probe incomplete or mismatch')
    out=Path(a.output_dir).resolve()
    if not out.is_relative_to(study.resolve()):raise ValueError('output must be inside study directory')
    out.mkdir(parents=True,exist_ok=False)
    runs=study/'runs'; evaluations=study/'evaluations'
    groups={'ablation-checkpoints.zip':sorted(p for seed in (42,43,44) for p in (runs/f'seed{seed}-state/initial.pt',runs/f'seed{seed}-state/final.pt')),
      'ablation-evaluations.zip':files(evaluations),
      'ablation-diagnostics.zip':files(diag),
      'ablation-provenance.zip':files(study/'analysis')+files(study/'configs')+files(study/'logs')+files(study/'tools')+[protocol]+
        [p for seed in (42,43,44) for p in files(runs/f'seed{seed}-state') if p.name not in ('initial.pt','final.pt')]}
    seen=set();items=[];assets=[]
    for name,paths in groups.items():
        dest=out/name
        with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
            for path in sorted(paths):
                if not ok(path):raise ValueError(f'unexpected input {path}')
                relative=path.relative_to(ROOT).as_posix()
                if relative in seen:raise ValueError(f'duplicate member: {relative}')
                seen.add(relative);original=path.read_bytes();published,changes=sanitized(path,original)
                info=zipfile.ZipInfo(relative,(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                z.writestr(info,published,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
                items.append({'asset':name,'path':relative,'original_bytes':len(original),'original_sha256':sha(original),
                              'published_bytes':len(published),'published_sha256':sha(published),'transformations':changes})
        payload=dest.read_bytes();assets.append({'name':name,'bytes':len(payload),'sha256':sha(payload)})
    verifier=(study/'tools/verify_ablation_release.py').read_bytes()
    with (out/'verify-ablation-release.py').open('xb') as f:f.write(verifier)
    manifest={'format_version':1,'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
      'tag':'register-position-ablation-20261113-v1','source_commit':'00fd6a8a4728b3209e003ce19953b7473f411d0b',
      'source_sha256':'7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a',
      'verifier':{'name':'verify-ablation-release.py','bytes':len(verifier),'sha256':sha(verifier)},
      'prior_register_release':{'tag':'register-programs-20261113-v1','url':'https://github.com/TianQijia/data8014-gp/releases/tag/register-programs-20261113-v1',
          'manifest_sha256':'e7b9ec6d0eecf946050ce3771cac607b24ca6c1f824934fb947783a86bc7f329',
          'note':'Dataset and existing 2D checkpoints/predictions are referenced from this prior Release, not duplicated.'},
      'notes':['Post-hoc ablation; prior 2D results were known.','Paths are repo-relative; verify and extract prior register Release first, then this Release.',
          'Original scientific artifacts and source snapshots are unmodified; operation-record transformations are listed per file.',
          'Reference PDFs, scratch outputs, caches, lock files and unrelated RTC artifacts are excluded. Integrity checks are not training reproduction.'],
      'assets':assets,'files':items}
    (out/'ablation-release-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
    print(f"Packaged {len(items)} files across {len(assets)} ZIPs; sanitized {sum(bool(x['transformations']) for x in items)}")


if __name__=='__main__':main()
