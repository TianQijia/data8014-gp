# DATA 8014 Final Project Presentation Script (Topic 4.6b)

- **Title**: *Do Intermediate Execution Steps Improve Compositional Generalization?*
- **Presenters**: Xinfeng Zhang & Qijia Tian (Group 22 · MedAI2 · The University of Hong Kong)
- **Corresponding Deck**: `submissions/presentation/topic-46b-revised.pptx` (13 Main Slides + 2 Backup Slides)
- **Target Duration**: **~8 minutes** (~1,120 simple spoken words + 10 `[Click]` transitions)

---

## Pacing Overview (8:00 Total)

| Slide | Section / Slide Title | Clicks | Target Time | Cumulative |
| :---: | :--- | :---: | :---: | :---: |
| **1** | Title Cover | 0 | 0:15 | 0:15 |
| **2** | Background | 1 | 0:45 | 1:00 |
| **3** | Equal-Length String Transformations: `R, T, C` | 1 | 0:35 | 1:35 |
| **4** | Shared Transformer Architecture & Three Training Modes | 2 | 0:45 | 2:20 |
| **5** | Preventing Function Leakage & Holding Out Unseen `RC` | 2 | 0:50 | 3:10 |
| **6** | 2D Positional Encoding Unlocks 98.7% Generalization | 1 | 0:45 | 3:55 |
| **7** | Locking In Our 2D Model to Probe Three Core Questions | 0 | 0:25 | 4:20 |
| **8** | Q1: When Do Intermediate Steps Help — and Where Do They Fail? | 1 | 0:55 | 5:15 |
| **9** | Q2: Why Do Failed Models Break — Single Step or Multi-Step? | 1 | 0:50 | 6:05 |
| **10** | Q3: Do Best-Performing Models Truly Use Their States? | 1 | 0:50 | 6:55 |
| **11** | Replication on Modulo-7 Register Arithmetic Programs | 0 | 0:25 | 7:20 |
| **12** | Summary: Do Intermediate Execution Steps Improve Generalization? | 0 | 0:35 | 7:55 |
| **13** | Thank You & Questions Welcome | 0 | 0:05 | 8:00 |

---

## Slide-by-Slide Spoken Script

### Slide 1 — Title Cover (0:00 – 0:15 | ~15s)
> **中文节奏**：开场问好，用一句话把题目翻译成大白话问题。

Hi everyone. Today Qijia and I are presenting Topic 4.6b: *Do Intermediate Execution Steps Improve Compositional Generalization?*

Simply put, if a model learns basic operations during training, does writing intermediate steps really help it combine them in unseen ways at test time?

---

### Slide 2 — Background (0:15 – 1:00 | ~45s)
> **中文节奏**：大模型常用 CoT 先写中间步骤再给答案 → 抛出 3 种“不用真读中间状态也能涨分”的替代解释 → `[Click]` 缩小研究范围到可控符号任务（字符串变换 + 模 7 寄存器）。

Large language models often use a scratchpad or Chain-of-Thought to write intermediate states step by step before the final answer.

We want to know whether those intermediate states themselves are truly useful, because there are three other explanations for the gain.

First, writing more steps makes the sequence longer, giving the Transformer more computation steps without actually using the state content.

Second, training sequences may share the exact same input-output behavior as the test combination, so the model solves it by memory and leaves the steps unused.

Third, training supervision may teach the model to write reasonable-looking steps, while its final answer still reads the initial input directly.

**[Click]**

To narrow our research scope and test this cleanly, we build controlled symbolic tasks—string transformations and modulo-7 registers—where we can check every state and every function exactly.

---

### Slide 3 — Equal-Length String Transformations: R, T, C (1:00 – 1:35 | ~35s)
> **中文节奏**：看顶部循环动图讲清 `R`（反转）、`T`（首字母移到末尾）、`C`（同步把相邻 `ba` 改成 `bb`） → `[Click]` 看底部 3 步程序例子 `T -> C -> R`。

Here is our main string task. We use equal-length strings over four letters—`a`, `b`, `c`, and `d`—and three simple operations.

`R` reverses the whole string. `T` moves the first letter to the end. And `C` changes every adjacent `"ba"` pair into `"bb"` at the same time.

**[Click]**

A program runs one to four operations in order. For example, `T` then `C` then `R` turns input `s0` into `s1`, then `s2`, and finally the answer `y`.

---

### Slide 4 — Shared Transformer Architecture & Three Training Modes (1:35 – 2:20 | ~45s)
> **中文节奏**：先指左边讲共享的 83 万参数因果 Transformer 与 Next-Token Loss → 右边先讲默认基线 `1. Direct` → `[Click]` 出 `2. State` → `[Click]` 出等长 `#` 对照组 `3. Filler`。

On the left is our network. Every experiment uses the same 0.83-million-parameter, 4-layer causal Transformer, trained from scratch with standard next-token prediction loss.

On the right are our three training modes on the exact same inputs. **Direct** is the natural baseline: given the input string and operations, it predicts only the final answer `y`.

**[Click]**

**State** adds step-by-step supervision: the model writes every intermediate string—`s1`, then `s2`—before `y`.

**[Click]**

Third, **Filler** replaces every intermediate string with `"#"` symbols of the exact same length, checking whether extra compute tokens alone help.

---

### Slide 5 — Preventing Function Leakage & Holding Out Unseen RC (2:20 – 3:10 | ~50s)
> **中文节奏**：先看列举出的 1–4 步序列 → `[Click]` 同色 = 完全相同的输入输出函数（如 `TC = RRTC`、`TRTC = RC`） → `[Click]` 红框含 `RC` 作为未见测试集（并删掉伪装的 `TRTC`），无框作为训练集。

Next, how do we split training and testing? First, we list all 120 operation sequences of length 1 to 4.

**[Click]**

In this closed world, different sequences can produce the exact same output on all inputs. Here, same color means the exact same function—like `TC` and `RRTC`, or `TRTC` and `RC`.

**[Click]**

To test compositional generalization, we must test an unseen operation pair. So our training set teaches `R`, `T`, and `C` well, but never includes `R` followed right by `C`. All sequences with `RC`—inside the red boxes—form our unseen test set, we drop `TRTC` so the model cannot cheat, and the unboxed ones form our training set.

---

### Slide 6 — 2D Positional Encoding Unlocks 98.7% Generalization (3:10 – 3:55 | ~45s)
> **中文节奏**：指左边架构图的位置编码模块 → `[Click]` 右上看消融结果（1D 只有 `53.2%`，其他 1D 变体也不稳，2D 跃升至 `98.7%`） → 右下指着 `State` 框解释：2D 把每个状态干净切开，模型不用耗费精力找状态边界，能专心学状态本身的信息。

Keeping the model and data fixed, we tested different positional encodings—the highlighted block on the left.

**[Click]**

At first, we used 1D absolute positional encoding, and State got only 53.2 percent, almost the same as `"#"` Filler. Other 1D encodings with extra priors also stayed low or unstable across seeds.

When we switched to 2D positional encoding, unseen `RC` accuracy jumped to 98.7 percent!

Look at the State box on the bottom right: 2D separates each intermediate state cleanly by giving every state its own segment and column index. That frees the model from wasting effort locating state boundaries, so it can focus on learning the state information itself.

---

### Slide 7 — Locking In Our 2D Model to Probe Three Core Questions (3:55 – 4:20 | ~25s)
> **中文节奏**：承上启下过渡页：锁定 98.7% 的 2D 模型，依次引出 Q1（生效边界）、Q2（针对失败模型：错在单步还是多步）、Q3（针对最优模型：真读了中间状态吗）。

Now we lock in this 98.7 percent 2D model and ask three clear questions.

**Q1** asks about boundaries: when do intermediate steps help, and where do they fail?

**Q2** looks at failed models: do they fail on single steps, or only in continuous multi-step generation?

And **Q3** looks at our best-performing models: do they truly read and use their intermediate states?

---

### Slide 8 — Q1: When Do Intermediate Steps Help — and Where Do They Fail? (4:20 – 5:15 | ~55s)
> **中文节奏**：左列讲 3 步任务只监督 1 个状态的对比（放在第 1 步后切开 `RC` 拿 `79.1%`，放在第 2 步后跳过 `RC` 跌到 `3.3%`；喂真 `s2` 弹回 `70.3%`） → `[Click]` 右列讲三条归零边界（`C` 只训第 1 步、长度 >16、步数 >4）并给出 Q1 回答。

Here is Q1, with the experiment setup on top and results below.

On the left, suppose on 3-step tasks we train the model to write only one intermediate state: either always after Step 1, or always after Step 2. At test time on unseen `R -> C -> T`, writing `s1` after Step 1 splits unseen `RC` into familiar `R` plus familiar `CT`, reaching 79.1 percent. Waiting until Step 2 forces the model to cross unseen `RC` in one leap, and accuracy crashes to 3.3 percent—worse than `"#"` Filler! Giving the true state `s2` brings it back to 70.3 percent, showing the state must split the unseen pair.

**[Click]**

On the right, if `C` is trained only at Step 1, or if test strings exceed length 16 or depth 4, accuracy drops to zero. So steps help only when they split the unseen pair within trained position, width, and depth.

---

### Slide 9 — Q2: Why Do Failed Models Break — Single Step or Multi-Step? (5:15 – 6:05 | ~50s)
> **中文节奏**：左列对比 `Continuous prompt`（0%）与单步 / `Step-by-step reset`（飙回 `97.6%–99.8%`） → `[Click]` 右列讲清两个原因：Reason 1 第 1 步受未见指令干扰，Reason 2 第 2 步无视 `s1` 照抄原输入 `s0`（280/282）。

In Q2, why did those models get zero percent? We test two zero-percent models with frozen weights: **Narrow**, where `C` was trained only at Step 1, and **Broad** tested on 8-step programs.

With a normal continuous prompt, both get zero. Yet on single operations alone—or when we reset the prompt step by step—all the failed models jump from zero to over 97 percent!

**[Click]**

On the right are the two reasons continuous generation fails. First, at Step 1, just seeing the unfamiliar `"R C"` prompt makes attention corrupt Step 1 right away. Second, even when Step 1 gets `s1` right, Narrow never learned to apply `C` at Step 2—in 280 out of 282 errors, Step 2 ignores `s1` and copies the initial input `s0`! So single-step skills are fine; failure comes from multi-step interference.

---

### Slide 10 — Q3: Do Best-Performing Models Truly Use Their States? (6:05 – 6:55 | ~50s)
> **中文节奏**：左列 Test A 看循环动图：锁死 `s0` 只改 `s1` 一个字母造出 `ba`，答案 `98.3%` 跟着翻转（遮住 `s1` 跌到 `0.1%`；屏蔽注意力仅 `0.02%`） → `[Click]` 右列 Test B 整串替换 `s1 -> s1'`：局部 `T/C` `98%` 跟新串，全局翻转 `R` 掉到 `41.7%`。

Now Q3: do our best models truly use their intermediate states?

In **Test A** on the left, keeping `s0` locked, we change one letter in `s1` from `c` to `b`, creating `"ba"`. As the animation shows, our 2D State model applies rule `C` and changes the next letter in the answer 98.3 percent of the time! Hiding `s1` at test time drops accuracy to 0.1 percent, and blocking attention to `s1` gives only 0.02 percent follow rate.

**[Click]**

In **Test B** on the right, we replace the whole state `s1` with a new string `s1'`. Local operations `T` and `C` follow the new state 98 percent of the time, while global reversal `R` drops to 41.7 percent, often copying old `s0`. So yes—best models truly read their states, though global operations still look back at early input.

---

### Slide 11 — Replication on Modulo-7 Register Arithmetic Programs (6:55 – 7:20 | ~25s)
> **中文节奏**：跨任务验证：3 寄存器模 7 算术任务在 6 个全新随机种子上一致复现（`State 89.3%`、逐步重置 `99.7%`、改活跃寄存器跟随率 `86.8%`）。

To check that this holds beyond strings, we tested 3-register arithmetic modulo 7 across six new seeds, holding out unseen multiply-then-add compositions.

Everything holds up: State reaches 89.3 percent versus 33.7 for Direct and 25.9 for Filler, step-by-step reset hits 99.7 percent, and changing a used register flips the answer 86.8 percent of the time.

---

### Slide 12 — Summary: Do Intermediate Execution Steps Improve Generalization? (7:20 – 7:55 | ~35s)
> **中文节奏**：先念顶部总回答 → 再点 Q1 / Q2 / Q3 三张卡片核心句 → 最后两句话点出局限性（小规模符号沙盘 + 显式二维坐标）与未来扩展（更大模型的结构化草稿 + 多步 Agent 逐步重置上下文）。

To sum up: intermediate steps do not work just by adding extra tokens. They help only when they decompose an unseen combination into aligned, well-trained single-step handoffs.

For **Q1**, states must split the crucial unseen seam and stay inside trained position, width, and depth. For **Q2**, failed models still work well on single-step inference; failures come from multi-step interference due to attention corruption and insufficient late-step training. And for **Q3**, our best-performing models genuinely use intermediate states.

As a limitation, we use small 0.83M symbolic models with explicit 2D coordinates rather than natural-language LLMs. Looking ahead, we can bring structured state alignment to larger models, and use step-by-step context reset in multi-step LLM agent systems so long histories do not interfere.

---

### Slide 13 — Thank You & Questions Welcome (7:55 – 8:00 | ~5s)

Thank you for listening! Xinfeng and I are happy to take your questions.

---

## Backup Slides Quick Q&A Notes (If Asked)

### Backup B1 — Late-C Training Dose Sweep & Markovianity Phase Transition (Slide 14)
- **When to jump here**: If asked *"How much Step 2+ training data for `C` do you actually need so `Narrow` doesn't get 0%?"*
- **What to say**:
  > We swept the fraction of late-position `C` examples from 0% up to 50% across 36 checkpoints. Even 5% to 10% late-`C` exposure lifts unseen `RC` accuracy above 96% on most seeds, though one seed still dips at 40%, showing high seed sensitivity near the boundary rather than a fixed deterministic threshold.

### Backup B2 — Full Q1 Condition Breakdown: Seam, Predecessor & Multi-C (Slide 15)
- **When to jump here**: If asked *"What if a test program uses `C` twice (`Multi-C`), when training had at most one `C`?"*
- **What to say**:
  > Panel C on the right tests training with at most one `C` and evaluating on `Multi-C` programs. 2D State still achieves 98.6% overall—and 97.7% when the second `C` actively rewrites the string, versus just 6.7% for Direct—showing moderate state distribution shift does not break State supervision.
