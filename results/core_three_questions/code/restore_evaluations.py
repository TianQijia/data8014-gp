"""Restore verified completed evaluation splits into a new recovery job."""
import argparse,hashlib,json,shutil
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--source',required=True,type=Path)
p.add_argument('--output',required=True,type=Path)
p.add_argument('--manifest',required=True,type=Path)
a=p.parse_args()
manifest=json.loads(a.manifest.read_text(encoding='utf8'))
for item in manifest:
 source=a.source/item['name'];target=a.output/item['name']
 if not source.is_file() or source.stat().st_size!=item['size'] or hashlib.sha256(source.read_bytes()).hexdigest()!=item['sha256']:
  raise ValueError('source differs from recorded result')
 target.parent.mkdir(parents=True,exist_ok=True)
 if target.exists():raise FileExistsError(target)
 shutil.copyfile(source,target)
 if target.stat().st_size!=item['size'] or hashlib.sha256(target.read_bytes()).hexdigest()!=item['sha256']:
  raise ValueError('restored output mismatch')
