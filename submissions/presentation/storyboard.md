# DATA8014 presentation storyboard

**Group 22 (MedAI2) · Xinfeng Zhang and Qijia Tian**

Slides 1–11 form the English talk. The rehearsal target is 9 minutes 35 seconds within the ten-minute slot. Slide 12 lists the references and links to six appendix slides for Q&A (13–18).

## 1. When do intermediate execution steps improve compositional generalization?

**0:00–0:25 · Opening**

Introduce the missing combination and the main result at familiar lengths.

**Speaker notes**

A model can reverse a string. It can also change letters according to a rule. Can it do both in an order it has never seen? At familiar lengths, one training setup solved 96 to 100 percent of those cases when the model wrote its intermediate results.

**Sources**

[Research report](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 2. Why compare written steps with filler tokens?

**0:25–1:10 · Prior work and research question**

Connect the two earlier findings to the choice of a length-matched control.

**Speaker notes**

That question is about compositional generalization. We take operations a model knows and put them together in a new way. Two earlier studies explain our choice of controls. Nye and colleagues found that training models to write intermediate results improved long addition and program execution. Pfau and colleagues found that, with dense supervision, even meaningless dots helped on two algorithmic tasks. So we gave two models equally many places to write. How much difference does it make if those places contain the actual values?

**Sources**

[Nye et al. (2021)](https://arxiv.org/abs/2112.00114) · [Pfau et al. (2024)](https://arxiv.org/abs/2404.15758)

## 3. The test is a familiar pair in a new order

**1:10–2:05 · Task and controls**

Trace the arrows, then point to the three targets for this one input.

**Speaker notes**

Read the first string backwards. That gives the middle string, the result of R, or reversal. Find the two a’s after the first b. Our rule C changes an a to b when its original left neighbor is b. Only the first of those two a’s changes. A third operation, T, rotates a string one place to the left. Training includes all three operations on strings of eight to sixteen letters. It always excludes R immediately followed by C.

Direct writes only the final answer. Filler first writes hash marks. State writes the actual letters in those same positions. We score the whole final string.

**Sources**

[Worked string example](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/examples.md) · [Training design](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 4. Decoder-only Transformer

**2:05–2:30 · Reading the decoder map**

Point to 2b, 4a and 4b on the map. The same numbers mark the corresponding experiments.

**Speaker notes**

Follow a token through our four-layer decoder. These numbers reappear beside the results. Green 2b marks how positions are counted. Orange 4a marks an edit to a written state, and 4b blocks the answer from reading it. Purple 5 takes the same question to a second task using registers.

**Sources**

[Original overview (slide 5)](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/presentation/topic-46b.pptx) · [Model and training](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 5. Written states reached 96–100% in one training setup

**2:30–3:55 · Effect and replication**

Start with the right-hand bars, then move to the independent ten-seed comparison on the left.

**Speaker notes**

Start with the bars on the right. Each group is one training seed. Substitution appeared in several positions during training, and the position count restarted at each segment. On fresh strings of familiar lengths, State scored 96, 100 and almost 100 percent. Direct ranged from 25 to 49 percent, and Filler from 15 to 38. Skipping substitution would change the answer in about 39 percent of the panel by weight. State still scored at least 93 percent on those cases.

On the left, ten other seeds used the same training file and a single position count. State beat each control in five seeds and both together in three. Test inputs and position parameter counts also differed. One matched pair reached low training loss sooner with segment resets. How much of the gap comes from position encoding remains open. Which step should a model write?

**Sources**

[Ten-seed replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/f0-ten-seed-replication-20261125/results.md) · [Fresh-panel scores](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/paired-2d-conditions-20261110/results.md) · [Training-loss comparison](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md)

## 6. Writing the reversal first helped on the unseen order

**3:55–5:15 · Placement and granularity**

Trace the change from step two to step one for each seed, then distinguish the separate density comparison.

**Speaker notes**

Here we trained models to write one intermediate string. Within each seed, they started from identical weights, saw the same examples in the same order, and ran for 6,000 updates. The test programs all began with reversal then substitution. A step-one target asks for the reversal. Step two already requires the unfamiliar pair.

Follow each line from step two to step one. The gains were about 65, 67 and 21 percentage points. Step one also beat Filler in all three seeds. On familiar programs, step two won twice.

On the right, a separate experiment varied how often the model wrote. Writing after every operation gave about 99 percent in both groups. Writing every two operations gave 62 percent when the break fell between R and C, and 37 elsewhere. Those groups contained different programs and depths. Does the model actually read the letters?

**Sources**

[Matched placement](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json) · [State granularity](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/eval_seam_groups.csv)

## 7. One edited letter changed the continuation

**5:15–6:20 · State use**

Point to the second letter in the supplied state and the third letter in the answer.

**Speaker notes**

Watch the third letter of the answer. In the top row, its left neighbor in the supplied state is b, so C changes the a to b. Now change just the second letter of that state from b to a. Both answers still begin with two b’s. The third letter should now be a.

We tested 1,067 cases where all six models had generated the correct original prefix. With a readable state, the weighted rate of exact agreement with the edited answer was 98.27 percent. For separately trained models whose answer could not attend to the state, it was 0.02 percent. Those models often got the original answer wrong too.

**Sources**

[One-character intervention](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/brief_findings.md) · [Worked example](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf)

## 8. Models followed familiar edits and still missed the new order

**6:20–7:10 · Transfer after an edit**

Use the two rows to distinguish success on familiar edits from unaided transfer.

**Speaker notes**

Could practice with edits teach a model the missing order? In this narrower training set, substitution appeared only as the first operation. Sometimes we replaced an intermediate string and recomputed everything that followed. The replacement could then be reversed or rotated, but it never fed into substitution during training.

On familiar programs, the models went from following 72 percent of edits to following every one we scored. On unseen programs containing R then C, unaided accuracy went from 0.08 to 0.10 percent. The very same models still missed almost every new combination.

**Sources**

[Paired augmentation results](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/mechanistic_study/data/narrow_tables.md)

## 9. At 17–19 characters, familiar orders failed too

**7:10–7:50 · Length limit**

Compare familiar and unseen orders before pointing to the missing c in the example.

**Speaker notes**

What happens past the training length? At fourteen to sixteen letters, State solved 186 to 192 of the 192 unseen RC cases. At seventeen to nineteen, even familiar orders scored zero. Giving substitution the full, correct reversal as a fresh input still gave zero. Look at the missing c. This model reversed only the first sixteen input letters, dropping the character that should have come first. That pattern appeared in at least 187 of 192 long cases per seed.

**Sources**

[Length panel and predictions](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json)

## 10. Writing register values improved accuracy in all six seeds

**7:50–8:50 · Register results**

Use the held-out dependency to explain the task, then read the top row across the three models.

**Speaker notes**

Does the advantage extend beyond strings? In our second task, a program updates three registers, each holding a value from zero to six. Imagine a multiplication writes a value that a later addition needs. That value helps determine the final answer. Training includes both operations but holds out this particular dependency.

State writes the register values after each intermediate instruction. Filler writes the same number of hash marks, and Direct goes straight to the answer. On the held-out programs, six paired seeds averaged 89 percent for State, 34 for Direct and 26 for Filler. State won all six comparisons against both controls. Now look at the familiar-program row.

**Sources**

[Register protocol](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/docs/register-programs.md) · [Six-seed replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md)

## 11. What carries over from strings to registers?

**8:50–9:35 · Discussion and close**

Compare what each task establishes and identify the open question for registers.

**Speaker notes**

On strings, moving the same supervision to the reversal gained 21 to 67 percentage points on the unseen order. Yet the Narrow models followed every familiar edit and still missed almost every new combination.

On registers, State also did better on familiar programs, scoring 96 percent against 73 and 66 for the controls. Some of its advantage may come from executing programs more reliably. We’d next compare models at similar familiar-program accuracy, then test how well each handles the unseen dependency. Thank you.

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

These rows vary where substitution appeared in training. In the narrowest set it could occur only first. In the middle set it could also follow rotation. The Broad set allowed a wider range of positions and contexts while still excluding adjacent R then C. We scored the same held-out templates for every row. All three Broad State models scored above 96 percent, while the middle row varied considerably by seed. We only compare State here. Frequencies and positions also changed with the training set, so this sweep cannot tell us the effect of one previous operation by itself.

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

Each model saw the same 6,912 held-out test rows and 20,736 familiar test rows. On the held-out programs, writing the first state beat both writing the second state and writing filler for every seed. On familiar programs, the second state did better for seeds 102 and 104. For example, seed 102 reached 95.45 percent with the second state and 90.46 with the first. The later target on a held-out program already requires the unfamiliar composition. This experiment measures what changes when we assign the full training and output policy.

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

The table shows the six replication seeds at 12,000 updates. Each model faced 6,144 held-out programs. State’s exact-match scores ranged from 80 to 98 percent and beat both controls in every row. The worked example comes from separate discovery checkpoints, seeds 43 and 44 at 30,000 updates. Before the final addition, the registers hold six, zero and five. Adding six and five modulo seven gives four. If we change the five to six, the answer becomes five. If we change only the middle register, the addition overwrites it and the correct answer stays four.

**Sources**

[Six-seed replication](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md) · [Register interventions](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md)

## 18. A stopping rule helped on familiar programs

**Appendix · Q&A**

Narrow interleaved models were tested with and without a program-length stopping rule.

**Speaker notes**

These are three frozen models trained with a different, interleaved output format on Narrow data. Once a full state has been written, a rule can tell the model whether to stop or continue if the model proposes a boundary. The model still generates every letter. On familiar programs, the rule raised exact match from 22.19 to 97.93 percent. On the held-out order, accuracy went from 0.05 to 0.31 percent. Fixing that decision explains many familiar errors, while most errors on the unseen composition persist.

**Sources**

[Stopping-rule comparison](https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/mechanistic_study/data/narrow_stop_diagnostic.md)
