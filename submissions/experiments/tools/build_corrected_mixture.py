import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import random


def compact(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode('ascii')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def rank(*values):
    return digest(compact(list(values)))


def hamilton(counts, size, seed, component):
    denominator = sum(counts.values())
    rows = []
    for template, count in sorted(counts.items()):
        numerator = size * count
        floor, remainder = divmod(numerator, denominator)
        rows.append(dict(template=template, source_count=count, ideal_numerator=numerator,
                         ideal_denominator=denominator, floor=floor, remainder=remainder,
                         quota=floor, tie_hash=rank(seed, component, template)))
    for row in sorted(rows, key=lambda r: (-r['remainder'], r['tie_hash'], r['template']))[:size-sum(r['floor'] for r in rows)]:
        row['quota'] += 1
    for row in rows:
        row['error_numerator'] = row['quota'] * denominator - row['ideal_numerator']
    return rows


def read_jsonl(path):
    raw = path.read_bytes().splitlines(keepends=True)
    return raw, [json.loads(line) for line in raw]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tokens(row):
    m, length = len(row['input']), len(row['program'])
    return {'total': (length + 1) * m + 2 * length + 3,
            'supervised': length * (m + 1), 'answer': m + 1,
            'auxiliary': (length - 1) * (m + 1)}


def budgets(rows, seeds):
    values = [tokens(row) for row in rows]
    output = {}
    for seed in seeds:
        order = list(range(len(rows)))
        random.Random(seed + 468).shuffle(order)
        prefix = order[:6144]
        result = {key: 468 * sum(v[key] for v in values) + sum(values[i][key] for i in prefix)
                  for key in values[0]}
        result['prefix_index_sha256'] = digest(compact(prefix))
        output[str(seed)] = result
    return output


def verify_source(source, fresh, task, formatting, config):
    manifest_path = source / 'manifest.json'
    if file_hash(manifest_path) != config['source_manifest_sha256']:
        raise ValueError('source manifest hash mismatch')
    manifest = json.loads(manifest_path.read_bytes())
    if file_hash(fresh) != config['fresh_panel_sha256']:
        raise ValueError('fresh panel hash mismatch')
    if file_hash(Path(task.__file__)) != config['frozen_task_sha256'] or file_hash(Path(formatting.__file__)) != config['frozen_formatting_sha256']:
        raise ValueError('frozen source hash mismatch')
    datasets = {}
    for name, info in manifest['files'].items():
        path = source / name
        if file_hash(path) != info['sha256']:
            raise ValueError('source file hash mismatch: ' + name)
        if name.endswith('.jsonl'):
            datasets[name] = read_jsonl(path)[1]
            if len(datasets[name]) != info['rows']:
                raise ValueError('row count mismatch: ' + name)
    audit = json.loads((source / 'audit.json').read_bytes())
    if len(audit['broad']) != 86 or len(audit['narrow']) != 45:
        raise ValueError('audit template counts mismatch')
    held = set(audit['heldout_functions'])
    if any('RC' in p or audit['function_ids'][p] in held for p in audit['broad']):
        raise ValueError('broad audit contamination')
    train_inputs = {r['input'] for name in ('train_narrow.jsonl', 'train_broad.jsonl') for r in datasets[name]}
    datasets['fresh'] = read_jsonl(fresh)[1]
    for name, rows in datasets.items():
        if name not in ('train_narrow.jsonl', 'train_broad.jsonl') and train_inputs.intersection(r['input'] for r in rows):
            raise ValueError('train/evaluation input contamination: ' + name)
        for row in rows:
            states = task.execute(row['input'], row['program'])
            if states != row['states'] or states[-1] != row['answer'] or audit['function_ids'][row['program']] != row['function_id'] or len(row['program']) != row['program_length']:
                raise ValueError('executor or metadata mismatch: ' + row['id'])
    narrow = datasets['train_narrow.jsonl']
    if len(narrow) != 8192 or len({r['sample_id'] for r in narrow}) != 8192:
        raise ValueError('unexpected train slots')
    for row in narrow:
        if len(formatting.prompt_ids(row) + formatting.target_ids(row, 'state')[0]) != tokens(row)['total']:
            raise ValueError('formatting length mismatch')
    return manifest, audit, datasets


def build(config, source, frozen, fresh, output):
    if output.exists():
        raise FileExistsError(f'output already exists: {output}')
    task = load_module('frozen_task', frozen / 'src/data8014/task.py')
    formatting = load_module('frozen_formatting', frozen / 'src/data8014/formatting.py')
    manifest, audit, datasets = verify_source(source, fresh, task, formatting, config)
    original_raw, original = read_jsonl(source / 'train_narrow.jsonl')
    narrow = Counter(r['program'] for r in original)
    late = Counter(r['program'] for r in datasets['train_broad.jsonl'] if 'C' in r['program'][1:])
    if len(narrow) != 45 or len(late) != 41 or sum(late.values()) != 1359:
        raise ValueError('unexpected empirical distribution')
    root = {'schema': 'corrected-mixture-v1', 'data_seed': config['data_seed'],
            'source_manifest_sha256': config['source_manifest_sha256'],
            'source_files': {name: info['sha256'] for name, info in manifest['files'].items()},
            'fresh_panel_sha256': config['fresh_panel_sha256'],
            'frozen_task_sha256': config['frozen_task_sha256'],
            'frozen_formatting_sha256': config['frozen_formatting_sha256'],
            'generator_sha256': file_hash(Path(__file__)), 'config_sha256': file_hash(Path(config['_path'])),
            'empirical_narrow_counts': dict(sorted(narrow.items())), 'empirical_late_counts': dict(sorted(late.items())),
            'arms': {}}
    output.mkdir(parents=True)
    for nlate in config['late_counts']:
        name = f'corrected-late-{nlate:04d}'
        directory = output / 'arms' / name
        directory.mkdir(parents=True)
        nquotas = hamilton(narrow, 8192 - nlate, config['data_seed'], 'narrow')
        lquotas = hamilton(late, nlate, config['data_seed'], 'late')
        wanted = {r['template']: r['quota'] for r in nquotas}
        groups = defaultdict(list)
        for index, row in enumerate(original):
            groups[row['program']].append(index)
        selected = []
        for template, indices in groups.items():
            drop = len(indices) - wanted[template]
            if drop < 0:
                raise ValueError('narrow quota exceeds original count')
            selected.extend(sorted(indices, key=lambda i: (rank(config['data_seed'], 'drop', template, original[i]['sample_id']), original[i]['sample_id']))[:drop])
        selected.sort(key=lambda i: (rank(config['data_seed'], 'late_slot', nlate, original[i]['sample_id']), original[i]['sample_id']))
        instances = [(r['template'], j) for r in lquotas for j in range(r['quota'])]
        instances.sort(key=lambda x: (rank(config['data_seed'], 'late_assignment', nlate, x[0], x[1]), x[0], x[1]))
        if len(selected) != nlate or len(instances) != nlate:
            raise ValueError('slot assignment count mismatch')
        lines, rows = original_raw.copy(), original.copy()
        selections = []
        for index, (program, occurrence) in zip(selected, instances):
            row = dict(original[index])
            states = task.execute(row['input'], program)
            row.update(program=program, program_length=len(program), states=states, answer=states[-1],
                       function_id=audit['function_ids'][program], id=f"{row['sample_id']}:{program}")
            if len(formatting.prompt_ids(row) + formatting.target_ids(row, 'state')[0]) != tokens(row)['total']:
                raise ValueError('mixed formatting length mismatch')
            rows[index] = row
            lines[index] = json.dumps(row, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii') + b'\n'
            selections.append({'slot_index': index, 'sample_id': row['sample_id'], 'original_template': original[index]['program'], 'late_template': program, 'occurrence': occurrence})
        if sum(a != b for a, b in zip(lines, original_raw)) != nlate:
            raise ValueError('changed row count mismatch')
        data_path = directory / 'train_narrow.jsonl'
        data_path.write_bytes(b''.join(lines))
        selection_path = directory / 'selection.json'
        selection_path.write_bytes(json.dumps(selections, sort_keys=True, separators=(',', ':')).encode('ascii') + b'\n')
        quota_path = directory / 'quotas.csv'
        with quota_path.open('w', newline='', encoding='utf-8') as handle:
            fields = ['component', 'template', 'source_count', 'ideal_numerator', 'ideal_denominator', 'floor', 'remainder', 'quota', 'error_numerator', 'tie_hash']
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator='\n')
            writer.writeheader()
            for component, quota in [('narrow', nquotas), ('late', lquotas)]:
                writer.writerows(dict(component=component, **r) for r in quota)
        observed = Counter(r['program'] for r in rows)
        expected = {r['template']: r['quota'] for r in nquotas + lquotas if r['quota']}
        if observed != expected:
            raise ValueError('realized distribution mismatch')
        manifest_path = directory / 'manifest.json'
        if nlate == 0:
            manifest_path.write_bytes((source / 'manifest.json').read_bytes())
        else:
            m = json.loads((source / 'manifest.json').read_bytes())
            m['files']['train_narrow.jsonl']['sha256'] = file_hash(data_path)
            m['training_template_probabilities']['narrow'] = {k: v / 8192 for k, v in sorted(observed.items())}
            m['corrected_mixture'] = {'schema': 'corrected-mixture-v1', 'late_rows': nlate, 'seed': config['data_seed'], 'quota_sha256': file_hash(quota_path), 'selection_sha256': file_hash(selection_path), 'source_manifest_sha256': config['source_manifest_sha256']}
            manifest_path.write_bytes((json.dumps(m, ensure_ascii=True, sort_keys=True, indent=2) + '\n').encode('ascii'))
        token_budget = budgets(rows, config['model_seeds'])
        if nlate == 0 and [token_budget[str(s)]['total'] for s in config['model_seeds']] != [192697317, 192697465, 192698235]:
            raise ValueError('baseline token budget mismatch')
        root['arms'][name] = {'late_rows': nlate, 'fraction_p': nlate / 8192, 'nominal': config['nominal'][str(nlate)],
            'training_data': data_path.relative_to(output).as_posix(), 'training_data_sha256': file_hash(data_path),
            'training_manifest': manifest_path.relative_to(output).as_posix(), 'training_manifest_sha256': file_hash(manifest_path),
            'selection_manifest_sha256': file_hash(selection_path), 'quota_table_sha256': file_hash(quota_path),
            'actual_distribution': dict(sorted(observed.items())), 'expected_tokens': token_budget,
            'max_input_width': max(tokens(r)['total'] - 1 for r in rows)}
        if root['arms'][name]['max_input_width'] >= 128:
            raise ValueError('model context limit exceeded')
    (output / 'corrected-mixture.json').write_bytes((json.dumps(root, sort_keys=True, indent=2) + '\n').encode('ascii'))


def main():
    parser = argparse.ArgumentParser()
    for argument in ('config', 'source', 'frozen-source', 'fresh-panel', 'output'):
        parser.add_argument('--' + argument, required=True, type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_bytes())
    config['_path'] = str(args.config)
    build(config, args.source, args.frozen_source, args.fresh_panel, args.output)


if __name__ == '__main__':
    main()
