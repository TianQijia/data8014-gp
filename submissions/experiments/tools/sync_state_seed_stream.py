"""Read-only SSH sync of completed State seeds and byte-verified private backups.

Live summaries belong under the ignored runs/ directory, not the frozen paper
figure. This tool never schedules training, changes remote state or deletes files.
"""
import argparse
import base64
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import shlex
import statistics
import subprocess
import tarfile

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
SHA = re.compile(r"[0-9a-f]{64}\Z")
RESULT_NAME = re.compile(r"seed-([0-9]+)\.json\Z")
EXPORT = r'''
import base64, hashlib, json, pathlib, re, subprocess, sys
root=pathlib.Path(sys.argv[1]); session=sys.argv[2]
known=json.load(sys.stdin)
digest=lambda b:hashlib.sha256(b).hexdigest()
policy=(root/'control/protocol.json').read_bytes()
p=root/'control/progress.json'
state=json.loads(p.read_text()) if p.exists() else {}
keys=('schema','status','issue','updated_at','last_update','next_seed','next_seed_candidate','current_seed','pending_phase','attempts_count','attempted_count','completed_count','failed_count','attempted','completed','failed','completed_seeds','failed_seeds')
public={k:state[k] for k in keys if k in state}
if isinstance(state.get('pending'),dict): public['pending']={k:state['pending'][k] for k in ('seed','phase','stage_failures') if k in state['pending']}
records=[]; complete=[]
for marker in sorted((root/'results').glob('seed-*.complete.json')):
 m=re.fullmatch(r'seed-([0-9]+)\.complete\.json',marker.name)
 if not m: continue
 seed=int(m[1]); payload=marker.read_bytes(); item=json.loads(payload)
 result=(root/'results'/('seed-'+str(seed)+'.json')).read_bytes()
 if digest(result)!=item['result_sha256']: raise ValueError('Completion/result hash mismatch')
 complete.append(seed)
 if known.get(str(seed))==digest(result): continue
 records.append({'seed':seed,'result':base64.b64encode(result).decode(),'result_sha256':digest(result),'completion':base64.b64encode(payload).decode()})
alive=subprocess.run(['tmux','has-session','-t',session],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
print(json.dumps({'protocol_sha256':digest(policy),'progress':public,'stop_requested':(root/'control/STOP').exists(),'session_running':alive,'completed_seeds':sorted(complete),'records':records}))
'''


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def atomic_bytes(path, payload):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)


def validate_result(value, completion, protocol, protocol_sha):
    seed = value.get("seed")
    if (type(seed) is not int or not protocol["start_seed"] <= seed < 2 ** 32
            or seed in protocol["excluded_seeds"] or completion.get("seed") != seed):
        raise ValueError("Unexpected seed identity")
    if (value.get("schema") != "state-seed-stream-result-v1" or value.get("condition") != "state"
            or value.get("status", "completed") != "completed" or value.get("budget_steps") != 30000
            or value.get("source_revision") != protocol["source_revision"]
            or value.get("source_sha256") != protocol["source_sha256"]
            or value.get("actual_manifest_sha256") != protocol["manifest_sha256"]
            or value.get("protocol_sha256") != protocol_sha or completion.get("protocol_sha256") != protocol_sha):
        raise ValueError("Result source/data/protocol identity differs")
    metrics = value.get("metrics", value)
    for name in ("seen_em", "heldout_em"):
        number = metrics.get(name)
        if type(number) not in (int, float) or not math.isfinite(number) or not 0 <= number <= 1:
            raise ValueError("Invalid seed metric")
    if not math.isclose(metrics.get("gap", math.inf), metrics["seen_em"] - metrics["heldout_em"], abs_tol=1e-12):
        raise ValueError("Seed gap is inconsistent")
    archive = completion["archive"]
    name = archive.get("name", f"seed-{seed}.tar.gz")
    if (name != f"seed-{seed}.tar.gz" or not SHA.fullmatch(archive.get("sha256", ""))
            or type(archive.get("bytes")) is not int or not 0 < archive["bytes"] < 1024 ** 3):
        raise ValueError("Invalid private archive descriptor")
    return {"seed": seed, "test_seen_em": metrics["seen_em"], "test_heldout_em": metrics["heldout_em"],
            "gap_pp": 100 * metrics["gap"],
            "seen_gate_pass": value.get("seen_gate_pass", value.get("seen_qualification", {}).get("status") == "pass"),
            "archive_name": name, "archive_bytes": archive["bytes"], "archive_sha256": archive["sha256"]}


def verify_archive(path, descriptor):
    if path.stat().st_size != descriptor["archive_bytes"] or sha(path) != descriptor["archive_sha256"]:
        raise ValueError("Downloaded archive bytes differ")
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        if len({m.name for m in members}) != len(members):
            raise ValueError("Duplicate archive members")
        index = json.load(archive.extractfile("archive-index.json"))
        expected = {row["path"]: row for row in index.get("files", index.get("members", []))}
        if not expected or set(expected) | {"archive-index.json"} != {m.name for m in members}:
            raise ValueError("Archive index differs from member set")
        for member in members:
            parts = PurePosixPath(member.name)
            if not member.isfile() or parts.is_absolute() or ".." in parts.parts:
                raise ValueError("Unsafe archive member")
            if member.name == "archive-index.json":
                continue
            expected_row = expected[member.name]
            digest = hashlib.sha256()
            with archive.extractfile(member) as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            if member.size != expected_row["bytes"] or digest.hexdigest() != expected_row["sha256"]:
                raise ValueError("Archive member bytes differ")
    return len(members)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--output", type=Path, default=REPO / "runs/state-seed-stream")
    parser.add_argument("--backup-dir", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=REPO / "configs/state-seed-stream-20261109.json")
    parser.add_argument("--session", default="data8014-state-stream")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", args.host):
        parser.error("host must be an SSH alias or hostname")
    output = args.output.resolve()
    result_dir = output / "results"
    result_dir.mkdir(parents=True, exist_ok=True)
    args.backup_dir.mkdir(parents=True, exist_ok=True)
    policy = json.loads(args.protocol.read_text(encoding="utf-8"))
    policy_sha = sha(args.protocol)
    known = {}
    for path in result_dir.glob("seed-*.json"):
        match = RESULT_NAME.fullmatch(path.name)
        if match and (result_dir / f"seed-{int(match[1])}.complete.json").exists():
            known[str(int(match[1]))] = sha(path)
    command = "python3 -c " + shlex.quote(EXPORT) + " " + shlex.quote(args.remote_root) + " " + shlex.quote(args.session)
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", args.host]
    response = subprocess.run([*ssh, command], input=json.dumps(known), text=True, capture_output=True, timeout=120, check=True)
    packet = json.loads(response.stdout)
    if packet["protocol_sha256"] != policy_sha:
        raise ValueError("Remote protocol differs from the committed protocol")
    new_seeds = []
    for item in packet["records"]:
        raw = base64.b64decode(item["result"], validate=True)
        completion_raw = base64.b64decode(item["completion"], validate=True)
        result, completion = json.loads(raw), json.loads(completion_raw)
        if hashlib.sha256(raw).hexdigest() != item["result_sha256"] or completion["result_sha256"] != item["result_sha256"]:
            raise ValueError("Result/completion bytes differ")
        validate_result(result, completion, policy, policy_sha)
        path = result_dir / f"seed-{result['seed']}.json"
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("An accepted result changed; refusing to replace it")
        atomic_bytes(path, raw)
        atomic_bytes(result_dir / f"seed-{result['seed']}.complete.json", completion_raw)
        new_seeds.append(result["seed"])
    rows, verified, errors = [], [], {}
    for seed in packet["completed_seeds"]:
        path = result_dir / f"seed-{seed}.json"
        value = json.loads(path.read_text(encoding="utf-8"))
        completion = json.loads((result_dir / f"seed-{seed}.complete.json").read_text(encoding="utf-8"))
        if sha(path) != completion["result_sha256"]:
            raise ValueError("Cached accepted result bytes changed")
        row = validate_result(value, completion, policy, policy_sha)
        rows.append(row)
        destination = args.backup_dir / row["archive_name"]
        marker = destination.with_suffix(destination.suffix + ".verified.json")
        try:
            already = marker.exists() and json.loads(marker.read_text())["sha256"] == row["archive_sha256"]
            if already and destination.exists() and sha(destination) == row["archive_sha256"]:
                verified.append(seed)
                continue
            if not destination.exists() or sha(destination) != row["archive_sha256"]:
                temporary = destination.with_suffix(destination.suffix + ".download")
                remote = str(PurePosixPath(args.remote_root) / "archives" / row["archive_name"])
                fetch = "python3 -c " + shlex.quote("import shutil,sys; f=open(sys.argv[1],'rb'); shutil.copyfileobj(f,sys.stdout.buffer)") + " " + shlex.quote(remote)
                with temporary.open("wb") as handle:
                    subprocess.run([*ssh, fetch], stdout=handle, stderr=subprocess.PIPE, timeout=300, check=True)
                count = verify_archive(temporary, row)
                temporary.replace(destination)
            else:
                count = verify_archive(destination, row)
            atomic_json(marker, {"seed": seed, "sha256": row["archive_sha256"], "verified_members": count})
            verified.append(seed)
        except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
            errors[str(seed)] = type(error).__name__
    with (output / "source_data.csv").open("w", encoding="utf-8", newline="") as handle:
        if rows:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
        else:
            handle.write("seed,test_seen_em,test_heldout_em,gap_pp,seen_gate_pass,archive_name,archive_bytes,archive_sha256\n")
    values = [r["test_heldout_em"] for r in rows]
    summary = {"schema": "state-seed-stream-sync-v1", "synced_at": datetime.now(timezone.utc).isoformat(),
               "protocol_sha256": policy_sha, "progress": packet["progress"],
               "session_running": packet["session_running"], "stop_requested": packet["stop_requested"],
               "completed_seeds": packet["completed_seeds"], "newly_synced_seeds": new_seeds,
               "archives_verified_seeds": verified, "backup_errors": errors,
               "heldout_descriptive": {"n": len(values), "mean": statistics.mean(values) if values else None,
                   "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
                   "min": min(values) if values else None, "max": max(values) if values else None},
               "scope": "Open-ended stream, descriptive statistics only; separate from historical runtime batches. The fixed paper figure is never overwritten."}
    atomic_json(output / "status.json", summary)
    lines = ["# 持续 State seed 实验（实时工作副本）", "", f"同步时间（UTC）：{summary['synced_at']}", "",
             f"完成 {len(rows)} 个 seed；状态：{packet['progress'].get('status', 'starting')}；后台会话：{packet['session_running']}。", "",
             "此目录是忽略 Git 的运行数据，固定论文图保存在 submissions/figures/state-seed-sensitivity。", "",
             "| seed | Test seen EM | Held-out EM | seen gate |", "| --- | ---: | ---: | --- |"]
    lines.extend(f"| {r['seed']} | {100*r['test_seen_em']:.3f}% | {100*r['test_heldout_em']:.3f}% | {r['seen_gate_pass']} |" for r in rows)
    (output / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"status": packet["progress"].get("status"), "completed": len(rows),
                      "new_seeds": new_seeds, "backups_verified": len(verified), "backup_errors": errors}))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
