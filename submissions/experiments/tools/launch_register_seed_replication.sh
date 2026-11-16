#!/bin/sh
# Three fixed lanes; configure all paths and physical GPU UUIDs through environment.
set -eu
: "${ROOT:?set ROOT to the shared batch directory}"
: "${PYTHON:?set PYTHON to the worker Python executable}"
: "${SOURCE:?set SOURCE to the frozen source directory}"
: "${DATA:?set DATA to the verified dataset directory}"
: "${CONFIG:?set CONFIG to the frozen training config outside SOURCE}"
: "${PLAN:?set PLAN to the replication plan}"
: "${CONTROLLER:?set CONTROLLER to the frozen controller}"
: "${GPU0:?set GPU0 to the first physical GPU UUID}"
: "${GPU2:?set GPU2 to the second physical GPU UUID}"
: "${GPU7:?set GPU7 to the third physical GPU UUID}"

[ "$GPU0" != "$GPU2" ] && [ "$GPU0" != "$GPU7" ] && [ "$GPU2" != "$GPU7" ] || { echo 'GPU UUIDs must be distinct' >&2; exit 1; }
command -v nice >/dev/null
command -v ionice >/dev/null
mkdir -p "$ROOT"
LOCK="$ROOT/.coordinator-lock"
mkdir "$LOCK" || { echo 'coordinator already active or stale lock needs inspection' >&2; exit 1; }
interrupted=0
on_signal() { interrupted=1; : > "$ROOT/STOP"; }
trap on_signal INT TERM
trap 'rmdir "$LOCK"' 0

# Publish complete, byte-pinned plan metadata before any worker can read it.
"$PYTHON" - "$ROOT" "$PLAN" "$CONTROLLER" "$CONFIG" <<'PY'
import hashlib, json, os, pathlib, sys, tempfile
root, plan, controller, config = map(pathlib.Path, sys.argv[1:])
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
pins = [(plan, '72a546fabcb10a4e0ca122e50111278e9198cc38f4fcc71ad14f6089cf271ef1'),
        (controller, '43bab961eacc63b666fd232278d861c93f6409071181efdfcf3102847be98125'),
        (config, '453b5ed57056be9ecff1be1080e2ca020659eb0d0416cb9b8cc33900c3855aa2')]
for path, expected in pins:
    if sha(path) != expected: raise SystemExit('pin mismatch: ' + str(path))
value = {'sha256': pins[0][1], 'plan': json.loads(plan.read_text(encoding='utf-8'))}
target = root / 'plan.json'
if target.exists():
    if json.loads(target.read_text(encoding='utf-8')) != value: raise SystemExit('batch plan mismatch')
else:
    fd, temp = tempfile.mkstemp(prefix='.plan-', dir=root)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(value, f, indent=2, sort_keys=True); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.link(temp, target)  # atomic, refuses an existing destination
    finally:
        os.unlink(temp)
PY

run_lane() {
    phase=$1 gpu=$2 first=$3 second=$4
    for seed in "$first" "$second"; do
        [ ! -e "$ROOT/STOP" ] || return 1
        mkdir -p "$ROOT/coordinator-logs"
        # Unique create-only logs preserve earlier attempts; the controller alone decides whether work may run.
        log=$(mktemp "$ROOT/coordinator-logs/${phase}-seed${seed}.XXXXXX.log") || { : > "$ROOT/STOP"; return 1; }
        if ! OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 nice -n 10 ionice -c 3 "$PYTHON" "$CONTROLLER" \
            --root "$ROOT" --plan "$PLAN" --source "$SOURCE" --data "$DATA" --config "$CONFIG" \
            --gpu "$gpu" --seed "$seed" --phase "$phase" >> "$log" 2>&1; then
            echo "worker failed: $phase seed $seed; see $log" >&2
            : > "$ROOT/STOP"
            return 1
        fi
    done
}

run_phase() {
    phase=$1
    run_lane "$phase" "$GPU0" 45 48 & p1=$!
    run_lane "$phase" "$GPU2" 46 49 & p2=$!
    run_lane "$phase" "$GPU7" 47 50 & p3=$!
    failure=0
    for pid in "$p1" "$p2" "$p3"; do
        # A signal can interrupt wait; retain the coordinator lock until the lane exits.
        while :; do
            if wait "$pid"; then break; else status=$?; fi
            if [ "$status" -gt 128 ] && kill -0 "$pid" 2>/dev/null; then continue; fi
            failure=1; break
        done
    done
    [ "$failure" -eq 0 ] && [ "$interrupted" -eq 0 ] && [ ! -e "$ROOT/STOP" ]
}

run_phase validation || { echo 'validation phase incomplete; tests not launched' >&2; exit 1; }
"$PYTHON" - "$CONTROLLER" "$PLAN" "$ROOT" <<'PY'
import importlib.util, json, pathlib, sys
spec=importlib.util.spec_from_file_location('frozen_replication_controller',sys.argv[1])
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
if not m.gate_open(pathlib.Path(sys.argv[3]), json.loads(pathlib.Path(sys.argv[2]).read_text(encoding='utf-8'))):
    raise SystemExit('global validation gate remains closed; tests not launched')
PY
[ ! -e "$ROOT/STOP" ] || { echo 'STOP present; tests not launched' >&2; exit 1; }
run_phase test || { echo 'test phase incomplete' >&2; exit 1; }
"$PYTHON" - "$CONTROLLER" "$PLAN" "$ROOT" <<'PY'
import importlib.util, json, pathlib, sys
spec=importlib.util.spec_from_file_location('frozen_replication_controller',sys.argv[1])
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
root=pathlib.Path(sys.argv[3]); plan=json.loads(pathlib.Path(sys.argv[2]).read_text(encoding='utf-8'))
if not all(m.done_valid(root, name, stage) for name, stage in m.tasks(plan, 'test')):
    raise SystemExit('test grid incomplete; inspect task intents')
PY
echo 'All three lanes completed both phases.'
