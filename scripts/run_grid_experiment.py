"""Run the frozen grid smoke or exploratory pilot sequentially."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.grid_experiment import main

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--intervention":
        from data8014.grid_interventions import main as intervention_main
        sys.argv.pop(1)
        intervention_main()
    else:
        raise SystemExit(main())
