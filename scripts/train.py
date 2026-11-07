"""Run with an installed package, or directly from the repository root."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.train import main

if __name__ == "__main__":
    raise SystemExit(main())
