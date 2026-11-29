"""Archive checked training identity and attempt timing, keeping raw receipts untouched."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import torch


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def redact(value, roots):
    text = str(value)
    for label, root in sorted(roots.items(), key=lambda pair: -len(pair[1])):
        if text.lower().startswith(root.lower()):
            suffix = text[len(root):].lstrip('\\/').replace('\\', '/')
            return label + ('/' + suffix if suffix else '')
    if Path(text).is_absolute():
        raise ValueError('Absolute path is outside declared redaction roots')
    return text.replace('\\', '/')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True, help='Local run and receipt mapping')
    p.add_argument('--output', required=True)
    p.add_argument('--previous-archive', help='Preserved prior derived archive, when extending a cohort')
    a = p.parse_args()
    config = json.loads(Path(a.config).read_text(encoding='utf-8'))
    roots = {key: str(Path(value).resolve()) for key, value in config['roots'].items()}
    result = []
    seen = set()
    for spec in config['runs']:
        model_key = (spec['split'], spec['condition'], spec['seed'])
        if model_key in seen:
            raise ValueError('Duplicate training model identity')
        seen.add(model_key)
        checkpoint = Path(spec['checkpoint'])
        checkpoint_sha = sha(checkpoint)
        if checkpoint_sha != spec['checkpoint_sha256']:
            raise ValueError('Final checkpoint hash differs')
        ck = torch.load(checkpoint, map_location='cpu', weights_only=False)
        if (ck['condition'] != spec['condition'] or ck['config']['training']['seed'] != spec['seed'] or
            ck['step'] != spec['step'] or ck['tokens'] != spec['tokens'] or ck['source_sha256'] != spec['source_sha256']):
            raise ValueError('Checkpoint condition/seed/step/tokens/source differs')
        attempts, durations, measured_runtime = [], [], None
        for name in spec.get('attempt_receipts', []):
            path = Path(name)
            receipt = json.loads(path.read_text(encoding='utf-8'))
            if measured_runtime is None and isinstance(receipt.get('runtime'), dict):
                measured_runtime = receipt['runtime']
            status = receipt.get('status', {})
            seconds = receipt.get('training_process_wall_seconds', receipt.get('resume_process_wall_seconds'))
            if seconds is not None:
                durations.append(seconds)
            wrapper_sha = receipt.get('wrapper_sha256') or receipt.get('recovery_wrapper_sha256')
            candidates = (path.parent / 'run_narrow_filler_training.py', path.parent / 'run_rtc_equal_token.py',
                          path.parent / 'run_f0_equal_token.py', path.parent / 'resume_optional_training.py')
            wrappers = [file for file in candidates if file.is_file() and sha(file) == wrapper_sha]
            if wrapper_sha and len(wrappers) != 1:
                raise ValueError('Recorded wrapper snapshot unavailable or ambiguous')
            logs = [file for file in (path.parent / 'training.log', path.parent / 'resume.log') if file.is_file()]
            if len(logs) != 1:
                raise ValueError('Expected exactly one raw attempt log')
            attempt = {'receipt': redact(path.resolve(), roots), 'receipt_sha256': sha(path),
                       'run_type': receipt.get('run_type'), 'returncode': receipt.get('returncode'),
                       'status': status.get('status'), 'status_step': status.get('step'),
                       'status_tokens': status.get('tokens'), 'error_type': status.get('error_type'),
                       'trainer_elapsed_seconds_at_status': status.get('elapsed_seconds'),
                       'process_wall_seconds': seconds,
                       'resume_step': receipt.get('resume_step'), 'previous_failure_step': receipt.get('failed_step'),
                       'checkpoint_sha256': receipt.get('checkpoint_sha256'),
                       'wrapper_sha256': wrapper_sha,
                       'wrapper_snapshot': redact(wrappers[0].resolve(), roots) if wrappers else None,
                       'log': redact(logs[0].resolve(), roots), 'log_sha256': sha(logs[0]),
                       'command': [redact(arg, roots) for arg in receipt.get('command', [])]}
            attempts.append(attempt)
        if spec.get('attempt_receipts') and (not attempts or attempts[-1]['status'] != 'completed'):
            raise ValueError('Final attempt is not recorded as completed')
        out = {'split': spec['split'], 'condition': spec['condition'], 'seed': spec['seed'],
               'origin': spec['origin'], 'checkpoint': redact(checkpoint.resolve(), roots),
               'checkpoint_sha256': checkpoint_sha, 'step': ck['step'], 'tokens': ck['tokens'],
               'source_revision': spec.get('source_revision'), 'source_sha256': ck['source_sha256'],
               'training_data_sha256': ck.get('data_sha256'),
               'training_manifest_sha256': ck.get('data_manifest_sha256'),
               'configuration': ck['config'], 'vocabulary': ck.get('vocabulary'),
               'model_parameters': sum(t.numel() for t in ck['model'].values()),
               'optimizer_and_rng_present': {key: ck.get(key) is not None for key in ('optimizer', 'python_rng', 'numpy_rng', 'torch_rng', 'cuda_rng')},
               'trainer_elapsed_seconds': ck.get('elapsed_seconds'),
               'attempts': attempts,
               'sum_attempt_process_wall_seconds': sum(durations) if durations and len(durations) == len(spec.get('attempt_receipts', [])) else None,
               'initial_checkpoint': spec.get('initial_checkpoint', 'not verified'),
               'runtime': measured_runtime if measured_runtime is not None else spec.get('runtime', 'See raw run provenance; not inferred'),
               'notes': spec.get('notes', [])}
        result.append(out)
    output = {'schema': 'optional-string-training-archive-v1', 'runs': result,
              'config_sha256': sha(a.config), 'source_code_sha256': sha(__file__),
              'archive_invocation': [redact(value, roots) for value in sys.argv],
              'redaction_roots': {key: 'machine-specific absolute root replaced by this label' for key in roots},
              'selection_and_sanitization': 'Selected status, timing, identities and commands from unchanged raw receipts. Machine-specific path prefixes were replaced using the declared roots; omitted stack traces and unrelated environment fields. Raw receipt hashes identify original bytes.',
              'timing_scope': 'Each attempt wall time covers its training subprocess; sum excludes scheduling gaps and archive/validation work and can include repeated work. Trainer elapsed is checkpoint-recorded cumulative time and is not interchangeable with attempt wall or whole-process wall time.',
              'missing_measurements': 'Phase timings, torch allocated/reserved peak, sampled device memory, CPU RSS, warmup and shared load were not systematically measured by these training wrappers. A separate full pytest was run with CUDA visible during the overall batch; exact temporal overlap and device utilization were not recorded.'}
    if a.previous_archive:
        output['previous_derived_archive'] = {'path': redact(Path(a.previous_archive).resolve(), roots),
                                              'sha256': sha(a.previous_archive),
                                              'change': 'Extended the original 2D/Narrow training archive with the independent F0 contingency cohort; original bytes retained.'}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(output, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(f'Archived {len(result)} checked checkpoint records: {a.output}')


if __name__ == '__main__':
    main()
