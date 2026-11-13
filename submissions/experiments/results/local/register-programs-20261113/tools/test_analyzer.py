"""Small end-to-end fixture; uses a temporary directory and no model or GPU."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import analyze_registers as a
from data8014.register_data import make_record
from data8014.register_formatting import VOCAB, target_ids, prompt_ids, parse_prediction, TOKEN_IDS


def write(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


def main():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        root = Path(tmp); dataset = root / 'dataset'; dataset.mkdir()
        program = [{'op': 'ADD', 'dst': 0, 'left': 0, 'right': 1},
                   {'op': 'MUL', 'dst': 1, 'left': 0, 'right': 2}]
        data = [make_record('validation_seen', [1, 2, 3], program), make_record('validation_seen', [2, 3, 4], program)]
        split = dataset / 'validation_seen.jsonl'
        split.write_text(''.join(json.dumps(r) + '\n' for r in data), encoding='utf-8')
        manifest = {'source_sha256': {'register_task.py': a.sha(a.ROOT / 'src/data8014/register_task.py')},
                    'files': {split.name: {'sha256': a.sha(split), 'count': len(data)}}}
        write(dataset / 'manifest.json', manifest)
        entries = []
        for condition in ('direct', 'state'):
            directory = root / condition; directory.mkdir(); predictions = []; items = []
            run_dir = root / (condition + '-run'); run_dir.mkdir()
            (run_dir / 'final.pt').write_bytes(b'synthetic checkpoint')
            binding = {'condition': condition, 'config': {'seed': 42, 'run_type': 'research'}, 'vocab': list(VOCAB),
                       'manifest_sha256': a.sha(dataset / 'manifest.json'), 'source_sha256': 'example', 'device': 'cpu'}
            write(run_dir / 'run.json', {'binding': binding, 'dataset_manifest': manifest, 'provenance': {'source_sha256': 'example'},
                                       'run_type': 'research', 'device': 'cpu', 'dtype': 'float32'})
            for i, d in enumerate(data):
                gold = target_ids(d, condition)[0]; pred = list(gold)
                if condition == 'state' and i == 0: pred[0] = TOKEN_IDS['0']
                if condition == 'direct' and i == 0: pred[-1] = TOKEN_IDS['PAD']
                parsed = parse_prediction(pred, condition, len(program)); valid = parsed['valid']
                answer = bool(valid and parsed['answer'] == d['answer'])
                trace = parsed['states'] == d['states'][:-1] if valid and condition == 'state' else None
                first = 0 if condition == 'state' and i == 0 else None
                transitions = [bool(first is not None)] if condition == 'state' else []
                predictions.append({'id': d['id'], 'initial_state': d['initial_state'], 'program': program, 'query': d['query'],
                    'metadata': d['metadata'], 'prompt_ids': prompt_ids(d), 'oracle_sha256': manifest['source_sha256']['register_task.py'],
                    'gold_states': d['states'][:-1], 'gold_answer': d['answer'], 'gold_ids': gold, 'prediction_ids': pred,
                    'prompt_tokens': [VOCAB[j] for j in prompt_ids(d)], 'gold_tokens': [VOCAB[j] for j in gold],
                    'prediction_tokens': [VOCAB[j] for j in pred],
                    'prediction': parsed, 'answer_exact': answer, 'trace_exact': trace, 'first_error_step': first, 'transition_errors': transitions})
                items.append({'length': 2, 'function': d['metadata']['query_function_id'], 'depth': d['metadata']['query_dependency_depth'],
                              'valid': valid, 'answer': answer, 'trace': trace, 'first_error': first,
                              'inconsistent': sum(transitions), 'checked': len(transitions)})
            (directory / 'predictions.jsonl').write_text(''.join(json.dumps(p) + '\n' for p in predictions), encoding='utf-8')
            summary = a.metrics(items, condition)
            summary.update({'condition': condition, 'split': 'validation_seen', 'manifest_sha256': a.sha(dataset / 'manifest.json'),
                            'available': len(data), 'max_examples': None, 'subset': False, 'checkpoint_sha256': a.sha(run_dir / 'final.pt'), 'source_sha256': 'example',
                            'device': 'cpu', 'dtype': 'float32'})
            write(directory / 'summary.json', summary)
            entries.append({'condition': condition, 'split': 'validation_seen', 'seed': 42, 'kind': 'research', 'directory': str(directory), 'run_directory': str(run_dir)})
        config = root / 'analysis.json'; write(config, {'dataset': str(dataset), 'evaluations': entries})
        command = [sys.executable, str(Path(a.__file__)), '--manifest', str(config), '--output', str(root / 'output.json')]
        subprocess.run(command, check=True)
        out = a.load_json(root / 'output.json')
        assert out['runs'][0]['metrics']['invalid_count'] == 1
        assert out['runs'][1]['metrics']['first_trace_error_by_instruction'] == {'1': 1}
        assert out['paired_research_full_split'][0]['differences'][0]['answer_em'] == 0.5
        data[0]['answer'] = (data[0]['answer'] + 1) % 7
        split.write_text(''.join(json.dumps(r) + '\n' for r in data), encoding='utf-8')
        command[-1] = str(root / 'bad.json')
        assert subprocess.run(command, capture_output=True).returncode != 0
        print('fixture checks passed: invalid format, trace transition, pairing, and tampered dataset')


if __name__ == '__main__': main()
