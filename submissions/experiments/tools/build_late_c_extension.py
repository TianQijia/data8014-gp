"""Build a nested, tiered late-C extension from the frozen 1359-row anchor."""
import argparse
import hashlib
from collections import Counter
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace

HELPER_SHA = '1e18311e593f1cbdd72fe687a4924dc36707cc70207316769ae1584d55e918e6'
helper_path = Path(__file__).with_name('build_narrow_context.py')
if hashlib.sha256(helper_path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != HELPER_SHA:
    raise ValueError('Frozen helper hash differs')
old = SimpleNamespace(**runpy.run_path(str(helper_path)))
sha, json_bytes, row_bytes = old.sha, old.json_bytes, old.row_bytes
ANCHOR_SHA = 'bebb39029579e13d63b72f19578bb74bcd4ac6001b44d2ca14fc8f3edb7ed3f2'
SEED = 2026111102
DOSES = (1638, 2048, 2731, 3277, 4096)


def build(source_dir, anchor_dir, task_source, fresh_panel, output_dir):
    source_dir, anchor_dir, task_source, fresh_panel = [Path(p).resolve(strict=True) for p in (source_dir, anchor_dir, task_source, fresh_panel)]
    output_dir = Path(output_dir).resolve()
    for src in (source_dir, anchor_dir):
        if output_dir == src or src in output_dir.parents or output_dir in src.parents:
            raise ValueError('Output must be separate from input directories')
    old.checked_bytes(anchor_dir / 'context-mixture.json', ANCHOR_SHA)
    anchor_meta = json.loads((anchor_dir / 'context-mixture.json').read_bytes())
    if anchor_meta['generator_sha256_lf'] != HELPER_SHA:
        raise ValueError('Anchor helper identity differs')
    if sha(task_source.read_bytes().replace(b'\r\n', b'\n')) != old.EXECUTOR_LF_SHA:
        raise ValueError('Executor hash differs')
    task = runpy.run_path(str(task_source)); execute = task['execute']
    manifest_raw = old.checked_bytes(source_dir / 'manifest.json', old.MANIFEST_SHA)
    manifest = json.loads(manifest_raw)
    files = {name: old.checked_bytes(source_dir / name, entry['sha256']) for name, entry in manifest['files'].items()}
    if sha(files['train_narrow.jsonl']) != old.NARROW_SHA or sha(files['train_broad.jsonl']) != old.BROAD_SHA:
        raise ValueError('Original training hashes differ')
    audit = json.loads(files['audit.json'])
    if audit != task['audit_templates']():
        raise ValueError('Executor audit differs')
    narrow, broad = [list(map(json.loads, files[f'train_{s}.jsonl'].splitlines())) for s in ('narrow', 'broad')]
    for name, rows in (('narrow', narrow), ('broad', broad)):
        if len(rows) != 8192: raise ValueError('Unexpected row count')
        old.verify_training_rows(rows, 'train_' + name, audit, execute)
    if any(n['input'] != b['input'] for n, b in zip(narrow, broad, strict=True)):
        raise ValueError('Input slots differ')
    panels = {n: raw for n, raw in files.items() if n.startswith(('test_', 'validation_'))}
    panels['fresh_heldout.jsonl'] = old.checked_bytes(fresh_panel, old.FRESH_SHA)
    inputs = {r['input'] for r in narrow}
    if any(json.loads(line)['input'] in inputs for raw in panels.values() for line in raw.splitlines()):
        raise ValueError('Evaluation input overlap')
    slots = old.order_slots(narrow, set(audit['broad']))
    if {d: len(v) for d, v in slots.items()} != {2:496, 3:499, 4:534}: raise ValueError('Old capacity differs')
    info = next(a for a in anchor_meta['arms'] if a['arm'] == 'late-c-1359')
    allocation = {int(k): v for k, v in info['moved_rows_by_depth'].items()}
    selected = {i for d, count in allocation.items() for i in slots[d][:count]}
    if len(selected) != 1359 or sha(json_bytes(sorted(selected))) != info['selection_sha256']:
        raise ValueError('Old selection differs')
    anchor_lines = files['train_narrow.jsonl'].splitlines(keepends=True)
    for i in selected: anchor_lines[i] = row_bytes(old.moved_row(narrow[i], audit, execute))
    anchor_payload = b''.join(anchor_lines)
    anchor_data = anchor_dir / 'late-c-1359' / 'data'
    if (anchor_payload != (anchor_data / 'train_narrow.jsonl').read_bytes()
        or sha(anchor_payload) != info['training_data_sha256']
        or sha((anchor_data / 'manifest.json').read_bytes()) != info['training_manifest_sha256']):
        raise ValueError('Anchor byte identity failed')
    anchor = list(map(json.loads, anchor_payload.splitlines()))
    heldout_ids = set(audit['heldout_functions'])
    tiers = {'A': [], 'B': [], 'C': []}
    for i, row in enumerate(anchor):
        p = row['program']; q = None; tier = None
        if i not in selected and p.startswith('CT') and 'TC' + p[2:] in audit['broad']:
            tier, q = 'A', 'TC' + p[2:]
        elif p.startswith('CR'):
            tier, q = 'B', 'TC' + p[2:]
        elif 'C' not in p and len(p) >= 2:
            tier, q = 'C', 'TC' + p[2:]
        if tier:
            if q not in audit['broad'] or 'RC' in q or q.count('C') != 1 or q.split('C')[0] != 'T' or audit['function_ids'][q] in heldout_ids:
                raise ValueError(f'Unsafe target {p} -> {q}')
            rank = sha(f"{SEED}:{row['program_length']}:{row['sample_id']}".encode('ascii'))
            tiers[tier].append((rank, i, q))
    for tier in tiers: tiers[tier].sort()
    if {k:len(v) for k,v in tiers.items()} != {'A':170,'B':1488,'C':3169}:
        raise ValueError('Unexpected tier capacities')
    sequence = sum((tiers[k] for k in ('A','B','C')), [])
    recipe = {'schema':'narrow-context-mixture-v1', 'extension_schema':'late-c-tiered-extension-v1',
        'schedule_seed':SEED, 'selection':'tiers A, B, C in order; ascending SHA-256 of seed:depth:sample_id within each tier',
        'tier_operations':{'A':'CT -> TC, preserving suffix', 'B':'CR -> TC, preserving suffix', 'C':'non-C first two operations -> TC, preserving suffix'},
        'tier_capacity':{k:len(v) for k,v in tiers.items()}, 'anchor_metadata_sha256':ANCHOR_SHA,
        'anchor_training_data_sha256':info['training_data_sha256'], 'anchor_manifest_sha256':info['training_manifest_sha256'],
        'prior_generator_sha256_lf':anchor_meta['generator_sha256_lf'], 'executor_sha256_lf':old.EXECUTOR_LF_SHA,
        'generator_sha256_lf':sha(Path(__file__).read_bytes().replace(b'\r\n', b'\n')),
        'original_manifest_sha256':old.MANIFEST_SHA, 'original_train_narrow_sha256':old.NARROW_SHA,
        'original_train_broad_sha256':old.BROAD_SHA, 'audit_sha256':sha(files['audit.json']),
        'evaluation_files_sha256':{n:sha(raw) for n,raw in panels.items()}, 'train_evaluation_input_overlap':0,
        'row_count':8192, 'unique_inputs':len(inputs), 'broad_calibration':old.c_summary(broad),
        'audit_method':audit['method'], 'full_control_audit':'all replacement templates broad; no RC; no held-out function IDs; exactly one C and no earlier R',
        'singleton_c_rows_preserved':sum(r['program']=='C' for r in narrow)}
    if recipe['singleton_c_rows_preserved'] != 977: raise ValueError('Singleton count differs')
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    arms = []
    with tempfile.TemporaryDirectory(prefix='.late-c-extension-', dir=output_dir.parent) as temporary:
        stage = Path(temporary) / 'build'; stage.mkdir()
        for dose, expected_c in zip(DOSES, (3994,3994,3994,4254,5073), strict=True):
            extra = sequence[:dose-1359]; rows = list(anchor); lines = list(anchor_lines)
            for _, i, q in extra:
                r = anchor[i]; states = execute(r['input'], q)
                rows[i] = dict(r, id=f"{r['sample_id']}:{q}", program=q, states=states, answer=states[-1], function_id=audit['function_ids'][q])
                lines[i] = row_bytes(rows[i])
            fixed = ('input', 'sample_id', 'length', 'program_length', 'weight', 'split', 'stratum')
            if any(any(a[k] != b[k] for k in fixed) for a, b in zip(narrow, rows, strict=True)):
                raise ValueError('Fixed row contract differs')
            payload = b''.join(lines); summary = old.c_summary(rows); counts = Counter(r['program'] for r in rows)
            if summary['late_c_rows'] != dose or summary['late_c_events'] != dose or summary['c_events'] != expected_c:
                raise ValueError('Dose or C total differs')
            tier_counts = {k:sum(1 for x in extra if x in set(tiers[k])) for k in tiers}
            depth = Counter(r['program_length'] for r in rows if 'C' in r['program'][1:])
            arm = f'extension-late-c-{dose:04d}'
            arm_info = {'arm':arm, 'moved_rows':dose, 'moved_rows_by_depth':dict(depth), 'tier_added_rows':tier_counts,
                'late_c_row_fraction':dose/8192, 'late_to_nonlate_ratio':dose/(8192-dose),
                'late_c_event_fraction':dose/summary['c_events'], 'training_data_sha256':sha(payload),
                'template_count':len(counts), 'selection_sha256':sha(json_bytes(sorted(i for _,i,_ in extra))),
                'changed_final_answers':sum(rows[i]['answer'] != narrow[i]['answer'] for i in range(8192) if rows[i] != narrow[i]), **summary}
            data = stage / arm / 'data'; data.mkdir(parents=True)
            for name, raw in files.items(): (data / name).write_bytes(payload if name == 'train_narrow.jsonl' else raw)
            updated = json.loads(manifest_raw); updated['files']['train_narrow.jsonl']['sha256'] = sha(payload)
            updated['training_template_probabilities']['narrow'] = {p:c/8192 for p,c in sorted(counts.items())}
            updated['sampling']['train_narrow'] = 'Fixed nested tiered extension slots; narrow probabilities are realized frequencies.'
            updated['context_mixture'] = recipe | arm_info
            m = json_bytes(updated); (data / 'manifest.json').write_bytes(m)
            arms.append(arm_info | {'training_manifest_sha256':sha(m)})
        (stage / 'context-mixture.json').write_bytes(json_bytes(recipe | {'arms':arms}))
        if output_dir.exists():
            expected = {p.relative_to(stage) for p in stage.rglob('*') if p.is_file()}
            actual = {p.relative_to(output_dir) for p in output_dir.rglob('*') if p.is_file()}
            if actual != expected or any((stage/p).read_bytes() != (output_dir/p).read_bytes() for p in expected): raise FileExistsError('Existing output differs')
            status = 'verified_existing'
        else:
            stage.rename(output_dir); status = 'created'
    return {'status':status, 'metadata_sha256':sha((output_dir/'context-mixture.json').read_bytes()), 'arms':arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('source-dir','anchor-dir','task-source','fresh-panel','output-dir'): parser.add_argument('--'+arg, required=True, type=Path)
    print(json.dumps(build(**vars(parser.parse_args())), indent=2))

if __name__ == '__main__': main()

