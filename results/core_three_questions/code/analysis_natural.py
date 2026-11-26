"""Weighted summaries for natural predictions with fixed subgroup definitions."""
import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'src'))
from data8014.task import execute


def group_labels(row):
    p=row['program'];result=['all']
    if len(p) in (3,4) and 'RC' in p:
        result.append('seam_cut' if p[1:3]=='RC' else 'seam_uncut')
    if 'RC' in p:
        result.append('rc_all')
        if 'CC' not in p:result.append('rc_no_cc')
        if 'CC' not in p and 'TC' not in p:result.append('rc_no_cc_or_tc')
        first=p.find('RC')+1;previous=row['states'][first-1];actual=row['states'][first]
        if len(p) in (3,4):
            seam='seam_cut' if p[1:3]=='RC' else 'seam_uncut'
            if previous!=actual:result.append(seam+'_c_active')
            if execute(row['input'],p[:first]+p[first+1:])[-1]!=row['answer']:result.append(seam+'_answer_relevant')
        if 'C' not in p[:first]:result.append('rc_no_prior_c')
        if previous!=actual:result.append('rc_c_active')
        if execute(row['input'],p[:first]+p[first+1:])[-1]!=row['answer']:result.append('rc_answer_relevant')
        if 'C' not in p[:first] and previous!=actual:result.append('rc_no_prior_c_active')
        if 'C' not in p[:first] and execute(row['input'],p[:first]+p[first+1:])[-1]!=row['answer']:result.append('rc_no_prior_c_answer_relevant')
    positions=[i for i,x in enumerate(p) if x=='C']
    if len(positions)>=2:
        second=positions[1];previous=row['states'][second-1];actual=row['states'][second]
        result.append('second_c_all')
        relation='second_c_predecessor_'+p[second-1]
        result.append(relation)
        if 'CC' not in p:result.append('multic_no_cc')
        active=previous!=actual
        relevant=execute(row['input'],p[:second]+p[second+1:])[-1]!=row['answer']
        if active:
            result.extend(['second_c_active',relation+'_active'])
            if 'CC' not in p:result.append('multic_no_cc_active')
        if relevant:
            result.extend(['second_c_answer_relevant',relation+'_answer_relevant'])
            if 'CC' not in p:result.append('multic_no_cc_answer_relevant')
    return result


def summarize(rows):
    groups=defaultdict(list)
    for row in rows:
        if execute(row['input'],row['program'])!=row['states']:raise ValueError('oracle mismatch')
        for label in group_labels(row):groups[label].append(row)
    out=[]
    for name,values in sorted(groups.items()):
        n=len(values);total=math.fsum(float(x['weight']) for x in values)
        hits=sum(bool(x['answer_correct']) for x in values)
        weighted=math.fsum(float(x['weight']) for x in values if x['answer_correct'])
        traces=[x for x in values if x.get('condition') in ('state','masked_state')]
        def trace_correct(row):
            pieces=row['output'].split('|')
            return row['terminated'] and len(pieces)==len(row['program']) and pieces==row['states']
        intermediate=[x for x in traces if len(x['program'])>=2]
        def intermediate_correct(row):
            pieces=row['output'].split('|');count=len(row['program'])-1
            return len(pieces)>count and pieces[:count]==row['states'][:count]
        out.append({'group':name,'n':n,'correct':hits,'weight':total,'weighted_correct':weighted,'weighted_accuracy':weighted/total,'trace_n':len(traces),'trace_correct':sum(trace_correct(x) for x in traces),'trace_weight':math.fsum(float(x['weight']) for x in traces),'trace_weighted_correct':math.fsum(float(x['weight']) for x in traces if trace_correct(x)),'full_execution_trace_definition':'all states including final plus EOS','intermediate_trace_n':len(intermediate),'intermediate_trace_correct':sum(intermediate_correct(x) for x in intermediate),'intermediate_trace_weight':math.fsum(float(x['weight']) for x in intermediate),'intermediate_trace_weighted_correct':math.fsum(float(x['weight']) for x in intermediate if intermediate_correct(x))})
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--predictions',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    with open(args.predictions,encoding='utf8') as stream:rows=[json.loads(x) for x in stream if x.strip()]
    scores=summarize(rows);out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    with (out/'groups.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(scores[0]));w.writeheader();w.writerows(scores)
    (out/'groups.json').write_text(json.dumps(scores,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
