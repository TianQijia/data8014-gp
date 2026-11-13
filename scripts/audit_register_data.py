#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from data8014.register_data import audit

def main():
    p = argparse.ArgumentParser(); p.add_argument('directory'); p.add_argument('--rebuild', action='store_true'); p.add_argument('--allow-source-mismatch', action='store_true'); args = p.parse_args()
    print(json.dumps(audit(args.directory, rebuild=args.rebuild, allow_source_mismatch=args.allow_source_mismatch), sort_keys=True))
if __name__ == '__main__': main()
