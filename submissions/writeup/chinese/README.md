# 中文最终论文（ICLR 会议论文版式）

本目录包含中文最终论文源码 [`main.tex`](main.tex)、编译产物 [`main.pdf`](main.pdf)、统一重绘的 6 幅矢量图表 [`figures/`](figures/README.md)、数据口径审稿记录 [`draft-review-notes.md`](draft-review-notes.md) 以及补充核验记录 [`supplemental-evidence.md`](supplemental-evidence.md)。

## 重新生成图表与编译 PDF

在仓库根目录下按顺序执行以下命令，可从已归档实验数据完整重绘全部矢量图并编译生成 [`main.pdf`](main.pdf)：

```powershell
python submissions/writeup/chinese/figures/plot_results.py
Push-Location submissions/writeup/chinese/figures
xelatex -interaction=nonstopmode -halt-on-error architecture.tex
Remove-Item -Force -ErrorAction SilentlyContinue architecture.aux, architecture.log
Pop-Location
Push-Location submissions/writeup/chinese
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
Remove-Item -Force -ErrorAction SilentlyContinue main.aux, main.log, main.out
Pop-Location
```
