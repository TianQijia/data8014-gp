"""Freeze the k=1 panel or evaluate an existing trusted State 2D checkpoint."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data8014.state_interventions import main


if __name__ == "__main__":
    main()
