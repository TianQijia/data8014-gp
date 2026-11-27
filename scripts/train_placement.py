"""Train a one-state policy with the standard guarded trainer and save step zero."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import torch
from data8014 import train

original_save = train.atomic_checkpoint
save_times = []


def save_with_initial(path, value):
    start = time.perf_counter()
    original_save(path, value)
    if value["step"] == 0:
        initial = Path(path).with_name("initial.pt")
        if initial.exists():
            raise FileExistsError(initial)
        shutil.copyfile(path, initial)
    save_times.append(time.perf_counter() - start)


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--output")
    wrapper_args, _ = parser.parse_known_args()
    train.atomic_checkpoint = save_with_initial
    start = time.perf_counter()
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    result = train.main()
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    output = Path(wrapper_args.output) if wrapper_args.output else None
    if output is not None and output.exists():
        measurement = {"wrapper_interval_seconds_after_imports": time.perf_counter() - start,
                       "checkpoint_save_interval_seconds": sum(save_times), "checkpoint_save_calls": len(save_times),
                       "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None,
                       "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved() if torch.cuda.is_available() else None,
                       "scope": "this process, current CUDA device; synchronize at end; includes initialization, training, checkpoint I/O",
                       "device_sampled_usage": "not measured", "cpu_rss": "not measured",
                       "separate_initialization_and_noncheckpoint_io_seconds": "not measured", "warmup": "CUDA graph capture if recorded by trainer",
                       "return_code": result}
        (output / f"wrapper_measurement-{uuid.uuid4().hex}.json").write_text(json.dumps(measurement, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    raise SystemExit(main())
