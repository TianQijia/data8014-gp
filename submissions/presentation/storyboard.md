# DATA8014 presentation storyboard

**Group 22 (MedAI2) · Xinfeng Zhang and Qijia Tian**

Slides 1–11 form the English talk. The rehearsal target is 9 minutes 35 seconds within the ten-minute slot. Slide 12 lists the references and links to six appendix slides for Q&A (13–18).

## 1. When do intermediate execution steps improve compositional generalization?

**0:00–0:25 · Opening**

Introduce the missing combination and the main result at familiar lengths.

**Speaker notes**

A model can reverse a string. It can also change letters according to a rule. Can it do both in an order it has never seen? In one setup, when the model wrote its intermediate results, it solved 96 to 100 percent of those cases at familiar lengths.

**Sources**

[Research report](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 2. Why compare written steps with filler tokens?

**0:25–1:10 · Prior work and research question**

Connect the two earlier findings to the choice of a length-matched control.

**Speaker notes**

This is compositional generalization, putting known operations together in a new way. Nye and colleagues found that training models to write intermediate results improved long addition and program execution. Pfau and colleagues found that, with dense supervision, even meaningless dots helped on two algorithmic tasks. So we gave two models the same number of output positions. How much difference does it make if those positions contain the actual values?

**Sources**

[Nye et al. (2021)](https://arxiv.org/abs/2112.00114) · [Pfau et al. (2024)](https://arxiv.org/abs/2404.15758)

## 3. The test is a familiar pair in a new order

**1:10–2:05 · Task and controls**

Trace the arrows, then point to the three targets for this one input.

**Speaker notes**

Let’s follow one example. Read the first string backwards. That gives the middle string, the result of R, or reversal. Now find the two a’s after the first b. Our rule C changes an a to b when its original left neighbor is b. Only the first of those two a’s changes. A third operation, T, rotates a string one place to the left. Training includes all three operations on strings of eight to sixteen letters, but always excludes R immediately followed by C.

Direct writes only the final answer. Filler first writes hash marks. State writes the actual intermediate letters in those same positions. We score the whole final string.

**Sources**

[Worked string example](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/examples.md) · [Training design](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 4. Decoder-only Transformer

**2:05–2:30 · Reading the decoder map**

Point to 2b, 4a and 4b on the map. The same numbers mark the corresponding experiments.

**Speaker notes**

This is our four-layer decoder. The map shows where the experiments connect to it: how positions are counted, and whether the final answer can read a written state. Later, we take the same question to a second task using registers.

**Sources**

[Original overview (slide 5)](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/presentation/topic-46b.pptx) · [Model and training](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 5. State reached 96–100% on unseen RC in one setup

**2:30–3:55 · Effect and replication**

Start with the left-hand bars, then move to the independent ten-seed comparison on the right.

**Speaker notes**

Start with the bars on the left. In the Broad training set, substitution appeared in several positions, and the position count restarted at each segment. On 15,552 fresh held-out test cases at familiar lengths, the three State seeds scored 96 to 100 percent. Direct ranged from 25 to 49 percent, and Filler from 15 to 38. The same 27 program templates appear on new input strings. The score weights held-out functions uniformly, then templates and input lengths within each function.

On the right is an independent ten-seed comparison using the same Broad training file but a single absolute position count. State beat both controls in three of ten seeds. The seeds, test inputs, and position parameter counts also differed. How much position encoding contributes remains open. Which state should the model write?

**Sources**

[Ten-seed replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/f0-ten-seed-replication-20261125/results.md) · [Fresh-panel scores](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/paired-2d-conditions-20261110/results.md) · [Training-loss comparison](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md)

## 6. Writing the reversal first helped on the unseen order

**3:55–5:15 · Where to write the state**

Compare the step-two and step-one columns for each seed.

**Speaker notes**

We compared three matched policies. The model wrote the state after R, the state after R then C, or filler. Each seed used identical starting weights and example order for 6,000 updates. The filler target was separate and identical for both state placements. The held-out programs had three or four operations and began with R then C, so both written states were intermediate, not final answers.

Compare the columns for the state after R then C and the state after R. The paired gains were about 65, 67 and 21 percentage points. Writing after R also beat filler in all three seeds. Does the model actually read the letters it writes?

**Sources**

[Matched placement](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json) · [State granularity](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/eval_seam_groups.csv)

## 7. One edited letter changed the continuation

**5:15–6:20 · State use**

Point to the second letter in the supplied state and the third letter in the answer.

**Speaker notes**

In the top row, C changes the third letter to b because its left neighbor is b. Change that neighbor to a, and the third letter should now stay a.

We tested 1,067 cases where all six models had generated the correct original prefix. These were three State models and three separately trained Masked models. A correct original final answer was not required. The State models agreed exactly with the edited answer at a weighted rate of 98.27 percent. For the Masked models, whose answer could not attend to the state, it was 0.02 percent. Those models often got the original final answer wrong too.

**Sources**

[One-character intervention](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/brief_findings.md) · [Worked example](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 8. Models followed familiar edits and still missed the new order

**6:20–7:10 · Transfer after an edit**

Use the two rows to distinguish success on familiar edits from unaided transfer.

**Speaker notes**

We now switch from supplied edits in the Broad setup to a narrower training set, where substitution appeared only as the first operation. Could practice with edits teach the missing order? Sometimes we replaced an intermediate string and recomputed everything that followed. The replacement never fed into substitution during training.

On eligible familiar edits, the models went from following 72 percent to 100 percent. On unseen programs containing R then C, unaided accuracy went from 0.08 to 0.10 percent.

**Sources**

[Paired augmentation results](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/mechanistic_study/data/narrow_tables.md)

## 9. At 17–19 characters, familiar orders failed too

**7:10–7:50 · Length limit**

Compare familiar and unseen orders before pointing to the missing c in the example.

**Speaker notes**

What happens past the training length? At fourteen to sixteen letters, State solved 186 to 192 of the 192 unseen R then C cases. Across the tested lengths seventeen to nineteen, even familiar orders scored zero out of 192. Giving substitution the full, correct reversal as a fresh input still gave zero. In this example, the missing leading c shows that the model reversed only the first sixteen input letters. That pattern appeared in at least 187 of 192 long cases per seed.

**Sources**

[Length panel and predictions](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json)

## 10. Writing register values improved accuracy in all six seeds

**7:50–8:50 · Register results**

Use the held-out dependency to explain the task, then read the top row across the three models.

**Speaker notes**

Does the advantage extend beyond strings? Our second task updates three registers, with values from zero to six. In this example, the registers are six, zero and five. Adding six and five modulo seven gives four. Training includes multiplication and addition but holds out a dependency in which a multiplication result is needed by a later addition.

State writes intermediate register values. Filler writes hash marks, and Direct goes straight to the answer. On the held-out programs, six paired seeds averaged 89 percent for State, 34 for Direct and 26 for Filler. State beat both controls in all six seeds. On familiar programs, the corresponding averages were 96, 73 and 66 percent. Some of State’s advantage may reflect more reliable execution of familiar programs.

**Sources**

[Register protocol](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/docs/register-programs.md) · [Six-seed replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md)

## 11. What carries over from strings to registers?

**8:50–9:35 · Discussion and close**

Compare what each task establishes and identify the open question for registers.

**Speaker notes**

So when do intermediate steps help? Written values helped on an unseen string order in one setup, and their placement mattered. But familiar edit-following did not ensure transfer, and longer strings exposed another limit. On registers, the advantage came alongside stronger familiar-program execution. A cautious next step is to compare models with similar familiar-program accuracy, then test their unseen dependencies. Thank you.

**Sources**

[Research report](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf) · [Register replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md)

## 12. References and Q&A

**Q&A index**

The six links jump directly to the corresponding appendix slide.

**Speaker notes**

Thank you for your questions. We can look at the individual register seeds and a worked edit, the two ways we supplied a correct reversal, or the full placement scores. The references here include the scratchpad and filler studies that motivated the controls.

**Sources**

[Research report](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 13. Which training programs included substitution?

**Appendix · Q&A**

State-only comparison on a common set of 10,368 rows. Each column is a training seed.

**Speaker notes**

These rows vary where substitution appeared in training. In the narrowest set it could occur only first. In the middle set it could also follow rotation. The Broad set allowed a wider range of positions and contexts while still excluding adjacent R then C. We scored the same held-out templates for every row. All three Broad State models scored above 96 percent, while the middle row varied considerably by seed. We only compare State here. Frequencies and positions also changed with the training set, so this sweep cannot tell us the effect of one previous operation by itself. In the fresh two-dimensional panel, cases where skipping substitution changes the answer account for 39.31 percent of the weighted panel; State scored at least 93 percent on those cases.

**Sources**

[Training coverage scores](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/tables.md)

## 14. The segment-reset model fit its training batches sooner

**Appendix · Q&A**

Compare the first logged loss thresholds and the separate held-out evaluations for one matched pair.

**Speaker notes**

For seed 102, two State models saw the same minibatches in the same order. The first recorded training-batch loss below 0.1 came at 1,000 updates with segment-reset positions and 2,500 with absolute positions. We logged once every 500 updates. The segment-reset model had an extra position table. Its held-out accuracy was also higher at 30,000 and 60,000 updates. These observations establish earlier fitting on these sampled batches for one pair. They leave open how much of the transfer gap comes from optimization.

**Sources**

[Matched training record](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md) · [Archived logs](https://github.com/TianQijia/data8014-gp/releases/tag/rtc-budget-followup-20261117-v1)

## 15. Placement scores on familiar and unseen programs

**Appendix · Q&A**

Weighted final-answer exact match for every placement policy, split and paired seed.

**Speaker notes**

Each model saw the same 6,912 held-out test rows and 20,736 familiar test rows. On the held-out programs, writing the first state beat both writing the second state and writing filler for every seed. On familiar programs, the second state did better for seeds 102 and 104. For example, seed 102 reached 95.45 percent with the second state and 90.46 with the first. The later target on a held-out program already requires the unfamiliar composition. This experiment measures what changes when we assign the full training and output policy. In a separate density comparison, writing after every operation reached about 99 percent in both template groups. Writing every two operations reached 62.36 percent when the break fell between R and C and 37.22 percent elsewhere. Program depth and template are confounded in that comparison.

**Sources**

[Placement scores](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json) · [Test design](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/README.md)

## 16. Length results by operation and program

**Appendix · Q&A**

Counts are raw exact matches out of 192 strings per cell. The middle two columns supply the same correct reversal in different prompts.

**Speaker notes**

Reversal needs the length to locate the letter to copy. Substitution looks one letter to the left. Weiss and colleagues give a program for reversal, and Zhou and colleagues show that the format of intermediate steps can affect length generalization. That motivated checking individual letters as well as whole answers.

In C alone, the correct reversal becomes the input to a new one-operation prompt. In RC with gold R, we keep the two-operation prompt and supply its first state. For seed 102 at lengths fourteen to sixteen, these gave 191 and 190 exact answers out of 192. On longer strings both gave zero. Isolated C still got the first sixteen letters right in 184, 192 and 192 cases across seeds. Even with the decoding allowance, the prompts used at most 67 of the model’s 128 positions.

**Sources**

[Counts and token checks](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json) · [Weiss et al. supplement](https://proceedings.mlr.press/v139/weiss21a/weiss21a-supp.pdf) · [Zhou et al.](https://proceedings.iclr.cc/paper_files/paper/2024/file/45ed1a72597594c097152ef9cc187762-Paper-Conference.pdf)

## 17. Register scores by seed and a worked edit

**Appendix · Q&A**

The table and the worked example refer to different checkpoints.

**Speaker notes**

The table shows the six replication seeds at 12,000 updates. Each model faced 6,144 held-out programs. State’s exact-match scores ranged from 80 to 98 percent and beat both controls in every row. The worked example comes from separate discovery checkpoints, seeds 43 and 44 at 30,000 updates. Before the final addition, the registers hold six, zero and five. Adding six and five modulo seven gives four. If we change the five to six, the answer becomes five. If we change only the middle register, the addition overwrites it and the correct answer stays four. In the separate discovery evaluation, both seeds scored 144 out of 144 on controlled relevant and irrelevant edits; those checkpoints and cases are separate from the six-seed replication.

**Sources**

[Six-seed replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md) · [Register interventions](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md)

## 18. A stopping rule helped on familiar programs

**Appendix · Q&A**

Narrow interleaved models were tested with and without a program-length stopping rule.

**Speaker notes**

These are three frozen models trained with a different, interleaved output format on Narrow data. Once a full state has been written, a rule can tell the model whether to stop or continue if the model proposes a boundary. The model still generates every letter. On familiar programs, the rule raised exact match from 22.19 to 97.93 percent. On the held-out order, accuracy went from 0.05 to 0.31 percent. Fixing that decision explains many familiar errors, while most errors on the unseen composition persist.

**Sources**

[Stopping-rule comparison](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/mechanistic_study/data/narrow_stop_diagnostic.md)
