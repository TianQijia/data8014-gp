"""Exercise sibling helper discovery up to a deliberate dataset-hash rejection."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/data8014/register_task.py').is_file())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        d = Path(tmp); dataset = d/'data'; dataset.mkdir(); (dataset/'manifest.json').write_text('{}')
        config = d/'config.json'; config.write_text('{}')
        protocol = d/'protocol.json'; protocol.write_text(json.dumps({'config':{'path':str(config),'sha256':sha(config)},'data':{'manifest_sha256':'deliberately-wrong'}}))
        census = d/'census.json'; census.write_text(json.dumps({'evidence':{'protocol_sha256':sha(protocol),'oracle_sha256':sha(ROOT/'src/data8014/register_task.py'),
            'algorithm_sha256':sha(HERE/'pretest_semantic_exposure.py'),'dataset_manifest_sha256':'deliberately-wrong'}}))
        plan = d/'plan.json'; plan.write_text(json.dumps({'original_protocol':{'sha256':sha(protocol)},'exposure_census':{'sha256':sha(census)}}))
        manifest = d/'manifest.json'; manifest.write_text(json.dumps({'dataset':str(dataset)}))
        analysis = d/'analysis.json'; analysis.write_text(json.dumps({'analysis_manifest_sha256':sha(manifest),'analyzer_sha256':sha(HERE/'analyze_registers.py')}))
        cmd=[sys.executable,str(HERE/'analyze_unexposed.py'),'--manifest',str(manifest),'--verified-analysis',str(analysis),
             '--census',str(census),'--plan',str(plan),'--protocol',str(protocol),'--output',str(d/'out.json')]
        result=subprocess.run(cmd,capture_output=True,text=True)
        assert result.returncode != 0 and 'dataset manifest mismatch' in result.stderr, result.stderr
        print('Sibling frozen helpers verified; deliberate dataset mismatch rejected')


if __name__ == '__main__': main()
