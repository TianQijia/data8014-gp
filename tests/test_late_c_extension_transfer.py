"""Check that incomplete or conflicting bulk backups cannot become accepted files."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'submissions/experiments/tools'))
spec = importlib.util.spec_from_file_location('narrow_backup_test', ROOT / 'submissions/experiments/tools/accept_narrow_context_batch.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)


def setup(monkeypatch, tmp_path, remote):
    expected=hashlib.sha256(remote).hexdigest()
    monkeypatch.setattr(mod.subprocess, 'check_output', lambda *a, **k: (expected+'  file\n').encode())
    return SimpleNamespace(host='research10', remote_root='/var/tmp/experiment', backup=tmp_path), expected


def test_scp_bulk_success_is_hash_checked_before_publication(monkeypatch, tmp_path):
    raw=b'actual result bytes\n'; args,expected=setup(monkeypatch,tmp_path,raw)
    def scp(argv, **kwargs):
        assert argv[:6] == ['scp','-q','-C','-o','BatchMode=yes','research10:/var/tmp/experiment/jobs/run/predictions.jsonl']
        assert kwargs['stdout'] is subprocess.DEVNULL and kwargs['check'] is True
        assert not (tmp_path/'jobs/run/predictions.jsonl').exists()
        Path(argv[-1]).write_bytes(raw)
    monkeypatch.setattr(mod.subprocess,'run',scp)
    assert mod.backup(args,'jobs/run/predictions.jsonl',expected) == raw
    assert (tmp_path/'jobs/run/predictions.jsonl').read_bytes() == raw
    assert not list((tmp_path/'transfer-partials').iterdir())


@pytest.mark.parametrize('failed', [False,True])
def test_incomplete_or_failed_scp_preserves_partial_without_publishing(monkeypatch,tmp_path,failed):
    args,expected=setup(monkeypatch,tmp_path,b'complete checkpoint')
    def scp(argv, **kwargs):
        Path(argv[-1]).write_bytes(b'truncated')
        if failed: raise subprocess.CalledProcessError(1,argv)
    monkeypatch.setattr(mod.subprocess,'run',scp)
    with pytest.raises((ValueError,subprocess.CalledProcessError)):
        mod.backup(args,'jobs/run/last.pt',expected)
    assert not (tmp_path/'jobs/run/last.pt').exists()
    partials=list((tmp_path/'transfer-partials').glob('*.partial'))
    assert len(partials)==1 and partials[0].read_bytes()==b'truncated'
    record=json.loads(partials[0].with_suffix('.partial.json').read_bytes())
    assert record['expected']==expected and record['received']==hashlib.sha256(b'truncated').hexdigest()


def test_existing_corrupt_backup_is_never_overwritten(monkeypatch,tmp_path):
    args,expected=setup(monkeypatch,tmp_path,b'correct')
    path=tmp_path/'jobs/run/last.pt';path.parent.mkdir(parents=True);path.write_bytes(b'prior bad bytes')
    monkeypatch.setattr(mod.subprocess,'run',lambda *a,**k: pytest.fail('must not replace existing artifact'))
    with pytest.raises(ValueError,match='existing file preserved'):
        mod.backup(args,'jobs/run/last.pt',expected)
    assert path.read_bytes()==b'prior bad bytes'


def test_explicit_ssh_user_host_and_leading_option_rejection(monkeypatch,tmp_path):
    raw=b'checkpoint'; args,expected=setup(monkeypatch,tmp_path,raw)
    args.host='researcher@research10.example'
    def scp(argv, **kwargs):
        assert argv[-2] == 'researcher@research10.example:/var/tmp/experiment/jobs/run/last.pt'
        Path(argv[-1]).write_bytes(raw)
    monkeypatch.setattr(mod.subprocess,'run',scp)
    assert mod.backup(args,'jobs/run/last.pt',expected) == raw
    args.host='-oProxyCommand=invalid'
    with pytest.raises(ValueError,match='Unsafe'):
        mod.backup(args,'jobs/run/other.pt',expected)


def test_index_mode_requires_inventory_and_rechecks_existing_bytes(monkeypatch,tmp_path):
    raw=b'correct'; args,expected=setup(monkeypatch,tmp_path,raw)
    args.remote_hashes={'jobs/run/last.pt':{'sha256':expected,'bytes':len(raw)}}
    monkeypatch.setattr(mod.subprocess,'check_output',lambda *a,**k: pytest.fail('index must avoid SSH SHA query'))
    path=tmp_path/'jobs/run/last.pt';path.parent.mkdir(parents=True);path.write_bytes(b'wrong')
    with pytest.raises(ValueError,match='existing file preserved'): mod.backup(args,'jobs/run/last.pt',expected)
    with pytest.raises(ValueError,match='inventory missing'): mod.backup(args,'jobs/run/missing.pt')
    assert path.read_bytes()==b'wrong'
