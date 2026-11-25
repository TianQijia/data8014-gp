import importlib.util
from pathlib import Path
import torch
from data8014.formatting import collate as original_collate
from data8014.model import Decoder
from data8014.task import execute

spec = importlib.util.spec_from_file_location('narrow', Path(__file__).parents[1] / 'results/mechanistic_study/code/narrow.py')
narrow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(narrow)


def record(program='RTC'):
    value = 'abcdabcd'
    states = execute(value, program)
    return {'input': value, 'program': program, 'states': states, 'answer': states[-1]}


def test_baseline_token_and_logits_parity():
    r = record()
    x, y, region, keys, queries, columns, ops = narrow.collate([narrow.encode(r)])
    expected = original_collate([r], 'state')
    assert all(torch.equal(a, b) for a, b in zip((x, y, region), expected[:3]))
    cfg = {'width': 32, 'heads': 4, 'layers': 2, 'max_seq_len': 128, 'dropout': 0., 'position_encoding': 'segment_reset_2d'}
    torch.manual_seed(1); old = Decoder(cfg)
    torch.manual_seed(1); new = narrow.NarrowDecoder(cfg)
    assert torch.allclose(old(x), new(x, keys, queries, columns, ops), atol=1e-6)


def test_markov_mask_and_counterfactual_alignment():
    row = narrow.encode(record(), reset_step=1, replacement='bbbbbbbb')
    x, y, regions, keys, queries, columns, ops = narrow.collate([row])
    mask = narrow.attention_mask(keys, queries, ops, True, False)[0, 0]
    for query in range(x.shape[1]):
        for key in range(query + 1):
            if queries[0, query] >= 2 and keys[0, key] == 0 and not ops[0, key]:
                assert not mask[query, key]
    assert all(item[5] == 0 for item in row if item[1] == 1)
    assert ''.join('abcd'[item[0] - 7] for item in row if item[1] == 2 and 7 <= item[0] <= 10) == execute('bbbbbbbb', 'T')[0]


def test_interleaved_operators_are_not_supervised():
    row = narrow.encode(record(), interleaved=True)
    assert all(item[5] == 0 for item in row if item[4])
    x, y, regions, keys, queries, columns, ops = narrow.collate([row])
    mask = narrow.attention_mask(keys, queries, ops, True, True)[0, 0]
    for q in range(x.shape[1]):
        for k in range(q + 1):
            if queries[0, q] >= 1 and ops[0, k] and keys[0, k] != queries[0, q]:
                assert not mask[q, k]


def test_batched_rollout_matches_serial_for_normal_and_malformed_prefixes():
    torch.set_num_threads(1)
    cfg = {'width':16,'heads':2,'layers':1,'max_seq_len':64,'dropout':0.}
    records = [record('RC'), record('RTC'), record('CRTC')]
    jobs = [(records[0], None), (records[1], (1, 'bbbbbbbb')), (records[2], (2, 'abababab'))]
    for interleaved in (False, True):
        torch.manual_seed(9); model = narrow.NarrowDecoder(cfg, markov=True, interleaved=interleaved).eval()
        assert narrow.rollout_batch(model, jobs, 'cpu') == [narrow.rollout(model, r, 'cpu', forced=f) for r, f in jobs]
        class Malformed(torch.nn.Module):
            max_seq_len = 64
            def __init__(self, inline):
                super().__init__(); self.interleaved = inline
            def forward(self, x, *args):
                logits = torch.zeros((*x.shape, 14)); logits[:,:,5] = 1
                return logits
        bad = Malformed(interleaved)
        assert narrow.rollout_batch(bad, jobs, 'cpu') == [narrow.rollout(bad, r, 'cpu', forced=f) for r, f in jobs]


def test_separator_readout_uses_next_step_and_masks_old_states():
    from data8014.formatting import TARGET, TOKEN_IDS
    for inline in (False, True):
        row = narrow.encode(record('CRTC'), interleaved=inline)
        x, _, _, keys, queries, _, ops = narrow.collate([row])
        mask = narrow.attention_mask(keys, queries, ops, True, inline)[0, 0]
        for q, token in enumerate(x[0]):
            if int(token) not in (TARGET, TOKEN_IDS['|']):
                continue
            step=int(queries[0,q]); assert step>=1
            # Separator's own representation predicts the next operation/state.
            assert mask[q,q]
            for k in range(q+1):
                kstep=int(keys[0,k]); instruction=bool(ops[0,k])
                if inline:
                    expected=(step-1<=kstep<=step) and (not instruction or kstep==step)
                else:
                    expected=(step-1<=kstep<=step) or instruction
                assert bool(mask[q,k])==expected
