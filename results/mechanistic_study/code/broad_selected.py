"""Sequence geometry and counterfactual augmentation for Narrow experiments."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))
from data8014.formatting import BOS, EOS, PROGRAM, TARGET, TOKEN_IDS
from data8014.task import execute
import torch


def encode(record, interleaved=False, reset_step=None, replacement=None):
    """Encode teacher forcing. Metadata describes each input and its next label.

    Loss regions apply to token labels, so they are shifted when collating.
    Interleaved operator tokens are supplied, not predicted.
    """
    program, initial = record['program'], record['input']
    states = execute(initial, program)
    if reset_step is not None:
        if not 1 <= reset_step < len(program) or not isinstance(replacement, str) or len(replacement) != len(initial) or set(replacement) - set('abcd'):
            raise ValueError('invalid counterfactual state')
        states[reset_step - 1] = replacement
        states[reset_step:] = execute(replacement, program[reset_step:])
    rows = []
    def add(token, key_step, query_step, col, instruction=False, region=0):
        rows.append((token, key_step, query_step, col, instruction, region))
    add(BOS, 0, 0, 0)
    for i, ch in enumerate(initial): add(TOKEN_IDS[ch], 0, 0, i + 1)
    if not interleaved:
        add(PROGRAM, -1, 0, 0, True)
        for i, op in enumerate(program): add(TOKEN_IDS[op], -1, 0, i + 1, True)
    add(TARGET, 0, 1, 0, not interleaved)
    for t, (op, state) in enumerate(zip(program, states), 1):
        if interleaved: add(TOKEN_IDS[op], t, t, 0, True)
        region = 2 if t == len(program) else 1
        if reset_step is not None and t <= reset_step: region = 0
        for i, ch in enumerate(state): add(TOKEN_IDS[ch], t, t, i + 1, False, region)
        if t < len(program): add(TOKEN_IDS['|'], t, t + 1, len(state) + 1, False, region)
        else: add(EOS, t, t, len(state) + 1, False, region)
    return rows


def augment(record, rng, probability=.25):
    if len(record['program']) < 2 or rng.random() >= probability:
        return encode(record)
    t = rng.randrange(1, len(record['program']))
    replacement = ''.join(rng.choice('abcd') for _ in record['input'])
    return encode(record, reset_step=t, replacement=replacement)


def attention_mask(keys, queries, instructions, markov, interleaved):
    """Boolean SDPA mask; query step refers to the next predicted token."""
    n = keys.shape[1]
    causal = torch.ones((n, n), dtype=torch.bool, device=keys.device).tril()[None]
    if not markov:
        return causal[:, None]
    q, k = queries[:, :, None], keys[:, None, :]
    context = (k >= q - 1) & (k <= q)
    if interleaved:
        context &= (~instructions[:, None, :]) | (k == q)
    else:
        context |= instructions[:, None, :]
    allowed = torch.where(q >= 1, context, torch.ones_like(context)) & causal
    return allowed[:, None]


def collate(rows, device='cpu'):
    width = max(len(row) - 1 for row in rows)
    def make(values, padding=0):
        return torch.tensor([v + [padding] * (width - len(v)) for v in values], device=device)
    inputs = make([[item[0] for item in row[:-1]] for row in rows])
    labels = make([[item[0] for item in row[1:]] for row in rows])
    regions = make([[item[5] for item in row[1:]] for row in rows])
    keys = make([[item[1] for item in row[:-1]] for row in rows])
    queries = make([[item[2] for item in row[:-1]] for row in rows])
    columns = make([[item[3] for item in row[:-1]] for row in rows])
    instructions = make([[item[4] for item in row[:-1]] for row in rows]).bool()
    return inputs, labels, regions, keys, queries, columns, instructions


from torch import nn
from torch.nn import functional as F
from data8014.model import Decoder, segment_coordinates


class NarrowDecoder(Decoder):
    """Baseline decoder with optional Markov mask and relative-step positions."""
    def __init__(self, config, markov=False, interleaved=False):
        super().__init__(dict(config, position_encoding='segment_reset_2d'))
        self.markov, self.interleaved = markov, interleaved
        if interleaved:
            del self.segment_positions
            self.relative_step = nn.ParameterList([
                nn.Parameter(torch.zeros(config['heads'], 2 * self.max_seq_len - 1))
                for _ in self.blocks])

    def forward(self, inputs, keys, queries, columns, instructions):
        if inputs.shape[1] > self.max_seq_len:
            raise ValueError('sequence exceeds context')
        if self.interleaved:
            x = self.tokens(inputs) + self.positions(columns)
        else:
            segment, local = segment_coordinates(inputs)
            x = self.tokens(inputs) + self.positions(local) + self.segment_positions(segment)
        mask = attention_mask(keys, queries, instructions, self.markov, self.interleaved)
        for index, block in enumerate(self.blocks):
            b, n, width = x.shape
            q, k, v = block.qkv(block.norm1(x)).reshape(b, n, 3, block.heads, width // block.heads).permute(2, 0, 3, 1, 4)
            if self.interleaved:
                offsets = (queries[:, :, None] - keys[:, None, :] + self.max_seq_len - 1).clamp(0, 2 * self.max_seq_len - 2)
                bias = self.relative_step[index][:, offsets].permute(1, 0, 2, 3).to(q.dtype)
                bias = bias.masked_fill(~mask, float('-inf'))
                attended = F.scaled_dot_product_attention(q, k, v, attn_mask=bias, dropout_p=block.dropout if self.training else 0.)
            else:
                attended = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, dropout_p=block.dropout if self.training else 0.)
            x = x + F.dropout(block.projection(attended.transpose(1, 2).reshape(b, n, width)), block.dropout, self.training)
            x = x + F.dropout(block.feedforward(block.norm2(x)), block.dropout, self.training)
        return self.output(self.norm(x))


def input_prefix(record, interleaved):
    """Return only the known prompt, with first interleaved operation supplied."""
    rows = encode(record, interleaved=interleaved)
    target = next(i for i, row in enumerate(rows) if row[0] == TARGET)
    return rows[:target + 1 + int(interleaved)]


def rollout(model, record, device, forced=None):
    """Unconstrained greedy output, with externally supplied inline operators.

    `forced=(t, value)` injects a gold prefix through t-1 and a replacement
    state at t, then generates the rest. The generated score excludes injected
    operator tokens, as in baseline evaluation.
    """
    interleaved = model.interleaved
    rows = input_prefix(record, interleaved)
    generated = []
    if forced is not None:
        t, value = forced
        injected = encode(record, interleaved=interleaved, reset_step=t, replacement=value)
        # The separator is part of the externally supplied prefix.
        end = next(i for i, row in enumerate(injected) if row[0] == TOKEN_IDS['|'] and row[1] == t)
        rows = injected[:end + 1]
        generated = [item[0] for item in rows if item[1] >= 1 and not item[4]]
        if interleaved:
            rows.append((TOKEN_IDS[record['program'][t]], t + 1, t + 1, 0, True, 0))
    current = 1 if forced is None else forced[0] + 1
    terminated = False
    budget = len(record['program']) * (len(record['input']) + 1) + 4
    with torch.inference_mode():
        for _ in range(max(0, budget - len(generated))):
            if len(rows) >= model.max_seq_len:
                break
            # collate consumes an unused final dummy label.
            x, _, _, keys, queries, cols, ops = collate([rows + [(0, 0, 0, 0, False, 0)]], device)
            token = int(model(x, keys, queries, cols, ops)[0, -1].argmax())
            generated.append(token)
            if token == EOS:
                terminated = True
                break
            if token == TOKEN_IDS['|']:
                rows.append((token, current, current + 1, rows[-1][3] + 1, False, 0))
                current += 1
                if interleaved and current <= len(record['program']):
                    rows.append((TOKEN_IDS[record['program'][current - 1]], current, current, 0, True, 0))
            else:
                # Local position within generated state, independent of predicted text.
                previous_col = rows[-1][3]
                rows.append((token, current, current, previous_col + 1, False, 0))
    return generated, terminated


def score_generated(record, generated, terminated):
    from data8014.formatting import VOCAB, decode
    from data8014.evaluate import score_output
    content = generated[:-1] if terminated else generated
    allowed = {i for i, token in enumerate(VOCAB) if token in tuple('abcd|#')}
    return score_output(record, decode(content), 'state', terminated=terminated,
                        invalid_token=any(token not in allowed for token in content))



def checked_data(path, train=False, split="train_narrow", expected_train_sha256=None):
    import json
    from pathlib import Path
    from data8014.runtime import sha256_file
    path = Path(path); manifest_path = path.parent / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    data_hash = sha256_file(path)
    if manifest.get('files', {}).get(path.name, {}).get('sha256') != data_hash:
        raise ValueError('dataset does not match manifest')
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not rows or len({r['id'] for r in rows}) != len(rows): raise ValueError('empty data or duplicate IDs')
    for row in rows:
        states = execute(row['input'], row['program'])
        if row['states'] != states or row['answer'] != states[-1]: raise ValueError('oracle disagreement')
        if train and split == 'train_narrow' and (row.get('split') != split or 'C' in row['program'][1:] or row['program'].count('C') > 1):
            raise ValueError('training data must be strictly Narrow')
        if train and split == 'train_broad' and (row.get('split') != split or 'RC' in row['program']):
            raise ValueError('training data must be Broad with no RC')
    if train and split == 'train_broad' and (not expected_train_sha256 or expected_train_sha256 != data_hash):
        raise ValueError('Broad requires the explicitly pinned training file SHA-256')
    return rows, data_hash, sha256_file(manifest_path)


def train_cli(args):
    import json, os, random, shutil, sys, time
    from pathlib import Path
    import numpy as np
    from data8014.formatting import VOCAB, segment_loss
    from data8014.runtime import atomic_checkpoint, atomic_json, provenance, run_lock, sha256_file, utc_now
    from data8014.train import validate_config, reconcile_metrics
    config = json.loads(Path(args.config).read_text(encoding='utf-8'))
    config['training']['seed'] = args.seed
    config['model']['position_encoding'] = 'segment_reset_2d'
    validate_config(config)
    cfg = config['training']; records, data_hash, manifest_hash = checked_data(args.data, train=True, split=args.training_split, expected_train_sha256=args.expected_train_sha256)
    dev = torch.device(args.device)
    if cfg['precision'] == 'bfloat16' and (dev.type != 'cuda' or not torch.cuda.is_bf16_supported()):
        raise ValueError('bfloat16 requires supported CUDA')
    if args.stop_after is not None and args.stop_after < 1: raise ValueError('invalid stop-after')
    output = Path(args.output)
    if not args.resume: output.mkdir(parents=True, exist_ok=False)
    elif not (output / 'last.pt').is_file(): raise ValueError('resume requires last.pt')
    torch.set_num_threads(cfg['threads']); random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    if dev.type == 'cuda': torch.cuda.manual_seed_all(args.seed)
    model = NarrowDecoder(config['model'], args.variant in ('markov', 'combined'), args.variant in ('interleaved', 'combined')).to(dev)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg['learning_rate'], weight_decay=cfg['weight_decay'])
    root = Path(__file__).resolve().parents[3]
    prov = provenance(root); own_hash = sha256_file(__file__)
    guard = {'config': config, 'variant': args.variant, 'training_split': args.training_split, 'expected_train_sha256': args.expected_train_sha256, 'data_sha256': data_hash,
             'manifest_sha256': manifest_hash, 'source_sha256': prov['source_sha256'],
             'narrow_sha256': own_hash, 'vocabulary': list(VOCAB), 'device_type': dev.type}
    with run_lock(output):
        step = epoch = offset = tokens = 0; elapsed_before = 0.
        if args.resume:
            saved = torch.load(output / 'last.pt', map_location=dev, weights_only=False)
            for key, value in guard.items():
                if saved.get(key) != value: raise ValueError('resume guard mismatch: ' + key)
            model.load_state_dict(saved['model']); optimizer.load_state_dict(saved['optimizer'])
            step, epoch, offset, tokens = (saved[k] for k in ('step','epoch','offset','tokens'))
            elapsed_before = saved['elapsed_seconds']; random.setstate(saved['python_rng']); np.random.set_state(saved['numpy_rng']); torch.set_rng_state(saved['torch_rng'].cpu())
            if dev.type == 'cuda': torch.cuda.set_rng_state_all([s.cpu() for s in saved['cuda_rng']])
            reconcile_metrics(output / 'metrics.jsonl', step)
        else:
            snapshot = output / 'source_snapshot'; snapshot.mkdir()
            for folder in ('src','scripts','configs'):
                shutil.copytree(root / folder, snapshot / folder, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            shutil.copy2(__file__, snapshot / 'narrow.py')
            for name in ('pyproject.toml', 'uv.lock'):
                if (root / name).is_file(): shutil.copy2(root / name, snapshot / name)
            atomic_json(output / 'run.json', {**prov, **guard, 'command': sys.argv, 'device': str(dev),
                'device_name': torch.cuda.get_device_name(dev) if dev.type == 'cuda' else 'CPU',
                'model_parameters': sum(p.numel() for p in model.parameters()), 'started_at': utc_now(),
                'source_snapshot_note': 'Includes dirty source; narrow.py hash is separately guarded.'})
        start = time.monotonic()
        def save():
            atomic_checkpoint(output / 'last.pt', {**guard, 'model':model.state_dict(), 'optimizer':optimizer.state_dict(),
                'step':step, 'epoch':epoch, 'offset':offset, 'tokens':tokens, 'elapsed_seconds':elapsed_before + time.monotonic() - start,
                'python_rng':random.getstate(), 'numpy_rng':np.random.get_state(), 'torch_rng':torch.get_rng_state(),
                'cuda_rng':torch.cuda.get_rng_state_all() if dev.type == 'cuda' else None})
        if not args.resume:
            save(); shutil.copy2(output / 'last.pt', output / 'initial.pt')
        cached = [encode(r, interleaved=model.interleaved) for r in records] if args.variant != 'doaugment' else None
        model.train()
        order = list(range(len(records))); random.Random(args.seed + epoch).shuffle(order)
        while step < cfg['max_steps']:
            if offset >= len(records):
                epoch += 1; offset = 0
                order = list(range(len(records))); random.Random(args.seed + epoch).shuffle(order)
            ids = order[offset:offset + cfg['batch_size']]
            sequences = [cached[i] if cached is not None else augment(records[i], random) for i in ids]
            x, y, regions, keys, queries, cols, ops = collate(sequences, dev)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast('cuda', dtype=torch.bfloat16, enabled=cfg['precision']=='bfloat16'):
                loss, answer, auxiliary = segment_loss(model(x, keys, queries, cols, ops), y, regions, cfg['auxiliary_weight'])
            if not torch.isfinite(loss): raise FloatingPointError('nonfinite loss')
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), cfg['gradient_clip'], error_if_nonfinite=True); optimizer.step()
            step += 1; offset += len(ids); tokens += sum(len(s) for s in sequences)
            if step % cfg['log_every'] == 0 or step == cfg['max_steps']:
                line = {'step':step, 'loss':float(loss.detach()), 'answer_loss':float(answer.detach()), 'auxiliary_loss':float(auxiliary.detach())}
                with (output / 'metrics.jsonl').open('a', encoding='utf-8') as h: h.write(json.dumps(line) + '\n'); h.flush(); os.fsync(h.fileno())
                print(json.dumps(line), flush=True)
            if step % cfg['checkpoint_every'] == 0: save()
            if args.stop_after is not None and step >= args.stop_after: break
        save(); atomic_json(output / 'status.json', {'status':'completed' if step == cfg['max_steps'] else 'paused', 'step':step, 'tokens':tokens, 'elapsed_seconds':elapsed_before + time.monotonic() - start})


def rollout_batch(model, jobs, device):
    """Greedy full-prefix decode; jobs are (record, optional (step, state))."""
    active = []
    for index, (record, forced) in enumerate(jobs):
        rows = input_prefix(record, model.interleaved)
        generated = []
        if forced is not None:
            t, replacement = forced
            injected = encode(record, interleaved=model.interleaved, reset_step=t, replacement=replacement)
            end = next(i for i, row in enumerate(injected) if row[0] == TOKEN_IDS['|'] and row[1] == t)
            rows = injected[:end + 1]
            generated = [item[0] for item in rows if item[1] >= 1 and not item[4]]
            if model.interleaved:
                rows.append((TOKEN_IDS[record['program'][t]], t + 1, t + 1, 0, True, 0))
        active.append({'index':index, 'record':record, 'rows':rows, 'generated':generated,
                       'current':1 if forced is None else forced[0]+1,
                       'budget':len(record['program'])*(len(record['input'])+1)+4})
    results = [None] * len(jobs)
    with torch.inference_mode():
        while active:
            candidates=[]
            for job in active:
                if len(job['rows']) >= model.max_seq_len or len(job['generated']) >= job['budget']:
                    results[job['index']] = (job['generated'], False)
                else:
                    candidates.append(job)
            if not candidates: break
            tensors = collate([job['rows'] + [(0,0,0,0,False,0)] for job in candidates], device)
            x, _, _, keys, queries, cols, ops = tensors
            logits = model(x, keys, queries, cols, ops)
            lengths = torch.tensor([len(job['rows'])-1 for job in candidates], device=device)
            predicted = logits[torch.arange(len(candidates),device=device), lengths].argmax(-1).tolist()
            active=[]
            for job, token in zip(candidates, predicted):
                job['generated'].append(token)
                if token == EOS:
                    results[job['index']] = (job['generated'], True); continue
                t=job['current']; rows=job['rows']; record=job['record']
                if token == TOKEN_IDS['|']:
                    rows.append((token,t,t+1,rows[-1][3]+1,False,0)); job['current']+=1
                    if model.interleaved and job['current'] <= len(record['program']):
                        step=job['current']; rows.append((TOKEN_IDS[record['program'][step-1]],step,step,0,True,0))
                else:
                    rows.append((token,t,t,rows[-1][3]+1,False,0))
                active.append(job)
    return results


def intervention_panel(records, per_stratum=2):
    """Fixed hash sample per program × input length × C-activity stratum.

    A row is sampled uniformly without replacement within its stratum. Original
    evaluation weight is multiplied by population size / selected size.
    """
    import hashlib
    from collections import defaultdict
    groups=defaultdict(list)
    for row in records:
        if len(row['program']) >= 2:
            groups[(row['program'],len(row['input']),str(row.get('stratum')))].append(row)
    selected=[]
    for group, rows in sorted(groups.items()):
        ordered=sorted(rows,key=lambda r:hashlib.sha256(('panel-v1:'+str(r['id'])).encode()).digest())
        chosen=ordered[:per_stratum]
        for row in chosen:
            selected.append((row,len(rows),len(chosen)))
    return selected


def evaluation_cli(args):
    import hashlib, json, random, sys
    from pathlib import Path
    from data8014.evaluate import summarize
    from data8014.runtime import atomic_json, provenance, sha256_file, utc_now
    checkpoint = torch.load(args.checkpoint, map_location='cpu', weights_only=False)
    root = Path(__file__).resolve().parents[3]; own_hash = sha256_file(__file__)
    source = provenance(root)
    if args.archived_baseline:
        if checkpoint.get('condition') != 'state' or checkpoint.get('step') != 30000 or checkpoint['config']['model'].get('position_encoding') != 'segment_reset_2d':
            raise ValueError('archived baseline must be a completed 2D State checkpoint')
        variant='baseline'; training_manifest=checkpoint['data_manifest_sha256']
    else:
        if checkpoint['narrow_sha256'] != own_hash or checkpoint['source_sha256'] != source['source_sha256']:
            raise ValueError('evaluation source does not match training source')
        variant=checkpoint['variant']; training_manifest=checkpoint['manifest_sha256']
    records, data_hash, manifest_hash = checked_data(args.data)
    if training_manifest != manifest_hash: raise ValueError('evaluation manifest differs from training')
    config = checkpoint['config']; torch.set_num_threads(config['training']['threads'])
    model = NarrowDecoder(config['model'], variant in ('markov','combined'), variant in ('interleaved','combined')).to(args.device)
    model.load_state_dict(checkpoint['model'], strict=True); model.eval()
    out = Path(args.output); out.mkdir(parents=True, exist_ok=False)
    started = utc_now(); predictions=[]; interventions=[]
    if args.natural_predictions:
        pred_path=Path(args.natural_predictions)
        receipt_path=Path(args.natural_receipt) if args.natural_receipt else pred_path.parent/'metrics.json'
        previous=json.loads(receipt_path.read_text(encoding='utf-8'))
        entries=list(previous.get('evaluations',{}).values()) if 'evaluations' in previous else [previous]
        if previous.get('checkpoint_sha256') != sha256_file(args.checkpoint) or not any(entry.get('data_sha256') == data_hash and entry.get('predictions_sha256') == sha256_file(pred_path) for entry in entries):
            raise ValueError('archived receipt lacks matching checkpoint/data/output hashes')
        predictions=[json.loads(line) for line in pred_path.read_text(encoding='utf-8').splitlines() if line.strip()]
        if len(predictions)!=len(records) or any(any(p.get(k)!=r.get(k) for k in ('id','input','program','answer','weight')) for p,r in zip(predictions,records)):
            raise ValueError('archived predictions do not match the panel')
    else:
        for start in range(0,len(records),args.batch_size):
            batch=records[start:start+args.batch_size]
            results=rollout_batch(model,[(row,None) for row in batch],args.device)
            for row,(generated,terminated) in zip(batch,results):
                predictions.append({**row, 'condition':'state', 'generated_token_ids':generated, **score_generated(row,generated,terminated)})
            if start//args.batch_size%10==0: print(json.dumps({'natural_evaluated':min(start+len(batch),len(records)),'total':len(records)}),flush=True)
    selected=intervention_panel(records, args.per_stratum)
    jobs=[]; descriptors=[]
    for row, population, sampled in selected:
        seed=int(hashlib.sha256(('intervention-v1:'+str(row['id'])).encode()).hexdigest(),16); rng=random.Random(seed)
        t=1+seed%(len(row['program'])-1); replacement=None
        for _ in range(256):
            candidate=''.join(rng.choice('abcd') for _ in row['input'])
            if execute(candidate,row['program'][t:])[-1]!=row['answer']:
                replacement=candidate; break
        item={'id':row['id'], 'program':row['program'], 'input':row['input'], 'stratum':row.get('stratum'),
              'weight':row['weight']*population/sampled, 'original_weight':row['weight'],
              'stratum_population':population, 'stratum_sampled':sampled, 'forced_step':t}
        if replacement is None:
            interventions.append({**item, 'eligible':False, 'reason':'no distinguishable state found in 256 deterministic draws'})
        else:
            jobs.append((row,(t,replacement))); descriptors.append(item)
    for start in range(0,len(jobs),args.batch_size):
        selected_jobs=jobs[start:start+args.batch_size]
        results=rollout_batch(model,selected_jobs,args.device)
        for item,(row,(t,replacement)),(generated,terminated) in zip(descriptors[start:start+args.batch_size],selected_jobs,results):
            score=score_generated(row,generated,terminated); expected=execute(replacement,row['program'][t:]); answer=score['predicted_answer']; original=row['answer']; alternative=expected[-1]
            if answer==alternative: category='y_prime'
            elif answer==original: category='y'
            elif answer is not None and len(answer)==len(original) and all(c in (a,b) for c,a,b in zip(answer,original,alternative)): category='mixed'
            else: category='other'
            parts=score['output'].split('|'); next_state=parts[t] if len(parts)>t else None
            interventions.append({**item,'eligible':True,'forced_state':replacement,'original_answer':original,
                'alternative_answer':alternative, 'expected_next':expected[0], 'generated_next':next_state,
                'generated_token_ids':generated, 'predicted_answer':answer, 'output':score['output'],
                'format_valid':score['format_valid'], 'terminated':terminated,'category':category,
                'follow':category=='y_prime','next_follow':next_state==expected[0],
                'matches_y_positions':sum(c==a for c,a in zip(answer or '',original)),
                'matches_y_prime_positions':sum(c==a for c,a in zip(answer or '',alternative))})
    for name, rows in (('predictions.jsonl', predictions), ('interventions.jsonl', interventions)):
        with (out/name).open('x',encoding='utf-8',newline='\n') as h:
            for row in rows: h.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
    eligible=[r for r in interventions if r['eligible']]; total=sum(r['weight'] for r in eligible)
    summary={'started_at':started,'completed_at':utc_now(),'command':sys.argv,'checkpoint_sha256':sha256_file(args.checkpoint),
        'data_sha256':data_hash,'manifest_sha256':manifest_hash,'evaluation_source_sha256':source['source_sha256'], 'narrow_sha256':own_hash,
        'training_source_sha256':checkpoint.get('source_sha256'),'training_data_sha256':checkpoint.get('data_sha256'),
        'training_variant':variant,'archived_baseline':args.archived_baseline,'reused_natural_predictions_sha256':sha256_file(args.natural_predictions) if args.natural_predictions else None,
        'natural_receipt_sha256':sha256_file(args.natural_receipt) if args.natural_receipt else None,
        'seed':config['training']['seed'],'step':checkpoint['step'],'device':args.device,'batch_size':args.batch_size,'torch':torch.__version__,
        'generation':'greedy full-prefix batched float32; target length plus 4', 'metrics':summarize(predictions),
        'intervention':{'definition':'hash-selected uniform sample within program × length × stratum; deterministic t and replacement; y differs from y-prime',
            'per_stratum':args.per_stratum,'attempted':len(interventions),'eligible':len(eligible),'excluded':len(interventions)-len(eligible),'eligible_weight':total,
            'counts':{category:sum(r['category']==category for r in eligible) for category in ('y_prime','y','mixed','other')},
            'weighted_fractions':{category:sum(r['weight'] for r in eligible if r['category']==category)/total if total else None for category in ('y_prime','y','mixed','other')},
            'next_follow_fraction':sum(r['weight']*r['next_follow'] for r in eligible)/total if total else None},
        'outputs_sha256':{name:sha256_file(out/name) for name in ('predictions.jsonl','interventions.jsonl')}}
    atomic_json(out/'metrics.json',summary)
    print(json.dumps({'status':'completed','rows':len(predictions),'intervention_eligible':len(eligible)}),flush=True)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    train = sub.add_parser('train')
    for name in ('config','data','output','variant','seed'): train.add_argument('--'+name, required=True, type=int if name=='seed' else str, choices=('baseline','markov','interleaved','combined','doaugment') if name=='variant' else None)
    train.add_argument('--training-split',choices=('train_narrow','train_broad'),default='train_narrow'); train.add_argument('--expected-train-sha256')
    train.add_argument('--device',default='cpu'); train.add_argument('--resume',action='store_true'); train.add_argument('--stop-after',type=int)
    evaluation = sub.add_parser('evaluate')
    for name in ('checkpoint','data','output'): evaluation.add_argument('--'+name, required=True)
    evaluation.add_argument('--device',default='cpu'); evaluation.add_argument('--batch-size',type=int,default=64)
    evaluation.add_argument('--per-stratum',type=int,default=2); evaluation.add_argument('--archived-baseline',action='store_true')
    evaluation.add_argument('--natural-predictions'); evaluation.add_argument('--natural-receipt')
    args = parser.parse_args()
    if args.command == 'evaluate' and (args.batch_size < 1 or args.per_stratum < 1): parser.error('batch size and per-stratum must be positive')
    if args.command == 'train': train_cli(args)
    else: evaluation_cli(args)


if __name__ == '__main__': main()
