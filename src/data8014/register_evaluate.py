"""Strict autoregressive evaluation; held-out evaluation requires explicit consent."""
import json
from collections import defaultdict
from pathlib import Path
import time
import torch
from .register_formatting import TOKEN_IDS, VOCAB, parse_prediction, prompt_ids, target_ids
from .register_model import RegisterDecoder
from .register_task import step
from .register_train import ROOT, choose_device, load_split, sync
from .runtime import atomic_json, provenance, sha256_file

SPLITS = ('validation_seen', 'test_seen', 'validation_atomic', 'test_atomic', 'test_heldout')


def evaluate(run_dir, dataset, output, split, *, allow_heldout=False, max_examples=None, batch_size=32, device='auto'):
    if split not in SPLITS: raise ValueError('invalid evaluation split')
    if split == 'test_heldout' and not allow_heldout: raise ValueError('held-out split requires --allow-heldout')
    if max_examples is not None and max_examples <= 0: raise ValueError('max_examples must be positive')
    if batch_size <= 0: raise ValueError('batch_size must be positive')
    start = time.perf_counter(); run_dir, dataset, output = Path(run_dir), Path(dataset), Path(output)
    checkpoint = torch.load(run_dir/'final.pt', map_location='cpu', weights_only=False); binding = checkpoint['binding']
    if binding['source_sha256'] != provenance(ROOT)['source_sha256']: raise ValueError('source fingerprint mismatch')
    if binding['manifest_sha256'] != sha256_file(dataset/'manifest.json'): raise ValueError('dataset manifest mismatch')
    if binding['vocab'] != list(VOCAB): raise ValueError('vocabulary mismatch')
    manifest = json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    rows = load_split(dataset, split, manifest)
    available = len(rows)
    if max_examples is not None: rows = rows[:max_examples]
    condition = binding['condition']; device = choose_device(device)
    model = RegisterDecoder(binding['config']['model']).to(device); model.load_state_dict(checkpoint['model'], strict=True); model.eval()
    # Exact prompt length groups avoid left-padding and its attention/position artifacts.
    groups = defaultdict(list)
    for row in rows: groups[len(prompt_ids(row))].append(row)
    results = []
    with torch.no_grad():
        for _, group in sorted(groups.items()):
            for start_index in range(0, len(group), batch_size):
                batch = group[start_index:start_index+batch_size]
                inputs = torch.tensor([prompt_ids(row) for row in batch], device=device)
                limit = len(target_ids(batch[0], condition)[0]); generated = [[] for _ in batch]; scores = [0.0]*len(batch); done = [False]*len(batch)
                if inputs.shape[1] + limit - 1 > model.max_seq_len: raise ValueError('evaluation sequence exceeds max_seq_len')
                for _ in range(limit):
                    logp = torch.log_softmax(model(inputs)[:, -1, :], dim=-1)
                    nxt = logp.argmax(-1); vals = logp.gather(1, nxt[:, None]).squeeze(1)
                    for i, token in enumerate(nxt.tolist()):
                        if not done[i]:
                            generated[i].append(token); scores[i] += float(vals[i]); done[i] = token == TOKEN_IDS['EOS']
                    if all(done): break
                    # Finished rows are irrelevant to other rows, which never attend across batch elements.
                    inputs = torch.cat((inputs, nxt[:, None]), dim=1)
                for row, pred, score in zip(batch, generated, scores):
                    parsed = parse_prediction(pred, condition, len(row['program']))
                    gold, _ = target_ids(row, condition); trace_gold = row['states'][:-1]
                    first_error = None; transition_errors = []
                    if condition == 'state' and parsed['valid']:
                        prev = row['initial_state']
                        for i, state in enumerate(parsed['states']):
                            if first_error is None and state != trace_gold[i]: first_error = i
                            transition_errors.append(state != step(prev, row['program'][i])); prev = state
                    results.append({'id': row['id'], 'initial_state': row['initial_state'], 'program': row['program'], 'query': row['query'],
                        'prompt_ids': prompt_ids(row), 'prompt_tokens': [VOCAB[x] for x in prompt_ids(row)],
                        'oracle_sha256': manifest['source_sha256']['register_task.py'],
                        'gold_ids': gold, 'prediction_ids': pred, 'gold_tokens': [VOCAB[x] for x in gold],
                        'prediction_tokens': [VOCAB[x] for x in pred], 'score_log_probability': score,
                        'gold_states': trace_gold, 'gold_answer': row['answer'], 'prediction': parsed,
                        'answer_exact': bool(parsed['valid'] and parsed['answer'] == row['answer']),
                        'trace_exact': (parsed['states'] == trace_gold if parsed['valid'] and condition == 'state' else None),
                        'first_error_step': first_error, 'transition_errors': transition_errors,
                        'metadata': row['metadata']})
    sync(device)
    results.sort(key=lambda x: x['id']); n = len(results)
    strata = defaultdict(lambda: {'count': 0, 'answer_correct': 0})
    function_groups = defaultdict(lambda: [0, 0])
    for item in results:
        length = len(item['program'])
        function = item['metadata']['query_function_id']
        function_groups[(length, function)][0] += int(item['answer_exact'])
        function_groups[(length, function)][1] += 1
        keys = [f"length={length}", f"dependency_depth={item['metadata']['query_dependency_depth']}",
                f"initial_has_zero={item['metadata']['initial_has_zero']}", f"answer_zero={item['metadata']['answer_zero']}",
                f"effectful_producer_intervention={any(e['effectful'] for e in item['metadata']['forbidden_interventions'])}"]
        for key in keys:
            strata[key]['count'] += 1; strata[key]['answer_correct'] += int(item['answer_exact'])
    by_length = defaultdict(list)
    for (length, _), (correct, count) in function_groups.items(): by_length[length].append(correct/count)
    length_macro = {str(length): sum(values)/len(values) for length, values in by_length.items()}
    output.mkdir(parents=True, exist_ok=False)
    with (output/'predictions.jsonl').open('w', encoding='utf-8', newline='\n') as handle:
        for item in results: handle.write(json.dumps(item, sort_keys=True)+'\n')
    valid = sum(x['prediction']['valid'] for x in results)
    atomic_json(output/'summary.json', {'split': split, 'condition': condition, 'checkpoint_sha256': sha256_file(run_dir/'final.pt'),
        'manifest_sha256': binding['manifest_sha256'], 'source_sha256': binding['source_sha256'],
        'count': n, 'available': available, 'max_examples': max_examples, 'subset': n < available,
        'invalid_count': n-valid, 'answer_exact_match': sum(x['answer_exact'] for x in results)/n,
        'trace_valid_rate': valid/n if condition == 'state' else None,
        'trace_exact_match': sum(x['trace_exact'] is True for x in results)/n if condition == 'state' else None,
        'first_trace_error_count': sum(x['first_error_step'] is not None for x in results) if condition == 'state' else None,
        'inconsistent_transitions': sum(sum(x['transition_errors']) for x in results) if condition == 'state' else None,
        'checked_transitions': sum(len(x['transition_errors']) for x in results) if condition == 'state' else None,
        'length_balanced_function_macro_answer_em': sum(length_macro.values())/len(length_macro),
        'function_macro_answer_em_by_length': length_macro,
        'strata': dict(strata), 'seconds': time.perf_counter()-start, 'device': str(device), 'dtype': 'float32'})
    return output
