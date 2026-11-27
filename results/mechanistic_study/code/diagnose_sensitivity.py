"""Regenerate the three-seed sensitivity rows from the published model summary."""
import argparse, json
from pathlib import Path
from diagnose_phase_aggregate import correlation_rows, original_three_seed_models, writecsv

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--data',type=Path,required=True)
a=p.parse_args()
path=a.data/'diag3b.json'
phase=json.loads(path.read_text(encoding='utf-8'))
# Preserve the original pooled calculations and source registry hash byte-for-byte in value.
pooled=[r for r in phase['correlations'] if r['sample']=='all']
if len(pooled)!=8: raise ValueError('expected eight pooled correlation rows')
phase['correlations']=pooled+correlation_rows('original_three_seeds',original_three_seed_models(phase['models']))
path.write_text(json.dumps(phase,indent=2,allow_nan=False)+'\n',encoding='utf-8')
writecsv(a.data/'diag3b_correlations.csv',phase['correlations'])
