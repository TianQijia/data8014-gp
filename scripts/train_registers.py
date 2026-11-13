#!/usr/bin/env python3
"""Train a register decoder."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import json
from data8014.register_train import train

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True); p.add_argument('--dataset', required=True); p.add_argument('--run-dir', required=True)
    p.add_argument('--condition', choices=('direct','state','filler'), required=True); p.add_argument('--device', default='auto')
    p.add_argument('--resume', action='store_true')
    p.add_argument('--seed', type=int, help='Override the configuration seed in memory')
    a = p.parse_args()
    with open(a.config, encoding='utf-8') as f: config = json.load(f)
    if a.seed is not None: config['seed'] = a.seed
    train(config, a.dataset, a.run_dir, a.condition, a.device, a.resume)
if __name__ == '__main__': main()
