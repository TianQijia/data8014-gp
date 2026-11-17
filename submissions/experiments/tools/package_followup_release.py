"""Package explicitly selected run roots; never alter inputs or overwrite outputs."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

PRIVATE = re.compile(rb'(?i)(?:[a-z]:(?:\\\\|\\|/)+users(?:\\\\|\\|/)+[^\\/\s"\x27,}]+|/(?:home|Users)/[^/\s"\x27,}]+)')
SECRET = re.compile(rb'(?i)(?:gh[pousr]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|authorization\s*:\s*Bearer\s+\S+|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
TEXT = {'.json', '.jsonl', '.log', '.txt', '.md', '.py', '.sh', '.csv', '.toml', '.yaml', '.yml'}
OMIT = {'__pycache__', '.git', '.run.lock', '.DS_Store'}
SANITIZABLE_AUDIT = 'runs/register-matched-ops/20261117-v3/independent-audit-source.py'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_bytes(path, data):
    if SECRET.search(data):
        raise ValueError(f'possible secret in {path}')
    if path.suffix.lower() in TEXT:
        published, count = PRIVATE.subn(b'<REDACTED_USER_ROOT>', data)
        return published, ['replace machine-specific user-root prefix'] if count else []
    if PRIVATE.search(data):
        raise ValueError(f'private path in binary: {path}')
    if path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as nested:
            for name in nested.namelist():
                if not name.endswith('/'):
                    content = nested.read(name)
                    if PRIVATE.search(content) or SECRET.search(content):
                        raise ValueError(f'private signature in nested archive: {path} / {name}')
    return data, []


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--spec', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding='utf-8'))
    args.output_dir.mkdir(parents=True, exist_ok=False)
    rows, assets, seen = [], [], set()
    for group in spec['groups']:
        asset = group['asset']
        if Path(asset).name != asset or not asset.endswith('.zip'):
            raise ValueError('unsafe asset name')
        dest = args.output_dir / asset
        with zipfile.ZipFile(dest, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
            for source in group['sources']:
                root = Path(source['root'])
                if not root.exists():
                    raise FileNotFoundError(root)
                paths = [root] if root.is_file() else sorted(p for p in root.rglob('*') if p.is_file())
                for path in paths:
                    rel = Path(path.name) if root.is_file() else path.relative_to(root)
                    if any(part in OMIT for part in rel.parts) or path.suffix == '.pyc':
                        continue
                    member = (Path(source['prefix']) / rel).as_posix()
                    if member in seen or member.startswith('/') or '..' in Path(member).parts or ':' in member:
                        raise ValueError(f'unsafe or duplicate member: {member}')
                    seen.add(member)
                    original = path.read_bytes()
                    published, transformations = safe_bytes(path, original)
                    if transformations and ('source_snapshot' in (part.lower() for part in Path(member).parts) or
                                            (path.suffix.lower() == '.py' and member != SANITIZABLE_AUDIT)):
                        raise ValueError(f'source snapshot cannot be transformed: {member}')
                    info = zipfile.ZipInfo(member, (2026, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, published, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
                    rows.append(dict(asset=asset, path=member, original_bytes=len(original), original_sha256=sha(original),
                                     published_bytes=len(published), published_sha256=sha(published), transformations=transformations))
        data = dest.read_bytes()
        assets.append(dict(name=asset, bytes=len(data), sha256=sha(data)))
    manifest = dict(format_version=1, tag=spec['tag'], packager_sha256=sha(Path(__file__).read_bytes()), source_provenance=spec['source_provenance'],
                    notes=spec['notes'], assets=assets, files=rows)
    (args.output_dir / 'release-manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n', encoding='utf-8', newline='\n')
    print(f"Packaged {len(rows)} files, {len(assets)} assets, {sum(bool(r['transformations']) for r in rows)} sanitized")


if __name__ == '__main__':
    main()
