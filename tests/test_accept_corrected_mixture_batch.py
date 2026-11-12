import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'
sys.path.insert(0,str(TOOLS))
spec=importlib.util.spec_from_file_location('corrected_accept_test',TOOLS/'accept_corrected_mixture_batch.py')
accept=importlib.util.module_from_spec(spec); spec.loader.exec_module(accept)


def test_inventory_must_be_stable():
    before={'uid':1000,'files':{'a':{'sha256':'a'*64,'bytes':5}}}
    accept.require_stable_inventory(before,before)
    with pytest.raises(ValueError):
        accept.require_stable_inventory(before,{'uid':1000,'files':{'a':{'sha256':'a'*64,'bytes':6}}})


def test_frozen_reuse_checks_remote_and_local_bytes(tmp_path):
    source=tmp_path/'source'; (source/'control').mkdir(parents=True)
    path=source/'control'/'test.py'; path.write_bytes(b'frozen')
    args=SimpleNamespace(plan=source/'control/plan.json',backup=tmp_path/'backup',remote_hashes={
        'control/test.py':{'sha256':accept.digest(b'frozen'),'bytes':6}})
    accept.reuse_frozen(args,'control/test.py',accept.digest(b'frozen'))
    assert (args.backup/'control/test.py').read_bytes()==b'frozen'
    args.remote_hashes['control/test.py']['bytes']=7
    with pytest.raises(ValueError): accept.reuse_frozen(args,'control/test.py',accept.digest(b'frozen'))


def test_rejects_unsafe_inventory_paths():
    for path in ('../outside','a/../b','/absolute','a\\bad'):
        with pytest.raises(ValueError): accept.relative_path(path)
