import hashlib
import io
import sys
import tarfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'
sys.path.insert(0, str(TOOLS))
from prestage_corrected_mixture_root import extract_verified


def test_extract_preserves_existing_and_rejects_conflict(tmp_path):
    path = tmp_path / 'archive.tar.gz'
    payload = b'frozen'
    with tarfile.open(path, 'w:gz') as tar:
        member = tarfile.TarInfo('jobs/example/result.json')
        member.size = len(payload)
        tar.addfile(member, io.BytesIO(payload))
    files = {'jobs/example/result.json': {'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}}
    destination = tmp_path / 'backup'
    extract_verified(path, files, destination)
    extract_verified(path, files, destination)
    target = destination / 'jobs/example/result.json'
    target.write_bytes(b'conflict')
    with pytest.raises(ValueError):
        extract_verified(path, files, destination)
    assert target.read_bytes() == b'conflict'


def test_extract_rejects_path_traversal(tmp_path):
    path = tmp_path / 'archive.tar.gz'
    with tarfile.open(path, 'w:gz'):
        pass
    with pytest.raises(ValueError):
        extract_verified(path, {'../escape': {'size': 0, 'sha256': '0' * 64}}, tmp_path / 'backup')
