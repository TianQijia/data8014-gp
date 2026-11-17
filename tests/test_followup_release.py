import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

import pytest


TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_package_preserves_raw_and_verifier_rejects_changed_or_extra_members(tmp_path, monkeypatch):
    pack, verify = load('package_followup_release'), load('verify_followup_release')
    raw = tmp_path / 'raw'
    raw.mkdir()
    original = b'{"path":"C:\\\\Users\\\\alice\\\\runs"}\n'
    (raw / 'record.json').write_bytes(original)
    (raw / 'checkpoint.pt').write_bytes(b'checkpoint bytes')
    spec = {'tag': 'test-v1', 'source_provenance': {'commit': 'test'}, 'notes': [],
            'groups': [{'asset': 'data.zip', 'sources': [{'root': str(raw), 'prefix': 'runs/test'}]}]}
    spec_path = tmp_path / 'spec.json'
    spec_path.write_text(json.dumps(spec), encoding='utf-8')
    out = tmp_path / 'out'
    monkeypatch.setattr(sys, 'argv', ['package', '--spec', str(spec_path), '--output-dir', str(out)])
    pack.main()
    manifest_path, asset = out / 'release-manifest.json', out / 'data.zip'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    row = next(r for r in manifest['files'] if r['path'].endswith('record.json'))
    assert (raw / 'record.json').read_bytes() == original
    assert row['original_sha256'] == hashlib.sha256(original).hexdigest()
    assert row['transformations'] and row['published_sha256'] != row['original_sha256']
    monkeypatch.setattr(sys, 'argv', ['verify', '--manifest', str(manifest_path), '--assets-dir', str(out)])
    verify.main()
    with zipfile.ZipFile(asset, 'a') as z:
        z.writestr('extra', b'unexpected')
    with pytest.raises(ValueError, match='asset mismatch'):
        verify.main()
    data = asset.read_bytes()
    manifest['assets'][0].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match='membership mismatch'):
        verify.main()


def test_binary_private_signature_is_not_rewritten(tmp_path):
    pack = load('package_followup_release')
    with pytest.raises(ValueError, match='private path in binary'):
        pack.safe_bytes(tmp_path / 'checkpoint.pt', b'C:\\Users\\alice\\private')
