"""Deterministic template generation and independently checked data manifests."""
import hashlib
import json
import random
import shutil
import tempfile
from collections import Counter, defaultdict
from itertools import product
from functools import lru_cache
from pathlib import Path
from .register_task import OPS, STATES, analyze, execute, signature, task_id, validate_instruction, validate_state, validate_query

SPLITS = ('train', 'validation_seen', 'test_seen', 'validation_atomic', 'test_atomic', 'test_heldout')

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True)

def digest(data): return hashlib.sha256(data).hexdigest()

def validate_config(config):
    if not isinstance(config, dict): raise ValueError('config must be an object')
    fields = ('seen_templates_per_length', 'heldout_templates_per_length', 'seen_train_inputs',
              'seen_validation_inputs', 'seen_test_inputs', 'heldout_inputs', 'atomic_train',
              'atomic_validation', 'atomic_test', 'rejection_budget')
    if type(config.get('seed')) is not int: raise ValueError('seed must be an integer')
    for field in fields:
        if type(config.get(field)) is not int or config[field] <= 0: raise ValueError(f'{field} must be a positive integer')
    lengths = config.get('lengths')
    if not isinstance(lengths, list) or not lengths or any(type(n) is not int or n < 2 for n in lengths) or len(set(lengths)) != len(lengths):
        raise ValueError('lengths must be unique integers >= 2')
    if config['atomic_train'] < 49 or config['atomic_train']+config['atomic_validation']+config['atomic_test'] > 343:
        raise ValueError('invalid atomic allocation')
    if config['seen_train_inputs']+config['seen_validation_inputs']+config['seen_test_inputs'] > 343 or config['heldout_inputs'] > 343:
        raise ValueError('input allocation exceeds state space')

def distribution(rows):
    return {'answer_counts': dict(sorted(Counter(str(x['answer']) for x in rows).items())),
            'length_counts': dict(sorted(Counter(str(len(x['program'])) for x in rows).items())),
            'answer_zero': sum(x['metadata']['answer_zero'] for x in rows),
            'initial_has_zero': sum(x['metadata']['initial_has_zero'] for x in rows),
            'opcode_sequences': dict(sorted(Counter(','.join(i['op'] for i in x['program']) for x in rows).items())),
            'unique_query_functions': len({x['metadata']['query_function_id'] for x in rows}),
            'query_function_counts': dict(sorted(Counter(x['metadata']['query_function_id'] for x in rows).items())),
            'live_forbidden_effectful': sum(any(e['effectful'] for e in x['metadata']['forbidden_interventions']) for x in rows)}

def manifest_digest(manifest):
    return digest(canonical({k:v for k,v in manifest.items() if k != 'manifest_sha256'}).encode())

def scalar_trace(initial, program):
    """Independent scalar implementation used by audit; no calls to execution oracle."""
    validate_state(initial)
    if not isinstance(program, list) or not program: raise ValueError('invalid program')
    r0, r1, r2 = initial; result = []
    for ins in program:
        validate_instruction(ins)
        registers = (r0, r1, r2); a = registers[ins['left']]; b = registers[ins['right']]
        if ins['op'] == 'ADD': v = (a + b) % 7
        elif ins['op'] == 'SUB': v = (a - b) % 7
        else: v = (a * b) % 7
        if ins['dst'] == 0: r0 = v
        elif ins['dst'] == 1: r1 = v
        else: r2 = v
        result.append([r0, r1, r2])
    return result

def independent_forbidden_edges(program, query):
    """Audit dependencies using backwards searches, independently of last-writer analysis."""
    edges = []
    for consumer, instruction in enumerate(program):
        for slot in ('left', 'right'):
            register = instruction[slot]
            for producer in range(consumer-1, -1, -1):
                if program[producer]['dst'] == register:
                    edges.append((producer, consumer, slot))
                    break
    last_query = next((i for i in range(len(program)-1,-1,-1) if program[i]['dst'] == query), None)
    live = set(); pending = [] if last_query is None else [last_query]
    while pending:
        consumer = pending.pop()
        if consumer in live: continue
        live.add(consumer)
        pending.extend(p for p,c,slot in edges if c == consumer)
    return [(p,c,slot,c in live) for p,c,slot in edges if program[p]['op'] == 'MUL' and program[c]['op'] == 'ADD']

def effectful(initial, program, query, states, analysis):
    # Intervention changes the producer output, not the original input or instruction.
    answer = states[-1][query]; results = []
    for edge in analysis['edges']:
        if not (edge['forbidden'] and edge['live']): continue
        i = edge['producer']; observed = states[i][program[i]['dst']]; changed = False
        for v in range(7):
            if v == observed: continue
            altered = list(states[i]); altered[program[i]['dst']] = v
            final = scalar_trace(altered, program[i+1:])[-1] if i+1 < len(program) else altered
            if final[query] != answer: changed = True; break
        results.append({'producer': i, 'consumer': edge['consumer'], 'slot': edge['slot'], 'effectful': changed})
    return results

@lru_cache(maxsize=None)
def function_id(program_json, query):
    return digest(bytes(signature(json.loads(program_json), query)))

def make_record(split, initial, program):
    query = program[-1]['dst']; states = execute(initial, program); info = analyze(program, query)
    info['forbidden_interventions'] = effectful(initial, program, query, states, info)
    info['query_function_id'] = function_id(canonical(program), query)
    info['answer_zero'] = states[-1][query] == 0
    info['initial_has_zero'] = 0 in initial
    return {'id': task_id(initial, program, query), 'split': split, 'initial_state': list(initial), 'program': program,
            'query': query, 'states': states, 'answer': states[-1][query], 'metadata': info}

def instructions():
    return [{'op': op, 'dst': dst, 'left': left, 'right': right}
            for op, dst, left, right in product(OPS, range(3), range(3), range(3))]

def atomic_states(ins, rng, ntrain, nval, ntest):
    groups = defaultdict(list)
    states = list(STATES); rng.shuffle(states)
    for state in states: groups[(state[ins['left']], state[ins['right']])].append(state)
    if ntrain < len(groups) or ntrain+nval+ntest > len(states):
        raise ValueError('atomic allocation cannot cover operand pairs with disjoint states')
    train = [group.pop() for _, group in sorted(groups.items())]
    remaining = [s for group in groups.values() for s in group]; rng.shuffle(remaining)
    train += remaining[:ntrain-len(train)]; remaining = remaining[ntrain-len(groups):]
    return train, remaining[:nval], remaining[nval:nval+ntest]

def build(config):
    validate_config(config)
    rng = random.Random(config['seed']); records = {s: [] for s in SPLITS}
    seen_signatures = {signature([ins]) for ins in instructions()}; held_signatures = set()
    seen_templates = []; held_templates = []; attempts = 0
    budget = config.get('rejection_budget', 100000)
    lengths = config['lengths']
    if not lengths or len(set(lengths)) != len(lengths): raise ValueError('lengths must be nonempty and unique')
    for kind in ('seen', 'held'):
        for length in lengths:
            if type(length) is not int or length < 2: raise ValueError('multi-step lengths must be >= 2')
            made = 0
            count = config['seen_templates_per_length'] if kind == 'seen' else config['heldout_templates_per_length']
            while made < count:
                attempts += 1
                if attempts > budget: raise ValueError('template rejection budget exhausted')
                if kind == 'seen':
                    # Guarantee at least one feasible held-out opcode pattern per length.
                    opcodes = ['MUL', 'ADD'] + [rng.choice(OPS) for _ in range(length-2)] if made == 0 else [rng.choice(OPS) for _ in range(length)]
                else:
                    eligible = [p for p in seen_templates if len(p) == length and any(p[i]['op'] == 'MUL' and p[j]['op'] == 'ADD' for i in range(length) for j in range(i+1,length))]
                    if not eligible: raise ValueError('no eligible seen opcode pattern')
                    opcodes = [ins['op'] for ins in rng.choice(eligible)]
                prog = [{'op': op, 'dst': rng.randrange(3), 'left': rng.randrange(3), 'right': rng.randrange(3)} for op in opcodes]
                a = analyze(prog); bad = [e for e in a['edges'] if e['forbidden']]
                if (kind == 'seen' and bad) or (kind == 'held' and not any(e['live'] for e in bad)): continue
                sig = signature(prog)
                if len(set(sig)) == 1: continue
                if kind == 'seen':
                    if any(canonical(prog) == canonical(p) for p in seen_templates): continue
                    seen_signatures.add(sig); seen_templates.append(prog)
                else:
                    if sig in seen_signatures or any(canonical(prog) == canonical(p) for p in held_templates): continue
                    held_signatures.add(sig); held_templates.append(prog)
                made += 1
    # Later seen templates can collide with earlier held templates, rejected above.
    for ins in instructions():
        parts = atomic_states(ins, rng, config['atomic_train'], config['atomic_validation'], config['atomic_test'])
        for split, states in zip(('train', 'validation_atomic', 'test_atomic'), parts):
            records[split].extend(make_record(split, s, [ins]) for s in states)
    for prog in seen_templates:
        states = list(STATES); rng.shuffle(states)
        sizes = [config['seen_train_inputs'], config['seen_validation_inputs'], config['seen_test_inputs']]
        if sum(sizes) > len(states): raise ValueError('seen split sizes exceed state space')
        start = 0
        for split, size in zip(('train', 'validation_seen', 'test_seen'), sizes):
            records[split].extend(make_record(split, s, prog) for s in states[start:start+size]); start += size
    for prog in held_templates:
        states = list(STATES); rng.shuffle(states)
        n = config['heldout_inputs']
        if n > len(states): raise ValueError('heldout split size exceeds state space')
        records['test_heldout'].extend(make_record('test_heldout', s, prog) for s in states[:n])
    return records, {'seen_templates': len(seen_templates), 'heldout_templates': len(held_templates), 'attempts': attempts}

def source_version():
    root = Path(__file__).resolve().parent
    return {name: digest((root/name).read_bytes()) for name in ('register_task.py', 'register_data.py', 'register_formatting.py') if (root/name).exists()}

def generate(config, destination):
    destination = Path(destination)
    if destination.exists(): raise FileExistsError(f'destination already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='.register-data-', dir=destination.parent))
    try:
        records, templates = build(config)
        files = {}; distributions = {}
        for split, rows in records.items():
            data = ''.join(canonical(row)+'\n' for row in rows).encode(); (tmp/f'{split}.jsonl').write_bytes(data)
            files[f'{split}.jsonl'] = {'sha256': digest(data), 'count': len(rows)}
            distributions[split] = distribution(rows)
        manifest = {'format_version': 1, 'config': config, 'source_sha256': source_version(), 'files': files,
                    'templates': templates, 'distributions': distributions,
                    'signature_scope': 'All 343 initial states, final query output; heldout compared against all seen and all 81 atomic templates.'}
        manifest['config_sha256'] = digest(canonical(config).encode())
        manifest['manifest_sha256'] = manifest_digest(manifest)
        (tmp/'manifest.json').write_text(canonical(manifest)+'\n', encoding='utf-8')
        summary = audit(tmp)
        (tmp/'audit.json').write_text(canonical(summary)+'\n', encoding='utf-8')
        tmp.rename(destination)
        return manifest
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True); raise

def audit(directory, *, rebuild=False, allow_source_mismatch=False):
    directory = Path(directory); manifest = json.loads((directory/'manifest.json').read_text()); all_ids = set()
    config = manifest['config']; validate_config(config)
    if manifest.get('manifest_sha256') != manifest_digest(manifest): raise ValueError('manifest integrity mismatch')
    if manifest.get('config_sha256') != digest(canonical(config).encode()): raise ValueError('config digest mismatch')
    if not allow_source_mismatch and manifest['source_sha256'] != source_version(): raise ValueError('source hash mismatch')
    signatures = {'seen': set(), 'held': set()}; templates = {'seen': {}, 'held': {}}
    coverage = defaultdict(set); counts = {}; rows_by_split = {}; split_template_counts = {s: Counter() for s in SPLITS}; split_templates = {s: set() for s in SPLITS}
    if set(manifest['files']) != {s+'.jsonl' for s in SPLITS}: raise ValueError('manifest split set mismatch')
    for split in SPLITS:
        name = split+'.jsonl'; data = (directory/name).read_bytes(); desc = manifest['files'][name]
        if digest(data) != desc['sha256']: raise ValueError(f'hash mismatch: {name}')
        rows = [json.loads(line) for line in data.splitlines()]; counts[split] = len(rows); rows_by_split[split] = rows
        if not rows: raise ValueError(f'empty split: {split}')
        if distribution(rows) != manifest['distributions'].get(split): raise ValueError(f'distribution mismatch: {split}')
        if len(rows) != desc['count']: raise ValueError(f'count mismatch: {name}')
        for row in rows:
            prog, state, query = row['program'], row['initial_state'], row['query']; validate_query(query)
            if query != prog[-1]['dst'] or row['split'] != split: raise ValueError('invalid split or query')
            ident = task_id(state, prog, query)
            if row['id'] != ident or ident in all_ids: raise ValueError('duplicate or invalid task id')
            all_ids.add(ident); trace = scalar_trace(state, prog)
            if row['states'] != trace or row['answer'] != trace[-1][query]: raise ValueError('trace or answer mismatch')
            info = analyze(prog, query); bad = independent_forbidden_edges(prog, query)
            if split != 'test_heldout' and bad: raise ValueError('forbidden seen edge')
            if split == 'test_heldout' and not any(e[3] for e in bad): raise ValueError('missing live forbidden edge')
            info['forbidden_interventions'] = effectful(state, prog, query, trace, info)
            info['query_function_id'] = function_id(canonical(prog), query)
            info['answer_zero'] = trace[-1][query] == 0; info['initial_has_zero'] = 0 in state
            if row['metadata'] != info: raise ValueError('metadata mismatch')
            key = canonical([prog, query]); split_templates[split].add(key); split_template_counts[split][key] += 1; group = 'held' if split == 'test_heldout' else 'seen'; templates[group][key] = (prog, query)
            if len(prog) == 1 and split == 'train': coverage[canonical(prog[0])].add((state[prog[0]['left']], state[prog[0]['right']]))
    expected_counts = {
        'train': 81*config['atomic_train'] + len(config['lengths'])*config['seen_templates_per_length']*config['seen_train_inputs'],
        'validation_seen': len(config['lengths'])*config['seen_templates_per_length']*config['seen_validation_inputs'],
        'test_seen': len(config['lengths'])*config['seen_templates_per_length']*config['seen_test_inputs'],
        'validation_atomic': 81*config['atomic_validation'], 'test_atomic': 81*config['atomic_test'],
        'test_heldout': len(config['lengths'])*config['heldout_templates_per_length']*config['heldout_inputs']}
    if counts != expected_counts: raise ValueError('config-derived split counts mismatch')
    if set(manifest['distributions']) != set(SPLITS): raise ValueError('distribution split set mismatch')
    allocations = {'train': (config['atomic_train'], config['seen_train_inputs']),
                   'validation_seen': (None, config['seen_validation_inputs']), 'test_seen': (None, config['seen_test_inputs']),
                   'validation_atomic': (config['atomic_validation'], None), 'test_atomic': (config['atomic_test'], None),
                   'test_heldout': (None, config['heldout_inputs'])}
    for split, counter in split_template_counts.items():
        atomic, multi = allocations[split]; by_length = Counter()
        for key, count in counter.items():
            prog, query = json.loads(key); length = len(prog); by_length[length] += 1
            if count != (atomic if length == 1 else multi): raise ValueError('per-template input allocation mismatch')
        expected_lengths = {}
        if atomic is not None: expected_lengths[1] = 81
        if multi is not None:
            for length in config['lengths']:
                expected_lengths[length] = config['heldout_templates_per_length'] if split == 'test_heldout' else config['seen_templates_per_length']
        if dict(by_length) != expected_lengths: raise ValueError('template count per length mismatch')
    t = manifest['templates']
    if t['seen_templates'] != len(config['lengths'])*config['seen_templates_per_length'] or t['heldout_templates'] != len(config['lengths'])*config['heldout_templates_per_length']:
        raise ValueError('template summary mismatch')
    if type(t['attempts']) is not int or not t['seen_templates'] + t['heldout_templates'] <= t['attempts'] <= config['rejection_budget']:
        raise ValueError('invalid template attempt count')
    if rebuild:
        rebuilt, rebuilt_templates = build(config)
        if rebuilt_templates != t: raise ValueError('rebuild template summary mismatch')
        for split, rows in rebuilt.items():
            rebuilt_bytes = ''.join(canonical(row)+'\n' for row in rows).encode()
            if digest(rebuilt_bytes) != manifest['files'][split+'.jsonl']['sha256']: raise ValueError(f'rebuild mismatch: {split}')
    for ins in instructions():
        expected = {(a,b) for a,b in product(range(7), repeat=2) if ins['left'] != ins['right'] or a == b}
        if coverage[canonical(ins)] != expected: raise ValueError('incomplete atomic training coverage')
        templates['seen'][canonical([[ins],ins['dst']])] = ([ins],ins['dst'])
    for group in templates:
        for prog, query in templates[group].values():
            # Scalar signature is intentionally separate from the generator's execution.
            sig = tuple(scalar_trace(list(s), prog)[-1][query] for s in STATES)
            if len(prog) > 1 and len(set(sig)) == 1: raise ValueError('constant multi-step function')
            signatures[group].add(sig)
    if signatures['seen'] & signatures['held']: raise ValueError('heldout semantic signature overlaps seen')
    if not split_templates['validation_seen'] <= split_templates['train'] or not split_templates['test_seen'] <= split_templates['train']:
        raise ValueError('seen evaluation template missing from training')
    seen_patterns = {tuple(i['op'] for i in templates['seen'][key][0]) for key in split_templates['train']}
    held_patterns = {tuple(i['op'] for i in p) for p, q in templates['held'].values()}
    if not held_patterns <= seen_patterns: raise ValueError('heldout opcode pattern absent from seen')
    return {'status': 'passed', 'counts': counts, 'unique_ids': len(all_ids), 'atomic_instruction_coverage': len(coverage),
            'seen_unique_signatures': len(signatures['seen']), 'heldout_unique_signatures': len(signatures['held']),
            'seed_rebuild_verified': rebuild, 'source_match_verified': not allow_source_mismatch, 'signature_states': 343, 'signature_intersection': 0, 'heldout_opcode_patterns': len(held_patterns), 'heldout_patterns_in_seen': len(held_patterns & seen_patterns)}
