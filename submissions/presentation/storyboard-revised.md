# DATA8014 Topic 4.6b — 8.5-Minute Final Presentation Script & Click Guide

- **Deck**: `submissions/presentation/topic-46b-revised.pptx` (PDF: `topic-46b-revised.pdf`)
- **Total Time**: ~8 min 30 sec (12 main slides + 2 Q&A backup slides)
- **Animation Control Rule**:
  - **Zero auto-looping GIFs**: Every animated diagram plays **once** (~2.5 sec) and freezes permanently on its final state so the audience has unlimited time to read it.
  - **Click-controlled steps**: Multi-part slides advance **only when you press Space / Right Arrow** (`[Click 1]`, `[Click 2]`).

---

## Slide 1 — Title Slide (0:00 – 0:20 | ~20s)
- **中文节奏**：自信开场，点出题目：中间推理步骤到底能不能帮模型学会“没见过的新操作组合”？
- **Spoken English**:
  > Good afternoon everyone. Today Qijia and I are presenting our project on Topic 4.6b: *Do Intermediate Execution Steps Improve Compositional Generalization?* In plain words: if a model learns basic operations during training, does writing step-by-step intermediate results actually help it combine those operations in brand-new ways at test time?

---

## Slide 2 — Motivation: Narrowing Down from LLMs to a Verifiable Sandbox (0:20 – 1:05 | ~45s)
- **中文节奏**：先抛大模型的 4 个混淆因素（训练数据泄题、多写几个字白嫖算力、过程胡说但答案蒙对、自然语言没法精确判分） → `[Click 1]` 缩小范围到封闭、100% 可验证的字符串变换沙盘。
- **Spoken English**:
  > `[Initial Screen]` People often assume Chain-of-Thought helps LLMs solve new combinations. But in large pre-trained models, four things are mixed together: maybe the "new" task leaked into pre-training data; maybe extra tokens just give the model extra compute; maybe the reasoning trace looks nice on the surface while the model guesses the answer through shortcuts; and natural language steps have no exact rule checker.
  > `[Click 1]` So we narrow the scope to a **closed, 100% verifiable string-transformation sandbox**, where we control every training program and check every intermediate state exactly.

---

## Slide 3 — Task Setup: Three String Operations (R, T, C) (1:05 – 1:50 | ~45s)
- **中文节奏**：上半部分动画自动播一次并停住，直观讲清 `R`（反转）、`T`（首字母移到末尾）、`C`（把相邻 `ba` 改成 `bb`）。然后按一下空格 `[Click 1]`，下半部分演示 `T -> C -> R` 一步步执行并停在终态。
- **Spoken English**:
  > `[Initial Screen]` Our sandbox uses equal-length strings over four letters `a, b, c, d` and three basic operations. **R** reverses the whole string. **T** shifts the first character to the end. And **C** scans adjacent pairs simultaneously and rewrites `ba` into `bb`.
  > `[Click 1]` A program is simply a sequence of 1 to 4 operations, like `T -> C -> R` shown below: starting from input `s0`, `T` produces intermediate state `s1`, `C` produces `s2`, and `R` produces the final answer `y`. Notice the animation stays fixed on the final trace so you can see every step clearly.

---

## Slide 4 — Model Architecture & How We Train (1:50 – 2:45 | ~55s)
- **中文节奏**：**先讲左边网络架构和训练目标**（4 层因果 Transformer Decoder，约 83 万参数，标准 Next-Token Prediction 交叉熵损失，只在监督的目标段算 Loss） → 再自然引出右边三种配对训练方式：默认显示直觉基线 `1. Direct` → `[Click 1]` 出 `2. State` → `[Click 2]` 出 `3. Filler`（`#` 占位符对照，排除“多算几个 token”的干扰）。
- **Spoken English**:
  > `[Initial Screen]` Before comparing supervision methods, let's look at our model on the left. All experiments share the exact same **0.83-million-parameter, 4-layer causal Transformer decoder**, trained from scratch with standard **next-token cross-entropy loss** on the target output tokens.
  > Given this architecture, the most intuitive way to train is **Direct** on the top right: feed the input string and operation sequence, and train the model to predict only the final answer `y`.
  > `[Click 1]` To add intermediate reasoning steps, we train **State**: after the prompt, we supervise every step-by-step intermediate string `s1, s2` all the way to `y`.
  > `[Click 2]` Finally, what if `State` only helps because generating extra tokens gives the Transformer extra thinking time? To rule that out, we add a length-matched **Filler** control, replacing every intermediate state with `#` symbols of the exact same length.

---

## Slide 5 — Benchmark Split: Same-Function Audit & Unseen RC Test Set (2:45 – 3:45 | ~60s)
- **中文节奏**：**完全由你按键控制节奏**！
  1. `[Initial Screen]` 先看穷举出的 1–4 步操作序列（共 120 个）。
  2. `[Click 1]` **同色 = 相同函数**：提一嘴封闭环境的坑——不同操作序列对所有输入会算出完全一样的函数（比如紫色的 `TRTC` 和 `RC` 完全等价），所以不能只按字面切分。
  3. `[Click 2]` **红框 = 含 `RC` 的未见测试集，无框 = 训练集**：**重点讲清为什么不在训练集训 `RC`、而在测试集全测 `RC`**——为了测真正的“组合泛化”，模型必须在训练集里单独学熟 `R` 和 `C`，但从未见过 `R` 后面紧跟 `C` 这个组合；测试集专门拿全部含 `RC` 的序列来考它能不能把学过的 `R` 和 `C` 拼起来！（等价的 `TRTC` 也一并从训练集划掉防作弊）。
- **Spoken English**:
  > `[Initial Screen]` Next, how do we build a clean benchmark? We enumerate all 120 programs of length 1 to 4.
  > `[Click 1]` Here is a subtle trap in a closed world: different operation sequences can compute the **exact same function** on every possible input. Here, **chips with the same color compute the exact same input-to-output function**—for example, `TRTC` in purple always gives the exact same output as `RC`.
  > `[Click 2]` Now, how do we test compositional generalization? To test whether a model can combine familiar operations in an **unseen order**, it must learn `R`, `T`, and `C` thoroughly during training, yet **never see `R` immediately followed by `C`**. So we put a **red box around all programs containing `RC` as our Unseen Test Set**, remove disguised equivalents like `TRTC` from training so the model cannot cheat, and keep the remaining unboxed programs as our **Training Set**.

---

## Slide 6 — Baseline Model & Positional Encoding Ablation (3:45 – 4:40 | ~55s)
- **中文节奏**：先指左边的复用架构图（高亮橙色 `Token + Positional Embedding` 模块，顺带报一下数据集规模：训练集 8,192，Seen 测试集 24,192，Unseen `RC` 测试集 15,552）。说明我们在完全相同的 Broad 数据上对位置编码做了消融实验 → `[Click 1]` 出右边的消融柱状图：1D 绝对编码只有 `53.2%`（和无意义 `#` 号 `52.2%` 一样，因为一维坐标里不同步的同一列间距随串长乱变，模型光认哪一段是状态就耗光了算力），几种 1D RoPE 变体要么在定长崩到 `17.8%`、要么跨种子极不稳定；而 **2D 分段列归零编码 `(Row = 段号, Col = 列号 0..n-1)`** 飙到 **`98.7%`**（改变答案的硬核子集上 `97.8% vs Direct 16.0%`）！
- **Spoken English**:
  > `[Initial Screen]` Using 8,192 training examples and 15,552 unseen `RC` test cases, we ran an ablation specifically on the **highlighted Positional Embedding block** in our Transformer architecture while keeping everything else fixed.
  > `[Click 1]` Look at the ablation results on the right. With our initial **1D Absolute baseline**, `State` gets only **53.2%**—virtually tied with `#` Filler at **52.2%**! Why? Because on a flat 1D tape, string lengths vary from 8 to 16, so column `j` of `s1` and column `j` of `s2` never sit at a fixed distance; the small model burns its capacity just figuring out where states start and align. Other 1D RoPE variants remain unstable across seeds. When we switch to **2D Segment-Reset coordinates**—giving each state its own `(Row, Column)` index—Unseen `RC` accuracy jumps to **98.7%** across all seeds (and **97.8% vs. 16.0% for Direct** when `C` actively changes the answer).

---

## Slide 7 — Roadmap: Probing Our 98.7% 2D Model on Three Questions (4:40 – 5:00 | ~20s)
- **中文节奏**：用这一页做自然过渡，不突兀跳进 Q1：既然我们锁定了这个接近满分（`98.7%`）的 2D State 模型，是不是说明“中间步骤永远管用”了？不一定！接下来我们就在这个 2D 底座上追问三个核心问题：Q1 边界在哪？Q2 失败时到底是单步不会算还是连续多步串味？Q3 高分模型是真的在读中间状态吗？
- **Spoken English**:
  > Now that we have a strong **98.7% 2D State model**, it is tempting to stop here and say "intermediate steps solved composition!" Not so fast. Locking in this exact 2D architecture lets us ask three deeper questions: **Q1**, where are the exact boundaries where intermediate steps help or fail? **Q2**, when a model fails, did it forget single operations or fail only during continuous multi-step generation? And **Q3**, do our 98.7% models genuinely **use** the intermediate states they write?

---

## Slide 8 — Q1: When Do Intermediate Steps Help — and Where Do They Fail? (5:00 – 6:00 | ~60s)
- **中文节奏**：2x2 上下对应结构（**上面讲实验怎么做，下面看实验结果**）：
  - 先看**左列（粗粒度单状态监督实验）**：对 3 步未见程序 `R -> C -> T`，如果只监督 1 个中间状态，把状态切在 `R` 后面（`Splits RC`）能把没见过的 `RC` 拆开，准确率 **`79.1%`**；但如果跳过 `RC` 放到 `C` 后面（`Skips RC`），模型得一口气盲算没见过的 `RC`，准确率暴跌到 **`3.3%`**（比 `#` 号 `18.3%` 还惨；一旦人工喂给它正确的 `s2`，立刻弹回 `70.3%`）。
  - `[Click 1]` 再看**右列（三条训练覆盖与尺度边界） + 底部 Q1 明确回答**：一旦 `C` 在训练中只在第 1 步出现过（`Narrow`）、或者测试串长超过训练上限 `16`、或者程序步数超过 `4`，准确率立刻掉到 **`0%`**！最后读底部横条明确回答 Q1。
- **Spoken English**:
  > `[Initial Screen]` Let's start with **Q1**. Each column shows the experimental setup on top and the results below. On the left, we test **coarse supervision** on 3-step unseen programs `R -> C -> T` with **only one** intermediate state. If we place that single state **after R**, it splits the unseen `RC` pair into familiar `R` followed by familiar `CT`, reaching **79.1%**. If we place it **after C**, skipping over `RC`, the model must cross unseen `RC` in one leap—accuracy crashes to **3.3%**, even worse than `#` Filler! Feeding the true `s2` restores **70.3%**, proving the crash comes from skipping the unseen `RC` seam.
  > `[Click 1]` On the right, we test three coverage boundaries: training `C` only at Step 1 (**Narrow**), testing strings longer than 16, or programs deeper than 4 steps. All three drop from **98.7% straight to 0%**. **So our answer to Q1 is clear**: intermediate steps help only when a state actually **splits the unseen pair**, and `C` was trained in Step 2+ positions within trained width and depth.

---

## Slide 9 — Q2: Single-Step Failure or Multi-Step Composition Failure? (6:00 – 7:00 | ~60s)
- **中文节奏**：先把左上角两个失败模型讲得明明白白：
  1. **Failed Model 1 (`Narrow`)**：训练时 `C` 只在第 1 步见过，连续测 `RC` 只有 `0.08%`；但**不改任何权重**，单测一步 `R/T/C` 高达 **`99.6%`**，用外部循环每算完一步把新串重新当单步输入喂回去（`Step-by-Step Reset`），整题立刻恢复到 **`97.6%`**！
  2. **Failed Model 2 (`Broad L=8`)**：把训练最多 4 步的模型拉去测 8 步长程序，连续生成 `0.0%`，逐步重置直接飙到 **`99.8%`**！
  - `[Click 1]` 按空格出右边**两个大白话真实例子**讲透为什么连续预测会崩：
    - **原因 1（首步指令干扰）**：明明第 1 步只是算最简单的翻转 `R`，只因输入指令写着没见过的 `<program> R C`，自注意力看到后面的 `C`，第 1 步算 `R` 就直接算错！
    - **原因 2（二步交接断裂）**：就算第 1 步侥幸写对了 `s1`，到了第 2 步该对 `s1` 做 `C` 时，**282 个错例里有 280 个**直接无视眼前的 `s1`，跑回去照抄最开头的原始输入 `s0`！最后点出底部 Q2 结论。
- **Spoken English**:
  > `[Initial Screen]` That brings us to **Q2**: why did those models get 0%? Did they fail to learn the basic operations? Let's test **two frozen 0% models** without changing a single weight: first, **Narrow**, where `C` was trained only at Step 1; second, **Broad extended to 8-step programs**. Look at the chart: under standard continuous generation, both score **0%**. Yet on isolated single operations, Narrow scores **99.6%**! And if we run a **step-by-step reset**—feeding each predicted string back as a fresh 1-step prompt—whole-program accuracy jumps to **97.6%** on Narrow and **99.8%** on 8-step programs!
  > `[Click 1]` Why does continuous generation fail when single steps are near-perfect? Inspecting the traces reveals two concrete bugs on the right. First, **prompt interference at Step 1**: merely seeing the unfamiliar `<program> R C` header causes attention to mess up `R` right at Step 1! Second, **broken handoff at Step 2**: even when Step 1 writes the exact right `s1`, in **280 out of 282 errors**, Step 2 completely ignores `s1` and copies the original input `s0` instead. **Answer to Q2**: single-step skills are intact—failure comes purely from multi-step context interference.

---

## Slide 10 — Q3: Do High-Scoring Models Actually Use Their Intermediate States? (7:00 – 7:50 | ~50s)
- **中文节奏**：标题直白问“高分模型真的利用了中间状态吗？”。
  - 先看**左列（单字母精确手术实验）**：锁死输入 `s0 = cdaccc` 不动，只把中间状态 `s1` 第 3 个字母从 `c` 改成 `b` 造出一个 `ba`；模型立刻对改后的 `s1` 执行 `Op C (ba -> bb)`，把答案第 4 位翻成 `b`，跟随率高达 **`98.3%`**！
  - **顺带在口头/备注彻底讲清两个屏蔽对照（回应你的疑问）**：
    1. **同一个 98.7% 模型在预测时把 `s1` 遮住（Test-time Mask）**：准确率瞬间从 `98.7%` 崩到 `0.1%`。
    2. **专门训练的 `State-Blocked (MaskedAns)` 对照（它和 `Direct` 有啥区别？）**：`Direct` 根本不写 `s1`，有人会质疑“会不会 `State` 赢只是因为训练时多预测 `s1` 带来了辅助梯度（Auxiliary Loss），预测答案 `y` 时根本没看 `s1`？”所以 `MaskedAns` **训练时照常写 `s1`、照常算 `s1` 的辅助 Loss**，唯独用 Attention Mask 禁止预测最终答案 `y` 时偷看 `s1`。结果它在未见 `RC` 上只有 **`11.1%`**，改 `s1` 时答案跟随率仅 **`0.02%`**——铁证说明光有辅助训练梯度没用，预测 `y` 时必须真看 `s1`！
  - `[Click 1]` 按空格出**右列（整串替换实验 + 底部 Q3 结论）**：上面框先讲清怎么做的——**锁死原输入 `s0` 不动，把整个 `s1` 换成另一条合法字符串 `s1'`**。结果下一步如果是局部操作 `T` 或 `C`，`98%` 乖乖跟着新 `s1'` 走；但如果是全局翻转 `R`，跟随率掉到 **`41.7%`**（超一半错例跑回去翻旧输入 `s0`）。最后呼应底部 Q3 回答：确实真读了中间状态，但没彻底忘掉早期历史！
- **Spoken English**:
  > `[Initial Screen]` Now for **Q3**: do our high-scoring **98.7%** models genuinely **use** the intermediate states they write? On the left, we lock the original input `s0 = cdaccc` and edit **just one letter** in state `s1` from `c` to `b`, creating a new `ba` pair. Watching the animation, the model applies **Operation C (`ba -> bb`)** to that edited state and flips the next letter in `Answer y` **98.3%** of the time! Conversely, if we mask `s1` at test time on this same model, accuracy crashes to **0.1%**. Even a specially trained **State-Blocked control**—which still generates `s1` for auxiliary training loss like `State`, but blocks final-answer attention from reading `s1`—gets only **11.1%** on unseen `RC` and **0.02%** follow.
  > `[Click 1]` On the right, we push harder with a **Whole-State Swap**: keeping `s0` locked while replacing the **entire string `s1`** with a new string `s1'`. Local operations `T` and `C` still follow the new `s1'` **98%** of the time, whereas global reversal `R` drops to **41.7%**, often pulling characters from old `s0`. **Answer to Q3**: yes—high-scoring models causally read their intermediate states, though global operations still peek back at earlier history.

---

## Slide 11 — Cross-Task Check: Modulo-7 Register Programs (7:50 – 8:15 | ~25s)
- **中文节奏**：用 25 秒快节奏展示跨任务复验：在完全不同的 3 寄存器模 7 算术任务（测试未见过的“先乘后加 `MUL -> ADD`”依赖）上，6 个全新随机种子全部复现：**`State 89.3%`** 远超 `Direct 33.7%` 和 `Filler 25.9%`；Q2 逐步重置 `99.7%`、Q3 改寄存器跟随率 `86.8%` 全部成立。
- **Spoken English**:
  > To verify this isn't an quirk of strings, we replicated our setup on **3-register modulo-7 arithmetic programs**, holding out unseen `MUL -> ADD` dependencies across six fresh seeds. Every finding replicates: **State averages 89.3%** versus **33.7% Direct** and **25.9% Filler**, step-by-step reset reaches **99.7%**, and editing an active register flips the model's answer **86.8%** of the time.

---

## Slide 12 — Conclusions, Limitations & Future Outlook (8:15 – 8:45 | ~30s)
- **中文节奏**：最后稳稳收束：
  1. **一句总回答（High-Level Answer）**：中间执行步骤**只有**在把未见组合真正拆成对齐的、训练见过的单步接力时才能显著提升组合泛化——它不是白送的魔法算力。
  2. **Q1 / Q2 / Q3 逐一闭环**（用直白的 `State Use` 替代生僻的 `Faithful`）。
  3. **局限性与未来展望（Limitations & Outlook）**：坦诚说明我们是在小规模符号沙盘和显式 2D 坐标下做的受控机理实验，不等同于自然语言大模型直接推理；但我们发现的**结构化状态对齐**与**逐步重置上下文（Step-by-Step Context Reset）**，可直接启发更大模型和 **Multi-Step LLM Agent 系统**（每步把环境状态摘出来重置上下文，避免长历史注意力串味）。致谢并欢迎提问！
- **Spoken English**:
  > Let's wrap up. **Overall**, intermediate steps improve compositional generalization **not** by adding extra thinking tokens, **but only when they turn an unseen combination into aligned, well-covered single-step state handoffs**. Specifically: for **Q1**, states must split the unseen seam within trained coverage and 2D alignment; for **Q2**, 0% failures come from multi-step prompt interference while single-step skills stay at **99.6%**; and for **Q3**, successful models genuinely **use their states** (**98.3%** follow), while still partially attending to early input.
  > **Limitations & Outlook**: our study uses compact 0.8M Transformers on clean symbolic tasks with explicit 2D coordinates, rather than natural-language LLMs. Looking ahead, extending **structured state alignment** and **step-by-step context reset** to larger models and **multi-step Agent workflows**—passing only the clean current state to each step instead of an ever-growing prompt—is a promising path to reliable multi-step reasoning. Thank you, and we welcome your questions!

---

## Backup Slides (For Q&A Only)
- **Backup B1 — Late-C Training Dose Sweep**: Shows all 36 checkpoints across 12 doses (0% to 100% late-position `C`). Even small exposure (5–10%) lifts accuracy above 96%, while 40% has a single-seed dip on seed 104 (3.3%), showing seed variance rather than a rigid deterministic threshold.
- **Backup B2 — Multi-C Generalization (`At-Most-One-C -> Multi-C`)**: Trained on programs with at most one `C`, `2D State` still achieves **98.6%** overall (**97.7%** when the second `C` actively rewrites vs. **6.7%** for `Direct`), showing moderate state distribution shift does not break `State`.
