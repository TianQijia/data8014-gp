# Length and supervision placement in the string task

Two experiments address the held-out order reverse-then-substitute (RC). The length evaluation reuses nine published Broad 2D models. The placement experiment trains step-1 State, step-2 State and a shared Filler on the same examples and minibatch order for each of seeds 102, 103 and 104. The reused seed labels pair policies within each study. The new placement trajectories have a different training population and budget.

## Restore the inputs

Use the repository's Python setup from the [project README](../../../../../README.md). The checkpoint [Release](https://github.com/TianQijia/data8014-gp/releases/tag/paired-2d-conditions-20261110) includes nine files and `SHA256SUMS.txt`. Their individual hashes also appear in the [paired study](../../research10/paired-2d-conditions-20261110/paired-results.json). Direct and Filler came from the cached training runs. The three State checkpoints came from the earlier State runs. All completed 30,000 updates on the same Broad file.

The [scientific-records Release](https://github.com/TianQijia/data8014-gp/releases/tag/experiments-20261107) contains the original extended test panels. Use the archive member directory `data/pilot-a3a5d1ce-s8015/`. The base generator reproduces the training rows, but its smaller test files do not identify the extended experiment. The pinned ZIP SHA-256 is `5a6ec1cf315043a1c377523bb3f3b74880a244cc40f3c1a890fab0da0361d3fc`. The extracted data manifest SHA-256 is `d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8`.

From the repository root, download both releases and extract the pinned files into an empty input directory.

```powershell
$inputs = 'runs/rtc-length-placement/inputs'
gh release download paired-2d-conditions-20261110 -R TianQijia/data8014-gp -D "$inputs/paired-2d-conditions-20261110"
gh release download experiments-20261107 -R TianQijia/data8014-gp -p cloud-scientific-records-20261107.zip -D $inputs
Get-FileHash "$inputs/cloud-scientific-records-20261107.zip" -Algorithm SHA256
python -m zipfile -e "$inputs/cloud-scientific-records-20261107.zip" "$inputs/extracted"
Copy-Item -LiteralPath "$inputs/extracted/data/pilot-a3a5d1ce-s8015" -Destination "$inputs/cloud-pinned-data" -Recurse
```

## Frozen-checkpoint panel

At each length 14 through 19, rejection sampling retains 16 strings in each joint activity cell. An operation is active when C changes its input, evaluated after R and after T. This sampling gives 64 strings per length and 96 active C cases among 192 strings in each three-length band, for each predecessor. The same strings, including their gold R and T predecessors when used as new inputs, are disjoint from the training inputs. We test RC and two familiar orders. TC shares the second operation and RT shares the first. Changing order also changes which operation is executed, so the comparisons do not identify a general effect of novelty.

The 8,192 Broad training rows include 522 R, 511 T, 986 C, 305 RT, 193 TC and zero RC single-template occurrences. The existing symbolic alias audit covers lengths 8–16. At each of the six diagnostic lengths, every one of the 86 Broad templates yielded a different answer from RC on at least 32 of the 64 tested inputs. The per-template witness counts check distinguishability on this panel, including its longer strings.

Run the [evaluator](../../../tools/evaluate_length_composition.py) once per released checkpoint. The two-segment State and Filler prompts, including the four-token decoding allowance, need at most 67 input positions on this panel. The largest trained within-segment coordinate on non-padding tokens was 16. The decoder accepts 128 input positions. All length-panel scores weight strings equally within the stated group.

```powershell
$lengthRuns = 'runs/rtc-length-placement/length-composition'
foreach ($condition in 'state','direct','filler') {
    foreach ($seed in 102,103,104) {
        python submissions/experiments/tools/evaluate_length_composition.py --data-dir "$inputs/cloud-pinned-data" --checkpoint "$inputs/paired-2d-conditions-20261110/$condition-seed-$seed-last.pt" --condition $condition --seed $seed --output "$lengthRuns/$condition-$seed" --device cuda
    }
}
python submissions/experiments/tools/summarize_length_composition.py --data-dir "$inputs/cloud-pinned-data" --input-dir $lengthRuns --output "$lengthRuns/rescored.json"
```

The [per-seed results and token audit](length-composition.json) contain separate counts for exact answer, valid format and the first generated state at each length. At lengths 14–16 the three State models scored 186, 192 and 192 out of 192 on RC. With the same weights at lengths 17–19, every condition and every seed scored zero on RC, TC, RT and the single-operation probes. The same-prompt State continuations also scored zero after the gold first state was supplied. Separate model fits account for training-seed variation. Additional strings and forced prefixes are repeated observations of those fits.

The post hoc fields compare the emitted final answer at long lengths against two 16-character candidates. One executes the full input and then takes its first 16 output characters. The other executes the program on the first 16 characters of the actual operand. For isolated R the candidates differed on all 192 long strings. In seed order 102, 103, 104, State matched the first candidate 0, 0 and 0 times, and the second 187, 192 and 191 times. For C the candidates coincide because the rule only looks left. Of 87 cases where copying the supplied reversal would already be wrong within the first 16 characters, the correct 16-character output occurred 82, 87 and 87 times for isolated C and 81, 87 and 87 times when continuing in the original RC prompt. All still ended early.

Three State seed-102 examples illustrate distinct errors. IDs refer to `state-102/predictions.jsonl`; the original two-operation prompt is used for each gold-prefix continuation.

| Sample ID | Free RC behavior | Effect of supplying the correct reversal |
| --- | --- | --- |
| `length:16:0131` | Input `ccbcdbcacdbddabd` produced the wrong first state `dbaddddcacbdcbcc` and final `dbbddddcacbdcbcc`. | Supplying `dbaddbdcacbdcbcc` restored the correct final `dbbddbdcacbdcbcc`. Four of the six in-range final errors were rescued this way. |
| `length:16:0141` | Input `bdaaabddadbbdcda` produced the correct first state `adcdbbdaddbaaadb` but final `adcdbbddddbbaadb`. | The same continuation remained wrong. The correct answer is `adcdbbdaddbbaadb`. Two of the six in-range errors already had a correct first state. |
| `length:17:0192` | Input `baabdaaaabbabdacc` gave `cadbabbaaaadbaab` as the first state and `cadbbbbbaaadbbab` as the final. Each has 16 characters. | Supplying the full 17-character `ccadbabbaaaadbaab` produced `ccadbbbbbaaadbba`. This is the correct prefix of `ccadbbbbbaaadbbab`, missing its final character. |

## Matched placement policies

The original comparison of Coarse State seam-hit and seam-miss groups used different held-out templates and depths. Here all policies use the same 4,091 training rows with programs of depth three or four. The target is a single state, a separator, and the final string. Only the selected intermediate string differs between State policies. On 3,727 training rows the two states differ in content. Every target pair matches in segment length and answer placement. Replacing the state with filler makes both token sequences identical on every row.

Training uses the [6,000-update configuration](../../../../../configs/placement-6000.json). The held-out panel contains 6,912 rows across twelve programs that start with RC. The seen fit check uses 20,736 rows on 36 familiar programs of the same depths. Both evaluations condition the original generator weights on the retained rows. The primary contrast is the paired final-answer EM difference, step 1 minus step 2.

Use the task's CUDA-enabled Python for these commands. The measured system was Windows on an RTX 5060 with driver 595.95, Python 3.12.10, PyTorch 2.14.0+cu130, CUDA 13.0, and tqdm 4.67.1. Training used BF16 autocast, batch 128, CUDA-resident cached batches and eager execution. Evaluation used FP32, batch 64, greedy full-prefix decoding. This differs from the environment of the earlier Broad checkpoints. Each model has four layers, four heads, width 128, segment-reset 2D positions, a 14-symbol vocabulary and 829,696 parameters. The placement models save both their historical step-zero and final checkpoint including optimizer and RNG state.

```powershell
$placement = 'runs/placement-20261128'
python scripts/prepare_placement_data.py --source "$inputs/cloud-pinned-data" --output "$placement/data"
foreach ($seed in 102,103,104) {
    foreach ($policy in 'step1','step2','filler') {
        $checkpointDir = "$placement/seed$seed-$policy"
        $step = if ($policy -eq 'step2') { 'step2' } else { 'step1' }
        $condition = if ($policy -eq 'filler') { 'filler' } else { 'state' }
        python scripts/train_placement.py --config configs/placement-6000.json --data "$placement/data/train_$step.jsonl" --condition $condition --output $checkpointDir --device cuda --seed $seed --batching cached --cache-placement cuda --no-cuda-graph
        foreach ($split in 'seen','heldout') {
            python scripts/evaluate_placement.py --checkpoint "$checkpointDir/last.pt" --data "$placement/data/${split}_$step.jsonl" --output "$checkpointDir-$split" --device cuda --batch-size 64 --no-kv-cache --no-cuda-graph
        }
    }
}
python submissions/experiments/tools/verify_placement_results.py --root $placement --source "$inputs/cloud-pinned-data" --output "$placement/independent-verification-posthoc.json"
```

### Placement results

Weighted final-answer EM in percent. Step 1 prints the reversal on these held-out programs; step 2 must print the result of the unfamiliar RC composition. The last column is the primary paired difference in percentage points. The [raw-token verification](placement-results.json) also gives unweighted correct counts, original weight masses and weight/prediction file identities.

| Seed | Seen step 1 | Seen step 2 | Seen Filler | Held-out step 1 | Held-out step 2 | Held-out Filler | Held-out difference |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 102 | 90.46 | 95.45 | 67.02 | 65.75 | 1.21 | 13.61 | +64.54 |
| 103 | 94.43 | 86.59 | 84.77 | 66.97 | 0.10 | 16.44 | +66.87 |
| 104 | 84.17 | 86.43 | 87.98 | 32.07 | 11.03 | 3.66 | +21.04 |

Deleting the second instruction C changed the immediate state on 3,571 held-out rows. Later operations erased that difference on 1,137, leaving 2,434 rows on which the deletion changed the final oracle answer. Conditional on those rows, step 1 scored 43.34%, 43.28% and 17.07% across the three seeds, compared with 0.47%, 0.00% and 2.74% for step 2 and 5.67%, 4.54% and 0.69% for Filler. On all 6,912 rows, weighted accuracy of the model's own intermediate string was 95.45%, 87.34% and 94.93% for step 1 and 0.83%, 0.10% and 8.98% for step 2. The policies ask the model to learn different intermediate functions. This comparison estimates their total effect on the specified programs at 6,000 updates.

### Runtime and records

All three initial model states matched tensor-for-tensor within each seed. Non-padding input-plus-target token totals were 34,157,902, 34,158,326 and 34,158,085 per policy at seeds 102, 103 and 104. The frozen [training source](https://github.com/TianQijia/data8014-gp/tree/21347d86e530698d38500a529e97f10eee6814f8) was also saved in the run directory as `placement-source.zip`, SHA-256 `9d311bf1c98f800cb8a062bb376cecf3c4a28dda7a147a0a18966be7d6cc60f3`. Each length evaluation saved its own inference source ZIP. The aggregation checked the committed source bytes inside each ZIP across models.

For each of the nine training processes the peak current-device PyTorch allocation was 245,074,944 bytes and the peak reservation was 299,892,736 bytes. The wrapper interval, starting after imports and synchronized at the end, ranged from 48.60 to 54.18 seconds; the timed checkpoint writes accounted for 0.29–0.55 seconds. The trainer's own elapsed counter includes cache setup, updates, logging and checkpoint work. Isolated training-loop time, initialization time alone, CPU RSS and peak device-wide usage were not measured. These runs used a shared desktop GPU, one invocation per trajectory, with no separate warmup. Generation has separate process records. An initial length-evaluator setup attempt ended on a missing tqdm dependency before inference; the package was supplied locally and the completed runs used the checked checkpoint identities.

The placement execution ledger lists nine completed training processes and eighteen completed evaluation processes, each with exit code zero. The outer PowerShell queue returned exit code one after the final evaluation. Its cause remains undetermined. All eighteen expected prediction files were present and passed the independent per-row verification.

### Portable artifacts

The [file inventory](artifacts-manifest.json) records the sizes and SHA-256 hashes of two local ZIP files and their individual members. `rtc-length-evaluation-v1.zip` contains per-input predictions and source snapshots for the nine frozen models. `rtc-fixed-placement-v1.zip` contains the derived data, step-zero and final weights, logs, predictions and verification output for the nine new models. The older checkpoint and dataset Releases above supply the inputs. This handoff keeps the two new ZIPs under `runs/rtc-length-placement/delivery-v1/`. Where the packager redacts a machine-specific path in text metadata, the inventory records both byte identities and the change. Scientific scores can be recomputed from the saved tokens with the commands above.

```powershell
$record = 'submissions/experiments/results/local/rtc-length-placement-20261128'
$delivery = 'runs/rtc-length-placement/delivery-v1'
python submissions/experiments/tools/package_followup_release.py --spec "$record/package-spec.json" --output-dir $delivery
python submissions/experiments/tools/verify_followup_release.py --manifest "$record/artifacts-manifest.json" --assets-dir $delivery
```

Packaging requires the recorded run directories and a new destination. To check an existing copy of the two ZIPs, run the verification command alone. It checks file integrity; the two experiment-specific verifiers separately check panel membership, model and data identity, and prediction scores.

To re-score the portable files on CPU, use a fresh restore directory and the original `cloud-pinned-data` directory from the first section. Both resulting JSON files matched the tracked results byte-for-byte when the two delivery ZIPs were restored in a separate directory.

```powershell
$restore = 'runs/rtc-length-placement/portable-restore'
python -m zipfile -e "$delivery/rtc-length-evaluation-v1.zip" $restore
python -m zipfile -e "$delivery/rtc-fixed-placement-v1.zip" $restore
python submissions/experiments/tools/summarize_length_composition.py --data-dir "$inputs/cloud-pinned-data" --input-dir "$restore/runs/rtc-length-placement/length-composition" --output "$restore/length-composition.json"
python submissions/experiments/tools/verify_placement_results.py --root "$restore/runs/placement-20261128" --source "$inputs/cloud-pinned-data" --output "$restore/placement-results.json"
foreach ($name in 'length-composition.json','placement-results.json') {
    if ((Get-FileHash "$restore/$name").Hash -ne (Get-FileHash "$record/$name").Hash) {
        throw "Restored scores differ in $name"
    }
}
```
