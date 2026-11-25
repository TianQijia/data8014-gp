"""Evaluate the same checkpoint on derived single-operation input panels.

Each source row supplies its original input and weight to R, T and C (weight / 3).
The derived panel is a diagnostic intervention, not the original program panel.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

SCRIPT = Path(__file__).with_name('spatial.py')
spec = importlib.util.spec_from_file_location('spatial_for_single', SCRIPT)
sp = importlib.util.module_from_spec(spec); spec.loader.exec_module(sp)


def derive(rows):
    out=[]
    for r in rows:
        for op in 'RTC':
            state=sp.execute(r['input'],op)[0]
            out.append({**r,'id':r['id']+':single:'+op,'sample_id':r['sample_id']+':single:'+op,
                        'program':op,'program_length':1,'states':[state],'answer':state,
                        'weight':r['weight']/3,'stratum':None,'original_program':r['program']})
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint',required=True); p.add_argument('--data',required=True); p.add_argument('--output',required=True)
    p.add_argument('--device',choices=['cpu','cuda'],default='cuda'); p.add_argument('--batch-size',type=int,default=64); p.add_argument('--threads',type=int,default=4)
    args=p.parse_args(); sp.verify_data(args.data)
    original_read=sp.read
    sp.read=lambda path: derive(original_read(path))
    sp.evaluate(args)
    output=Path(args.output); predictions=original_read(output/'predictions.jsonl')
    by_op={}
    for op in 'RTC':
        rows=[r for r in predictions if r['program']==op]; weight=sum(r['weight'] for r in rows)
        by_op[op]={'N':len(rows),'errors':sum(not r['correct'] for r in rows),'weight_sum':weight,
                   'weighted_error_rate':sum(r['weight']*(not r['correct']) for r in rows)/weight}
    sp.dump(output/'single_operation.json',{'source_data_sha256':sp.sha(args.data),'checkpoint_sha256':sp.sha(args.checkpoint),
        'predictions_sha256':sp.sha(output/'predictions.jsonl'),'script_sha256':sp.sha(__file__),
        'command':sys.argv,'method':'replace program on every input with each of R,T,C; original row weight / 3', 'by_operation':by_op})
if __name__=='__main__': main()
