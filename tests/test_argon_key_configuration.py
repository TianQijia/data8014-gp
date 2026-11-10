"""Keep interactive credential configuration outside source control."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('argon_key_config_test', ROOT / 'scripts/configure_argon_key.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_atomic_local_key_save_never_leaves_temporary_secret(tmp_path):
    path = tmp_path / 'profile/argon-api-key.txt'
    module.save_key('example-secret-value-001', path)
    assert path.read_bytes() == b'example-secret-value-001\n'
    module.save_key('example-secret-value-002', path)
    assert path.read_bytes() == b'example-secret-value-002\n'
    assert [p.name for p in path.parent.iterdir()] == ['argon-api-key.txt']


def test_bad_input_preserves_existing_key(tmp_path):
    path = tmp_path / 'credential.txt'
    module.save_key('example-secret-value-001', path)
    for value in ('', 'xxx', 'two pieces', 'line\nbreak'):
        with pytest.raises(ValueError):
            module.save_key(value, path)
    assert path.read_bytes() == b'example-secret-value-001\n'


def test_repo_path_is_rejected_before_writing():
    with pytest.raises(ValueError, match='outside'):
        module.save_key('example-secret-value-001', ROOT / 'should-not-exist-key.txt')
    assert not (ROOT / 'should-not-exist-key.txt').exists()


def test_local_profile_default_matches_consultation_reader(monkeypatch, tmp_path):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    assert module.default_key_path() == tmp_path / 'data8014/argon-api-key.txt'
