# DATA 8014 final writeup draft

[Chinese illustrated draft](chinese/README.md) includes the compiled PDF, LaTeX source, and figure files.

[Draft PDF](main.pdf), [paper source](main.tex), [presentation slides](../presentation/topic-46b.pptx) and [speaker notes](../presentation/storyboard.md) are working materials for Group 22, topic 4.6b. The draft uses the ICLR 2027 style shipped with the [proposal](../proposal/main.tex) and has nine main-text pages, one references page and six appendix pages. Appendix E covers early training loss and next-token conditioning. Appendix F compares decoding with a stopping rule and training with replaced states. The course guideline allows up to nine main-text pages excluding references and permits appendices. The HKU campus final writeup is due December 4, 2026, Hong Kong time. Confirm the author contributions and AI-use disclosure before submitting.

The Transformer study map is available as an [editable PowerPoint master](../presentation/assets/transformer-study-map.pptx) and a [vector PDF](../presentation/assets/transformer-study-map.pdf). To revise it, edit the master and re-export the slide at its original size as a vector PDF with fonts embedded (use the PowerPoint PDF/A option when available). Build from this directory so the shared style and figures can be located. The proposal's documented Tectonic setup applies.

```powershell
tectonic main.tex
```

## Evidence for the paper and slides

| Result | Source and scope |
| --- | --- |
| Ten-seed F0 replication | [Acceptance and source](../experiments/results/research-cluster/f0-ten-seed-replication-20261125/README.md) · ten paired new seeds; historical cohort separate |
| Controlled 2D questions | [Report and tables](../../results/core_three_questions/report.md) · seam, coverage, reset, masking and interventions; three seeds per condition |
| Mechanistic sensitivity | [Study and reproduction](../../results/mechanistic_study/README.md) · corrected three-seed subset is 36 checkpoints across 12 doses; seen R/T interventions are not held-out C |
| Original formal comparison | [F0 analysis and audit](../../docs/project-records/formal-results.md) · three paired seeds, original weights and prespecified decision rule |
| Broad 2D string comparison | [Three paired seeds](../../docs/project-records/paired-2d-conditions-20261110.md) · original and fresh weighted splits, inference outputs and C-relevance |
| Length and composition | [Frozen-checkpoint panel and raw-token re-scoring](../experiments/results/local/rtc-length-placement-20261128/README.md#frozen-checkpoint-panel) · nine released models, 384 shared inputs, raw counts by length, program, seed and C activity |
| Placement of one supervised state | [Matched placement training and evaluation](../experiments/results/local/rtc-length-placement-20261128/README.md#matched-placement-policies) · three paired training seeds, one state after step 1 or 2, one shared Filler, 6,000 updates per model |
| Training coverage | [Fixed-moment study](../../docs/project-records/fixed-moment-c-coverage.md) · covered contexts and remaining differences |
| Register discovery and replication | [Discovery](../experiments/results/local/register-programs-20261113/README.md) · [discovery Release](https://github.com/TianQijia/data8014-gp/releases/tag/register-programs-20261113-v1) · [six new seeds](../experiments/results/research-cluster/register-six-seed-replication-20261114/README.md) |
| Register budget | [PR #33 at b21cc2b](https://github.com/TianQijia/data8014-gp/blob/b21cc2b012b17ba67f414ddc24ee0f26d23bc16d/submissions/experiments/results/local/register-budget-diagnostic-20261116/README.md) · two encoding configurations, three seed identities and two State checkpoints per trajectory |
| Same-operand diagnosis | [PR #34 matched-operand archive](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/register-matched-ops-20261117/README.md) · weighted register panel, 1,200 pairs per checkpoint |
| RTC budget, register interventions and restart | [PR #34 follow-up at 1fc9d76](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/semantic-followup-20261117/README.md) · named splits, checkpoint identities and independent scoring records |
| Prior string intervention | [String donor cases](../../docs/project-records/rq3-2d-state-intervention-20261110.md) · separate from the register intervention |
| RTC core-v2 | [Execution record](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/rq2-core-20261117/README.md) · protocol and runner, unexecuted |

The fixed URLs for PR #33 and PR #34 identify the evidence revisions used while drafting. Check their public availability and the archive indexes before submission. The paper distinguishes archived prediction re-scoring from reconstruction of training.

Model and optimizer settings come from the [F0 freeze record](../../docs/project-records/formal-freeze.md) and [F0 config](../../configs/formal-30000-candidate.json), the [Broad 2D config](../../configs/state-segment_reset_2d-30000.json), and the [register config](../experiments/results/local/register-programs-20261113/research-segment_reset_2d-12000.json). Each later study's archive records its own overrides, split weights and checkpoint identities.

The empirical appendix tables and dose plot are generated from the tracked CSV summaries using Python with Matplotlib (checked with 3.11.2):

```powershell
python build_appendix.py
tectonic main.tex
```

The appendix reports saved-output analyses; rebuilding it does not rerun model training or generation.
