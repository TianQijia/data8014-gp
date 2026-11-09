"""Read-only SSH synchronization of the fixed single-seed State PE ablation."""
import argparse
import base64
import csv
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import tarfile

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
REVISION = "d9f21d560cbfe7f10080b313c220ab800712de4e"
SOURCE = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"
PROTOCOL_SHA = "0be99d7c7a4a020aebabc2ff47bab0e84e5182a9a8b665b5d98859698ebbd78e"
VARIANTS = ("learned_absolute", "rope_relative_bias", "segment_reset_2d")
BASELINE_ADDED = ("variant", "baseline_reused", "test_seen_em", "test_heldout_em", "model_parameters",
                  "elapsed_seconds", "training_tokens")
SHA = re.compile(r"[a-f0-9]{64}\Z")
spec = importlib.util.spec_from_file_location("pe_sync_archive_verifier", HERE.with_name("sync_state_seed_stream.py"))
archive_helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive_helper)
sha = archive_helper.sha
atomic_json = archive_helper.atomic_json
atomic_bytes = archive_helper.atomic_bytes
verify_archive = archive_helper.verify_archive

EXPORT = r'''
import base64,hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(sys.argv[1])
policy=(root/'code/configs/state-pe-ablation-20261110.json').read_bytes()
progress_path=root/'control/progress.json'
progress=json.loads(progress_path.read_text()) if progress_path.exists() else {}
keys=('schema','status','issue','updated_at','current_variant','phase','completed','completed_variants','protocol_sha256','stage_failures')
public={k:progress[k] for k in keys if k in progress}
records=[]; runs={}
for variant in ('learned_absolute','rope_relative_bias','segment_reset_2d'):
 path=root/'results'/(variant+'.json')
 if path.exists():
  raw=path.read_bytes(); value=json.loads(raw)
  if value.get('status')=='completed': records.append({'variant':variant,'result':base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest()})
 status=root/'runs'/variant/'status.json'
 if status.exists():
  value=json.loads(status.read_text()); runs[variant]={k:value[k] for k in ('status','step','max_steps','tokens','elapsed_seconds','updated_at','condition','loss','answer_loss','auxiliary_loss') if k in value}
alive=subprocess.run(['tmux','has-session','-t','data8014-state-pe'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
print(json.dumps({'protocol_sha256':hashlib.sha256(policy).hexdigest(),'progress':public,'run_status':runs,'stop_requested':(root/'control/STOP').exists(),'session_running':alive,'records':records}))
'''


def finite_number(value, low=0., high=math.inf):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def validate_result(value, variant, policy):
    if variant not in VARIANTS or value.get("variant") != variant:
        raise ValueError("variant_identity_mismatch")
    if (value.get("seed") != 101 or type(value.get("seed")) is not int or value.get("condition") != "state"
            or value.get("status") != "completed" or value.get("budget_steps") != 30000
            or value.get("data_manifest_sha256") != policy["manifest_sha256"]):
        raise ValueError("result_identity_mismatch")
    baseline = variant == "learned_absolute"
    expected = policy["baseline"] if baseline else {"source_revision": REVISION, "source_sha256": SOURCE}
    if any(value.get(key) != expected[key] for key in ("source_revision", "source_sha256")):
        raise ValueError("result_source_identity_mismatch")
    runtime = value.get("runtime", {})
    if any(runtime.get(key) != val for key, val in policy["runtime"].items() if key != "driver"):
        raise ValueError("result_runtime_mismatch")
    if baseline:
        original = {key: val for key, val in value.items() if key not in BASELINE_ADDED}
        raw = (json.dumps(original, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if (hashlib.sha256(raw).hexdigest() != policy["baseline"]["result_sha256"]
                or value.get("baseline_reused") is not True
                or runtime.get("driver_version") != policy["runtime"]["driver"]
                or value.get("test_seen_em") != value.get("seen_em")
                or value.get("test_heldout_em") != value.get("heldout_em")
                or value.get("model_parameters") != 813312
                or value.get("elapsed_seconds") != 1157.2110455734655
                or value.get("training_tokens") != 192385846):
            raise ValueError("baseline_original_result_identity_mismatch")
    else:
        config = value.get("config", {})
        pinned_config = json.loads((REPO / "configs" / ("state-" + variant + "-30000.json")).read_text(encoding="utf-8"))
        if (value.get("schema") != "state-position-encoding-result-v1" or value.get("step") != 30000
                or value.get("protocol_sha256") != PROTOCOL_SHA
                or config != pinned_config
                or config.get("model", {}).get("position_encoding") != variant
                or config.get("training", {}).get("seed") != 101
                or config.get("training", {}).get("max_steps") != 30000
                or value.get("qualification", {}).get("status") not in ("pass", "fail")):
            raise ValueError("variant_configuration_or_protocol_identity_mismatch")
        canonical = json.loads(json.dumps(config))
        canonical["training"].pop("seed", None)
        digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if value.get("training_config_sha256") != digest or not SHA.fullmatch(value.get("checkpoint_sha256", "")):
            raise ValueError("variant_config_or_checkpoint_hash_mismatch")
        if value.get("seen_gate_pass") is not (value["qualification"]["status"] == "pass"):
            raise ValueError("qualification_label_mismatch")
    seen, heldout = value.get("test_seen_em"), value.get("test_heldout_em")
    if not finite_number(seen, 0, 1) or not finite_number(heldout, 0, 1):
        raise ValueError("invalid_result_metric")
    gap = 100 * (seen - heldout)
    recorded_gap = 100 * value.get("gap", math.inf) if baseline else value.get("gap_pp", math.inf)
    if not finite_number(recorded_gap, -100, 100) or not math.isclose(gap, recorded_gap, abs_tol=1e-10):
        raise ValueError("result_gap_mismatch")
    descriptor = value.get("archive", {})
    name = "seed-101.tar.gz" if baseline else variant + ".tar.gz"
    if (descriptor.get("name") != name or not SHA.fullmatch(descriptor.get("sha256", ""))
            or type(descriptor.get("bytes")) is not int or not 0 < descriptor["bytes"] < 1024 ** 3
            or (not baseline and (type(descriptor.get("verified_members")) is not int or descriptor["verified_members"] <= 0))
            or (baseline and descriptor["sha256"] != policy["baseline"]["archive_sha256"])):
        raise ValueError("invalid_archive_descriptor")
    parameters = value.get("model_parameters")
    elapsed = value.get("elapsed_seconds") if baseline else value.get("training_elapsed_seconds")
    tokens = value.get("training_tokens")
    if type(parameters) is not int or parameters <= 0 or type(tokens) is not int or tokens <= 0 or not finite_number(elapsed, 1e-12):
        raise ValueError("invalid_resource_metrics")
    return {"variant": variant, "seed": 101, "test_seen_em": seen, "test_heldout_em": heldout, "gap_pp": gap,
            "seen_gate_pass": value.get("seen_gate_pass"), "model_parameters": parameters,
            "training_elapsed_seconds": elapsed, "training_tokens": tokens,
            "archive_name": name, "archive_bytes": descriptor["bytes"], "archive_sha256": descriptor["sha256"]}


def accept_result(path, raw):
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("accepted_result_changed_refusing_overwrite")
    if not path.exists():
        atomic_bytes(path, raw)


def backup_archive(ssh, remote_root, backup_dir, row, expected_members=None):
    destination = backup_dir / row["archive_name"]
    if destination.exists():
        count = verify_archive(destination, row)
    else:
        temporary = destination.with_suffix(destination.suffix + ".download")
        attempt = 1
        while temporary.exists():
            temporary = destination.with_suffix(destination.suffix + f".download-{attempt}")
            attempt += 1
        folder = "baseline" if row["variant"] == "learned_absolute" else "archives"
        remote = str(PurePosixPath(remote_root) / folder / row["archive_name"])
        fetch = "python3 -c " + shlex.quote("import shutil,sys; f=open(sys.argv[1],'rb'); shutil.copyfileobj(f,sys.stdout.buffer)") + " " + shlex.quote(remote)
        with temporary.open("xb") as handle:
            subprocess.run([*ssh, fetch], stdout=handle, stderr=subprocess.PIPE, timeout=300, check=True)
        count = verify_archive(temporary, row)
        if expected_members is not None and count != expected_members:
            raise ValueError("archive_member_count_mismatch")
        temporary.replace(destination)
    if expected_members is not None and count != expected_members:
        raise ValueError("archive_member_count_mismatch")
    atomic_json(destination.with_suffix(destination.suffix + ".verified.json"),
                {"variant": row["variant"], "sha256": row["archive_sha256"], "verified_members": count})
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--backup-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=REPO / "runs/state-position-encoding-20261110")
    parser.add_argument("--protocol", type=Path, default=REPO / "configs/state-pe-ablation-20261110.json")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", args.host):
        parser.error("host must be an SSH alias or hostname")
    if sha(args.protocol) != PROTOCOL_SHA:
        raise ValueError("local_protocol_identity_mismatch")
    policy = json.loads(args.protocol.read_text(encoding="utf-8"))
    output, backup = args.output.resolve(), args.backup_dir.resolve()
    results = output / "results"
    results.mkdir(parents=True, exist_ok=True)
    backup.mkdir(parents=True, exist_ok=True)
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", args.host]
    command = "python3 -c " + shlex.quote(EXPORT) + " " + shlex.quote(args.remote_root)
    packet = json.loads(subprocess.run([*ssh, command], text=True, capture_output=True, timeout=120, check=True).stdout)
    rows, complete, verified, errors = [], [], [], {}
    if packet.get("protocol_sha256") != PROTOCOL_SHA:
        errors["protocol"] = "remote_protocol_identity_mismatch"
    else:
        seen = set()
        for item in packet["records"]:
            variant = item.get("variant", "unknown")
            try:
                if variant in seen:
                    raise ValueError("duplicate_result_variant")
                seen.add(variant)
                raw = base64.b64decode(item["result"], validate=True)
                if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                    raise ValueError("export_result_bytes_mismatch")
                value = json.loads(raw)
                row = validate_result(value, variant, policy)
                accept_result(results / (variant + ".json"), raw)
                rows.append(row)
                complete.append(variant)
                backup_archive(ssh, args.remote_root, backup, row, value["archive"].get("verified_members"))
                verified.append(variant)
            except (KeyError, OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
                errors[variant] = str(error) if isinstance(error, ValueError) else type(error).__name__
    rows.sort(key=lambda row: VARIANTS.index(row["variant"]))
    summary = {"schema": "state-position-encoding-sync-v1", "synced_at": datetime.now(timezone.utc).isoformat(),
               "protocol_sha256": PROTOCOL_SHA, "progress": packet.get("progress", {}),
               "run_status": packet.get("run_status", {}), "session_running": packet.get("session_running"),
               "stop_requested": packet.get("stop_requested"), "completed_variants": complete,
               "archives_verified_variants": verified, "backup_errors": errors,
               "scope": "Exploratory seed101 PE ablation; no paper figures changed or training scheduled by sync."}
    atomic_json(output / "status.json", summary)
    if not errors or rows:
        fields = list(rows[0]) if rows else ["variant", "seed", "test_seen_em", "test_heldout_em", "gap_pp", "seen_gate_pass"]
        with (output / "source_data.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
        lines = ["# State 位置编码消融（实时工作副本）", "", "固定 seed 101、30,000 更新；单 seed 结果仅作探索性比较。", "",
                 "| 位置编码 | Test seen EM | Held-out EM | Seen gate |", "| --- | ---: | ---: | --- |"]
        lines.extend(f"| {r['variant']} | {100*r['test_seen_em']:.3f}% | {100*r['test_heldout_em']:.3f}% | {r['seen_gate_pass']} |" for r in rows)
        (output / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"completed": complete, "backups_verified": verified, "backup_errors": errors}))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
