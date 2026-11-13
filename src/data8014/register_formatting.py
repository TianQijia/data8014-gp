"""Unambiguous token protocol for register prompts and supervision."""
from .register_task import OPS, validate_state, validate_program, validate_query

VOCAB = ('PAD', 'BOS', 'EOS', 'PROGRAM', 'QUERY', 'TARGET', ';', '|', '#', *OPS,
         'R0', 'R1', 'R2', '0', '1', '2', '3', '4', '5', '6')
TOKEN_IDS = {token: i for i, token in enumerate(VOCAB)}
CONDITIONS = ('direct', 'state', 'filler')

def prompt_ids(record):
    state, program, query = record['initial_state'], record['program'], record['query']
    validate_state(state); validate_program(program); validate_query(query)
    tokens = ['BOS', *(str(x) for x in state), 'PROGRAM']
    for ins in program:
        tokens.extend((ins['op'], 'R'+str(ins['dst']), 'R'+str(ins['left']), 'R'+str(ins['right']), ';'))
    tokens.extend(('QUERY', 'R'+str(query), 'TARGET'))
    return [TOKEN_IDS[x] for x in tokens]

def target_ids(record, condition):
    if condition not in CONDITIONS: raise ValueError('unknown condition')
    states, program, answer = record['states'], record['program'], record['answer']
    validate_program(program)
    if not isinstance(states, list) or len(states) != len(program): raise ValueError('invalid states')
    for state in states: validate_state(state)
    if type(answer) is not int or not 0 <= answer < 7: raise ValueError('invalid answer')
    tokens = []
    if condition != 'direct':
        for state in states[:-1]:
            tokens.extend([str(x) for x in state] if condition == 'state' else ['#']*3)
            tokens.append('|')
    answer_start = len(tokens); tokens.extend((str(answer), 'EOS'))
    return [TOKEN_IDS[x] for x in tokens], answer_start

def collate(records, condition, device='cpu'):
    import torch
    if not records: raise ValueError('empty batch')
    items = []
    for record in records:
        prompt = prompt_ids(record); target, answer_start = target_ids(record, condition)
        full = prompt+target
        labels = [-100]*(len(prompt)-1)+target
        segments = [0]*(len(prompt)-1)+[1]*answer_start+[2]*(len(target)-answer_start)
        items.append((full[:-1], labels, segments))
    width = max(len(x[0]) for x in items)
    inputs = torch.full((len(items), width), TOKEN_IDS['PAD'], dtype=torch.long, device=device)
    labels = torch.full((len(items), width), -100, dtype=torch.long, device=device)
    segments = torch.zeros((len(items), width), dtype=torch.long, device=device)
    for i, (x,y,z) in enumerate(items):
        inputs[i,:len(x)] = torch.tensor(x, device=device); labels[i,:len(y)] = torch.tensor(y, device=device)
        segments[i,:len(z)] = torch.tensor(z, device=device)
    return inputs, labels, segments, int((labels != -100).sum().item())

def parse_prediction(ids, condition, program_length):
    result = {'valid': False, 'states': [], 'answer': None}
    if condition not in CONDITIONS or type(program_length) is not int or program_length < 1: return result
    try:
        tokens = [VOCAB[int(i)] if 0 <= int(i) < len(VOCAB) else '' for i in ids]
        expected = 2 if condition == 'direct' else 4*(program_length-1)+2
        if len(tokens) != expected or tokens[-1] != 'EOS' or tokens[-2] not in tuple('0123456'): return result
        states = []
        if condition != 'direct':
            for i in range(program_length-1):
                group = tokens[4*i:4*i+4]
                if group[3] != '|': return result
                if condition == 'filler':
                    if group[:3] != ['#']*3: return result
                else:
                    if any(x not in tuple('0123456') for x in group[:3]): return result
                    states.append([int(x) for x in group[:3]])
        return {'valid': True, 'states': states, 'answer': int(tokens[-2])}
    except (TypeError, ValueError, IndexError): return result
