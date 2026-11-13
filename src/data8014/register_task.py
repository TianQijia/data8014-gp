"""Finite-register language, execution, and structural analysis."""
from itertools import product
import hashlib
import json

OPS = ('ADD', 'SUB', 'MUL')
STATES = tuple(product(range(7), repeat=3))

def validate_state(state):
    if not isinstance(state, (list, tuple)) or len(state) != 3 or any(type(x) is not int or not 0 <= x < 7 for x in state):
        raise ValueError('state must contain three integers in 0..6')

def validate_instruction(ins):
    if not isinstance(ins, dict) or set(ins) != {'op', 'dst', 'left', 'right'} or ins['op'] not in OPS:
        raise ValueError('invalid instruction')
    if any(type(ins[k]) is not int or not 0 <= ins[k] < 3 for k in ('dst', 'left', 'right')):
        raise ValueError('register indices must be integers in 0..2')

def validate_program(program):
    if not isinstance(program, (list, tuple)) or not program:
        raise ValueError('program must be nonempty')
    for ins in program:
        validate_instruction(ins)

def step(state, instruction):
    validate_state(state); validate_instruction(instruction)
    a, b = state[instruction['left']], state[instruction['right']]
    op = instruction['op']
    value = {'ADD': lambda: a + b, 'SUB': lambda: a - b, 'MUL': lambda: a * b}[op]() % 7
    result = list(state); result[instruction['dst']] = value
    return result

def execute(state, program):
    validate_state(state); validate_program(program)
    states = []
    for ins in program:
        state = step(state, ins); states.append(state)
    return states

def validate_query(query):
    if type(query) is not int or not 0 <= query < 3:
        raise ValueError('query must be a register index in 0..2')

def signature(program, query=None):
    validate_program(program)
    if query is None: query = program[-1]['dst']
    validate_query(query)
    return tuple(execute(s, program)[-1][query] for s in STATES)

def task_id(initial_state, program, query):
    validate_state(initial_state); validate_program(program); validate_query(query)
    payload = json.dumps([list(initial_state), program, query], sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(payload.encode()).hexdigest()

def analyze(program, query=None):
    validate_program(program)
    if query is None: query = program[-1]['dst']
    validate_query(query)
    last = [None] * 3; edges = []; depths = []; overwritten = []
    for i, ins in enumerate(program):
        producers = []
        for slot in ('left', 'right'):
            p = last[ins[slot]]
            if p is not None:
                edges.append({'producer': p, 'consumer': i, 'slot': slot, 'distance': i-p,
                              'producer_op': program[p]['op'], 'consumer_op': ins['op']})
                producers.append(p)
        depths.append(1 + max((depths[p] for p in producers), default=0))
        if last[ins['dst']] is not None: overwritten.append(last[ins['dst']])
        last[ins['dst']] = i
    live = set(); todo = [] if last[query] is None else [last[query]]
    while todo:
        i = todo.pop()
        if i in live: continue
        live.add(i); todo.extend(e['producer'] for e in edges if e['consumer'] == i)
    for e in edges:
        e['live'] = e['consumer'] in live
        e['forbidden'] = e['producer_op'] == 'MUL' and e['consumer_op'] == 'ADD'
    return {'edges': edges, 'live_instructions': sorted(live), 'dependency_depths': depths,
            'query_dependency_depth': depths[last[query]] if last[query] is not None else 0,
            'overwritten_writes': overwritten, 'op_counts': {op: sum(x['op'] == op for x in program) for op in OPS},
            'query': query, 'query_last_writer': last[query]}
