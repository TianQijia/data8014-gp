"""Measure first-RC C-step outputs under a forced gold prefix.

The input rows and their original weights define the denominator before any
model output is read. Validation rescores saved token IDs without inference.
Only use generate with a checkpoint from a trusted, verified archive.
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import sys


SCHEMA = 'state-position-late-c-probe-v1'
CLASSES = ('correct', 'shortcut_c_s0', 'copy_gold_previous', 'malformed', 'other')
SHA256 = re.compile(r'[0-9a-f]{64}\Z')


@dataclass(frozen=True)
class Probe:
    row_id: str
    weight: float
    c_index: int
    prefix: tuple[int, ...]
    correct: str
    shortcut: str
    previous: str
    boundary: int

    @property
    def width(self):
        return len(self.correct)


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def parse_json(payload):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result

    def nonfinite(_value):
        raise ValueError('Nonfinite JSON number')

    return json.loads(payload, object_pairs_hook=unique, parse_constant=nonfinite)


def jsonl(payload):
    return [parse_json(line) for line in payload.splitlines()]


def check_ids(ids, vocabulary_size):
    if (not isinstance(ids, list) or not ids
            or any(type(token) is not int or not 0 <= token < vocabulary_size for token in ids)):
        raise ValueError('Generated IDs must be a nonempty list of vocabulary IDs')


def build_probes(rows, task, formatting):
    """Select first RC only, and keep it only if the two C targets differ."""
    probes, seen = [], set()
    for row in rows:
        row_id = row['id']
        if not isinstance(row_id, str) or not row_id or row_id in seen:
            raise ValueError('Input row IDs must be nonempty and unique')
        seen.add(row_id)
        original, program = row['input'], row['program']
        if not isinstance(original, str) or not isinstance(program, str) or not program:
            raise ValueError(f'Invalid input or program: {row_id}')
        states = task.execute(original, program)
        if states != row['states'] or states[-1] != row['answer']:
            raise ValueError(f'Input truth disagrees with the executor: {row_id}')
        weight = row['weight']
        if type(weight) not in (int, float) or not math.isfinite(weight) or weight <= 0:
            raise ValueError(f'Invalid original row weight: {row_id}')
        rc = program.find('RC')
        if rc < 0:
            continue
        c_index = rc + 1
        previous, correct = states[c_index - 1], states[c_index]
        shortcut = task.execute(original, 'C')[-1]
        if correct == shortcut:
            continue
        prefix = formatting.prompt_ids(row)
        for state in states[:c_index]:
            prefix.extend(formatting.TOKEN_IDS[symbol] for symbol in state + '|')
        boundary = formatting.EOS if c_index == len(program) - 1 else formatting.TOKEN_IDS['|']
        probes.append(Probe(row_id, float(weight), c_index, tuple(prefix), correct, shortcut, previous, boundary))
    if not probes:
        raise ValueError('No first-RC rows distinguish the two C targets')
    return probes


def greedy_c_step(model, probes, *, device, batch_size, max_seq_len):
    """Decode exactly n + 1 IDs. Each call sees only prefix and generated IDs."""
    import torch

    if type(batch_size) is not int or batch_size < 1:
        raise ValueError('Batch size must be positive')
    buckets = defaultdict(list)
    for index, probe in enumerate(probes):
        if len(probe.prefix) + probe.width > max_seq_len:
            raise ValueError(f'Probe exceeds model context: {probe.row_id}')
        buckets[len(probe.prefix), probe.width].append((index, probe))
    predictions = [None] * len(probes)
    was_training = model.training
    model.eval()
    try:
        with torch.inference_mode():
            for (_, width), group in sorted(buckets.items()):
                for offset in range(0, len(group), batch_size):
                    batch = group[offset:offset + batch_size]
                    tokens = torch.tensor([probe.prefix for _, probe in batch], dtype=torch.long, device=device)
                    generated = []
                    for step in range(width + 1):
                        next_ids = model(tokens)[:, -1].argmax(dim=-1)
                        generated.append(next_ids)
                        if step < width:
                            tokens = torch.cat((tokens, next_ids[:, None]), dim=1)
                    for (index, probe), ids in zip(batch, torch.stack(generated, dim=1).tolist(), strict=True):
                        predictions[index] = {'id': probe.row_id, 'generated_token_ids': ids}
    finally:
        model.train(was_training)
    return predictions


def classify(probe, ids, formatting):
    chars = {formatting.TOKEN_IDS[symbol] for symbol in 'abcd'}
    if (len(ids) != probe.width + 1 or ids[-1] != probe.boundary
            or any(token not in chars for token in ids[:-1])):
        return 'malformed'
    content = formatting.decode(ids[:-1])
    if content == probe.correct:
        return 'correct'
    if content == probe.shortcut:
        return 'shortcut_c_s0'
    if content == probe.previous:
        return 'copy_gold_previous'
    return 'other'


def weighted_counts(probes, classes):
    weights = {name: [] for name in CLASSES}
    for probe, label in zip(probes, classes, strict=True):
        weights[label].append(probe.weight)
    total = math.fsum(probe.weight for probe in probes)
    return {
        'eligible_rows': len(probes), 'eligible_weight': total,
        'categories': {name: {'rows': len(weights[name]), 'weight': math.fsum(weights[name]),
                              'rate': math.fsum(weights[name]) / total} for name in CLASSES},
    }


def rescore(probes, predictions, formatting):
    """Recompute exclusive categories on exactly the planned row order."""
    classes = []
    for probe, row in zip(probes, predictions, strict=True):
        if set(row) != {'id', 'generated_token_ids'} or row['id'] != probe.row_id:
            raise ValueError('Probe output row identity, order or schema differs')
        ids = row['generated_token_ids']
        check_ids(ids, len(formatting.VOCAB))
        if len(ids) != probe.width + 1:
            raise ValueError('Raw probe must retain exactly n + 1 attempted IDs')
        classes.append(classify(probe, ids, formatting))
    return weighted_counts(probes, classes)


def natural_c_step(rows, probes, predictions, formatting):
    """Score natural C under the same denominator, even when predecessors err.

    Each earlier segment must have n character IDs followed by a pipe so the
    C-step slot is identifiable. Broken earlier structure counts as malformed.
    Previous content need not match gold. Later output is outside this endpoint.
    """
    by_id = {probe.row_id: probe for probe in probes}
    classes = []
    chars = {formatting.TOKEN_IDS[symbol] for symbol in 'abcd'}
    pipe = formatting.TOKEN_IDS['|']
    for row, prediction in zip(rows, predictions, strict=True):
        if (prediction.get('condition') != 'state'
                or any(prediction.get(key) != value for key, value in row.items())):
            raise ValueError('Natural prediction is not bound to the input row')
        ids = prediction['generated_token_ids']
        check_ids(ids, len(formatting.VOCAB))
        if formatting.EOS in ids[:-1]:
            raise ValueError('Natural trace continues after EOS')
        probe = by_id.get(row['id'])
        if probe is None:
            continue
        span = probe.width + 1
        start = probe.c_index * span
        valid_predecessors = len(ids) >= start and all(
            ids[offset + probe.width] == pipe and all(i in chars for i in ids[offset:offset + probe.width])
            for offset in range(0, start, span)
        )
        classes.append(classify(probe, ids[start:start + span], formatting) if valid_predecessors else 'malformed')
    return weighted_counts(probes, classes)


def describe(data_bytes, rows, probes, raw_bytes, formatting, natural_bytes=None):
    result = {
        'schema': SCHEMA, 'data_sha256': sha(data_bytes), 'input_rows': len(rows),
        'eligible_manifest_sha256': sha(b''.join(canonical(vars(probe)) for probe in probes)),
        'predictions_sha256': sha(raw_bytes), 'vocabulary': list(formatting.VOCAB),
        'gold_prefix': rescore(probes, jsonl(raw_bytes), formatting),
        'copy_overlaps_correct_weight': math.fsum(probe.weight for probe in probes if probe.previous == probe.correct),
        'copy_overlaps_shortcut_weight': math.fsum(probe.weight for probe in probes if probe.previous == probe.shortcut),
    }
    if natural_bytes is not None:
        result['natural_predictions_sha256'] = sha(natural_bytes)
        result['natural'] = natural_c_step(rows, probes, jsonl(natural_bytes), formatting)
    return result


def write_new(path, payload):
    with path.open('xb') as handle:
        handle.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    for action in ('generate', 'validate'):
        sub = actions.add_parser(action)
        sub.add_argument('--code', type=Path)
        sub.add_argument('--data', type=Path, required=True)
        sub.add_argument('--data-sha256')
        sub.add_argument('--output', type=Path, required=True)
        sub.add_argument('--natural-predictions', type=Path)
        sub.add_argument('--checkpoint-sha256', required=action == 'generate')
        if action == 'generate':
            sub.add_argument('--checkpoint', type=Path, required=True)
            sub.add_argument('--device', choices=('cpu', 'cuda'), required=True)
            sub.add_argument('--batch-size', type=int, default=64)
    args = parser.parse_args()
    code = (args.code or Path(__file__).resolve().parents[3]).resolve(strict=True)
    sys.path.insert(0, str(code / 'src'))
    from data8014 import formatting, task

    for module in (formatting, task):
        expected = code / 'src/data8014' / Path(module.__file__).name
        if Path(module.__file__).resolve() != expected:
            raise ValueError('Imported task libraries do not come from the requested checkout')
    data_bytes = args.data.read_bytes()
    if args.data_sha256 is not None and sha(data_bytes) != args.data_sha256:
        raise ValueError('Input data differs from expected SHA-256')
    rows = jsonl(data_bytes)
    probes = build_probes(rows, task, formatting)
    natural_bytes = args.natural_predictions.read_bytes() if args.natural_predictions is not None else None
    summary_path = args.output / 'summary.json'
    raw_path = args.output / 'predictions.jsonl'
    if args.action == 'validate':
        saved = parse_json(summary_path.read_bytes())
        model = saved['model']
        if (not SHA256.fullmatch(model['checkpoint_sha256'])
                or (args.checkpoint_sha256 is not None and args.checkpoint_sha256 != model['checkpoint_sha256'])):
            raise ValueError('Saved model checkpoint identity differs')
        expected = describe(data_bytes, rows, probes, raw_path.read_bytes(), formatting, natural_bytes)
        if canonical(saved) != canonical({**expected, 'model': model}):
            raise ValueError('Saved summary differs from independent rescoring')
        print(json.dumps({'status': 'accepted', 'predictions_sha256': expected['predictions_sha256']}))
        return

    import io
    import torch
    from data8014.model import Decoder

    if Path(sys.modules[Decoder.__module__].__file__).resolve() != code / 'src/data8014/model.py':
        raise ValueError('Imported model does not come from the requested checkout')
    checkpoint_bytes = args.checkpoint.read_bytes()
    if sha(checkpoint_bytes) != args.checkpoint_sha256:
        raise ValueError('Trusted checkpoint differs from its expected SHA-256')
    checkpoint = torch.load(io.BytesIO(checkpoint_bytes), map_location='cpu', weights_only=False)
    if checkpoint['condition'] != 'state' or checkpoint['vocabulary'] != list(formatting.VOCAB):
        raise ValueError('Diagnostic requires a State checkpoint with the same vocabulary')
    config = checkpoint['config']
    torch.set_num_threads(config['training'].get('threads', 4))
    model = Decoder(config['model']).to(args.device)
    model.load_state_dict(checkpoint['model'], strict=True)
    args.output.mkdir(parents=True, exist_ok=False)
    raw = b''.join(canonical(row) for row in greedy_c_step(
        model, probes, device=args.device, batch_size=args.batch_size, max_seq_len=config['model']['max_seq_len']))
    summary = describe(data_bytes, rows, probes, raw, formatting, natural_bytes)
    summary['model'] = {
        'checkpoint_sha256': args.checkpoint_sha256, 'seed': config['training']['seed'],
        'variant': config['model'].get('position_encoding', 'learned_absolute'),
        'training_step': checkpoint['step'], 'training_source_sha256': checkpoint['source_sha256'],
        'training_data_manifest_sha256': checkpoint['data_manifest_sha256'],
        'config_sha256': sha(canonical(config)), 'batch_size': args.batch_size,
        'device': args.device, 'torch_version': torch.__version__,
    }
    write_new(raw_path, raw)
    write_new(summary_path, canonical(summary))
    print(json.dumps({'status': 'completed', 'eligible_rows': len(probes), 'predictions_sha256': sha(raw)}))


if __name__ == '__main__':
    main()
