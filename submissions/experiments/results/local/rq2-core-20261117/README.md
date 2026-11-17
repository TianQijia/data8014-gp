# RQ2 same-operand A/C execution record

This execution is authorized by the user's 17 November 2026 request to perform the experiments needed for the project questions. The original design records remain unchanged and are design records, not records of execution. The runner is prepared for a new inference-only execution of the reviewed core-v2 design, but no preparation manifest, gate, or main inference has run because the historical artifacts and source closure have not been located or verified. No training, condition B, new natural rollouts, historical replay, or cross-period per-example rescue comparisons are included.

- [Original v1 protocol](protocol-v1.json): exact Git object at `87a6d967994f6a66a6b5c4728c8b9abbb351aa98`, SHA-256 `4653db22a44bcf813cd08b6619797151fabafe7035ac96e1e5bf281bce4da57c`.
- [Reviewed core-v2](protocol-core-v2.json): exact Git object at `97762e11444882dc2749ee8d78b010e4a80c6482`, SHA-256 `08c596d23bf77a6cf0cf37753963d0462b68cdbb9d6092b27264f9fa38bee7b4`. Core-v2 supersedes v1 where they differ.
- Tool: `submissions/experiments/tools/run_rq2_core.py`. The fresh panel, all six checkpoints and saved prediction files, training files, manifests, and complete historical source closure must independently match the pinned identities in the code before any inference. Actual file locations are private inputs, not embedded in code.

A uses the oracle predecessor as input with the current operation alone; C uses the original prompt and the full gold history through the preceding step. For each input-selected case, measure content and boundary separately, as well as their conjunction; malformed outputs remain in denominators. A and C differ in prompt and position as well as context. Results cannot uniquely identify internal mechanisms. Arms remain separate with three seeds each. The existing fresh panel has been inspected, so this is not an unread confirmation.

The private JSON spec must contain `source_root`, `v1_protocol`, `core_protocol`, and `fresh_panel` paths, a `data` object with paths named `fixed_moment_manifest`, `narrow_manifest`, `narrow_training`, `0_manifest`, and `0_training`, and a `models` list of objects with `arm` (`0` or `narrow`), integer `seed` (102, 103, 104), `checkpoint`, and `prediction` paths. The pinned actual bytes, not values supplied by that spec, establish identities. Each path must refer to the retained historical artifact. Do not use a reconstructed checkpoint.

After source and inputs have been independently located and the implementation reviewed, the intended phases are:

```text
python submissions/experiments/tools/run_rq2_core.py prepare --spec PRIVATE_SPEC --output NEW_PRIVATE_OUTPUT
python submissions/experiments/tools/run_rq2_core.py gate --spec PRIVATE_SPEC --prepared NEW_PRIVATE_OUTPUT --device cuda:0
python submissions/experiments/tools/run_rq2_core.py run --spec PRIVATE_SPEC --prepared NEW_PRIVATE_OUTPUT --device cuda:0
python submissions/experiments/tools/run_rq2_core.py analyze --spec PRIVATE_SPEC --prepared NEW_PRIVATE_OUTPUT --output NEW_PRIVATE_SUMMARY
```

`prepare` freezes 1,331 output-independent anchors and their group and padded-batch membership plus the at-most-12-case stability subset. Gate generates each applicable fixed batch twice for all six checkpoints, storing both token outputs and all padding. A genuine mismatch fails the gate, stops the main phase, and requires diagnosis; there is no automatic retry. The main phase requires a passing and unchanged gate. Runs write to new, separate paths and leave historical artifacts untouched. Runtime measurements and complete per-case outputs are private run artifacts; do not commit them to Git.

At creation of this record, the private historical archive and complete source closure have not been located or verified. No manifests, gate, or main inference have been executed. Commands above describe the intended workflow and are not claimed as checked experimental runs. Archive acceptance and file hash verification are not training reproduction.
