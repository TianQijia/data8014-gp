#!/usr/bin/env python3
"""Create an independently verified, read-only F0 host snapshot over SSH.

Usage: python sync_f0_seed_replication.py --host research10
  --remote-root /var/tmp/data8014-f0-ten-seed-20261125
  --phase validation --destination /absolute/new/local/snapshot

Use --phase final only after testing has finished. Each invocation makes a new,
separate directory and adjacent JSON inventory. It refuses a live train/test
tmux session, live batch process, incomplete or changed receipts, unsafe file
types, or any difference between inventories taken before and after transfer.
Remote data and frozen source are deliberately omitted; keep their independent
backups. The inventory contains relative paths, byte sizes and SHA-256 hashes.
The local host must have OpenSSH; the remote needs python3, tmux and GNU tar.
"""
import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import tarfile
import tempfile

REMOTE = r"""import hashlib,json,os,stat,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve(strict=True)
phase=sys.argv[2]
if not root.is_dir() or root==Path('/'): raise SystemExit('invalid root')
for mode in ('train','test'):
 session='data8014-f0-ten-seeds-20261125-'+mode
 result=subprocess.run(['tmux','has-session','-t','='+session],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 if result.returncode==0: raise SystemExit('active tmux session: '+session)
 if result.returncode!=1: raise SystemExit('cannot check tmux session: '+session)
# Ignore this SSH command's own shell ancestors; its command text embeds the
# detector itself. Check same-user processes including orphaned pilot children.
ancestors=set()
pid=os.getpid()
while pid and pid not in ancestors:
 ancestors.add(pid)
 try: pid=int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[1])
 except (OSError,ValueError,IndexError): break
for proc in Path('/proc').iterdir():
 if not proc.name.isdigit() or int(proc.name) in ancestors: continue
 try:
  if proc.stat().st_uid!=os.getuid(): continue
  args=(proc/'cmdline').read_bytes().replace(b'\0',b' ').decode('utf-8','replace')
 except (FileNotFoundError,ProcessLookupError): continue
 except OSError as e: raise SystemExit('cannot inspect process: '+str(e))
 if str(root) in args and any(x in args for x in ('controller.py','run_f0_seed_replication.py','scripts/run_pilot.py','scripts/train.py','scripts/evaluate.py')):
  raise SystemExit('active batch process pid '+proc.name)
plan=json.loads((root/'plan.json').read_text(encoding='utf-8'))
lanes=plan['lanes']
seeds=[s for values in lanes.values() for s in values]
if len(seeds)!=5 or len(set(seeds))!=5 or any(type(s) is not int for s in seeds): raise SystemExit('expected five unique host seeds')
names=['seed%d-%s'%(s,c) for s in seeds for c in ('direct','filler','state')]
stages=['validation']+(['test_seen','test_heldout'] if phase=='final' else [])
for name in names:
 for stage in stages:
  receipt=root/'controller'/'done'/name/(stage+'.json')
  if not receipt.is_file() or receipt.is_symlink(): raise SystemExit('missing receipt: '+str(receipt))
if phase=='final' and not (root/'test-authorization.json').is_file(): raise SystemExit('missing test authorization')
# Explicit allowlist; never recurse into source, data, input bundles or venv.
tops=['models','controller']+(['tests'] if phase=='final' else [])
fixed=['plan.json','control.sha256','run_f0_seed_replication.py','f0-ten-seed-replication-20261125.json','isolation.json','seeds.json','runtime.json']
if phase=='final': fixed+=['test-authorization.json']
for p in sorted(root.iterdir()):
 if p.name in fixed or p.name.startswith(('launch-','runtime','runner','protocol')) or p.name.endswith('.log'):
  tops.append(p.name)
result={}
def scan(p):
 try: st=p.lstat()
 except FileNotFoundError: raise SystemExit('file disappeared: '+str(p))
 rel=p.relative_to(root).as_posix()
 if stat.S_ISDIR(st.st_mode):
  for child in sorted(p.iterdir()): scan(child)
 elif stat.S_ISREG(st.st_mode):
  h=hashlib.sha256()
  with p.open('rb') as f:
   for block in iter(lambda:f.read(1048576),b''): h.update(block)
  end=p.stat()
  if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=(end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns): raise SystemExit('file changed while hashing: '+rel)
  result[rel]={'size':st.st_size,'sha256':h.hexdigest()}
 else: raise SystemExit('unsafe file type: '+rel)
for name in sorted(set(tops)):
 p=root/name
 if p.exists() or p.is_symlink(): scan(p)
for required in ('plan.json','control.sha256','run_f0_seed_replication.py','f0-ten-seed-replication-20261125.json'):
 if required not in result: raise SystemExit('missing metadata: '+required)
for name in names:
 for stage in stages:
  key='controller/done/'+name+'/'+stage+'.json'
  receipt=json.loads((root/key).read_text(encoding='utf-8'))
  if receipt.get('task')!=name or receipt.get('stage')!=stage or not isinstance(receipt.get('files'),dict) or not receipt['files']: raise SystemExit('invalid receipt '+key)
  for rel,digest in receipt['files'].items():
   if rel not in result or result[rel]['sha256']!=digest: raise SystemExit('receipt artifact mismatch: '+rel)
print(json.dumps(result,sort_keys=True))
"""


def ssh(host, command, **kwargs):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", host, command], check=True, **kwargs)


def inventory(host, remote, phase):
    command = "python3 -c " + shlex.quote(REMOTE) + " " + shlex.quote(remote) + " " + shlex.quote(phase)
    return json.loads(ssh(host, command, capture_output=True, text=True).stdout)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def safe_relative(name):
    """Reject paths that can escape or alias files on Windows and POSIX."""
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or path.as_posix() != name or ".." in path.parts:
        return False
    for part in path.parts:
        if any(c in '<>:"\\|?*' or ord(c) < 32 for c in part) or part.endswith((".", " ")):
            return False
        stem = part.split(".", 1)[0].upper()
        if stem in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(r"(?:COM|LPT)[1-9]", stem):
            return False
    return True


def unpack(archive, output, expected):
    seen = set()
    with tarfile.open(archive, "r:") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            if (not member.isfile() or not safe_relative(member.name)
                    or member.name not in expected or member.name in seen):
                raise ValueError("unsafe, duplicate or unexpected tar member: " + member.name)
            seen.add(member.name)
            target = output.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = tar.extractfile(member)
            if stream is None:
                raise ValueError("tar member cannot be read")
            with stream, target.open("xb") as dest:
                while True:
                    block = stream.read(1048576)
                    if not block: break
                    dest.write(block)
    if seen != set(expected):
        raise ValueError("tar members differ from inventory")


def publish_noreplace(source, destination):
    if os.name == 'nt':
        os.rename(source, destination)  # Windows fails if the target exists.
        return
    # Linux renameat2 makes the no-overwrite check and rename indivisible.
    libc = ctypes.CDLL(None, use_errno=True)
    rename = libc.renameat2
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    if rename(-100, os.fsencode(source), -100, os.fsencode(destination), 1):
        number = ctypes.get_errno()
        if number == errno.EEXIST:
            raise FileExistsError(destination)
        raise OSError(number, os.strerror(number))


def sync(host, remote, phase, destination):
    if not re.fullmatch(r"[A-Za-z0-9_.@-]+", host) or host.startswith("-"):
        raise ValueError("invalid SSH host")
    if not remote.startswith("/") or "\n" in remote or "\0" in remote:
        raise ValueError("remote root must be an absolute POSIX path")
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    sidecar = destination.parent / (destination.name + "-transfer-inventory.json")
    # Exclusive reservation avoids clobbering an existing transfer or inventory.
    with sidecar.open("x", encoding="utf-8", newline="\n") as reservation:
        before = inventory(host, remote, phase)
        if not before: raise ValueError("empty remote inventory")
        for path in before:
            if not safe_relative(path):
                raise ValueError("unsafe inventory path")
        if len({path.casefold() for path in before}) != len(before):
            raise ValueError("case-insensitive inventory path collision")
        with tempfile.TemporaryDirectory(prefix="f0-sync-", dir=destination.parent) as temp:
            temp = Path(temp); archive = temp / "snapshot.tar"; extracted = temp / "snapshot"
            extracted.mkdir()
            cmd = "tar -C " + shlex.quote(remote) + " --hard-dereference --no-recursion --null -T - -cf -"
            with archive.open("xb") as out:
                ssh(host, cmd, input=b"".join(p.encode("utf-8") + b"\0" for p in sorted(before)), stdout=out)
            after = inventory(host, remote, phase)
            if before != after: raise ValueError("remote inventory changed during transfer")
            unpack(archive, extracted, before)
            local = {p.relative_to(extracted).as_posix(): {"size": p.stat().st_size, "sha256": digest(p)}
                     for p in extracted.rglob("*") if p.is_file()}
            if local != before: raise ValueError("downloaded files do not match remote inventory")
            record = {"schema": "f0-seed-replication-transfer-v1", "host": host,
                      "phase": phase, "files": before, "archive_sha256": digest(archive)}
            reservation.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
            reservation.flush()
            # Same filesystem rename; never overwrite an existing snapshot.
            publish_noreplace(extracted, destination)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", required=True)
    p.add_argument("--remote-root", required=True)
    p.add_argument("--phase", choices=("validation", "final"), required=True)
    p.add_argument("--destination", required=True, type=Path)
    a = p.parse_args()
    sync(a.host, a.remote_root, a.phase, a.destination)


if __name__ == "__main__":
    main()
