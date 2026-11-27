# Topic 4.6b presentation

[Editable PowerPoint](topic-46b.pptx) · [English slide copy and Chinese speaking notes](storyboard.md)

The deck uses editable PowerPoint text and shapes. The PowerShell source builds the presentation and its notes using Microsoft PowerPoint on Windows. From the repository root, with PowerShell 7 and PowerPoint installed:

```powershell
pwsh -NoProfile -File submissions/presentation/build.ps1
```

The script overwrites `topic-46b.pptx` and exports slide PNGs to `qa-render/` for visual inspection. The source links in the deck point to the repository evidence; the assignment guideline is a locally supplied course document. Design cues draw on [Open Design](https://github.com/nexu-io/open-design/blob/main/design-systems/editorial/DESIGN.md) and [Open CoDesign](https://github.com/OpenCoworkAI/open-codesign/blob/main/apps/desktop/resources/templates/scaffolds/decks/slide-16-9.html).

The teaching team's notice shared by the user sets a **10-minute presentation limit**.

Visual references: [Wattenberg, Viégas and Johnson, *How to Use t-SNE Effectively*](https://distill.pub/2016/misread-tsne/) and [Elhage et al., *A Mathematical Framework for Transformer Circuits*](https://transformer-circuits.pub/2021/framework/index.html). The opening example follows the principle in [Simon Peyton Jones, *How to give a great research talk*](https://www.microsoft.com/en-us/research/academic-program/give-great-research-talk/).

Additional visual reference: [Claude Fable and Mythos 5.2](https://www.anthropic.com/claude-fable-and-mythos-5-2).
