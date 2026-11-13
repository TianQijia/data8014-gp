"""Package only this register study; preserve originals and document transformations."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY = Path('runs/register-programs/20261113')
EXCLUDE_NAMES = {'.run.lock', '.DS_Store'}
EXCLUDE_PARTS = {'__pycache__', 'archive-recheck'}
EXCLUDE_SUFFIXES = {'.pdf', '.pyc', '.tmp'}
WIN_USER = re.compile(rb'(?i)[A-Z]:[\\/]+Users[\\/]+[^\\/\s"\x27,}]+')
UNIX_USER = re.compile(rb'/(?:home|Users)/[^/\s"\x27,}]+')
SECRET = re.compile(rb'(?i)(?:gh[pousr]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|authorization\s*:\s*Bearer\s+\S+|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
EMAIL = re.compile(rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
TEXT = {'.txt', '.json', '.jsonl', '.log', '.md', '.py', '.toml', '.csv', '.yaml', '.yml', '.sh'}


def digest(data): return hashlib.sha256(data).hexdigest()
def ok(path): return path.is_file() and path.name not in EXCLUDE_NAMES and not set(path.parts)&EXCLUDE_PARTS and path.suffix.lower() not in EXCLUDE_SUFFIXES
def files(directory): return sorted(p for p in directory.rglob('*') if ok(p))


def sanitize(path, data):
    steps=[]
    if path.name in ('gpu-before.txt','gpu-after.txt'):
        marker=b'| Processes:'; at=data.find(marker)
        if at < 0: raise ValueError(f'GPU process-table boundary missing: {path.relative_to(ROOT)}')
        boundary=data.rfind(b'\n+',0,at)
        if boundary < 0: raise ValueError('GPU table border missing')
        data=data[:boundary].rstrip()+b'\n\n[Process table omitted for privacy.]\n'; steps.append('omit NVIDIA-SMI process table')
    if path.suffix.lower() in TEXT:
        if WIN_USER.search(data) or UNIX_USER.search(data):
            if path.name != 'runtime-environment.json': raise ValueError(f'unexpected private path in {path.relative_to(ROOT)}')
            data=WIN_USER.sub(b'<REDACTED_USER_ROOT>',data); data=UNIX_USER.sub(b'<REDACTED_USER_ROOT>',data)
            steps.append('replace machine-specific user-root prefix; retain path suffix')
        if SECRET.search(data): raise ValueError(f'possible credential in {path.relative_to(ROOT)}')
        # Email signatures in source code may be authorship, so stop for review rather than silently modify.
        if EMAIL.search(data): raise ValueError(f'email-like text requires review: {path.relative_to(ROOT)}')
    else:
        if WIN_USER.search(data) or UNIX_USER.search(data) or SECRET.search(data): raise ValueError(f'private signature in binary {path.relative_to(ROOT)}')
    if 'source_snapshot' in path.parts and steps: raise ValueError('source snapshot must remain byte-identical')
    return data, steps


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output-dir',required=True); args=p.parse_args()
    out=Path(args.output_dir).resolve()
    if not out.is_relative_to((ROOT/STUDY).resolve()): raise ValueError('output must be inside study directory')
    out.mkdir(parents=True,exist_ok=False)
    research=ROOT/STUDY/'research/2d-12000'; calibration=ROOT/STUDY/'calibration'
    categories={'register-dataset.zip':files(ROOT/'data/register-pilot'),
      'register-research-checkpoints.zip':sorted(p for d in research.glob('seed*-*') if d.is_dir() for p in (d/'initial.pt',d/'final.pt')),
      'register-research-evaluations.zip':files(research/'evaluations'),
      'register-calibration.zip':sum((files(calibration/name) for name in ('2d-12000','absolute-12000','absolute-3000','absolute-30000')),[]),
      'register-provenance.zip':files(research/'logs')+files(research/'analysis')+
        [p for d in sorted(research.glob('seed*-*')) if d.is_dir() for p in files(d) if p.name not in ('initial.pt','final.pt')]+
        files(ROOT/STUDY/'configs')+[ROOT/STUDY/name for name in ('frozen-protocol.json','pretest-semantic-exposure.json','supplemental-pretest-analysis-plan.json','audit-register-pilot.json')]+
        [ROOT/STUDY/'tools'/name for name in ('analyze_registers.py','analyze_unexposed.py','pretest_semantic_exposure.py','render_register_results.py','package_release.py','verify_release.py')]}
    entries=[]; assets=[]; seen=set()
    for asset, paths in categories.items():
        destination=out/asset
        with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
            for path in sorted(paths):
                if not ok(path): raise ValueError(f'bad input: {path}')
                relative=path.relative_to(ROOT).as_posix()
                if relative in seen: raise ValueError(f'duplicate member {relative}')
                seen.add(relative); raw=path.read_bytes(); published,steps=sanitize(path,raw)
                info=zipfile.ZipInfo(relative,(2026,1,1,0,0,0)); info.compress_type=zipfile.ZIP_DEFLATED; info.external_attr=0o100644<<16
                z.writestr(info,published,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
                entries.append({'asset':asset,'path':relative,'original_bytes':len(raw),'original_sha256':digest(raw),
                                'published_bytes':len(published),'published_sha256':digest(published),'transformations':steps})
        data=destination.read_bytes(); assets.append({'name':asset,'bytes':len(data),'sha256':digest(data)})
    manifest={'format_version':1,'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
      'tag':'register-programs-20261113-v1','source_commit':'11d7ce87ffbfbe39eaec46be65f2006de099a8f1',
      'source_sha256':'7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a',
      'notes':['Paths are repository-relative; extract all ZIPs into one checkout at the source commit.',
               'Original scientific artifacts and source snapshots remain byte-identical; operation records may be sanitized as individually listed.',
               'GPU readings are shared-device snapshots, not process-level peaks. Hash verification is not experiment reproduction.',
               'Reference PDFs, scratch fixtures, caches, locks and this package output are excluded.'],
      'assets':assets,'files':entries}
    (out/'register-release-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(f"Packaged {len(entries)} files; {sum(bool(e['transformations']) for e in entries)} sanitized; {len(assets)} ZIPs")


if __name__=='__main__': main()
