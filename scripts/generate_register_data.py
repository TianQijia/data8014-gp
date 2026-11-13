#!/usr/bin/env python3
"""Generate a new isolated register corpus; never replace an existing directory."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from data8014.register_data import generate

def main():
    p = argparse.ArgumentParser(); p.add_argument('--config', required=True); p.add_argument('--output', required=True)
    args = p.parse_args()
    result = generate(json.loads(Path(args.config).read_text(encoding='utf-8')), args.output)
    print(json.dumps({'output': args.output, 'counts': {k: v['count'] for k,v in result['files'].items()}}, sort_keys=True))
if __name__ == '__main__': main()
