# English ICLR Paper

This directory contains the English conference paper [`main.tex`](main.tex), compiled [`main.pdf`](main.pdf), and reproducible vector figures in [`figures/`](figures/). It uses the repository's shared ICLR style file (`submissions/proposal/iclr2027_conference.sty`).

## Build Instructions

From the repository root:

```powershell
python submissions/writeup/english/figures/plot_results.py
Push-Location submissions/writeup/english/figures
pdflatex -interaction=nonstopmode -halt-on-error architecture.tex
Remove-Item -Force -ErrorAction SilentlyContinue architecture.aux, architecture.log
Pop-Location
Push-Location submissions/writeup/english
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
Remove-Item -Force -ErrorAction SilentlyContinue main.aux, main.log, main.out
Pop-Location
```
