"""Read-only watcher for terminal jobs and verified local inventories."""
import json
import subprocess
import sys
import time
from pathlib import Path

script=Path('results/core_three_questions/code/collect_training.py')
base=Path('results/core_three_questions/artifacts/collected/research10')
groups=['data8014-core-natural-01-20261127','data8014-core-natural-02-20261127']
errors={g:0 for g in groups}
while groups:
    for group in groups[:]:
        cmd=[sys.executable,str(script),'--host','research10','--root','/var/tmp','--group',group]
        try:
            result=subprocess.run(cmd+['--status-only'],capture_output=True,text=True,check=True,timeout=90)
            status=json.loads(result.stdout.splitlines()[0]);completed=status['counts'].get('completed',0)
            verified=len(list((base/group/'verification').glob('*.json')))
            if completed>verified:
                subprocess.run(cmd,check=True,timeout=900)
            done=sum(status['counts'].get(s,0) for s in ['running','queued'])==0
            if done:
                print('TERMINAL',group,status['counts'],status['issues'],flush=True);groups.remove(group)
            errors[group]=0
        except Exception as exc:
            errors[group]+=1;print('COLLECTION_ERROR',group,errors[group],str(exc),flush=True)
            if errors[group]>=3:groups.remove(group)
    if groups:time.sleep(45)
