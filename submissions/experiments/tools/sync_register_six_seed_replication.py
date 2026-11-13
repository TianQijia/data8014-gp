#!/usr/bin/env python3
"""Read-only SSH snapshot of a completed shared batch; verify every byte before publish."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile
import sys

REMOTE = r'''import hashlib,json,os,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
if not root.is_dir(): raise SystemExit('batch root missing')
if any((root/'locks').iterdir()): raise SystemExit('workers or stale locks present')
for seed in range(45,51):
 for c in ('direct','filler','state'):
  for stage in ('train','validation_seen','validation_atomic','test_seen','test_atomic','test_heldout'):
   if not (root/'done'/('seed%d-%s'%(seed,c))/(stage+'.json')).is_file(): raise SystemExit('incomplete batch')
result={}
for p in sorted(root.rglob('*')):
 if p.is_symlink(): raise SystemExit('symlink refused: '+str(p))
 if p.is_file():
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(1048576),b''):h.update(b)
  result[p.relative_to(root).as_posix()]={'size':p.stat().st_size,'sha256':h.hexdigest()}
print(json.dumps(result,sort_keys=True))'''


def ssh(host, command, **kwargs): return subprocess.run(['ssh', '-o', 'BatchMode=yes', host, command], check=True, **kwargs)


def remote_inventory(host, root):
    command = 'python3 -c ' + shlex.quote(REMOTE) + ' ' + shlex.quote(root)
    return json.loads(ssh(host,command,capture_output=True,text=True).stdout)


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()


def sync(host, remote, destination):
    if not re.fullmatch(r'[A-Za-z0-9_.@-]+',host) or host.startswith('-'): raise ValueError('invalid SSH host')
    if not remote.startswith('/') or '\n' in remote: raise ValueError('remote root must be an absolute POSIX path')
    destination=destination.resolve()
    if destination.exists(): raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    sidecar=destination.parent/(destination.name+'-transfer-inventory.json')
    # Reserve a unique transfer record before contacting the host; never overwrite it.
    reservation=sidecar.open('x',encoding='utf-8',newline='\n')
    try:
        before=remote_inventory(host,remote)
        with tempfile.TemporaryDirectory(prefix='register-sync-', dir=destination.parent) as temp:
            temp=Path(temp); archive=temp/'batch.tar'; extracted=temp/'batch'; extracted.mkdir()
            with archive.open('wb') as f:
                ssh(host,'tar -C '+shlex.quote(remote)+' -cf - .',stdout=f)
            after=remote_inventory(host,remote)
            if before != after: raise ValueError('remote batch changed during transfer')
            with tarfile.open(archive,'r:') as tar:
                members=tar.getmembers()
                for member in members:
                    path=Path(member.name)
                    if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):
                        raise ValueError('unsafe archive member')
                tar.extractall(extracted, members=members, filter='data')
            local={}
            for p in sorted(extracted.rglob('*')):
                if p.is_symlink(): raise ValueError('local symlink refused')
                if p.is_file(): local[p.relative_to(extracted).as_posix()]={'size':p.stat().st_size,'sha256':digest(p)}
            if local != before: raise ValueError('download inventory mismatch')
            inventory_path=temp/'transfer-inventory.json'
            inventory_path.write_text(json.dumps({'remote_batch_inventory':before,'tar_sha256':digest(archive)},indent=2,sort_keys=True)+'\n',encoding='utf-8')
            # Publish atomically on the destination filesystem; inventory is outside batch bytes.
            extracted.rename(destination)
            reservation.write(inventory_path.read_text(encoding='utf-8'))
            reservation.flush()
    finally:
        reservation.close()


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--host',required=True);p.add_argument('--remote-root',required=True);p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args();sync(a.host,a.remote_root,a.destination)

if __name__=='__main__':main()
