#!/usr/bin/env python3
"""Evaluate a register decoder autoregressively."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.register_evaluate import evaluate, SPLITS

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-dir', required=True); p.add_argument('--dataset', required=True); p.add_argument('--output', required=True)
    p.add_argument('--split', choices=SPLITS, required=True); p.add_argument('--allow-heldout', action='store_true')
    p.add_argument('--max-examples', type=int); p.add_argument('--batch-size', type=int, default=32); p.add_argument('--device', default='auto')
    a = p.parse_args()
    evaluate(a.run_dir, a.dataset, a.output, a.split, allow_heldout=a.allow_heldout, max_examples=a.max_examples, batch_size=a.batch_size, device=a.device)
if __name__ == '__main__': main()
