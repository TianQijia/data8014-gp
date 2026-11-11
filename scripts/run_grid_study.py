"""Run the qualified, common-milestone grid study."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.grid_study import main

if __name__ == "__main__":
    raise SystemExit(main())
