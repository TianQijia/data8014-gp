"""Build audited 2D-study datasets using the project executor and exact BDD classes."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from data8014.data import _record, _rng, _sample_inputs
from data8014.task import INPUT_LENGTHS, audit_templates, template_probabilities


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def rows(path):
    with path.open(encoding="utf8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write(path, items):
    with path.open("x", encoding="utf8", newline="\n") as handle:
        for row in items:
            handle.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    return {"rows": len(items), "sha256": sha(path)}


def setup(audit):
    broad = audit["broad"]
    tc = [p for p in broad if "CC" not in p]
    cc = [p for p in broad if "TC" not in p]
    all_programs = [p for p in audit["function_ids"] if p]
    candidates = [p for p in all_programs if p.count("C") >= 2]
    less = [p for p in all_programs if p.count("C") <= 1]
    held = [p for p in candidates if not any(len(q) < len(p) and audit["function_ids"][q] == audit["function_ids"][p] for q in less)]
    held_ids = {audit["function_ids"][p] for p in held}
    removed = [p for p in less if audit["function_ids"][p] in held_ids]
    train = [p for p in less if p not in removed]
    assert all("RC" not in p for p in tc + cc)
    assert all(set(p[i-1] for i,c in enumerate(p) if i and c == "C") <= {"T"} for p in tc)
    assert all(set(p[i-1] for i,c in enumerate(p) if i and c == "C") <= {"C"} for p in cc)
    assert {audit["function_ids"][p] for p in train}.isdisjoint(held_ids)
    return {"tc_only": tc, "cc_only": cc, "at_most_one_c": train}, held, removed, sorted(set(candidates) - set(held))


def generate(source, output):
    source = source.resolve()
    existing = json.loads((source / "manifest.json").read_text(encoding="utf8"))
    for name in ("train_broad.jsonl", "test_heldout.jsonl", "test_seen.jsonl", "validation_seen.jsonl"):
        if sha(source / name) != existing["files"][name]["sha256"]:
            raise ValueError("source manifest mismatch: " + name)
    audit = audit_templates()
    groups, multi, removed, aliases = setup(audit)
    original_train = rows(source / "train_broad.jsonl")
    seen = rows(source / "test_seen.jsonl")
    val = rows(source / "validation_seen.jsonl")
    held = rows(source / "test_heldout.jsonl")
    assert len(original_train) == 8192
    output.mkdir(parents=True, exist_ok=False)
    audit_result = {
        "method": audit["method"], "input_lengths": list(INPUT_LENGTHS),
        "source_data_version": audit["version"], "source_manifest_sha256": sha(source / "manifest.json"),
        "train_templates": groups, "multi_c_heldout": multi,
        "multi_c_heldout_removed_shorter_alias": {p: [q for q in audit["function_ids"] if q.count("C") <= 1 and len(q) < len(p) and audit["function_ids"][p] == audit["function_ids"][q]] for p in aliases},
        "multi_c_training_removed_heldout_alias": {p: [q for q in multi if audit["function_ids"][p] == audit["function_ids"][q]] for p in removed},
        "position_coverage": {}, "heldout_subsets": {
            "pure_rc_no_cc_tc": [p for p in audit["heldout"] if "CC" not in p and "TC" not in p],
            "rc_no_cc": [p for p in audit["heldout"] if "CC" not in p],
            "rc_all": audit["heldout"],
        },
        "uniformity_note": "R and T preserve an exactly uniform population distribution; finite datasets and overlap-rejection do not guarantee exact uniformity.",
        "training_sampling": "original 1/(2 mean C count) group mass per program length; each arm shares the original 8192 input strings and lengths",
    }
    files={}
    for name, templates in groups.items():
        target=output/name
        target.mkdir()
        probs=template_probabilities(templates)
        for pos in range(1,5):
            eligible=[p for p in templates if len(p)>=pos and p[pos-1]=="C"]
            audit_result["position_coverage"].setdefault(name,{})[str(pos)]=eligible
        rng = _rng(existing["config"]["seed"], "core_three_questions:"+name+":programs")
        programs=list(probs)
        weights=list(probs.values())
        train=[]
        for i, source_row in enumerate(original_train):
            program=rng.choices(programs, weights=weights, k=1)[0]
            train.append(_record(source_row["input"], program, "train_broad", f"train:{i}", 1/len(original_train), audit))
        if name != "at_most_one_c":
            test_seen,validation,test_heldout=seen,val,held
        else:
            allowed=set(templates)
            def filtered(source_rows):
                selected=[dict(r) for r in source_rows if r["program"] in allowed]
                total=sum(r["weight"] for r in selected)
                for r in selected:r["weight"] /= total
                return selected
            test_seen,validation=filtered(seen),filtered(val)
            excluded={r["input"] for r in train+test_seen+validation}
            classes=defaultdict(list)
            for p in multi:classes[audit["function_ids"][p]].append(p)
            test_heldout=[]
            for fid, templates_for_function in sorted(classes.items()):
                for length in INPUT_LENGTHS:
                    label=f"multi_c_heldout:{fid}:n{length}"
                    inputs=_sample_inputs(length,8,_rng(existing["config"]["seed"],label),excluded)
                    excluded.update(inputs)
                    for i,value in enumerate(inputs):
                        for p in templates_for_function:
                            row=_record(value,p,"test_heldout",f"{label}:{i}",1/len(classes)/len(templates_for_function)/len(INPUT_LENGTHS)/len(inputs),audit)
                            states=execute_states = row["states"]
                            positions=[j for j,c in enumerate(p) if c=="C"]
                            k=positions[1]
                            row["second_c_active"] = states[k] != states[k-1]
                            test_heldout.append(row)
        train_values={r["input"] for r in train}
        eval_values={r["input"] for r in test_seen+validation+test_heldout}
        if train_values & eval_values:raise ValueError(name+" training/test overlap")
        arms={"train_broad.jsonl":train,"test_seen.jsonl":test_seen,"validation_seen.jsonl":validation,"test_heldout.jsonl":test_heldout}
        arm_files={k:write(target/k,v) for k,v in arms.items()}
        manifest={"version":audit["version"],"config":existing["config"],"files":arm_files,"name":name,
                  "source_manifest_sha256":sha(source/"manifest.json"),"generator_sha256":sha(Path(__file__)),
                  "templates":templates,"template_probabilities":probs,"generated_at_utc":datetime.now(timezone.utc).isoformat(),
                  "train_program_counts":dict(sorted(Counter(r["program"] for r in train).items())),
                  "train_c_total":sum(r["program"].count("C") for r in train),
                  "train_c_position_counts":{str(i):sum(len(r["program"])>=i and r["program"][i-1]=="C" for r in train) for i in range(1,5)},
                  "split_input_overlap_train_vs_all_evaluation":0}
        (target/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf8")
        files[name]=manifest
    (output/"audit.json").write_text(json.dumps(audit_result,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(json.dumps({"output":str(output),"counts":{k:len(v) for k,v in groups.items()},"multi_heldout":len(multi),"removed_train":len(removed),"discarded":len(aliases),"audited":audit_result["position_coverage"]},ensure_ascii=False))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    generate(a.source,a.output)
