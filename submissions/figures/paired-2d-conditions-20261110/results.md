# 固定 2D 编码的同 seed 比较

| Seed | 测试集 | Direct | Filler | State | State − Direct (pp) | State − Filler (pp) | Filler − Direct (pp) |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 102 | Original seen | 94.82% | 97.45% | 99.30% | +4.48 | +1.85 | +2.63 |
| 102 | Original held-out | 25.81% | 21.23% | 96.34% | +70.53 | +75.11 | -4.58 |
| 102 | Fresh held-out | 25.36% | 20.98% | 96.04% | +70.68 | +75.06 | -4.38 |
| 103 | Original seen | 98.63% | 97.73% | 100.00% | +1.37 | +2.27 | -0.90 |
| 103 | Original held-out | 49.44% | 38.18% | 99.99% | +50.55 | +61.81 | -11.26 |
| 103 | Fresh held-out | 49.08% | 38.01% | 100.00% | +50.92 | +61.99 | -11.07 |
| 104 | Original seen | 98.55% | 95.73% | 99.98% | +1.43 | +4.26 | -2.83 |
| 104 | Original held-out | 47.90% | 14.73% | 99.82% | +51.92 | +85.09 | -33.17 |
| 104 | Fresh held-out | 47.55% | 14.54% | 99.90% | +52.35 | +85.36 | -33.01 |

三个配对 seed 的差值统计（单位为百分点）。

| 测试集 | 对比 | 均值 | 样本 SD | 范围 |
| :--- | :--- | ---: | ---: | :--- |
| Original seen | State − Direct | +2.43 | 1.78 | [+1.37, +4.48] |
| Original seen | State − Filler | +2.79 | 1.28 | [+1.85, +4.26] |
| Original seen | Filler − Direct | -0.37 | 2.76 | [-2.83, +2.63] |
| Original held-out | State − Direct | +57.67 | 11.16 | [+50.55, +70.53] |
| Original held-out | State − Filler | +74.00 | 11.68 | [+61.81, +85.09] |
| Original held-out | Filler − Direct | -16.34 | 14.95 | [-33.17, -4.58] |
| Fresh held-out | State − Direct | +57.98 | 11.02 | [+50.92, +70.68] |
| Fresh held-out | State − Filler | +74.13 | 11.71 | [+61.99, +85.36] |
| Fresh held-out | Filler − Direct | -16.15 | 14.98 | [-33.01, -4.38] |

训练重复数为三个配对 seed。State 为已验收的 2D 模型，Direct 和 Filler 为同配置下的新训练。
