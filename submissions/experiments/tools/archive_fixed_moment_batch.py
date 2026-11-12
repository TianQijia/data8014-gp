"""Create and verify a private, complete archive of a finished batch.

Run on Linux only after independently verifying this script's SHA. Checkpoints
and predictions remain private. Partial output is retained on any failure.
"""
import argparse
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tarfile


ARMS = ("narrow", "-8", "-6", "-4", "-2", "0", "2", "4")
JOBS = {f"{arm}__{seed}" for arm in ARMS for seed in (102, 103, 104)}


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def bounded(root, relative):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("unsafe relative path")
    path = root / relative
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("input outside root or not a file")
    return path


def source_fingerprint(code):
    sources = {}
    for folder in ("src", "scripts", "configs"):
        for path in sorted((code / folder).rglob("*")):
            if path.is_file() and path.suffix in (".py", ".json", ".sh"):
                sources[path.relative_to(code).as_posix()] = sha(path)
    for name in ("pyproject.toml", "uv.lock"):
        if (code / name).is_file():
            sources[name] = sha(code / name)
    return hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()


def metadata(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, stat.S_IMODE(info.st_mode))


def scan(root, venv_target):
    """Enumerate every regular file, rejecting all but the exact venv link."""
    venv = root / "venv"
    if venv_target is None:
        if venv.exists() or venv.is_symlink():
            raise ValueError("unexpected venv entry")
    elif not venv.is_symlink() or venv.resolve(strict=True) != venv_target or not venv_target.is_dir():
        raise ValueError("venv link identity differs")
    files = {}
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        for name in dirs + names:
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            info = path.lstat()
            if relative == "venv":
                if not stat.S_ISLNK(info.st_mode):
                    raise ValueError("venv must be a symlink")
                if name in dirs:
                    dirs.remove(name)
                continue
            if stat.S_ISLNK(info.st_mode) or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
                raise ValueError("unexpected link or special file: " + relative)
            if stat.S_ISREG(info.st_mode):
                if relative == "archive-index.json":
                    raise ValueError("reserved archive member exists")
                files[relative] = metadata(info)
    return files


def open_checked(root, relative, expected):
    path = root / relative
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    handle = os.fdopen(fd, "rb")
    if metadata(os.fstat(handle.fileno())) != expected or metadata(path.lstat()) != expected:
        handle.close()
        raise ValueError("file changed: " + relative)
    return handle


def hash_checked(root, relative, expected):
    with open_checked(root, relative, expected) as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if metadata(os.fstat(handle.fileno())) != expected or metadata((root / relative).lstat()) != expected:
            raise ValueError("file changed during read: " + relative)
        return digest


def validate_plan(root, pin, inventory):
    plan_path = root / "control/plan.json"
    if sha(plan_path) != pin:
        raise ValueError("plan hash differs")
    plan = json.loads(plan_path.read_bytes())
    if plan.get("schema") != "fixed-moment-batch-plan-v1" or set(plan.get("jobs", [])) != JOBS or len(plan["jobs"]) != 24:
        raise ValueError("plan does not contain the complete 24 jobs")
    if not isinstance(plan.get("files"), dict) or len(plan["files"]) != 105:
        raise ValueError("plan file inventory must contain 105 pinned inputs")
    code_expected = {name for name in plan["files"] if name.startswith("code/")}
    if {name for name in inventory if name.startswith("code/")} != code_expected:
        raise ValueError("code inventory differs from plan")
    for name, expected in plan["files"].items():
        bounded(root, name)
        if name not in inventory or hash_checked(root, name, inventory[name]) != expected:
            raise ValueError("planned input differs: " + name)
    if source_fingerprint(root / "code") != plan["training_source_sha256"]:
        raise ValueError("training source fingerprint differs")
    return plan


def validate_results(root, plan, pin):
    if (root / "control/STOP").exists():
        raise ValueError("STOP exists")
    state_path = root / "control/status.json"
    state_bytes = state_path.read_bytes()
    state = json.loads(state_bytes)
    if (state.get("plan_sha256") != pin or state.get("stop_requested") is not False
            or set(state.get("jobs", {})) != JOBS):
        raise ValueError("controller state differs")
    results = {}
    for job in sorted(JOBS):
        info = state["jobs"][job]
        if info.get("status") != "completed":
            raise ValueError("job incomplete: " + job)
        folder = root / "jobs" / job
        result_path = folder / "result.json"
        digest = sha(result_path)
        if digest != info.get("result_sha256"):
            raise ValueError("result hash differs: " + job)
        result = json.loads(result_path.read_bytes())
        if result.get("job") != job or result.get("plan_sha256") != pin:
            raise ValueError("result identity differs: " + job)
        training = folder / "training"
        status = json.loads((training / "status.json").read_bytes())
        if status != result.get("training_status") or status.get("status") != "completed" or status.get("step") != 30000:
            raise ValueError("training completion differs: " + job)
        if sha(training / "last.pt") != result.get("checkpoint_sha256"):
            raise ValueError("checkpoint hash differs: " + job)
        if set(result.get("evaluations", {})) != {"seen", "heldout", "fresh"}:
            raise ValueError("evaluation inventory differs: " + job)
        for label, evaluation in result["evaluations"].items():
            prediction = bounded(root, evaluation["file"])
            if not prediction.resolve(strict=True).is_relative_to(folder.resolve(strict=True)):
                raise ValueError("prediction outside job: " + job)
            if sha(prediction) != evaluation["predictions_sha256"]:
                raise ValueError("prediction hash differs: " + job + "/" + label)
        results[job] = digest
    return hashlib.sha256(state_bytes).hexdigest(), results


def acquire_locks(root, stack):
    import fcntl
    for path in [root / "control/.daemon.lock", *(root / "jobs" / job / "training/.run.lock" for job in sorted(JOBS))]:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        handle = stack.enter_context(os.fdopen(fd, "rb"))
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("lock is not a regular file")
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


class HashingReader:
    def __init__(self, handle):
        self.handle = handle
        self.digest = hashlib.sha256()

    def read(self, size=-1):
        data = self.handle.read(size)
        self.digest.update(data)
        return data


def verify_tar(path, index_bytes, files):
    with tarfile.open(path, "r:gz") as archive:
        seen = set()
        for member in archive:
            if not member.isfile() or member.name in seen:
                raise ValueError("invalid or duplicate tar member")
            seen.add(member.name)
            handle = archive.extractfile(member)
            if member.name == "archive-index.json":
                if handle.read() != index_bytes:
                    raise ValueError("archive index differs")
            else:
                expected = files.get(member.name)
                if expected is None or member.size != expected["bytes"] or member.mode != expected["mode"]:
                    raise ValueError("archive member metadata differs")
                if hashlib.file_digest(handle, "sha256").hexdigest() != expected["sha256"]:
                    raise ValueError("archive member digest differs")
        if seen != set(files) | {"archive-index.json"}:
            raise ValueError("archive member inventory differs")


def archive_batch(root, plan_sha, venv_target, archive_path, receipt_path):
    root = root.resolve(strict=True)
    venv_target = venv_target.resolve(strict=True) if venv_target is not None else None
    if venv_target is not None and venv_target.is_relative_to(root):
        raise ValueError("venv target must be outside root")
    archive_path = archive_path.absolute()
    receipt_path = receipt_path.absolute()
    for path in (archive_path, receipt_path):
        if path.exists() or path.is_symlink() or path.parent.resolve(strict=True).is_relative_to(root):
            raise ValueError("output exists or lies inside root")
    if archive_path.parent.resolve(strict=True) / archive_path.name == receipt_path.parent.resolve(strict=True) / receipt_path.name:
        raise ValueError("archive and receipt must differ")
    with ExitStack() as stack:
        acquire_locks(root, stack)
        before = scan(root, venv_target)
        plan = validate_plan(root, plan_sha, before)
        state_sha, result_hashes = validate_results(root, plan, plan_sha)
        files = {name: {"bytes": meta[2], "mode": meta[5], "sha256": hash_checked(root, name, meta)}
                 for name, meta in sorted(before.items())}
        index = {"schema": "fixed-moment-private-archive-index-v1", "plan_sha256": plan_sha,
                 "state_sha256": state_sha, "result_sha256": result_hashes, "files": files,
                 "excluded": ({"venv": {"reason": "existing private environment symlink", "target": str(venv_target)}}
                              if venv_target is not None else {}),
                 "checkpoint_scope": "Final checkpoints retain optimizer and RNG state; initial step-zero files may have been overwritten, and preempted checkpoints are preserved only if present."}
        index_bytes = (json.dumps(index, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
        with tarfile.open(archive_path, "x:gz", compresslevel=1) as archive:
            header = tarfile.TarInfo("archive-index.json")
            header.size, header.mode = len(index_bytes), 0o600
            archive.addfile(header, io.BytesIO(index_bytes))
            for name, expected in files.items():
                meta = before[name]
                with open_checked(root, name, meta) as handle:
                    stream = HashingReader(handle)
                    header = tarfile.TarInfo(name)
                    header.size, header.mode, header.mtime = expected["bytes"], expected["mode"], meta[3] // 1_000_000_000
                    archive.addfile(header, stream)
                    if stream.digest.hexdigest() != expected["sha256"] or metadata(os.fstat(handle.fileno())) != meta or metadata((root / name).lstat()) != meta:
                        raise ValueError("file changed while archiving: " + name)
        with archive_path.open("rb+") as handle:
            os.fsync(handle.fileno())
        if scan(root, venv_target) != before:
            raise ValueError("root inventory or file metadata changed")
        if sha(root / "control/plan.json") != plan_sha or validate_results(root, plan, plan_sha) != (state_sha, result_hashes):
            raise ValueError("plan, state or results changed during archive")
        verify_tar(archive_path, index_bytes, files)
        receipt = {"schema": "fixed-moment-private-archive-receipt-v1", "plan_sha256": plan_sha,
                   "state_sha256": state_sha, "archive_sha256": sha(archive_path),
                   "archive_bytes": archive_path.stat().st_size, "file_count": len(files),
                   "index_sha256": hashlib.sha256(index_bytes).hexdigest(), "verified_tar": True}
        with receipt_path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--venv-target", type=Path, help="required only if root/venv is a symlink")
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    if os.name != "posix" or (args.venv_target is not None and not args.venv_target.is_absolute()):
        parser.error("Linux and, if supplied, an absolute pinned venv target are required")
    print(json.dumps(archive_batch(args.root, args.plan_sha256, args.venv_target, args.archive, args.receipt)))


if __name__ == "__main__":
    main()
