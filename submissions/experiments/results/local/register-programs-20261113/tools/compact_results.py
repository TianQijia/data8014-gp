"""Extract auditable summaries without copying local paths or bulk predictions."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--primary', required=True); p.add_argument('--secondary', required=True); p.add_argument('--output-dir', required=True)
    args = p.parse_args(); primary_path = Path(args.primary); secondary_path = Path(args.secondary)
    primary = json.loads(primary_path.read_text(encoding='utf-8')); secondary = json.loads(secondary_path.read_text(encoding='utf-8'))
    out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    a = {'source_analysis_sha256': sha(primary_path), 'analyzer_sha256': primary['analyzer_sha256'],
         'analysis_manifest_sha256': primary['analysis_manifest_sha256'],
         'runs': [{k: r[k] for k in ('seed', 'condition', 'split', 'subset', 'metrics', 'evidence')} for r in primary['runs']],
         'paired_research_full_split': primary['paired_research_full_split']}
    b = {'source_analysis_sha256': sha(secondary_path), 'scope': secondary['scope'], 'evidence': secondary['evidence'],
         'subset_count': secondary['subset_count'], 'runs': secondary['runs'], 'paired_contrasts': secondary['paired_contrasts']}
    for name, payload in (('test-results.json', a), ('unexposed-results.json', b)):
        with (out/name).open('x',encoding='utf-8',newline='\n') as f: json.dump(payload,f,indent=2,sort_keys=True); f.write('\n')


if __name__ == '__main__': main()
