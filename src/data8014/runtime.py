"""Atomic artifacts, exclusive run ownership and reproducibility metadata."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import torch


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _replace_with_retry(source, destination):
    """Retry transient Windows access, sharing and lock violations only."""
    delays = (0.01, 0.025, 0.05, 0.1, 0.2)
    for attempt in range(len(delays) + 1):
        try:
            os.replace(source, destination)
            return
        except OSError as error:
            if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == len(delays):
                raise
            time.sleep(delays[attempt])


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    _replace_with_retry(temporary, path)


def atomic_checkpoint(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as handle:
        torch.save(value, handle)
        handle.flush()
        os.fsync(handle.fileno())
    _replace_with_retry(temporary, path)


@contextmanager
def run_lock(directory):
    """OS releases the advisory lock even after SIGKILL or process failure."""
    with (Path(directory) / ".run.lock").open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            if not handle.read(1):
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("Another process owns this run directory") from exc
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def provenance(root):
    root = Path(root)
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
        return result.stdout.strip() if result.returncode == 0 else None
    sources = {}
    for folder in ("src", "scripts", "configs"):
        for path in sorted((root / folder).rglob("*")):
            if path.is_file() and path.suffix in (".py", ".json", ".sh"):
                sources[path.relative_to(root).as_posix()] = sha256_file(path)
    for name in ("pyproject.toml", "uv.lock"):
        if (root / name).is_file():
            sources[name] = sha256_file(root / name)
    source_hash = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()
    return {"created_at": utc_now(), "command": sys.argv, "python": sys.version,
            "platform": platform.platform(), "git_revision": git("rev-parse", "HEAD"),
            "git_status": git("status", "--porcelain"), "source_sha256": source_hash,
            "source_files": sources, "packages": {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()},
            "torch": torch.__version__, "cuda": torch.version.cuda}
