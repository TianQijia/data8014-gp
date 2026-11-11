"""Generate or independently recompute and verify the grid-machine data."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.grid_data import generate_dataset, verify_dataset

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--config", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--verify", action="store_true")
args = parser.parse_args()
config = json.loads(args.config.read_text(encoding="utf-8"))
manifest = verify_dataset(args.output, config) if args.verify else generate_dataset(config, args.output, command=sys.argv)
print(json.dumps({"status": "verified" if args.verify else "complete", "files": manifest["files"]}, indent=2))
