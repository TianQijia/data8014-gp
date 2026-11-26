"""Full-prefix state-model diagnostics with explicit token-level receipts.

This file never mutates training artifacts. Each output is a new directory.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))
from data8014.formatting import BOS, EOS, PAD, PROGRAM, TARGET, TOKEN_IDS, VOCAB, prompt_ids
from data8014.model import Decoder
from data8014.task import execute


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path):
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def segment(tokens):
    """A state is usable only with an observed legal boundary."""
    chars = []
    for token in tokens:
        if token in (TOKEN_IDS['|'], EOS):
            return ''.join(chars), token
        if token not in (TOKEN_IDS[c] for c in 'abcd'):
            return None, None
        chars.append(VOCAB[token])
    return None, None


def generate(model, prefixes, device, max_tokens, program_lengths=None):
    """Greedy decoding, padding on the right and recomputing full prefix each time."""
    contexts = [list(p) for p in prefixes]
    outputs = [[] for _ in contexts]
    done = [False] * len(contexts)
    with torch.inference_mode():
        for _ in range(max_tokens):
            active = [i for i, flag in enumerate(done) if not flag]
            if not active:
                break
            lengths = [len(contexts[i]) for i in active]
            width = max(lengths)
            x = torch.full((len(active), width), PAD, dtype=torch.long, device=device)
            for j, i in enumerate(active):
                x[j, :lengths[j]] = torch.tensor(contexts[i], device=device)
            if program_lengths is None:
                logits = model(x)
            else:
                sizes = torch.tensor([program_lengths[i] for i in active], device=device)
                logits = model(x, sizes)
            picks = logits[torch.arange(len(active), device=device), torch.tensor(lengths, device=device) - 1].argmax(-1).tolist()
            for i, token in zip(active, picks):
                outputs[i].append(token)
                if token in (TOKEN_IDS['|'], EOS):
                    done[i] = True
                else:
                    contexts[i].append(token)
    return outputs


def gold_prefix(row, before_step):
    result = prompt_ids(row)
    for state in row['states'][:before_step - 1]:
        result.extend(TOKEN_IDS[c] for c in state)
        result.append(TOKEN_IDS['|'])
    return result


def single_prefix(state, op):
    return [BOS] + [TOKEN_IDS[c] for c in state] + [PROGRAM, TOKEN_IDS[op], TARGET]


def run_step(model, items, device, batch_size, mask_model=False):
    out = []
    for start in range(0, len(items), batch_size):
        batch = items[start:start + batch_size]
        lengths = [item['program_length'] for item in batch] if mask_model else None
        generated = generate(model, [x['prefix'] for x in batch], device,
                             max(x['max_tokens'] for x in batch), lengths)
        for item, tokens in zip(batch, generated):
            value, boundary = segment(tokens)
            valid = value is not None and len(value) == item['length']
            out.append({'tokens': tokens, 'value': value if valid else None,
                        'boundary': boundary, 'valid': valid})
    return out


def load_model(checkpoint, model_code, device):
    ck = torch.load(checkpoint, map_location='cpu', weights_only=False)
    config = ck['config']['model']
    if config.get('position_encoding') != 'segment_reset_2d':
        raise ValueError('checkpoint is not segment-reset 2D')
    if model_code:
        spec = importlib.util.spec_from_file_location('core_training_for_eval', model_code)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        masked = ck.get('condition') == 'masked_state'
        model = module.CoreDecoder(config, masked_answer=masked)
    else:
        if ck.get('condition') != 'state':
            raise ValueError('baseline must be State')
        masked = False
        model = Decoder(config)
    model.load_state_dict(ck['model'], strict=True)
    model.to(device).eval()
    return model, ck, masked


def target_step(row, rule):
    program = row['program']
    if rule == 'rc':
        index = program.find('RC')
        return index + 2 if index >= 0 else None
    if rule == 'second-c':
        positions = [i + 1 for i, op in enumerate(program) if op == 'C']
        return positions[1] if len(positions) >= 2 else None
    raise ValueError(rule)


def expected_state(row, op, state):
    return execute(state, op)[0]


def candidate_cc(state):
    """Find one exact preimage under simultaneous C with a four-state DP."""
    paths = {state[0]: state[0]}
    for target in state[1:]:
        next_paths = {}
        for previous, value in sorted(paths.items()):
            for current in 'abcd':
                emitted = 'b' if previous == 'b' and current == 'a' else current
                if emitted == target and current not in next_paths:
                    next_paths[current] = value + current
        paths = next_paths
        if not paths:
            return None
    answer = min(paths.values())
    assert execute(answer, 'C')[0] == state
    return answer


def diagnostics(args):
    script_sha256 = digest(__file__)
    if digest(args.checkpoint) != args.checkpoint_sha256 or digest(args.panel) != args.panel_sha256:
        raise ValueError('checkpoint or panel hash mismatch')
    if digest(args.predictions) != args.predictions_sha256:
        raise ValueError('natural prediction hash mismatch')
    records = read_jsonl(args.panel)
    predictions = read_jsonl(args.predictions)
    if len(records) != len(predictions):
        raise ValueError('panel length mismatch')
    for row, pred in zip(records, predictions):
        if any(row.get(k) != pred.get(k) for k in ('id', 'input', 'program', 'answer', 'weight')):
            raise ValueError('prediction differs from evaluation panel')
        if execute(row['input'], row['program']) != row['states']:
            raise ValueError('oracle mismatch')
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(args.threads)
    model, checkpoint, masked = load_model(args.checkpoint, args.model_code, args.device)
    prior_path=Path(args.reuse_target)
    prior_meta=json.loads((prior_path.parent/'metrics.json').read_text(encoding='utf8'))
    if prior_meta['checkpoint_sha256']!=args.checkpoint_sha256 or prior_meta['panel_sha256']!=args.panel_sha256 or prior_meta['predictions_sha256']!=args.predictions_sha256 or prior_meta['output_sha256']!=digest(prior_path):
        raise ValueError('prior probe checkpoint/panel/prediction binding mismatch')
    prior = {r['id']:r for r in read_jsonl(args.reuse_target)}
    if len(prior)!=len(records): raise ValueError('reuse requires one prior target diagnostic per panel row')
    if args.rule == 'all-errors':
        selected = []
        for row,pred in zip(records,predictions):
            parts=pred.get('output','').split('|')
            for index,gold in enumerate(row['states']):
                step=index+1
                boundary_ok=(len(parts)>step if step<len(row['program']) else pred['terminated'] and len(parts)==step)
                if index<len(parts) and parts[index]==gold and not boundary_ok and step!=prior[row['id']]['target_step']:
                    selected.append((row,pred,step))
    else:
        selected = [(r, p, target_step(r, args.rule)) for r, p in zip(records, predictions)]
        selected = [(r, p, t) for r, p, t in selected if t is not None]
    rows = []
    batch_size = args.batch_size
    for start in range(0, len(selected), batch_size):
        batch = selected[start:start + batch_size]
        gold_jobs, single_jobs, alt_jobs = [], [], []
        for row, pred, t in batch:
            previous = row['states'][t - 2] if t > 1 else row['input']
            op = row['program'][t - 1]
            gold_jobs.append({'prefix': gold_prefix(row, t), 'length': len(previous), 'max_tokens':len(previous)+5, 'program_length':len(row['program'])})
            single_jobs.append({'prefix': single_prefix(previous, op), 'length':len(previous), 'max_tokens':len(previous)+5, 'program_length':1})
            alt_input = previous[-1] + previous[:-1] if args.context == 'TC' else candidate_cc(previous)
            alt_program = 'TC' if args.context == 'TC' else 'CC'
            if t == 2 and op == 'C' and alt_input is not None:
                alt_row = {'input':alt_input, 'program':alt_program, 'states':execute(alt_input, alt_program)}
                alt_jobs.append({'owner':len(gold_jobs)-1, 'prefix':gold_prefix(alt_row,2), 'length':len(previous), 'max_tokens':len(previous)+5, 'program_length':2, 'alt_input':alt_input, 'alt_program':alt_program})
        gold = run_step(model,gold_jobs,args.device,batch_size,masked)
        single = run_step(model,single_jobs,args.device,batch_size,masked)
        alternative = run_step(model,alt_jobs,args.device,batch_size,masked) if alt_jobs else []
        by_owner = {item['owner']:(item, result) for item,result in zip(alt_jobs,alternative)}
        loop_inputs = [prior[row['id']]['loop_answer'] for row,_,_ in batch]
        loop_traces = [prior[row['id']]['loop_trace'] for row,_,_ in batch]
        for i,(row,pred,t) in enumerate(batch):
            n=len(row['input']); previous=row['states'][t-2] if t>1 else row['input']; op=row['program'][t-1]
            parts=pred.get('output','').split('|')
            actual=parts[t-1] if len(parts)>=t and len(parts[t-1])==n and set(parts[t-1])<=set('abcd') else None
            previous_generated=(parts[t-2] if t>1 and len(parts)>=t-1 and len(parts[t-2])==n and set(parts[t-2])<=set('abcd') else (row['input'] if t==1 else None))
            target=row['states'][t-1]; expected_boundary=EOS if t==len(row['program']) else TOKEN_IDS['|']; gold_correct=gold[i]['value']==target and gold[i]['boundary']==expected_boundary
            single_correct=single[i]['value']==target and single[i]['boundary']==EOS
            natural_correct=actual==target
            if natural_correct: category='correct'
            elif previous_generated != previous and gold_correct: category='upstream_propagation' if previous_generated is not None else 'missing_previous_gold_recovered'
            elif gold_correct: category='gold_prefix_recovered'
            elif not gold[i]['valid'] or not single[i]['valid'] or gold[i]['boundary']!=expected_boundary or single[i]['boundary']!=EOS: category='invalid_probe'
            elif not single_correct: category='primitive_execution'
            else: category='pure_compositional'
            altitem,alt = by_owner.get(i,(None,None))
            misbinding = gold[i]['value'] in {expected_state(row,op,row['input']),row['input'],previous} if gold[i]['value'] is not None else False
            rows.append({'id':row['id'],'input':row['input'],'program':row['program'],'weight':row['weight'],'stratum':row.get('stratum'),'target_step':t,'operation':op,'gold_previous':previous,'gold_state':target,'natural_output':pred.get('output'),'natural_state':actual,'natural_previous':previous_generated,'gold_prefix_probe':gold[i],'single_step_probe':single[i],'category':category,'state_source_match':misbinding,'natural_previous_valid':previous_generated is not None,'target_c_active':(target!=previous if op=='C' else None),'prior_c_count':row['program'][:t-1].count('C'),'alternate_context_seen_in_training':args.context_seen,'alternate_context':altitem,'alternate_probe':alt,'alternate_recovers':bool(alt and alt['value']==target and alt['boundary']==EOS),'alternate_unavailable':t!=2 or altitem is None,'loop_trace':loop_traces[i],'loop_answer':loop_inputs[i],'loop_correct':loop_inputs[i]==row['answer'],'gold_answer':row['answer']})
        print(json.dumps({'finished':min(start+batch_size,len(selected)),'total':len(selected)}),flush=True)
    destination=out/'diagnostics.jsonl'
    with destination.open('x',encoding='utf-8',newline='\n') as stream:
        for row in rows: stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
    if digest(__file__) != script_sha256:
        raise ValueError('evaluation script changed during execution')
    summary={'checkpoint_sha256':digest(args.checkpoint),'panel_sha256':digest(args.panel),'predictions_sha256':digest(args.predictions),'reuse_target_sha256':digest(args.reuse_target),'output_sha256':digest(destination),'script_sha256':script_sha256,'model_code_sha256':digest(args.model_code) if args.model_code else None,'seed':checkpoint.get('seed',checkpoint.get('config',{}).get('training',{}).get('seed')),'rule':args.rule,'context':args.context,'n':len(rows),'weight':math.fsum(r['weight'] for r in rows),'device':args.device,'torch':torch.__version__,'precision':'float32','batch_size':batch_size,'full_prefix_no_kv':True,'category_counts':{c:sum(r['category']==c for r in rows) for c in sorted({r['category'] for r in rows})}}
    (out/'metrics.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('checkpoint','checkpoint-sha256','panel','panel-sha256','predictions','predictions-sha256','output'): p.add_argument('--'+name,required=True)
    p.add_argument('--reuse-target',required=True);p.add_argument('--model-code');p.add_argument('--context-seen',action='store_true');p.add_argument('--rule',choices=['rc','second-c','all-errors'],default='rc');p.add_argument('--context',choices=['TC','CC'],default='TC');p.add_argument('--batch-size',type=int,default=32);p.add_argument('--device',choices=['cpu','cuda'],default='cpu');p.add_argument('--threads',type=int,default=2)
    args=p.parse_args();diagnostics(args)


if __name__=='__main__':main()
