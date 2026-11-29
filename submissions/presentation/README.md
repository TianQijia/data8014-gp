# Topic 4.6b presentation

[Editable PowerPoint](topic-46b.pptx) · [Presentation PDF](topic-46b.pdf) · [English slide copy and Chinese speaking notes](storyboard.md)

The seventeen-slide deck presents the string experiments, including the frozen-model length comparison and single-state placement comparison; register programs are a separate short supplement. Slides 14–17 are Q&A backups after the references. The native [architecture map](assets/transformer-study-map.pptx) on slide 5 contains editable text, shapes and connectors. The presentation also uses editable data marks, generated explanatory illustrations (not experimental evidence) and the official HKU mark. Image provenance and prompts are in [assets/image-prompts.md](assets/image-prompts.md). To rebuild on Windows with PowerShell 7 and Microsoft PowerPoint installed, from the repository root:

```powershell
pwsh -NoProfile -File submissions/presentation/build.ps1
```

The script reads the native map from the repository-relative asset path for its palette and rebuilds slide 5 with editable PowerPoint shapes, requests TrueType font embedding, exports a full 16:9, one-slide-per-page PDF using PowerPoint, stages both files before replacing the deck and PDF, and exports fresh slide PNGs to the managed `qa-render/` folder. It preserves image aspect ratios, closes only the presentation it creates and does not quit PowerPoint. The teaching team's notice shared by the user sets a 10-minute presentation limit.

Design reference: [jiji262/claude-design-skill](https://github.com/jiji262/claude-design-skill), read without installation. Its Swiss editorial demo informed the aligned folio and restrained grid; its design principles informed the single accent and readable hierarchy. Research values and caveats link to primary result summaries.

The cover uses the official HKU identity from the university website: [HKU identity specifications](https://www.hku.hk/en/about-hku/university-identity/basic-specifications).
