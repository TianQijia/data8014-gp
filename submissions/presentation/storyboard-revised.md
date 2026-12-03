# DATA8014 Topic 4.6b — Podium Cue Notes (8.5 Min, Bullet Format)

> **How to use on stage**: Every slide note below has only **3–4 short bullets** (`Core` / `Setup` / `Result & Why` / `Say`). Glance down for 1 second, grab the keyword + number, and speak naturally!

---

## Slide 1 — Title Cover (~15s)
- **[本页讲啥]** 开场点题：中间执行步骤到底能不能改善“未见组合泛化”？
- **[Say]**:
  - Hi everyone, we are Group 22 (Xinfeng Zhang & Qijia Tian).
  - Our topic asks a simple question: **Do intermediate execution steps truly help a model combine familiar operations in unseen orders?**

---

## Slide 2 — Background (~45s)
- **[本页讲啥]** LLMs 用 Scratchpad / CoT 先写中间状态再给答案；我们要测**中间状态本身到底有没有用**，因为有 3 种替代解释 → `[按空格]` 所以我们用可控的 Symbolic Tasks 来精确验证。
- **[Top & 3 Alternative Explanations]**:
  - LLMs use Scratchpad / Chain-of-Thought to write intermediate states before the final answer — **but do intermediate states themselves truly help?**
  - Three alternative explanations could account for CoT gains without real state reasoning:
    1. **Extra Compute Steps**: Longer sequences simply give the Transformer more forward computation steps.
    2. **Equivalent Training Shortcuts**: Training op sequences may share the exact same input-output behavior as test combinations (solved by memory, steps unused).
    3. **Unused Intermediate States**: Auxiliary loss teaches the model to write plausible steps, while the final answer still reads the initial input directly.
- **[Click 1 — Why Symbolic Tasks]**:
  - To separate real state reasoning from these three shortcuts, we build **controlled Symbolic Tasks** (String Transformations & Modulo-7 Registers) where every intermediate state and equivalence can be verified exactly.

---

## Slide 3 — Task 1: Equal-Length String Transformations (~45s)
- **[本页讲啥]** 介绍主任务：3 个等长字符串操作 `R / T / C`（顶部循环动图） → `[按空格]` 看一个 3 步例子 `T -> C -> R`。
- **[Top (Looping GIF)]**:
  - Strings of `a, b, c, d` (length 8–16), 3 exact ops:
  - **R** = Reverse whole string; **T** = Shift 1st char to end; **C** = Rewrite every `ba -> bb` simultaneously.
- **[Click 1 — Bottom Example]**:
  - A program chains 1 to 4 ops: e.g., `T -> C -> R` turns `s0` into `s1`, `s2`, and final answer `y`.

---

## Slide 4 — Model Architecture & Three Training Modes (~50s)
- **[本页讲啥]** 先指左边讲模型和 Loss → 右边依次出 `Direct` → `[按空格] State` → `[按空格] Filler`。
- **[Left — Model & Objective]**:
  - Same **0.83M 4-layer causal Transformer decoder** for all runs.
  - Objective: standard **next-token cross-entropy loss** on target tokens.
- **[Right — 3 Paired Modes]**:
  - **1. Direct** (default): `s0 + ops -> y` (no intermediate steps).
  - **[Click 1] 2. State**: `s0 + ops -> s1 | s2 | y` (supervise every intermediate string).
  - **[Click 2] 3. '#' Filler**: replace `s1, s2` with `#` of the **exact same length** (controls for extra compute tokens!).

---

## Slide 5 — Benchmark Split: Function Audit & Unseen RC (~55s)
- **[本页讲啥]** 穷举 120 个操作序列 → `[按第1下]` 同色表示完全相同的函数 → `[按第2下]` 红框含 `RC` 做测试集，无框做训练集。
- **[Initial]**: Enumerate all 120 programs of 1–4 steps.
- **[Click 1 — Same Color = Same Function]**:
  - Different op sequences can give the exact same output on all inputs (e.g., `TC = RRTC`, and `TRTC = RC`).
- **[Click 2 — Red Box = Test Set, Unboxed = Train Set]**:
  - **Why hold out `RC`?** To test true compositional generalization, the model must learn `R, T, C` individually in training, **never see `RC` together**, and be tested on **all `RC` programs** (`15,552` cases; `TRTC` also removed from train so it cannot cheat).

---

## Slide 6 — Ablation Conclusion: 2D Positional Encoding Unlocks 98.7% (~50s)
- **[本页讲啥]** 左边高亮位置编码模块 → `[按空格]` 右上讲 1D 变体全不行、2D 飙到 `98.7%` → 右下指着 `State` 框说清原因：2D 帮模型把每个状态分段对齐，模型不用再费算力切分状态，能专心读状态内容。
- **[Left]**: Same 0.83M Transformer & Broad data (`8,192` train / `15,552` unseen `RC`); we ablate the **Positional Embedding** block.
- **[Click 1 — Top Right Results]**:
  - Initial **1D Absolute** gets only **53.2%** (`≈` Filler **52.2%**); other 1D RoPE priors stay low or unstable across seeds.
  - **2D Positional Encoding** jumps to **98.7%** (`97.8% vs Direct 16.0%` when `C` actually changes the answer)!
- **[Bottom Right — Simple Reason]**:
  - Look at the `State` box below: **2D gives each state its own segment & column `(0..n-1)`** — this frees the model from figuring out where states start/end, so it can focus on the state information itself!

---

## Slide 7 — Roadmap: Probing Our 2D Model on Q1, Q2, Q3 (~20s)
- **[本页讲啥]** 简短过渡：锁定这个高分 2D 模型，对比追问三个问题（Q1 边界、Q2 失败模型错在哪、Q3 表现最好的模型真用状态了吗）。
- **[Say]**:
  - Locking in this 2D model, we test three questions:
  - **Q1**: Where are the exact boundaries where steps help or fail?
  - **Q2 (Failed Models)**: When accuracy drops to 0%, is it a single-step bug or a multi-step bug?
  - **Q3 (Best Models)**: Do our best-performing models truly read their intermediate states?

---

## Slide 8 — Q1: When Do Steps Help — and Where Do They Fail? (~55s)
- **[本页讲啥]** 先讲左列（只给 1 个粗粒度状态：切开 `RC` vs 跳过 `RC`） → `[按空格]` 讲右列（3 条归零边界）+ 底部结论。
- **[Left — Coarse 1-State Placement (`R -> C -> T`)]**:
  - Setup (top): Supervise only **1 state** — either **after R** (splits `RC`) or **after C** (skips `RC`).
  - Result (bottom): **Splits RC = 79.1%** vs. **Skips RC = 3.3%** (worse than `#` Filler `18.3%`; feeding true `s2` recovers `70.3%`).
- **[Click 1 — Right Boundaries & Answer]**:
  - Train `C` only at Step 1 (**Narrow**), Width `> 16`, or Depth `> 4` → **all drop to ~0%**.
  - **Answer to Q1**: Steps help **only** when a state splits the unseen pair, within trained step positions, width, and depth.

---

## Slide 9 — Q2: Why Do Failed Models Break — Single Step or Multi-Step? (~55s)
- **[本页讲啥]** 左边看两个 0% 冻结模型（`Narrow` 和 `Broad 8步`）单步其实 `99.6%`、逐步重置恢复到 `97.6%–99.8%` → `[按空格]` 右边讲两个直白原因。
- **[Left — Frozen-Weight Test]**:
  - Test two 0% models without changing weights: **Narrow** (`C` trained only at Step 1) & **Broad at Depth L=8**.
  - Continuous prompt = **0%**, **Single op alone = 99.6%**, **Step-by-Step Reset = 97.6% & 99.8%**!
- **[Click 1 — Right Why Continuous Fails]**:
  - **Bug 1 (Step 1)**: Just seeing unfamiliar `R C` in the prompt makes attention mess up `R` at Step 1.
  - **Bug 2 (Step 2)**: Even when `s1` is right, in **280 / 282** errors Step 2 ignores `s1` and copies `s0`!
  - **Answer to Q2**: Single-step skills are intact (`99.6%`); failure comes purely from continuous multi-step interference.

---

## Slide 10 — Q3: Do Best-Performing Models Truly Use Their States? (~50s)
- **[本页讲啥]** 左边循环动图（结尾停 4 秒）：锁死 `s0` 只改 `s1` 一个字母，答案跟随率 **`98.3%`**（遮住 `s1` 掉到 `0.1%`） → `[按空格]` 右边把整条 `s1` 换成 `s1'`：局部 `T/C` `98%` 跟新串，全局 `R` 掉到 `41.7%`。
- **[Left — Test A: Edit 1 Letter in `s1`]**:
  - Lock `s0 = cdaccc`; flip 1 letter in `s1` (`c -> b`) to create `ba` → model applies `Op C (ba -> bb)` and flips `y` **98.3%** of the time!
  - Hide `s1` at test time → accuracy drops **98.7% → 0.1%**; attention-blocked control (`MaskedAns`) gets **0.02%** follow.
- **[Click 1 — Right Test B: Swap Whole `s1 -> s1'`]**:
  - Keep old `s0`, replace entire `s1` with new `s1'`: local ops **T (98.4%)** & **C (97.6%)** follow `s1'`, but global **R drops to 41.7%** (>50% errors copy old `s0`).
  - **Answer to Q3**: Yes — top models genuinely read `s1`, though global ops still partially peek back at `s0`.

---

## Slide 11 — Cross-Task Check: Modulo-7 Registers (~25s)
- **[本页讲啥]** 在 3 寄存器模 7 算术任务（6 个新种子，留出未见 `MUL -> ADD`）上全部复现。
- **[Key Numbers]**:
  - **State = 89.3%** vs. **Direct 33.7%** and **Filler 25.9%** (wins in 6/6 seeds).
  - Step Reset = **99.7%** (Q2); editing an active register flips the answer **86.8%** of the time (Q3).

---

## Slide 12 — Summary, Limitations & Outlook (~30s)
- **[本页讲啥]** 一句话总结 + Q1/Q2/Q3 回应 + 局限性与扩展（大模型结构化草稿、Agent 每步重置上下文）。
- **[Say]**:
  - **Overall**: Intermediate steps don't add magic compute — they work **only** when they split unseen combinations into aligned, well-covered step handoffs.
  - **Q1** needs seam-splitting & 2D alignment; **Q2** shows 0% failures are multi-step context bugs (`99.6%` single-step); **Q3** proves best models read `s1` (`98.3%` follow).
  - **Limitations & Future**: Tested on compact 0.83M symbolic tasks with explicit 2D indices; next, bring structured state alignment to larger models and **step-by-step context reset** to multi-step **LLM Agents**!

---

## Slide 13 — Thank You & Q&A (~5s)
- **[Say]**: Thank you for listening! Xinfeng and I are happy to take any questions.
