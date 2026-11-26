"""Validate frozen Core checkpoint source before invoking an evaluation command."""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path
import torch


def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checkpoint',required=True);p.add_argument('--source-root',required=True);p.add_argument('--model-code',required=True);p.add_argument('--evaluation-root',required=True);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
 if not a.command:raise ValueError('expected command after --')
 ck=torch.load(a.checkpoint,map_location='cpu',weights_only=False);expected=ck['source_sha256']
 if not isinstance(expected,dict) or not expected:raise ValueError('requires Core checkpoint with per-file frozen source')
 root=Path(a.source_root).resolve()
 for rel,digest in expected.items():
  path=(root/rel).resolve()
  if not path.is_relative_to(root) or not path.is_file() or sha(path)!=digest:raise ValueError('source mismatch: '+rel)
 model_key='results/core_three_questions/code/model_training.py'
 if model_key not in expected or sha(a.model_code)!=expected[model_key]:raise ValueError('specified model code mismatch')
 eval_root=Path(a.evaluation_root).resolve()
 for rel,digest in expected.items():
  if rel.startswith('src/'):
   path=(eval_root/rel).resolve()
   if not path.is_relative_to(eval_root) or not path.is_file() or sha(path)!=digest:raise ValueError('evaluation runtime source mismatch: '+rel)
 command=a.command[1:] if a.command[0]=='--' else a.command
 subprocess.run(command,check=True)

if __name__=='__main__':main()
