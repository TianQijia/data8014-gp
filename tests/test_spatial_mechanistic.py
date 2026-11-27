"""Checks for experiment-specific RoPE, tags, and data matching."""
import importlib.util
import json
from pathlib import Path
import random
import torch

PATH = Path(__file__).resolve().parents[1] / 'results/mechanistic_study/code/spatial.py'
spec = importlib.util.spec_from_file_location('spatial_study', PATH)
sp = importlib.util.module_from_spec(spec); spec.loader.exec_module(sp)


def sample(program='RC'):
    value='abcdabcd'; states=sp.execute(value,program)
    return dict(id='a',sample_id='a',input=value,program=program,states=states,answer=states[-1],
                length=8,program_length=len(program),weight=1.,split='train_broad',stratum='answer_relevant')


def test_tagged_regions_and_filler_alignment():
    row=sample(); x,y,regions,_=sp.encode(row,'state',True)
    fx,fy,fregions,_=sp.encode(row,'filler',True)
    assert len(x)==len(fx)==len(y)==len(fy)==len(regions)
    assert regions==fregions and regions.count(1)==17 and regions.count(2)==17
    prompt_len=1+16+1+2+1
    assert x[:prompt_len]==fx[:prompt_len]
    assert fy[prompt_len-1:prompt_len+15:2]==[len(sp.VOCAB)+i for i in range(8)]
    assert all(t==sp.TOKEN_IDS['#'] for t in fy[prompt_len:prompt_len+16:2])


def test_tags_do_not_change_character_validity():
    ids=sp.encode_chars('abcdabcd',True); ids[0]=len(sp.VOCAB)+3
    chars,valid,tags=sp.parse_segment(ids,8,True)
    assert chars=='abcdabcd' and valid and not tags


def test_causal_rope_and_batch_width_independence():
    torch.manual_seed(9)
    model=sp.RopeDecoder(dict(width=16,heads=2,layers=2,max_seq_len=64,dropout=0.,rope_base=10000.),False).eval()
    x=torch.tensor([[1,7,8,9,10,3,11,4]])
    with torch.no_grad():
        short=model(x); long=model(torch.cat([x,torch.tensor([[7,8,9]])],dim=1))
    torch.testing.assert_close(short,long[:,:x.shape[1]],atol=1e-6,rtol=1e-5)
    assert not any('relative_bias' in k for k in model.state_dict())


def test_cache_and_training_order_match_reference():
    rows=[sample('R'),sample('TR'),sample('C')]
    encoded=[sp.encode(r,'state',True) for r in rows]
    order=list(range(len(rows))); random.Random(102).shuffle(order)
    cache=sp.TokenBatchCache(encoded,device='cpu')
    x,y,z,n=cache.batch(order)
    for i,j in enumerate(order):
        a,b,c,_=encoded[j]
        assert x[i,:len(a)].tolist()==a and y[i,:len(b)].tolist()==b and z[i,:len(c)].tolist()==c
    assert n==sum(encoded[j][3] for j in order)
