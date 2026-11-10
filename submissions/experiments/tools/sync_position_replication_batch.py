"""Read-only sync of finite 2D replications and member-verified private backups.

This tool never schedules work or changes the server. Original-test acceptance
does not imply independent semantic acceptance or backup of reused-model fresh
evaluations; that later stage is explicitly left pending.
"""
import argparse
import base64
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
SEEDS = (102, 103, 104)
TRAINING_TOKENS = {102: 192386168, 103: 192387444, 104: 192386774}
VARIANT = "segment_reset_2d"
REVISION = "d9f21d560cbfe7f10080b313c220ab800712de4e"
SOURCE = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"
PROTOCOL_SHA = "07dd8e6b45ee0e253e114fade585c7c76136a0dc0156bb277deedf504302f182"
RESOURCE_POLICY_SHA = "7da455398ab94c5c5892b843d81f111aed51ab49453d8e752d7e6c1898e9a8ce"
HANDOFF_HELPER_SHA = "0aa576d1bf1c10df3ae8e0b7e6af7bfea124246e18146d1731f216ebecd5f946"
SHA = re.compile(r"[a-f0-9]{64}\Z")
CHECKS = {"single_step_overall", "each_single_primitive", "seen_overall", "each_program_length",
          "broad_seen_overall", "each_broad_program_length"}
DATA_SHA = {"test_seen": "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535",
            "test_heldout": "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928",
            "train_broad": "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"}
spec = importlib.util.spec_from_file_location("replication_sync_archive_verifier", HERE.with_name("sync_state_seed_stream.py"))
archive_helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive_helper)
sha, atomic_json, atomic_bytes = archive_helper.sha, archive_helper.atomic_json, archive_helper.atomic_bytes
verify_archive = archive_helper.verify_archive

EXPORT = r'''
import base64,hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(sys.argv[1])
policy=(root/'control/protocol.json').read_bytes()
def filtered(path, keys):
 if not path.exists(): return {}
 value=json.loads(path.read_text())
 return {k:value[k] for k in keys if k in value}
progress=filtered(root/'control/progress.json',('schema','status','issue','updated_at','current_seed','phase','reserved_seeds','completed_seeds','training_runs_reserved','training_runs_max','source_revision','source_sha256','protocol_sha256','final_acceptance_complete'))
attempts=filtered(root/'control/attempts.json',('schema','status','issue','protocol_sha256','reserved_seeds','launched_seeds','completed_seeds','pending','stage_failures'))
if isinstance(attempts.get('pending'),dict): attempts['pending']={k:attempts['pending'][k] for k in ('seed','phase') if k in attempts['pending']}
records=[]; runs={}; seed_stops=[]
for seed in (102,103,104):
 path=root/'results'/('seed-'+str(seed)+'.json')
 if path.exists():
  raw=path.read_bytes(); value=json.loads(raw)
  if value.get('status')=='completed': records.append({'seed':seed,'result':base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest()})
 child=root/'seeds'/('seed-'+str(seed))
 runs[str(seed)]=filtered(child/'runs/segment_reset_2d/status.json',('status','step','max_steps','tokens','elapsed_seconds','updated_at','condition','loss','answer_loss','auxiliary_loss'))
 if (child/'control/STOP').exists():seed_stops.append(seed)
post=filtered(root/'post-evaluations.json',('schema','status','protocol_sha256','evaluations'))
if isinstance(post.get('evaluations'),list):
 post['evaluations']=[{k:v[k] for k in ('label','seed','variant','revision','source','checkpoint_sha256','semantic_acceptance','metrics_sha256','predictions_sha256') if k in v} for v in post['evaluations']]
alive=subprocess.run(['tmux','has-session','-t','data8014-state-pe-replication'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
packet={'protocol_sha256':hashlib.sha256(policy).hexdigest(),'progress':progress,'attempts':attempts,'run_status':runs,'stop_requested':(root/'control/STOP').exists(),'seed_stop_requested':seed_stops,'session_running':alive,'post_evaluations':post,'records':records}
if len(sys.argv)>2:
 import os
 def blob(path):
  if not path.exists():return None
  if path.is_symlink() or not path.is_file() or path.stat().st_size>1048576:raise ValueError('invalid_resource_metadata_file')
  raw=path.read_bytes();return {'bytes':base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest()}
 def process(pid):
  try:
   directory=pathlib.Path('/proc')/str(pid)
   if directory.stat().st_uid!=os.getuid():return None
   raw=(directory/'cmdline').read_bytes()
   helper_name=sys.argv[3] if len(sys.argv)>3 else 'handoff_replication_resources.py'
   if helper_name not in ('handoff_replication_resources.py','handoff_replication_resources_v2.py'):raise ValueError('unapproved_handoff_helper_basename')
   argv=[v.decode('utf-8') for v in raw.split(b'\0') if v]
   script_index=2 if len(argv)>1 and argv[1]=='-u' else 1
   if len(argv)<=script_index:return None
   cwd=(directory/'cwd').resolve()
   def absolute(value):
    path=pathlib.Path(value)
    return (cwd/path).resolve() if not path.is_absolute() else path.resolve()
   script=absolute(argv[script_index])
   scripts=[(root/'control'/name).resolve() for name in ('run_shared_position_replication.py',helper_name)]
   if script not in scripts:return None
   python_matches=absolute(argv[0])==(root/'venv/bin/python').resolve()
   argv[script_index]=str(script)
   tail=(directory/'stat').read_text().rsplit(')',1)[1].split()
   return {'pid':pid,'uid':directory.stat().st_uid,'state':tail[0],'starttime':int(tail[19]),'argv':argv,
           'python_matches':python_matches}
  except (OSError,ValueError,IndexError,UnicodeError):return None
 processes=[]
 for directory in pathlib.Path('/proc').iterdir():
  if directory.name.isdigit():
   value=process(int(directory.name))
   if value:processes.append(value)
 shared_alive=subprocess.run(['tmux','has-session','-t','data8014-resource-handoff'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
 helper_name=sys.argv[3] if len(sys.argv)>3 else 'handoff_replication_resources.py'
 if helper_name not in ('handoff_replication_resources.py','handoff_replication_resources_v2.py'):raise ValueError('unapproved_handoff_helper_basename')
 names=('run_shared_position_replication.py','shared_gpu_resources.py',helper_name)
 if len(sys.argv)>4:names+=('recover_replication_handoff.py',)
 packet.update(old_session_running=alive,shared_session_running=shared_alive,resource_amendment={
  'policy':blob(root/'control/resource-policy.json'),'intent':blob(root/'control/resource-handoff-intent.json'),
  'receipt':blob(root/'control/resource-handoff-receipt.json'),'recovery':blob(root/'control/resource-handoff-recovery.json'),'helpers_sha256':{name:hashlib.sha256((root/'control'/name).read_bytes()).hexdigest() for name in names},
  'remote_uid':os.getuid(),'processes':processes})
print(json.dumps(packet))
'''


def read_json_bytes(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate_json_key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def finite(value, low=0., high=math.inf):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def validate_result(value, seed, policy):
    if type(seed) is not int or seed not in SEEDS or type(value.get("seed")) is not int or value["seed"] != seed:
        raise ValueError("replication_seed_identity_mismatch")
    if (value.get("schema") != "state-position-replication-result-v1" or value.get("variant") != VARIANT
            or value.get("condition") != "state" or value.get("status") != "completed"
            or value.get("step") != 30000 or type(value.get("step")) is not int
            or value.get("budget_steps") != 30000 or type(value.get("budget_steps")) is not int
            or value.get("source_revision") != REVISION or value.get("source_sha256") != SOURCE
            or value.get("protocol_sha256") != PROTOCOL_SHA
            or value.get("data_manifest_sha256") != policy["manifest_sha256"]
            or value.get("batch_acceptance_status") != "original_tests_complete_fresh_acceptance_pending"):
        raise ValueError("replication_result_identity_mismatch")
    config = read_json_bytes((REPO / "configs/state-segment_reset_2d-30000.json").read_bytes())
    config["training"]["seed"] = seed
    canonical = json.loads(json.dumps(config)); canonical["training"].pop("seed", None)
    config_sha = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    if (json.dumps(value.get("config"), sort_keys=True, allow_nan=False) != json.dumps(config, sort_keys=True, allow_nan=False)
            or value.get("training_config_sha256") != config_sha
            or value.get("config_sha256") != policy["config_sha256"]
            or value.get("source_config_sha256") != policy["config_sha256"]
            or value.get("source_config_seed") != 101 or value.get("seed_override") != seed
            or not SHA.fullmatch(value.get("checkpoint_sha256", ""))):
        raise ValueError("replication_configuration_or_checkpoint_mismatch")
    runtime = value.get("runtime", {})
    if any(runtime.get(k) != v for k, v in policy["runtime"].items() if k != "driver"):
        raise ValueError("replication_runtime_mismatch")
    qualification = value.get("qualification", {})
    checks = qualification.get("checks", {})
    if (set(checks) != CHECKS or any(type(v) is not bool for v in checks.values())
            or qualification.get("status") not in ("pass", "fail")
            or (qualification["status"] == "pass") is not all(checks.values())
            or value.get("seen_gate_pass") is not (qualification["status"] == "pass")
            or qualification.get("checkpoint_sha256") != value["checkpoint_sha256"]):
        raise ValueError("replication_qualification_binding_mismatch")
    for split, binding in value.get("test_provenance", {}).items():
        if split not in ("test_seen", "test_heldout"):
            raise ValueError("unexpected_test_split")
        expected = {"checkpoint_sha256": value["checkpoint_sha256"], "data_sha256": DATA_SHA[split],
                    "data_manifest_sha256": policy["manifest_sha256"], "training_data_sha256": DATA_SHA["train_broad"],
                    "training_source_sha256": SOURCE, "evaluation_source_sha256": SOURCE,
                    "evaluation_revision": REVISION, "training_config_sha256": config_sha,
                    "training_step": 30000, "training_max_steps": 30000}
        if any(binding.get(k) != v for k, v in expected.items()):
            raise ValueError("replication_test_binding_mismatch")
        if not all(SHA.fullmatch(binding.get(k, "")) for k in ("metrics_sha256", "predictions_sha256")):
            raise ValueError("replication_test_hash_mismatch")
    if set(value.get("test_provenance", {})) != {"test_seen", "test_heldout"}:
        raise ValueError("replication_test_coverage_mismatch")
    seen, held = value.get("test_seen_em"), value.get("test_heldout_em")
    gap = 100 * (seen - held) if finite(seen, 0, 1) and finite(held, 0, 1) else math.inf
    if not finite(gap, -100, 100) or not finite(value.get("gap_pp"), -100, 100) or not math.isclose(gap, value["gap_pp"], abs_tol=1e-10):
        raise ValueError("replication_metric_or_gap_mismatch")
    if (value.get("model_parameters") != 829696 or type(value.get("model_parameters")) is not int
            or value.get("training_tokens") != TRAINING_TOKENS[seed] or type(value.get("training_tokens")) is not int
            or value.get("test_rows_rescored") != 39744 or not finite(value.get("training_elapsed_seconds"), 1e-12)):
        raise ValueError("replication_resource_or_test_count_mismatch")
    fresh = value.get("fresh_evaluation", {})
    if (fresh.get("semantic_acceptance") != "pending_independent_validation"
            or fresh.get("directory") != "evaluations/segment_reset_2d/fresh_heldout"
            or not all(SHA.fullmatch(fresh.get(k, "")) for k in ("metrics_sha256", "predictions_sha256"))):
        raise ValueError("fresh_evaluation_descriptor_mismatch")
    archive = value.get("archive", {})
    if (archive.get("name") != f"seed-{seed}.tar.gz" or not SHA.fullmatch(archive.get("sha256", ""))
            or type(archive.get("bytes")) is not int or not 0 < archive["bytes"] < 1024 ** 3
            or type(archive.get("verified_members")) is not int or archive["verified_members"] <= 0):
        raise ValueError("invalid_archive_descriptor")
    return {"seed": seed, "variant": VARIANT, "test_seen_em": seen, "test_heldout_em": held,
            "gap_pp": gap, "seen_gate_pass": value["seen_gate_pass"],
            "archive_name": archive["name"], "archive_bytes": archive["bytes"],
            "archive_sha256": archive["sha256"], "archive_members": archive["verified_members"],
            "checkpoint_sha256": value["checkpoint_sha256"], "source_config_sha256": value["source_config_sha256"],
            "accepted_result_without_archive": {k: v for k, v in value.items() if k != "archive"}}


def validate_control(packet):
    if packet.get("protocol_sha256") != PROTOCOL_SHA:
        raise ValueError("remote_protocol_identity_mismatch")
    for label in ("progress", "attempts"):
        item = packet.get(label, {})
        if not item:
            continue
        if item.get("protocol_sha256") != PROTOCOL_SHA:
            raise ValueError("remote_" + label + "_protocol_identity_mismatch")
        expected_schema = "state-position-replication-" + ("progress-v1" if label == "progress" else "attempts-v1")
        if item.get("schema") != expected_schema:
            raise ValueError("remote_" + label + "_schema_mismatch")
        for name in ("reserved_seeds", "launched_seeds", "completed_seeds"):
            if name in item and (not isinstance(item[name], list) or len(item[name]) > 3
                                 or item[name] != list(SEEDS[:len(item[name])])
                                 or any(type(s) is not int for s in item[name])):
                raise ValueError("remote_attempt_order_or_budget_mismatch")
        if label == "attempts" and not (set(item.get("completed_seeds", [])).issubset(item.get("launched_seeds", []))
                                        and set(item.get("launched_seeds", [])).issubset(item.get("reserved_seeds", []))):
            raise ValueError("remote_attempt_ledger_inconsistent")
        if label == "progress" and (item.get("source_revision") != REVISION or item.get("source_sha256") != SOURCE
                                    or item.get("training_runs_max") != 3
                                    or item.get("training_runs_reserved") != len(item.get("reserved_seeds", []))
                                    or item.get("final_acceptance_complete") is not False):
            raise ValueError("remote_progress_identity_or_acceptance_mismatch")


def validate_post_index(post, policy):
    if not post:
        return
    if (post.get("schema") != "state-position-replication-post-evaluations-v1"
            or post.get("protocol_sha256") != PROTOCOL_SHA
            or post.get("status") not in ("running", "wrapper_outputs_complete_semantic_acceptance_pending")
            or not isinstance(post.get("evaluations"), list)):
        raise ValueError("post_evaluation_index_identity_mismatch")
    expected = {item["label"]: item for item in policy["post_evaluations"]}
    labels = []
    for item in post["evaluations"]:
        label = item.get("label")
        if label not in expected or label in labels:
            raise ValueError("post_evaluation_coverage_mismatch")
        labels.append(label)
        if (any(item.get(k) != expected[label][k] for k in ("seed", "variant", "revision", "source", "checkpoint_sha256"))
                or item.get("semantic_acceptance") != "pending_independent_validation"
                or not all(SHA.fullmatch(item.get(k, "")) for k in ("metrics_sha256", "predictions_sha256"))):
            raise ValueError("post_evaluation_binding_mismatch")
    if (labels != list(expected)[:len(labels)]
            or (post["status"] == "wrapper_outputs_complete_semantic_acceptance_pending" and set(labels) != set(expected))):
        raise ValueError("post_evaluation_coverage_mismatch")


def accept_result(path, raw):
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("accepted_result_changed_refusing_overwrite")
    if not path.exists():
        atomic_bytes(path, raw)


def _resource_blob(item, *, required=False):
    if item is None and not required:
        return None, None
    if not isinstance(item, dict) or not isinstance(item.get("sha256"), str) or not SHA.fullmatch(item["sha256"]):
        raise ValueError("resource_metadata_hash_missing")
    raw = base64.b64decode(item.get("bytes", ""), validate=True)
    if len(raw) > 1048576 or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("resource_metadata_bytes_mismatch")
    return read_json_bytes(raw), raw


def _controller_argv(argv, root, *, shared, policy_sha):
    if not isinstance(argv, list) or len(argv) < 2 or any(not isinstance(v, str) for v in argv):
        return False
    script_index = 2 if argv[1] == "-u" else 1
    script = "run_shared_position_replication.py" if shared else "run_position_replication_batch.py"
    if len(argv) <= script_index:
        return False
    script_path = PurePosixPath(argv[script_index])
    if ".." in script_path.parts:
        return False
    if not script_path.is_absolute():
        script_path = PurePosixPath(root) / script_path
    if script_path != PurePosixPath(root) / "control" / script:
        return False
    flags = argv[script_index + 1:]
    allowed = {"--root", "--protocol-sha256", "--poll", "--retry"}
    if shared:
        allowed.add("--resource-policy-sha256")
    if len(flags) % 2 or any(flags[i] not in allowed for i in range(0, len(flags), 2)):
        return False
    names = flags[::2]
    if len(names) != len(set(names)):
        return False
    parsed = dict(zip(names, flags[1::2]))
    if (parsed.get("--root") != root or parsed.get("--protocol-sha256") != PROTOCOL_SHA
            or (shared and parsed.get("--resource-policy-sha256") != policy_sha)):
        return False
    for key in ("--poll", "--retry"):
        if key in parsed:
            try:
                value = float(parsed[key])
            except ValueError:
                return False
            if not math.isfinite(value) or value < 0 or (key == "--poll" and value == 0):
                return False
    return True


def resource_lifecycle(packet, policy, remote_root, *, handoff_helper_name="handoff_replication_resources.py",
                       handoff_helper_sha=HANDOFF_HELPER_SHA, recovery_helper_sha=None):
    """Only a receipt-bound live wrapper can replace the original session."""
    amendment = packet.get("resource_amendment")
    if not isinstance(amendment, dict):
        raise ValueError("resource_amendment_export_missing")
    exported, policy_raw = _resource_blob(amendment.get("policy"), required=True)
    if (hashlib.sha256(policy_raw).hexdigest() != RESOURCE_POLICY_SHA or exported != policy
            or policy.get("training_protocol_sha256") != PROTOCOL_SHA
            or policy.get("schema") != "state-position-replication-resource-amendment-v1"):
        raise ValueError("resource_policy_identity_mismatch")
    if (handoff_helper_name not in ("handoff_replication_resources.py", "handoff_replication_resources_v2.py")
            or not isinstance(handoff_helper_sha, str) or not SHA.fullmatch(handoff_helper_sha)):
        raise ValueError("handoff_helper_pin_invalid")
    helpers = dict(policy["helper_sha256"], **{handoff_helper_name: handoff_helper_sha})
    if recovery_helper_sha is not None:
        if not isinstance(recovery_helper_sha, str) or not SHA.fullmatch(recovery_helper_sha):
            raise ValueError("recovery_helper_pin_invalid")
        helpers["recover_replication_handoff.py"] = recovery_helper_sha
    if amendment.get("helpers_sha256") != helpers:
        raise ValueError("resource_helper_bytes_mismatch")
    intent, intent_raw = _resource_blob(amendment.get("intent"))
    receipt, receipt_raw = _resource_blob(amendment.get("receipt"))
    recovery, recovery_raw = _resource_blob(amendment.get("recovery"))
    if recovery is not None and recovery_helper_sha is None:
        raise ValueError("recovery_evidence_requires_explicit_helper_pin")
    uid = amendment.get("remote_uid")
    if type(uid) is not int or uid < 0 or not isinstance(amendment.get("processes"), list):
        raise ValueError("resource_process_inventory_invalid")
    wrappers = []
    for info in amendment["processes"]:
        if (not isinstance(info, dict) or type(info.get("pid")) is not int or info["pid"] <= 0
                or type(info.get("starttime")) is not int or info["starttime"] <= 0):
            raise ValueError("resource_process_identity_invalid")
        if (info.get("uid") == uid and info.get("state") in ("R", "S", "D", "T", "t", "I") and info.get("python_matches") is True
                and _controller_argv(info.get("argv"), remote_root, shared=True, policy_sha=RESOURCE_POLICY_SHA)):
            wrappers.append(info)
    if len(wrappers) > 1:
        raise ValueError("multiple_shared_controllers")
    expected = {"protocol_sha256": PROTOCOL_SHA, "resource_policy_sha256": RESOURCE_POLICY_SHA,
                "entrypoint_sha256": helpers["run_shared_position_replication.py"],
                "handoff_helper_sha256": handoff_helper_sha, "no_descendants_at_gate": True,
                "ledger_mutations_performed": False}
    for value, schema in ((intent, "state-position-resource-handoff-intent-v1"),
                          (receipt, "state-position-resource-handoff-receipt-v1")):
        if value is None:
            continue
        if value.get("schema") != schema or any(type(value.get(k)) is not type(v) or value[k] != v for k, v in expected.items()):
            raise ValueError("resource_handoff_identity_mismatch")
        original = value.get("old_controller", {})
        if (type(original.get("pid")) is not int or original["pid"] <= 0 or original.get("uid") != uid
                or type(original.get("starttime")) is not int or original["starttime"] <= 0
                or not _controller_argv(original.get("argv"), remote_root, shared=False, policy_sha=RESOURCE_POLICY_SHA)
                or type(value.get("successor_pid")) is not int or value["successor_pid"] <= 0):
            raise ValueError("resource_handoff_process_binding_mismatch")
        before = value.get("before", {})
        if (before.get("decision") != "handoff" or not all(SHA.fullmatch(before.get(k, "")) for k in ("ledger_sha256", "progress_sha256"))):
            raise ValueError("resource_handoff_boundary_missing")
    if receipt is not None:
        if (intent is None or any(receipt.get(k) != v for k, v in intent.items() if k != "schema")
                or receipt.get("status") != "ready_to_exec_pinned_wrapper"
                or receipt.get("old_controller_exit_confirmed") is not True
                or receipt.get("daemon_lock_release_confirmed") is not True
                or receipt.get("ledger_after_sha256") != receipt["before"]["ledger_sha256"]):
            raise ValueError("resource_receipt_intent_binding_mismatch")
    if recovery is not None:
        if intent is None or receipt is not None:
            raise ValueError("recovery_requires_original_intent_and_no_original_receipt")
        recovery_expected = {
            "schema": "state-position-resource-handoff-recovery-v1",
            "original_intent_sha256": hashlib.sha256(intent_raw).hexdigest(),
            "recovery_helper_sha256": recovery_helper_sha,
            "protocol_sha256": PROTOCOL_SHA, "resource_policy_sha256": RESOURCE_POLICY_SHA,
            "entrypoint_sha256": helpers["run_shared_position_replication.py"],
            "status": "ready_to_exec_pinned_wrapper", "ledger_mutations_performed": False,
            "no_batch_processes_confirmed": True, "daemon_lock_acquired": True,
            "authorization": "user_requested_safe_recovery_20261110"}
        if any(type(recovery.get(k)) is not type(v) or recovery[k] != v for k, v in recovery_expected.items()):
            raise ValueError("recovery_identity_or_evidence_mismatch")
        if json.dumps(recovery.get("before"), sort_keys=True) != json.dumps(intent["before"], sort_keys=True):
            raise ValueError("recovery_original_boundary_mismatch")
        if (type(recovery.get("successor_pid")) is not int or recovery["successor_pid"] <= 0
                or type(recovery.get("successor_starttime")) is not int or recovery["successor_starttime"] <= 0
                or type(recovery.get("successor_uid")) is not int or recovery["successor_uid"] != uid):
            raise ValueError("recovery_successor_identity_invalid")
        try:
            created = datetime.fromisoformat(recovery["created_at"])
            if created.tzinfo is None:
                raise ValueError("missing_timezone")
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("recovery_timestamp_invalid") from error
        if wrappers and any(wrappers[0][key] != recovery["successor_" + key] for key in ("pid", "starttime", "uid")):
            raise ValueError("shared_wrapper_recovery_identity_mismatch")
    active_receipt = recovery if recovery is not None else receipt
    if wrappers and (active_receipt is None or wrappers[0]["pid"] != active_receipt["successor_pid"]):
        raise ValueError("shared_wrapper_without_matching_receipt")
    old, shared = packet.get("old_session_running"), packet.get("shared_session_running")
    if type(old) is not bool or type(shared) is not bool:
        raise ValueError("resource_session_inventory_invalid")
    if recovery is not None and old:
        raise ValueError("recovery_conflicts_with_original_controller_session")
    valid_shared = bool(shared and active_receipt is not None and wrappers)
    if valid_shared:
        lifecycle = "shared_controller_verified"
    elif active_receipt is not None:
        lifecycle = "handoff_receipt_without_live_shared_controller"
    elif old:
        lifecycle = "waiting_for_safe_handoff"
    else:
        lifecycle = "original_controller_missing_no_verified_successor"
    status = {"lifecycle": lifecycle, "policy_sha256": RESOURCE_POLICY_SHA, "helpers_sha256": helpers,
              "intent_sha256": hashlib.sha256(intent_raw).hexdigest() if intent_raw is not None else None,
              "receipt_sha256": hashlib.sha256(receipt_raw).hexdigest() if receipt_raw is not None else None,
              "recovery_sha256": hashlib.sha256(recovery_raw).hexdigest() if recovery_raw is not None else None,
              "recovery_helper_sha256": recovery_helper_sha,
              "wrapper_controller_pid": wrappers[0]["pid"] if valid_shared else None,
              "wrapper_controller_starttime": wrappers[0]["starttime"] if valid_shared else None,
              "old_session_running": old, "shared_session_running": shared,
              "session_running": bool(old or valid_shared)}
    raw = {"resource-policy.json": policy_raw}
    if intent_raw is not None:
        raw["resource-handoff-intent.json"] = intent_raw
    if receipt_raw is not None:
        raw["resource-handoff-receipt.json"] = receipt_raw
    if recovery_raw is not None:
        raw["resource-handoff-recovery.json"] = recovery_raw
    return status, raw


def backup_archive(ssh, remote_root, backup_dir, row):
    destination = backup_dir / row["archive_name"]
    if destination.exists():
        count = verify_archive(destination, row)
    else:
        temporary = destination.with_suffix(destination.suffix + ".download")
        index = 1
        while temporary.exists():
            temporary = destination.with_suffix(destination.suffix + f".download-{index}"); index += 1
        remote = str(PurePosixPath(remote_root) / "archives" / row["archive_name"])
        fetch = "python3 -c " + shlex.quote("import shutil,sys; f=open(sys.argv[1],'rb'); shutil.copyfileobj(f,sys.stdout.buffer)") + " " + shlex.quote(remote)
        with temporary.open("xb") as handle:
            subprocess.run([*ssh, fetch], stdout=handle, stderr=subprocess.PIPE, timeout=300, check=True)
        count = verify_archive(temporary, row)
        if count != row["archive_members"]:
            raise ValueError("archive_member_count_mismatch")
        verify_result_in_archive(temporary, row)
        temporary.replace(destination)
    if count != row["archive_members"]:
        raise ValueError("archive_member_count_mismatch")
    verify_result_in_archive(destination, row)
    atomic_json(destination.with_suffix(destination.suffix + ".verified.json"),
                {"seed": row["seed"], "sha256": row["archive_sha256"], "verified_members": count})
    return count


def verify_result_in_archive(path, row):
    """Bind the accepted summary and checkpoint to the member-verified bytes."""
    with tarfile.open(path, "r:gz") as bundle:
        index = read_json_bytes(bundle.extractfile("archive-index.json").read())
        if (index.get("schema") != "state-position-replication-backup-v1"
                or index.get("seed") != row["seed"] or index.get("variant") != VARIANT):
            raise ValueError("archive_result_identity_mismatch")
        files = {entry["path"]: entry for entry in index["files"]}
        if (files.get("runs/segment_reset_2d/last.pt", {}).get("sha256") != row["checkpoint_sha256"]
                or files.get("config/source-config.json", {}).get("sha256") != row["source_config_sha256"]):
            raise ValueError("archive_checkpoint_or_config_binding_mismatch")
        captured = read_json_bytes(bundle.extractfile("results/accepted-original-metrics.json").read())
        if captured != row["accepted_result_without_archive"]:
            raise ValueError("archive_accepted_result_binding_mismatch")


def sync_packet(packet, policy, output, backup, ssh, remote_root, *, resource_policy=None,
                handoff_helper_name="handoff_replication_resources.py", handoff_helper_sha=HANDOFF_HELPER_SHA,
                recovery_helper_sha=None):
    """Consume a read-only export; independently retain each failure and original."""
    rows, completed, verified, errors = [], [], [], {}
    resource_status = None
    try:
        validate_control(packet)
        validate_post_index(packet.get("post_evaluations", {}), policy)
        if resource_policy is not None:
            resource_status, metadata = resource_lifecycle(packet, resource_policy, remote_root,
                handoff_helper_name=handoff_helper_name, handoff_helper_sha=handoff_helper_sha,
                recovery_helper_sha=recovery_helper_sha)
            folder = output / "resource-amendment"
            folder.mkdir(exist_ok=True)
            for name, raw in metadata.items():
                accept_result(folder / name, raw)
    except (TypeError, ValueError) as error:
        errors["protocol_or_control"] = str(error)
        resource_status = None
    if not errors:
        seen = set()
        for item in packet.get("records", []):
            seed = item.get("seed")
            try:
                if type(seed) is not int or seed not in SEEDS or seed in seen:
                    raise ValueError("duplicate_or_unapproved_result_seed")
                seen.add(seed)
                raw = base64.b64decode(item["result"], validate=True)
                if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                    raise ValueError("export_result_bytes_mismatch")
                row = validate_result(read_json_bytes(raw), seed, policy)
                accept_result(output / "results" / f"seed-{seed}.json", raw)
                rows.append(row); completed.append(seed)
                backup_archive(ssh, remote_root, backup, row)
                verified.append(seed)
            except (KeyError, TypeError, OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
                errors[str(seed)] = str(error) if isinstance(error, ValueError) else type(error).__name__
    summary = {"schema": "state-position-replication-sync-v1", "synced_at": datetime.now(timezone.utc).isoformat(),
               "protocol_sha256": PROTOCOL_SHA, "progress": packet.get("progress", {}),
               "attempts": packet.get("attempts", {}), "run_status": packet.get("run_status", {}),
               "session_running": (resource_status["session_running"] if resource_status is not None
                                   else False if resource_policy is not None else packet.get("session_running")),
               "old_session_running": packet.get("old_session_running", packet.get("session_running")),
               "shared_session_running": packet.get("shared_session_running", False),
               "resource_amendment": resource_status,
               "stop_requested": packet.get("stop_requested"),
               "seed_stop_requested": packet.get("seed_stop_requested", []),
               "completed_seeds": sorted(completed), "archives_verified_seeds": sorted(verified), "backup_errors": errors,
               "post_evaluations": packet.get("post_evaluations", {}),
               "post_evaluations_backup_status": "not_backed_up_by_this_sync",
               "fresh_panel_semantic_acceptance": "pending_independent_validation",
               "final_acceptance_complete": False,
               "scope": "Read-only original-result/archive sync; no new training, paper figures, or final fresh-panel acceptance."}
    atomic_json(output / "status.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--backup-dir", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=REPO / "runs/argon-loop/round-002/replication")
    parser.add_argument("--protocol", type=Path, default=REPO / "configs/state-position-replication-20261110-v2.json")
    parser.add_argument("--resource-policy", type=Path, help="Optional pinned resource amendment; does not change training protocol")
    parser.add_argument("--handoff-helper-name", choices=("handoff_replication_resources.py", "handoff_replication_resources_v2.py"),
                        default="handoff_replication_resources.py")
    parser.add_argument("--handoff-helper-sha256", default=HANDOFF_HELPER_SHA)
    parser.add_argument("--recovery-helper-sha256", help="Explicit pin for separately authorized failed-handoff recovery")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", args.host):
        parser.error("host must be an SSH alias or hostname")
    remote = PurePosixPath(args.remote_root)
    if not remote.is_absolute() or ".." in remote.parts:
        parser.error("remote root must be an absolute nonescaping POSIX path")
    if sha(args.protocol) != PROTOCOL_SHA:
        raise ValueError("local_protocol_identity_mismatch")
    policy = read_json_bytes(args.protocol.read_bytes())
    resource_policy = None
    if args.recovery_helper_sha256 is not None and (args.resource_policy is None or not SHA.fullmatch(args.recovery_helper_sha256)):
        raise ValueError("recovery_requires_resource_policy_and_valid_helper_pin")
    if args.resource_policy is not None:
        if sha(args.resource_policy) != RESOURCE_POLICY_SHA:
            raise ValueError("local_resource_policy_identity_mismatch")
        resource_policy = read_json_bytes(args.resource_policy.read_bytes())
        if not SHA.fullmatch(args.handoff_helper_sha256):
            raise ValueError("local_handoff_helper_pin_invalid")
    output, backup = args.output.resolve(), args.backup_dir.resolve()
    (output / "results").mkdir(parents=True, exist_ok=True); backup.mkdir(parents=True, exist_ok=True)
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=2", args.host]
    command = "python3 -c " + shlex.quote(EXPORT) + " " + shlex.quote(args.remote_root)
    if resource_policy is not None:
        command += " " + shlex.quote(RESOURCE_POLICY_SHA) + " " + shlex.quote(args.handoff_helper_name)
        if args.recovery_helper_sha256 is not None:
            command += " " + shlex.quote(args.recovery_helper_sha256)
    try:
        packet = read_json_bytes(subprocess.run([*ssh, command], text=True, capture_output=True, timeout=120, check=True).stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        atomic_json(output / "sync-error.json", {"status": "sync_failed", "observed_at": datetime.now(timezone.utc).isoformat(),
                                               "error_type": type(error).__name__, "last_successful_status_preserved": True})
        return 1
    summary = sync_packet(packet, policy, output, backup, ssh, args.remote_root,
                          resource_policy=resource_policy, handoff_helper_name=args.handoff_helper_name,
                          handoff_helper_sha=args.handoff_helper_sha256, recovery_helper_sha=args.recovery_helper_sha256)
    print(json.dumps({k: summary[k] for k in ("completed_seeds", "archives_verified_seeds", "backup_errors", "final_acceptance_complete")}))
    return 1 if summary["backup_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
