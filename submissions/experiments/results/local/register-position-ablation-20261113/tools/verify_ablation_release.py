"""Verify register Release ZIPs and optionally safely extract into a checkout."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def sha(data): return hashlib.sha256(data).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--manifest',required=True); p.add_argument('--assets-dir',required=True); p.add_argument('--extract-to')
    args=p.parse_args(); manifest=json.loads(Path(args.manifest).read_text(encoding='utf-8')); assets=Path(args.assets_dir)
    if manifest['format_version']!=1: raise ValueError('unsupported manifest')
    own=Path(__file__).read_bytes(); verifier=manifest['verifier']
    if len(own)!=verifier['bytes'] or sha(own)!=verifier['sha256']: raise ValueError('verifier hash mismatch')
    expected={}; asset_rows={a['name']:a for a in manifest['assets']}
    if len(asset_rows)!=len(manifest['assets']): raise ValueError('duplicate asset')
    for item in manifest['files']:
        path=item['path']; parts=PurePosixPath(path)
        if path in expected or parts.is_absolute() or any(x in ('..','.') for x in parts.parts) or '\\' in path or ':' in path: raise ValueError('unsafe or duplicate member')
        if item['asset'] not in asset_rows: raise ValueError('unknown asset')
        expected[path]=item
    data_by_name={}; count=0
    for asset, row in asset_rows.items():
        if Path(asset).name!=asset: raise ValueError('unsafe asset name')
        data=(assets/asset).read_bytes()
        if len(data)!=row['bytes'] or sha(data)!=row['sha256']: raise ValueError('asset hash mismatch')
        with zipfile.ZipFile(assets/asset) as z:
            names=z.namelist(); wanted=[k for k,v in expected.items() if v['asset']==asset]
            if len(names)!=len(set(names)) or set(names)!=set(wanted): raise ValueError('ZIP membership mismatch')
            for info in z.infolist():
                if info.is_dir() or (info.external_attr >> 16) & 0o170000 != 0o100000: raise ValueError('non-regular ZIP member')
                content=z.read(info); e=expected[info.filename]
                if len(content)!=e['published_bytes'] or sha(content)!=e['published_sha256']: raise ValueError('member hash mismatch')
                if not e['transformations'] and (e['published_sha256']!=e['original_sha256'] or e['published_bytes']!=e['original_bytes']): raise ValueError('unreported transformation')
                if '/source_snapshot/' in info.filename and e['transformations']: raise ValueError('source snapshot transformed')
                if info.filename.endswith('/run.json') or '/source_snapshot/' in info.filename: data_by_name[info.filename]=content
                if args.extract_to:
                    base=Path(args.extract_to).resolve(); dest=(base/PurePosixPath(info.filename)).resolve()
                    if not dest.is_relative_to(base): raise ValueError('extraction escapes destination')
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    if dest.exists():
                        if not dest.is_file() or sha(dest.read_bytes())!=e['published_sha256']: raise FileExistsError(f'existing file differs: {info.filename}')
                    else:
                        with dest.open('xb') as f: f.write(content)
                count+=1
    snapshots=0
    for name, content in data_by_name.items():
        if not name.endswith('/run.json'): continue
        record=json.loads(content); source=record['provenance']['source_files']; prefix=name[:-len('run.json')]+'source_snapshot/'
        for relative, expected_sha in source.items():
            if prefix+relative not in data_by_name or sha(data_by_name[prefix+relative])!=expected_sha: raise ValueError('source snapshot file mismatch')
        source_hash=sha(json.dumps(source,sort_keys=True).encode())
        if source_hash!=record['binding']['source_sha256']: raise ValueError('source snapshot fingerprint mismatch')
        snapshots+=1
    print(f'Verified {len(asset_rows)} assets, {count} members, and {snapshots} training source snapshots')
    print('File integrity verification is not model reproduction.')


if __name__=='__main__': main()
