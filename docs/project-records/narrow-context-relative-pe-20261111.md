# Narrow 的上下文覆盖与相对二维编码

## 冻结设计

[实验配置](../../configs/narrow-context-20261111.json)固定 30,000 更新、batch 128、BF16、原优化器与缓存组批。三个面板为与前一轮相同的共同 seen、原 held-out、fresh held-out。主指标为原 held-out 最终答案加权精确匹配率。

混合剂量只把原 narrow 的起始 `CT` 调换成 `TC`，保持原 8,192 个输入及顺序、程序长度、每个样本的 R/T/C 多重集合、每个深度的 C 次数和全局 3,994 次 C。改写模板必须在审计的 broad 训练集合内，排除 `RC`、其函数等价模板以及任何更早位置出现 R 的改写。剂量为改写行数占 8,192 的比例，对应 0、41、82、164、410、819、1,359 行。各深度采用 broad 晚 C 行数分配的嵌套抽样。可用的相邻交换槽有 1,529 个，因此最高点采用与 broad 相同的 16.59% 晚 C 行率。Broad 还有重复 C 及其它上下文，作为独立参考点。训练监督的状态串按执行器重算。相邻交换可改变 C 实际改写的字符数，各剂量的改写字符数和改变最终答案的行数均单独留存。

原分段重置 2D State 在七档 × seed 102、103、104 新训 21 个，Direct 只在零剂量和最高剂量用 seed 102 新训两次。两个新编码各用原 narrow 数据训练三个 State 模型。Broad 三个原 State 检查点只重新评估。总计 29 个新训练与三项纯评估。

- 轴向相对 2D RoPE 保留原行段和段内列坐标，Q/K 各半维度按行、列旋转，底数 100。输入只有 token 嵌入。
- 步相对 2D PE 输入加零基列嵌入，操作符统一 OP 列，段起始符统一 SEP 列。第 t 个操作符与第 t 个输出段同为 step t。注意力含有每头有符号步差偏置及 `−softplus(a) × max(0, Δstep − 1)`，a 从零开始训练。因果掩码按实际 token 顺序，后面步的程序 token 在提示词里仍可见。Direct 首段 step 为程序长度，State/Filler 首段为 1。相对编码减少直接提供的绝对步号线索，上下文仍可能使模型推断步号。

三种编码的参数量分别为 829,696、796,928、817,664。对比反映完整编码方案的作用，参数量随被移除的嵌入与新增偏置一同变化。新训练继续沿用原配置的 128 宽度、4 头和 4 层。

诊断只看原 held-out 中第一个 RC，预先选取 `C(s[t−1]) ≠ C(s₀)` 的行。主诊断喂给模型真实前缀，自回归生成整个 C 状态及边界，按全体固定合格行的原权重计算 `C(s₀)` 命中率。另从自由生成中重判同一指标，并保留格式无效、正确状态、直接复制及其它结果。自由生成与固定前缀可区分前缀错误和局部 C 状态错误。镜像变化属于行为证据。

由 [混合数据工具](../../submissions/experiments/tools/build_narrow_context.py)生成数据并记录各臂 SHA256。由 [批次打包工具](../../submissions/experiments/tools/prepare_narrow_context_batch.py)绑定代码、训练数据、面板及 broad 检查点。只在空闲 GPU 上开任务，独立锁、四空闲物理核、nice 10、ionice 7。若外来计算进入同卡，仅停止自身任务，保留日志，验证检查点后续跑。失败结果与原工件保留。

## 提交与复算

研究分支 `feat/tian-narrow-context-and-relative-pe` 从 `origin/main` 的 `a39986d` 建立，训练源冻结于 `c9fc5e7`。数据生成器保留历史字节（LF 归一化 SHA256 `1e18311e593f1cbdd72fe687a4924dc36707cc70207316769ae1584d55e918e6`）；其自身哈希写入混合数据元数据，因此须保留末尾空行以复现固定的元数据哈希。七档数据清单 SHA256 为 `bebb39029579e13d63b72f19578bb74bcd4ac6001b44d2ca14fc8f3edb7ed3f2`。research10 上 Python 3.12.4、PyTorch 2.8.0+cu126 和 CUDA 12.6 通过预检，批次清单 SHA256 为 `6b80a272f1fa02d45edf9348cc3dff037670fd85aa06276e396456f429f96718`。实际提交命令如下。

```bash
ssh research10 'tmux new-session -d -s data8014-narrow-context "cd /var/tmp/ysfeng-data8014-narrow-context-20261111 && exec sh control/start.sh"'
```

[验收工具](../../submissions/experiments/tools/accept_narrow_context_batch.py)核对训练配置、数据和检查点来源，并从保存的生成 token 独立复算三套测试及 C 步诊断。只有全部模型通过验收后才生成公开结果表。[绘图入口](../../submissions/figures/narrow-context-20261111/plot_context.py)以该结果为输入。

轴向 RoPE 102 在第 13,797 步第四次因同卡外来计算让出 GPU，达到原控制器的续跑上限。训练锁释放后备份该断点及日志，逐件校验。新控制器 SHA256 为 `fff7a1c84e829268086518662d72c5a2a0c7273b19d6dd45aef58aff7a5b8417`，绑定原台账与断点 SHA256 `bc7b93ad511e3af30e4b88acc9a3c641d042e99cd508c5c0ac993a7bc59e889d`，仅接续这一项，原控制器和训练数据保留。验收时使用 `--recover axial_relative_2d_rope-state-102 bc7b93ad511e3af30e4b88acc9a3c641d042e99cd508c5c0ac993a7bc59e889d`。

```bash
ssh research10 'tmux new-session -d -s data8014-narrow-context-axial102 "cd /var/tmp/ysfeng-data8014-narrow-context-20261111 && exec sh control/start-axial102-recovery.sh"'
```

步相对 2D 102 同样达到自动恢复上限，在第 345 步保存了断点。训练状态、检查点和日志已逐文件备份并核对。使用同一独立恢复工具，验收时追加 `--recover step_relative_2d-state-102 008e2e11694df36b0486c99be70a66be9ff14850b017664f898d4e1d4f5fe355`。间歇运行日志显示该模式的步耗时高于轴向 RoPE，稳定吞吐尚待在连续空闲资源上测量。

```bash
ssh research10 'tmux new-session -d -s data8014-narrow-context-step102 "cd /var/tmp/ysfeng-data8014-narrow-context-20261111 && exec sh control/start-step102-recovery.sh"'
```

本地验收命令如下，末尾加 `--status-only` 时仅查询台账。

```powershell
python submissions/experiments/tools/accept_narrow_context_batch.py --host research10 --remote-root /var/tmp/ysfeng-data8014-narrow-context-20261111 --plan D:/tmp/data8014-narrow-context-20261111/batch/control/plan.json --backup D:/tmp/data8014-narrow-context-20261111/accepted-backup --output submissions/experiments/results/research10/narrow-context-20261111/accepted.json --recover axial_relative_2d_rope-state-102 bc7b93ad511e3af30e4b88acc9a3c641d042e99cd508c5c0ac993a7bc59e889d --recover step_relative_2d-state-102 008e2e11694df36b0486c99be70a66be9ff14850b017664f898d4e1d4f5fe355
python submissions/figures/narrow-context-20261111/plot_context.py --input submissions/experiments/results/research10/narrow-context-20261111/accepted.json --output-dir submissions/figures/narrow-context-20261111
```

## 历史自由生成端点复算

在新训练结束前，用已验收的上一轮原始生成 token 验证了诊断。在相同 15,521 个合格原留出行上，直接按整段和边界重判。此表只描述已有模型的自由生成，新的剂量实验以固定真值前缀为主诊断。

| Seed | Narrow 写出 C(s₀) | Narrow 格式无效 | Broad 写出 C(s₀) | Broad 正确 C 状态 |
| ---: | ---: | ---: | ---: | ---: |
| 102 | 9.917% | 36.461% | 0.000% | 97.103% |
| 103 | 0.319% | 58.190% | 0.000% | 100.000% |
| 104 | 0.018% | 70.120% | 0.000% | 99.861% |

这些历史端点提示先分开看格式失效和 C(s₀) 命中。固定前缀能在各模型共同的分母上检验，给出正确上游状态之后是否仍使用该错误规则。

## 统一断点续跑

2026 年 11 月 11 日上午核对时，原队列的 20 项已完成，其余 12 项因外来 GPU 计算多次中断而达到原续跑上限。没有 STOP 或存活的批次进程。合并原台账及两份单任务恢复台账后，保留 20 个完成结果哈希、12 个最新检查点哈希以及原台账文件哈希。131 份备份工件已下载并按成员校验。归档 SHA256 为 `cccf07de7cb77c22b969a45f371599b23fb3dc9189a18f9cfa94a44e4d0f49d0`。

新冻结恢复输入 `control/continuation-input-20261111.json` 的 SHA256 为 `c56dd54fac43be6a9b639f699d85676cb827b34eb2f71b85f0dec33a56116e4f`，独立控制器 `control/continue_condition_batch.py` 的 SHA256 为 `cffa65896117c0dc0c0279d2cc646c056d03f22bc7128fbd04f23bd25266bde4`。原冻结训练源、数据、预算和已完成结果沿用。续跑状态写入 `control/continued-status.json`。GPU 1、2、4 已分别接到任务。

```bash
ssh research10 'tmux new-session -d -s data8014-narrow-context-continue "cd /var/tmp/ysfeng-data8014-narrow-context-20261111 && exec sh control/start-continuation.sh"'
```

验收命令在上述两项 `--recover` 之后追加 `--continuation-sha256 c56dd54fac43be6a9b639f699d85676cb827b34eb2f71b85f0dec33a56116e4f`，以完整核对台账衔接及先前已完成结果。

## 完整批次的记录范围

本批次包括 29 次新训练（七档 State 各三个 seed 共 21 次、两个 Direct seed 102 端点、两种新编码各三个 State 共 6 次）和三项已有 broad State 检查点的重新评估。`late-c-0000` 为原分段重置 2D 的基线；新编码为 `axial_relative_2d_rope` 和 `step_relative_2d`。训练源冻结于 `c9fc5e7`，私有计划 SHA256 为 `6b80a272f1fa02d45edf9348cc3dff037670fd85aa06276e396456f429f96718`，统一续跑输入 SHA256 为 `c56dd54fac43be6a9b639f699d85676cb827b34eb2f71b85f0dec33a56116e4f`。完整训练状态及 RNG 的断点续跑是重试，不增加研究 seed；已完成结果没有重复训练。

训练器报告的 `training_elapsed_seconds` 仅代表其累计计时，包含其 I/O 和续跑；队列、评估、设备级使用量、torch 峰值 allocated/reserved、CPU RSS 和分阶段耗时均未测量，逐次运行的驱动版本亦未记录，不能由该值推断这些指标。逐模型检查点哈希、结果哈希、token 数和训练器累计时间见验收台账。图表视觉验收已完成。

本地完整验收曾遇到一个原始检查点下载截断：远端原件正确，截断的传输工件予以保留。对 `.pt` 使用压缩传输重试后，下载结果的 SHA256 与预期一致；验收重用此前已校验文件继续进行。这是传输与验收重试，没有重新训练模型。

## 完整验收结果

[验收台账](../../submissions/experiments/results/research10/narrow-context-20261111/accepted.json)保存全部 32 项的三个面板分数、探针摘要及来源信息；[图表目录](../../submissions/figures/narrow-context-20261111/README.md)包含逐模型数据与同 seed 差值。下表单位为百分比，State 为三个 seed 等权均值 ± 样本标准差，以及三个 seed 的范围；这是三个固定 seed 的描述性汇总。Direct 每个端点仅有 seed 102，故无标准差。Gold-prefix 是给定正确前缀的 C(s₀) 命中率，natural 为同一合格行上的自由生成读数，两种读数分别报告。

| 训练组（late-C 行占比） | 原 held-out EM | Gold-prefix C(s₀) | Natural C(s₀) |
| --- | ---: | ---: | ---: |
| State 0% | 0.08 ± 0.11 [0.00, 0.20] | 8.25 ± 8.91 [2.17, 18.49] | 3.42 ± 5.63 [0.02, 9.92] |
| State 0.5005% | 14.58 ± 11.11 [1.89, 22.54] | 1.13 ± 0.84 [0.33, 2.00] | 0.24 ± 0.14 [0.08, 0.34] |
| State 1.001% | 20.78 ± 17.51 [0.56, 31.47] | 1.29 ± 1.73 [0.05, 3.27] | 0.50 ± 0.69 [0.05, 1.30] |
| State 2.002% | 14.60 ± 9.73 [6.87, 25.52] | 0.79 ± 0.67 [0.02, 1.25] | 0.37 ± 0.59 [0.02, 1.06] |
| State 5.005% | 17.06 ± 18.01 [1.07, 36.57] | 0.46 ± 0.38 [0.05, 0.79] | 0.42 ± 0.62 [0.05, 1.13] |
| State 9.998% | 28.94 ± 28.21 [2.08, 58.33] | 0.19 ± 0.20 [0.00, 0.39] | 0.13 ± 0.08 [0.04, 0.18] |
| State 16.589% | 30.14 ± 21.86 [10.05, 53.41] | 0.21 ± 0.18 [0.01, 0.37] | 0.07 ± 0.07 [0.00, 0.13] |
| 天然 broad State 参照 | 98.72 ± 2.06 [96.34, 99.99] | 0.00 ± 0.00 [0.00, 0.00] | 0.00 ± 0.00 [0.00, 0.00] |
| 原 narrow，轴向相对 2D RoPE State | 2.53 ± 2.07 [0.23, 4.24] | 11.40 ± 1.23 [9.98, 12.21] | 8.15 ± 0.39 [7.73, 8.48] |
| 原 narrow，步相对 2D State | 1.69 ± 1.07 [0.66, 2.80] | 0.76 ± 0.49 [0.20, 1.11] | 1.58 ± 1.67 [0.23, 3.44] |
| Direct 0%，seed 102 | 22.21 | — | — |
| Direct 16.589%，seed 102 | 19.24 | — | — |

这些观察显示，相对于零剂量，所测正剂量组的平均 held-out EM 较高、gold-prefix C(s₀) 命中率较低，但各剂量和 seed 间变化较大，不能据此断言逐剂量单调改善。最高匹配剂量仍明显低于天然 broad 参照；CT→TC 匹配设计保持每行操作计数及全局 3,994 次 C，却不能代表天然 broad 的全部上下文，因此 broad 是不连线的独立参照。步相对编码在这些 seed 上降低了 gold-prefix C(s₀) 命中，但最终答案得分仍低；行为一致性不证明内部机制。编码方案的参数量分别为 829,696、796,928、817,664，差异不能只归于单一位置编码细节。图表的最新 PNG 和单独渲染的 PDF 已通过视觉验收：字形完整，无裁切或重叠，标记留白和刻度范围清晰。600 dpi 图表的 300 项探针类别和 32 项分数数值检查通过。

验收覆盖 32 项结果、1,769,472 条常规预测及 30 × 15,521 = 465,630 条 gold-prefix 探针记录，并核对配置、检查点、数据、源代码和探针绑定。`accepted.json` SHA256 为 `e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8`。训练 token 数在相同条件与 seed 下分别为 State 102：192,697,317，State 103：192,697,465，State 104：192,698,235，Direct 102：117,239,276。Seen 结果也有下降：2.002% 剂量 seed 102 为 88.572%，轴向 RoPE seed 104 为 88.944%；完整面板结果见验收台账。
