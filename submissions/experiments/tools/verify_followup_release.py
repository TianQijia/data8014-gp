"""Verify downloaded follow-up Release assets and their ZIP members."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--assets-dir', type=Path, required=True)
    a = p.parse_args()
    manifest = json.loads(a.manifest.read_text(encoding='utf-8'))
    if manifest['format_version'] != 1:
        raise ValueError('unsupported manifest')
    assets = {r['name']: r for r in manifest['assets']}
    if len(assets) != len(manifest['assets']):
        raise ValueError('duplicate asset')
    expected = {}
    for row in manifest['files']:
        name = row['path']
        path = PurePosixPath(name)
        if name in expected or path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name or row['asset'] not in assets:
            raise ValueError('unsafe, duplicate or unbound member')
        if not row['transformations'] and (row['original_bytes'], row['original_sha256']) != (row['published_bytes'], row['published_sha256']):
            raise ValueError('unreported transformation')
        expected[name] = row
    for name, row in assets.items():
        if Path(name).name != name:
            raise ValueError('unsafe asset name')
        data = (a.assets_dir / name).read_bytes()
        if len(data) != row['bytes'] or sha(data) != row['sha256']:
            raise ValueError(f'asset mismatch: {name}')
        with zipfile.ZipFile(a.assets_dir / name) as z:
            names = z.namelist()
            wanted = {n for n, item in expected.items() if item['asset'] == name}
            if len(set(names)) != len(names) or set(names) != wanted:
                raise ValueError(f'membership mismatch: {name}')
            for info in z.infolist():
                if info.is_dir() or (info.external_attr >> 16) & 0o170000 != 0o100000:
                    raise ValueError('non-regular member')
                content, item = z.read(info), expected[info.filename]
                if len(content) != item['published_bytes'] or sha(content) != item['published_sha256']:
                    raise ValueError(f'member mismatch: {info.filename}')
    print(f"Verified {len(assets)} assets and {len(expected)} members; integrity is not experiment reproduction.")


if __name__ == '__main__':
    main()
