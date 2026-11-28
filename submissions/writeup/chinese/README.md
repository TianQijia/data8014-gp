# 中文配图论文

[编译后的论文 PDF](main.pdf) · [LaTeX 源文件](main.tex) · [补充证据](supplemental-evidence.md) · [原稿待作者确认](draft-review-notes.md)

本版本按作者贴在对话中的中文原稿排版，保留措辞、章节顺序和五张表格的原始数值。六张图随文排版，图注注明评测口径。待确认问题见独立说明。

| 论文图 | PDF | 可编辑文件 | 数据 |
| --- | --- | --- | --- |
| 图 1 · 共享提示、2D 位置表示与三个训练目标 | [架构](figures/architecture.pdf) | [TikZ](figures/architecture.tex) | [PNG 预览](figures/architecture.png) |
| 图 2 · Q1 三条件表现及答案相关层 | [条件表现](figures/q1-performance.pdf) | [SVG](figures/q1-performance.svg) | [CSV](figures/q1-performance.csv) |
| 图 3 · Q1 放置、覆盖与长度 | [条件边界](figures/q1-conditions.pdf) | [SVG](figures/q1-conditions.svg) | [CSV](figures/q1-conditions.csv) |
| 图 4 · Q2 同权重的失败定位 | [错误诊断](figures/q2-diagnosis.pdf) | [SVG](figures/q2-diagnosis.svg) | [CSV](figures/q2-diagnosis.csv) |
| 图 5 · Q3 单字符、整串与一致前缀 | [状态干预](../../../results/core_three_questions/figures/fig3_q3_state_faithfulness.pdf) | [SVG](../../../results/core_three_questions/figures/fig3_q3_state_faithfulness.svg) | [数据表](../../../results/core_three_questions/data/tables.md) |
| 图 6 · Q3 扩大替换范围 | [上下文替换](../../figures/rq3-2d-context-scopes-20261110/scope_response.pdf) | [SVG](../../figures/rq3-2d-context-scopes-20261110/scope_response.svg) | [分组结果](../../experiments/results/research10/rq3-2d-context-scopes-20261110/report.md) |

## 重新生成

在仓库根目录用 Python 3 和 Matplotlib 3.9.2 生成定量图。各图口径见[绘图说明](figures/README.md)。架构图改自 [thesis-figure-skill 的 TikZ 模板](https://github.com/0xE1337/thesis-figure-skill/tree/ee398072b3751d33520e602bba720ff70e74be37/skills/thesis-figure-skill)，附 [MIT 许可](figures/LICENSE-thesis-figure.txt)。

```powershell
python submissions/writeup/chinese/figures/plot_results.py
Push-Location submissions/writeup/chinese/figures
xelatex -interaction=nonstopmode -halt-on-error architecture.tex
Pop-Location
Push-Location submissions/writeup/chinese
xelatex -interaction=nonstopmode -halt-on-error -file-line-error main.tex
xelatex -interaction=nonstopmode -halt-on-error -file-line-error main.tex
Pop-Location
```

已用 Windows MiKTeX 的 XeLaTeX 和 ctex 编译，并用 Python/PyMuPDF 渲染检查 11 页。图内使用矢量 PDF。上表链接提供独立图件、源码与数据。
