"""Restore exact verified checkpoint bytes into a new recovery job directory."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('--source',required=True,type=Path)
p.add_argument('--output',required=True,type=Path)
p.add_argument('--manifest',required=True,type=Path)
a=p.parse_args()
manifest=json.loads(a.manifest.read_text(encoding='utf8'))
a.output.mkdir(parents=True,exist_ok=False)
for name,digest in sorted(manifest.items()):
    source=a.source/name
    if hashlib.sha256(source.read_bytes()).hexdigest()!=digest:
        raise ValueError('recovery source hash mismatch: '+name)
    shutil.copyfile(source,a.output/name)
    if hashlib.sha256((a.output/name).read_bytes()).hexdigest()!=digest:
        raise ValueError('recovery output hash mismatch: '+name)
