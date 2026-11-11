# Late-C 剂量与窄训练位置编码对照

表内分数与 C(s₀) 比例均以百分比表示。训练重复单位为 seed。
均值为 seed 等权平均，括号内为样本标准差（百分点）。
Direct 只在两个端点使用 seed 102。破折号表示该指标不适用或标准差不可定义。

## 按组汇总

| 训练组 | 条件 | late C 行占比 | n | Held-out EM | Seen EM | Fresh EM | Gold-prefix C(s₀) | Natural C(s₀) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| late-c-0000 | state | 0.000% | 3 | 0.08 (0.11) | 98.18 (2.29) | 0.13 (0.15) | 8.25 (8.91) | 3.42 (5.63) |
| late-c-0041 | state | 0.500% | 3 | 14.58 (11.11) | 99.95 (0.08) | 14.59 (11.04) | 1.13 (0.84) | 0.24 (0.14) |
| late-c-0082 | state | 1.001% | 3 | 20.78 (17.51) | 100.00 (0.00) | 20.92 (17.66) | 1.29 (1.73) | 0.50 (0.69) |
| late-c-0164 | state | 2.002% | 3 | 14.60 (9.73) | 96.19 (6.59) | 14.68 (9.73) | 0.79 (0.67) | 0.37 (0.59) |
| late-c-0410 | state | 5.005% | 3 | 17.06 (18.01) | 99.63 (0.64) | 17.27 (18.09) | 0.46 (0.38) | 0.42 (0.62) |
| late-c-0819 | state | 9.998% | 3 | 28.94 (28.21) | 100.00 (0.00) | 28.99 (28.40) | 0.19 (0.20) | 0.13 (0.08) |
| late-c-1359 | state | 16.589% | 3 | 30.14 (21.86) | 99.54 (0.80) | 29.99 (21.80) | 0.21 (0.18) | 0.07 (0.07) |
| broad | state | 16.589% | 3 | 98.72 (2.06) | 99.76 (0.40) | 98.65 (2.26) | 0.00 (0.00) | 0.00 (0.00) |
| late-c-0000 | direct | 0.000% | 1 | 22.21 | 99.29 | 21.69 | — | — |
| late-c-1359 | direct | 16.589% | 1 | 19.24 | 98.84 | 18.46 | — | — |
| axial_relative_2d_rope | state | 0.000% | 3 | 2.53 (2.07) | 96.27 (6.35) | 2.40 (1.90) | 11.40 (1.23) | 8.15 (0.39) |
| step_relative_2d | state | 0.000% | 3 | 1.69 (1.07) | 99.98 (0.04) | 1.89 (1.19) | 0.76 (0.49) | 1.58 (1.67) |

## 各 seed 的分数

| 训练组 | 条件 | Seed | 来源 | Held-out EM | Seen EM | Fresh EM | Gold-prefix C(s₀) | Natural C(s₀) |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| late-c-0000 | state | 102 | trained | 0.20 | 95.61 | 0.30 | 18.49 | 9.92 |
| late-c-0000 | state | 103 | trained | 0.05 | 98.94 | 0.08 | 4.11 | 0.32 |
| late-c-0000 | state | 104 | trained | 0.00 | 100.00 | 0.00 | 2.17 | 0.02 |
| late-c-0041 | state | 102 | trained | 22.54 | 99.99 | 22.67 | 1.05 | 0.34 |
| late-c-0041 | state | 103 | trained | 1.89 | 99.99 | 2.01 | 0.33 | 0.08 |
| late-c-0041 | state | 104 | trained | 19.31 | 99.85 | 19.09 | 2.00 | 0.30 |
| late-c-0082 | state | 102 | trained | 31.47 | 100.00 | 31.68 | 0.05 | 0.05 |
| late-c-0082 | state | 103 | trained | 0.56 | 100.00 | 0.54 | 3.27 | 1.30 |
| late-c-0082 | state | 104 | trained | 30.29 | 100.00 | 30.56 | 0.54 | 0.15 |
| late-c-0164 | state | 102 | trained | 6.87 | 88.57 | 6.81 | 0.02 | 0.02 |
| late-c-0164 | state | 103 | trained | 11.40 | 99.99 | 11.66 | 1.10 | 0.04 |
| late-c-0164 | state | 104 | trained | 25.52 | 100.00 | 25.56 | 1.25 | 1.06 |
| late-c-0410 | state | 102 | trained | 13.53 | 98.89 | 14.14 | 0.79 | 1.13 |
| late-c-0410 | state | 103 | trained | 1.07 | 100.00 | 0.95 | 0.54 | 0.08 |
| late-c-0410 | state | 104 | trained | 36.57 | 100.00 | 36.71 | 0.05 | 0.05 |
| late-c-0819 | state | 102 | trained | 26.41 | 100.00 | 26.50 | 0.17 | 0.17 |
| late-c-0819 | state | 103 | trained | 2.08 | 100.00 | 1.92 | 0.39 | 0.18 |
| late-c-0819 | state | 104 | trained | 58.33 | 100.00 | 58.55 | 0.00 | 0.04 |
| late-c-1359 | state | 102 | trained | 26.94 | 98.61 | 27.07 | 0.37 | 0.13 |
| late-c-1359 | state | 103 | trained | 10.05 | 100.00 | 9.79 | 0.25 | 0.08 |
| late-c-1359 | state | 104 | trained | 53.41 | 100.00 | 53.10 | 0.01 | 0.00 |
| broad | state | 102 | reference | 96.34 | 99.30 | 96.04 | 0.00 | 0.00 |
| broad | state | 103 | reference | 99.99 | 100.00 | 100.00 | 0.00 | 0.00 |
| broad | state | 104 | reference | 99.82 | 99.98 | 99.90 | 0.00 | 0.00 |
| late-c-0000 | direct | 102 | trained | 22.21 | 99.29 | 21.69 | — | — |
| late-c-1359 | direct | 102 | trained | 19.24 | 98.84 | 18.46 | — | — |
| axial_relative_2d_rope | state | 102 | trained | 0.23 | 99.93 | 0.28 | 12.21 | 8.48 |
| axial_relative_2d_rope | state | 103 | trained | 3.11 | 99.94 | 2.98 | 12.02 | 8.25 |
| axial_relative_2d_rope | state | 104 | trained | 4.24 | 88.94 | 3.94 | 9.98 | 7.73 |
| step_relative_2d | state | 102 | trained | 0.66 | 99.99 | 0.77 | 0.96 | 0.23 |
| step_relative_2d | state | 103 | trained | 2.80 | 100.00 | 3.14 | 0.20 | 3.44 |
| step_relative_2d | state | 104 | trained | 1.61 | 99.93 | 1.75 | 1.11 | 1.06 |

## 新编码相对原分段重置 2D 的同 seed 差值

| 编码 | Seed | Held-out 差值 pp | Seen 差值 pp | Fresh 差值 pp | Gold-prefix C(s₀) 差值 pp |
| --- | ---: | ---: | ---: | ---: | ---: |
| axial_relative_2d_rope | 102 | +0.03 | +4.33 | -0.02 | -6.28 |
| axial_relative_2d_rope | 103 | +3.06 | +1.00 | +2.90 | +7.91 |
| axial_relative_2d_rope | 104 | +4.24 | -11.06 | +3.94 | +7.81 |
| step_relative_2d | 102 | +0.46 | +4.39 | +0.47 | -17.53 |
| step_relative_2d | 103 | +2.76 | +1.06 | +3.05 | -3.91 |
| step_relative_2d | 104 | +1.61 | -0.07 | +1.75 | -1.06 |

## 图注

**剂量图。** a 为原 held-out 程序上的加权最终答案精确匹配率，b 为 gold prefix 条件下 C 步输出与 C(s₀) 的加权匹配率。
两个面板纵轴标注刻度范围不同：a 为 0–100%，b 为 0–20%；边界外留有少量空白。
每个正剂量的横坐标是训练中含 late C 的实际行占比，对数间隔。0% 单列，线段连接同一 seed 的实测正剂量，蓝线为三个 seed 的等权均值。
天然 broad State 参照绘在相同的 1,359／8,192 行占比处，用不连线的空心方块显示三个 seed 和均值（大方块）。
天然 broad 和等行数剂量的 late-C 事件数及数据组成可以不同。Direct 的两个端点只显示 seed 102 的最终答案得分。
探针在第一次 RC 的 C 步比较实际输出与 C(s₀)，仅使用真实 C 目标和 C(s₀) 不同的记录，并沿用原测试权重。
Gold prefix 提供正确的上游状态，natural 读取同一批记录的模型原生输出。两种读数的分母一致。
输出与 C(s₀) 一致是行为指标，内部执行机制仍待检验。

**Dose figure.** Panel a shows weighted final-answer exact match on the original held-out test.
Panel b shows the weighted rate of matching C(s₀) at the C step under a gold prefix.
The panels use different labeled y-axis ranges: 0–100% in a and 0–20% in b, with small margins beyond the ticks.
Positive doses are placed at the logarithm of the realized percentage of training rows containing a late C.
The zero-dose point is separate. Lines link observations from the same training seed and the blue line shows the unweighted mean of seeds 102–104.
Unconnected open squares at 1,359 of 8,192 rows show natural broad State reference scores and their mean (large square).
The matched row share can still yield different late-C event counts and training composition.
Direct markers show seed 102 at the two final-answer endpoints.
The probe uses the first RC only on rows where the true C target differs from C(s₀), with fixed original weights.
Gold-prefix and natural readouts use the same eligible rows. C(s₀) agreement is a behavioral readout.

**位置编码图。** 三组均使用原始 narrow 训练集，配对比较分段重置 2D、轴向 2D RoPE 和步相对 2D。
a 为原 held-out 加权最终答案精确匹配率，b 为同一 gold-prefix C(s₀) 读数。线连接同一 seed，蓝线为三个 seed 等权均值。
两个面板纵轴标注刻度范围不同：a 为 0–5%，b 为 0–20%；边界外留有少量空白。

**Position-encoding figure.** The paired comparison uses the same original narrow training set for segment-reset 2D, axial 2D RoPE and step-relative 2D.
Panel a shows original held-out weighted final-answer exact match. Panel b shows the same gold-prefix C(s₀) readout.
The panels use different labeled y-axis ranges: 0–5% in a and 0–20% in b, with small margins beyond the ticks.
Lines link matched training seeds. The blue line is the unweighted mean of three seeds.

误差条与显著性检验均未纳入。CSV 保留全精度比例以及探针各类别的行数和权重。
