"""Compare actual initial checkpoint tensors for one paired seed."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import torch

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY=ROOT/'runs/register-position-ablation/20261113'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,choices=(42,43,44),required=True);p.add_argument('--output',required=True);a=p.parse_args()
    protocol_path=STUDY/'frozen-protocol.json'; protocol=json.loads(protocol_path.read_text(encoding='utf-8'))
    if sha(protocol_path)!='96106c5db32f51468b85779d7fc560a86057ff502bddf3df62993228d0f2e364':raise ValueError('protocol hash mismatch')
    new=ROOT/protocol['absolute_run_template'].format(seed=a.seed)/'initial.pt'
    baseline=next(x for x in protocol['baseline_2d'] if x['seed']==a.seed);old=ROOT/baseline['run_dir']/'initial.pt'
    if sha(old)!=baseline['initial_checkpoint_sha256']:raise ValueError('2D checkpoint mismatch')
    abs_cp=torch.load(new,map_location='cpu',weights_only=False);two_cp=torch.load(old,map_location='cpu',weights_only=False)
    for cp,position in ((abs_cp,'learned_absolute'),(two_cp,'segment_reset_2d')):
        b=cp['binding']
        if cp['step']!=0 or b['condition']!='state' or b['config']['seed']!=a.seed or b['config']['model']['position_encoding']!=position or b['source_sha256']!=protocol['source']['source_sha256'] or b['manifest_sha256']!=protocol['dataset']['manifest_sha256']:raise ValueError('initial checkpoint binding mismatch')
    left,right=abs_cp['model'],two_cp['model']; shared=set(left)&set(right)
    missing=set(left)-set(right);extra=set(right)-set(left)
    if missing or extra!={'segment_positions.weight'} or len(shared)!=53:raise ValueError('unexpected model tensor structure')
    mismatches=sorted(k for k in shared if not torch.equal(left[k],right[k]))
    historic=None
    if a.seed==42:
        path=ROOT/protocol['calibration_replication']['historical_run']/'initial.pt'
        if sha(path)!=protocol['calibration_replication']['initial_sha256']:raise ValueError('historical calibration hash mismatch')
        cp=torch.load(path,map_location='cpu',weights_only=False);oldmodel=cp['model']
        historic={'initial_checkpoint_sha256':sha(path),'same_tensor_keys':set(left)==set(oldmodel),
                  'all_model_tensors_equal':set(left)==set(oldmodel) and all(torch.equal(left[k],oldmodel[k]) for k in left)}
    result={'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'seed':a.seed,
            'protocol_sha256':sha(protocol_path),'algorithm_sha256':sha(Path(__file__)),
            'absolute_initial_sha256':sha(new),'baseline_2d_initial_sha256':sha(old),'shared_tensor_count':len(shared),
            'shared_tensors_bitwise_equal':not mismatches,'mismatched_tensor_names':mismatches,
            'absolute_parameter_count':sum(v.numel() for v in left.values()),'baseline_2d_parameter_count':sum(v.numel() for v in right.values()),
            'extra_2d_tensors':sorted(extra),'historical_calibration':historic}
    dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x',encoding='utf-8',newline='\n') as f:json.dump(result,f,indent=2);f.write('\n')
    print(f"Seed {a.seed}: {len(shared)} shared tensors, bitwise equal={not mismatches}; parameters {result['absolute_parameter_count']}/{result['baseline_2d_parameter_count']}")
    if mismatches:raise SystemExit(1)


if __name__=='__main__':main()
