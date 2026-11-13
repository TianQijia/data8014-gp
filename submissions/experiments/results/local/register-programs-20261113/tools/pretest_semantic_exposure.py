"""Census exact scalar-function overlap; never reads model predictions."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
sys.path.insert(0, str(ROOT/'src'))
from data8014.register_task import STATES, execute, signature, task_id


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def canonical(value): return json.dumps(value, sort_keys=True, separators=(',', ':'))
def load_rows(path):
    with path.open(encoding='utf-8') as f: return [json.loads(line) for line in f if line.strip()]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', required=True); p.add_argument('--protocol', required=True); p.add_argument('--output', required=True)
    args = p.parse_args(); dataset = Path(args.dataset); protocol = Path(args.protocol)
    binding = json.loads(protocol.read_text(encoding='utf-8')); manifest_path = dataset/'manifest.json'
    if sha(manifest_path) != binding['data']['manifest_sha256']: raise ValueError('manifest hash mismatch')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')); oracle = ROOT/'src/data8014/register_task.py'
    if sha(oracle) != manifest['source_sha256']['register_task.py']: raise ValueError('oracle source hash mismatch')
    split_rows = {}
    for split in ('train', 'test_heldout'):
        path = dataset/(split+'.jsonl'); info = manifest['files'][path.name]
        if sha(path) != info['sha256']: raise ValueError('split hash mismatch')
        rows = load_rows(path)
        if len(rows) != info['count'] or len({r['id'] for r in rows}) != len(rows): raise ValueError('split count or ID mismatch')
        for r in rows:
            if r['id'] != task_id(r['initial_state'],r['program'],r['query']): raise ValueError('task ID mismatch')
        split_rows[split] = rows
    programs = {canonical(r['program']): r['program'] for r in split_rows['train'] if len(r['program']) > 1}
    intermediates = set()
    for program in programs.values():
        traces = [execute(state, program) for state in STATES]
        for instruction in range(len(program)-1):
            for register in range(3): intermediates.add(bytes(t[instruction][register] for t in traces))
    held = split_rows['test_heldout']; cache = {}; exposed, unexposed, exposed_functions = [], [], set()
    counts = {'all': Counter(), 'exposed': Counter(), 'unexposed': Counter()}; templates = {'all': set(), 'exposed': set(), 'unexposed': set()}
    functions = set()
    for row in held:
        key = (canonical(row['program']), row['query'])
        if key not in cache:
            value = bytes(signature(row['program'], row['query'])); fn_id = hashlib.sha256(value).hexdigest()
            cache[key] = (value in intermediates, fn_id)
        matched, fn_id = cache[key]
        if row['metadata']['query_function_id'] != fn_id: raise ValueError('held-out function ID mismatch')
        functions.add(fn_id); group = 'exposed' if matched else 'unexposed'
        (exposed if matched else unexposed).append(row['id'])
        if matched: exposed_functions.add(fn_id)
        length = str(len(row['program']))
        for name in ('all',group): counts[name][length] += 1; templates[name].add(key)
    payload = {'format_version':1, 'created_utc': datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
      'definition':'Exact final-query scalar function on all 343 initial states matches any scalar register function emitted in State supervision for any actual multi-step training template, after instructions 1 through L-1.',
      'interpretation':'Function overlap does not imply identical prompts or establish leakage; the held-out final-query exclusion and structural held-out edge remain separate claims.',
      'evidence':{'protocol_sha256':sha(protocol),'dataset_manifest_sha256':sha(manifest_path),'train_sha256':sha(dataset/'train.jsonl'),
                  'heldout_sha256':sha(dataset/'test_heldout.jsonl'),'oracle_sha256':sha(oracle),'algorithm_sha256':sha(Path(__file__))},
      'training_multistep_templates':len(programs), 'unique_intermediate_scalar_functions':len(intermediates),
      'heldout_unique_query_functions':len(functions), 'exposed_query_function_ids':sorted(exposed_functions),
      'rows':{name:{'count':sum(counts[name].values()),'by_length':dict(sorted(counts[name].items())), 'template_count':len(templates[name])} for name in counts},
      'exposed_example_ids':sorted(exposed),'unexposed_example_ids':sorted(unexposed)}
    with Path(args.output).open('x',encoding='utf-8',newline='\n') as f: json.dump(payload,f,indent=2,sort_keys=True); f.write('\n')
    print(json.dumps({k:payload[k] for k in ('training_multistep_templates','unique_intermediate_scalar_functions','heldout_unique_query_functions','rows')},indent=2))


if __name__ == '__main__': main()
