"""Bounded CPU audit of trusted 2D-PE generation metadata independence.

Only this project's hash-verified checkpoint is loaded; archives are not
extracted. No parameter updates, network calls, or new training are performed.
"""
import argparse
import copy
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tarfile


HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
REVISION = "d9f21d560cbfe7f10080b313c220ab800712de4e"
SOURCE = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"
DATA_SHA = "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"
SOURCE_PATHS = ("src/data8014/model.py", "src/data8014/formatting.py", "src/data8014/evaluate.py",
                "src/data8014/train.py", "src/data8014/task.py", "src/data8014/runtime.py",
                "configs/state-segment_reset_2d-30000.json", "configs/formal-30000-candidate.json",
                "configs/state-pe-ablation-20261110.json")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def module_from_path(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_sources():
    """Allow checkout EOL conversion only; executing core must equal frozen Git."""
    hashes = {}
    for name in SOURCE_PATHS:
        actual = (REPO / name).read_bytes().replace(b"\r\n", b"\n")
        frozen = subprocess.check_output(["git", "-C", str(REPO), "show", f"{REVISION}:{name}"], stderr=subprocess.DEVNULL)
        if actual != frozen:
            raise ValueError("Executing source differs from frozen PE checkout: " + name)
        hashes[name] = digest(actual)
    return hashes


def visible_target_length(record):
    # R/T/C preserve length. L output strings, L-1 pipes, and one EOS.
    return len(record["input"]) * len(record["program"]) + len(record["program"]) - 1 + 1


def fake_truth(record):
    """Change truth strings and a boundary, preserving the total generation cap."""
    if len(record["program"]) < 2:
        raise ValueError("Boundary-shift audit requires at least two State segments")
    fake = copy.deepcopy(record)
    mapping = str.maketrans("abcd", "bcda")
    states = [state.translate(mapping) for state in record["states"]]
    states[0] += "a"
    states[1] = states[1][:-1]
    fake["states"], fake["answer"] = states, states[-1]
    return fake


def select_panel(records):
    groups = {(n, depth): [] for n in range(8, 17) for depth in (2, 3, 4)}
    for record in records:
        key = record["length"], record["program_length"]
        if key in groups and len(groups[key]) < 2:
            groups[key].append(record)
    if any(len(items) != 2 for items in groups.values()):
        raise ValueError("The fixed first-two-rows panel is incomplete")
    return [record for key in sorted(groups) for record in groups[key]]


def verify_tokens_unchanged(original, changed):
    if len(original) != len(changed) or not original:
        raise ValueError("Generation panel sizes differ")
    mismatch = []
    for i, (left, right) in enumerate(zip(original, changed)):
        if left["id"] != right["id"] or left["generated_token_ids"] != right["generated_token_ids"]:
            mismatch.append(i)
    if mismatch:
        raise ValueError(f"Generated tokens depend on fake gold metadata at panel rows {mismatch}")
    return len(original)


def initialization_check(torch, Decoder, config, seeds=(102, 103, 104)):
    baseline_config = {key: value for key, value in config.items() if key != "position_encoding"}
    before = torch.get_rng_state()
    result = []
    try:
        for seed in seeds:
            torch.manual_seed(seed)
            baseline = Decoder(baseline_config)
            baseline_rng = torch.get_rng_state().clone()
            torch.manual_seed(seed)
            variant = Decoder(config)
            variant_rng = torch.get_rng_state().clone()
            common = {name: tensor for name, tensor in baseline.state_dict().items() if name != "positions.weight"}
            variant_state = variant.state_dict()
            equal = all(torch.equal(value, variant_state[name]) for name, value in common.items())
            local_table_equal = torch.equal(baseline.positions.weight, variant.positions.weight)
            rng_equal = torch.equal(baseline_rng, variant_rng)
            order_baseline, order_variant = list(range(8192)), list(range(8192))
            random.Random(seed).shuffle(order_baseline)
            random.Random(seed).shuffle(order_variant)
            if not equal or not local_table_equal or not rng_equal or order_baseline[:128] != order_variant[:128]:
                raise ValueError("Step-zero initialization/RNG/minibatch matching failed")
            result.append({"seed": seed, "step_zero_non_pe_parameter_tensors_equal": equal,
                           "shared_non_pe_tensor_count": len(common),
                           "initial_local_and_absolute_position_tables_equal": local_table_equal,
                           "post_initialization_cpu_torch_rng_equal": rng_equal,
                           "first_minibatch_index_sha256": digest(json.dumps(order_baseline[:128], separators=(",", ":")).encode()),
                           "first_minibatch_index_equal": True, "training_updates_performed": 0,
                           "baseline_parameters": sum(p.numel() for p in baseline.parameters()),
                           "variant_parameters": sum(p.numel() for p in variant.parameters())})
    finally:
        torch.set_rng_state(before)
    return result


def audit(archive_path, result_path, data_path):
    sources = verify_sources()
    sync = module_from_path(HERE.with_name("sync_position_encoding_batch.py"), "generation_audit_pins")
    policy_path = REPO / "configs/state-pe-ablation-20261110.json"
    if sync.sha(policy_path) != sync.PROTOCOL_SHA:
        raise ValueError("Frozen PE protocol differs")
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    result_bytes = result_path.read_bytes()
    result = json.loads(result_bytes)
    if result.get("variant") != "segment_reset_2d" or result.get("source_revision") != REVISION or result.get("source_sha256") != SOURCE:
        raise ValueError("Expected the accepted seed-101 2D result")
    descriptor = sync.validate_result(result, "segment_reset_2d", policy)
    members = sync.verify_archive(archive_path, descriptor)
    if members != result["archive"]["verified_members"]:
        raise ValueError("Archive member count differs")
    data_bytes = data_path.read_bytes()
    if digest(data_bytes) != DATA_SHA:
        raise ValueError("Original held-out data differs")
    records = [json.loads(line) for line in data_bytes.decode("utf-8").splitlines()]
    if len(records) != 15552 or any(r["split"] != "test_heldout" for r in records):
        raise ValueError("Original held-out row count/split differs")
    with tarfile.open(archive_path, "r:gz") as archive:
        index = {entry["path"]: entry for entry in json.load(archive.extractfile("archive-index.json"))["files"]}
        name = "runs/segment_reset_2d/last.pt"
        checkpoint_bytes = archive.extractfile(name).read()
        if digest(checkpoint_bytes) != result["checkpoint_sha256"] or index[name]["sha256"] != result["checkpoint_sha256"]:
            raise ValueError("Trusted checkpoint SHA differs")
    # Deserialization is deliberately after all archive/checkpoint byte checks.
    import torch
    torch.set_num_threads(4)
    sys.path.insert(0, str(REPO / "src"))
    model_module = importlib.import_module("data8014.model")
    formatting = importlib.import_module("data8014.formatting")
    evaluator = importlib.import_module("data8014.evaluate")
    for module in (model_module, formatting, evaluator):
        if not Path(module.__file__).resolve().is_relative_to((REPO / "src").resolve()):
            raise ValueError("Imported inference library is outside the verified checkout")
    checkpoint = torch.load(io.BytesIO(checkpoint_bytes), map_location="cpu", weights_only=False)
    expected = {"config": result["config"], "condition": "state", "step": 30000,
                "source_sha256": SOURCE, "data_manifest_sha256": policy["manifest_sha256"],
                "data_sha256": "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a",
                "vocabulary": list(formatting.VOCAB)}
    if any(checkpoint.get(key) != value for key, value in expected.items()):
        raise ValueError("Trusted checkpoint provenance/config differs")
    if any(len(formatting.target_ids(r, "state")[0]) != visible_target_length(r) for r in records):
        raise ValueError("Gold target cap differs from visible input/program length formula")
    panel = select_panel(records)
    changed = [fake_truth(r) for r in panel]
    if any(formatting.prompt_ids(a) != formatting.prompt_ids(b)
           or len(formatting.target_ids(a, "state")[0]) != len(formatting.target_ids(b, "state")[0])
           or len(a["states"][0]) == len(b["states"][0]) for a, b in zip(panel, changed)):
        raise ValueError("Fake-label panel failed to preserve prompt/budget or change boundaries")
    model = model_module.Decoder(result["config"]["model"])
    model.load_state_dict(checkpoint["model"], strict=True)
    model.eval()
    original_outputs = evaluator.greedy_predictions(model, panel, "state", device="cpu", batch_size=16, progress=False)
    fake_outputs = evaluator.greedy_predictions(model, changed, "state", device="cpu", batch_size=16, progress=False)
    verified_rows = verify_tokens_unchanged(original_outputs, fake_outputs)
    matching = initialization_check(torch, model_module.Decoder, result["config"]["model"])
    if (verify_sources() != sources or data_path.read_bytes() != data_bytes or result_path.read_bytes() != result_bytes
            or sync.sha(archive_path) != descriptor["archive_sha256"]):
        raise ValueError("Inputs or verified sources changed during audit")
    selected_ids = [r["id"] for r in panel]
    return {"schema": "position-generation-metadata-audit-v1", "status": "completed",
            "model_variant": "segment_reset_2d", "seed": 101, "source_revision": REVISION,
            "source_sha256": SOURCE, "core_sources_sha256_lf": sources,
            "audit_tool_sha256_lf": digest(HERE.read_bytes().replace(b"\r\n", b"\n")),
            "checkpoint_sha256": result["checkpoint_sha256"], "result_sha256": digest(result_bytes),
            "archive_sha256": descriptor["archive_sha256"], "archive_members_verified": members,
            "data_sha256": DATA_SHA, "device": "cpu", "local_torch": torch.__version__,
            "local_python": sys.version.split()[0], "threads": 4, "training_updates_performed": 0,
            "visible_budget_formula": "n*L + L-1 + 1 = L*(n+1)", "budget_identity_original_rows": len(records),
            "panel_selection": "First two original file-order rows for each input length8..16 x program length2..4; no model-output selection",
            "panel_rows": len(panel), "panel_unique_input_clusters": len({(r['function_id'], r['length'], r['sample_id']) for r in panel}),
            "panel_ids_sha256": digest(json.dumps(selected_ids, separators=(",", ":")).encode()),
            "metadata_mutation": "Rotate truth characters and move one character from second to first target segment, preserving total target length and prompt",
            "token_identical_rows": verified_rows, "token_mismatches": 0, "fake_score_compared_to_original_em": False,
            "step_zero_checks": matching,
            "limitations": ["Bounded 54-row CPU audit, not an exhaustive proof of absence of every leakage channel.",
                            "Gold metadata content/boundaries are changed while total generation cap is held fixed; unequal caps would be a different test.",
                            "Does not require CPU outputs to reproduce historical CUDA tokens bit-for-bit.",
                            "Step-zero shared weights/RNG are matched; different PE may legitimately produce different gradients and step-one weights.",
                            "One fitted model and selected known-domain length/depth cells; no new accuracy or seed-robustness claim.",
                            "The model has additional segment parameters and a changed inductive bias; this audit does not isolate their causal contributions."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--result", "--results", dest="result", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.archive, args.result, args.data)
    payload = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    if args.output.exists() and args.output.read_bytes() != payload:
        raise ValueError("Existing audit differs; use a new output file")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(payload)
    print(json.dumps({"status": result["status"], "panel_rows": result["panel_rows"],
                      "token_identical_rows": result["token_identical_rows"], "token_mismatches": result["token_mismatches"]}))


if __name__ == "__main__":
    main()
