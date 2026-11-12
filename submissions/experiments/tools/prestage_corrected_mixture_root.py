"""Prestage one naturally completed original partition without accepting results."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace

from prepare_corrected_mixture_batch import sha, validate_hosts, relative
from accept_corrected_mixture_batch import remote_inventory, require_stable_inventory
from archive_corrected_mixture_batch import REMOTE, ready, ssh, verify_index


def extract_verified(archive_path, files, destination):
    """Publish only regular verified members without overwriting existing bytes."""
    destination.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise ValueError('Staging root is a symlink')
    with tarfile.open(archive_path, 'r:gz') as archive:
        for name, info in sorted(files.items()):
            relative(name)
            target = destination / name
            parent = destination
            for component in Path(name).parts[:-1]:
                parent = parent / component
                parent.mkdir(exist_ok=True)
                if parent.is_symlink() or not parent.is_dir():
                    raise ValueError('Unsafe staging directory: ' + name)
            if target.is_symlink():
                raise ValueError('Staged file is a symlink: ' + name)
            if target.exists():
                if not target.is_file() or target.stat().st_size != info['size'] or sha(target) != info['sha256']:
                    raise ValueError('Existing staged file differs: ' + name)
                continue
            fd, partial_name = tempfile.mkstemp(prefix='.stage-', suffix='.partial', dir=target.parent)
            partial = Path(partial_name)
            with os.fdopen(fd, 'wb') as output, archive.extractfile(name) as source:
                while block := source.read(1024 * 1024):
                    output.write(block)
            if partial.stat().st_size != info['size'] or sha(partial) != info['sha256']:
                raise ValueError('Extracted file differs: ' + name)
            try:
                os.link(partial, target)
            except FileExistsError:
                if target.is_symlink() or not target.is_file() or target.stat().st_size != info['size'] or sha(target) != info['sha256']:
                    raise ValueError('Concurrent staged file differs: ' + name)
            partial.unlink()


def stage(global_path, global_sha, root_id, backup):
    if sha(global_path) != global_sha:
        raise ValueError('Global plan hash differs')
    global_plan = json.loads(global_path.read_bytes())
    if global_plan.get('schema') != 'corrected-mixture-partitions-v1':
        raise ValueError('Global plan schema differs')
    entries = global_plan['partitions']
    validate_hosts(entries)
    # The donor requires the amendment-specific fence and cannot use this tool.
    if root_id not in ('research10', 'research20'):
        raise ValueError('Only ordinary original roots may be staged')
    entry = entries[root_id]
    plan_path = global_path.parent / root_id / 'control/plan.json'
    if sha(plan_path) != entry['plan_sha256']:
        raise ValueError('Frozen plan differs')
    plan = json.loads(plan_path.read_bytes())
    if plan['jobs'] != entry['jobs'] or set(plan['job_specs']) != set(entry['jobs']):
        raise ValueError('Plan jobs differ')
    args = SimpleNamespace(host=root_id, remote_root=entry['remote_root'], python=entry['python'])
    inventory = remote_inventory(args, entry['plan_sha256'])
    for name, pin in plan['files'].items():
        relative(name)
        local = plan_path.parent.parent / name
        if sha(local) != pin or inventory['files'].get(name, {}).get('sha256') != pin:
            raise ValueError('Frozen file differs: ' + name)
    status_sha = inventory['files']['control/status.json']['sha256']
    ready(root_id, entry, plan, status_sha)
    command = 'nice -n 10 ionice -c 3 ' + shlex.quote(entry['python']) + ' -c ' + shlex.quote(REMOTE)
    command += ' ' + shlex.quote(entry['remote_root']) + ' ' + shlex.quote(entry['plan_sha256'])
    info = json.loads(ssh(root_id, command, timeout=7200))
    root = entry['remote_root'].rstrip('/')
    expected = root.rsplit('/', 1)[0] + '/.' + root.rsplit('/', 1)[1] + '-archive-' + entry['plan_sha256'] + '.tar.gz'
    if info['archive'] != expected or info['uid'] != inventory['uid']:
        raise ValueError('Archive identity differs')
    files = {k: {'size': v['bytes'], 'sha256': v['sha256']} for k, v in inventory['files'].items()}
    if info['files'] != files:
        raise ValueError('Archive inventory differs')
    staging = backup / '.prestage'
    staging.mkdir(parents=True, exist_ok=True)
    archive_path = staging / (root_id + '-' + info['archive_sha256'] + '.tar.gz')
    if not archive_path.exists():
        fd, name = tempfile.mkstemp(prefix=root_id + '-', suffix='.partial', dir=staging)
        os.close(fd)
        partial = Path(name)
        subprocess.run(['scp', '-q', '-C', '-o', 'BatchMode=yes', root_id + ':' + info['archive'], str(partial)], check=True, timeout=7200)
        verify_index(partial, files, info['archive_sha256'], info['archive_bytes'])
        try:
            os.link(partial, archive_path)
        except FileExistsError:
            pass
        partial.unlink()
    verify_index(archive_path, files, info['archive_sha256'], info['archive_bytes'])
    ready(root_id, entry, plan, status_sha)
    require_stable_inventory(inventory, remote_inventory(args, entry['plan_sha256']))
    extract_verified(archive_path, files, backup / root_id)
    # Recheck after extraction; this record is a staging receipt, not acceptance.
    ready(root_id, entry, plan, status_sha)
    require_stable_inventory(inventory, remote_inventory(args, entry['plan_sha256']))
    receipt = {'schema': 'corrected-mixture-prestage-v1', 'global_plan_sha256': global_sha,
               'root_id': root_id, 'host': root_id, 'plan_sha256': entry['plan_sha256'],
               'inventory': inventory, 'archive': info}
    data = (json.dumps(receipt, indent=2, sort_keys=True) + '\n').encode('utf-8')
    path = staging / (root_id + '-receipt.json')
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Existing staging receipt differs')
    else:
        with path.open('xb') as handle:
            handle.write(data)
    return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--global-plan', required=True, type=Path)
    parser.add_argument('--global-sha', required=True)
    parser.add_argument('--root-id', required=True, choices=('research10', 'research20'))
    parser.add_argument('--backup', required=True, type=Path)
    args = parser.parse_args()
    print(stage(args.global_plan, args.global_sha, args.root_id, args.backup))
