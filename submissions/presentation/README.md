# Topic 4.6b presentation

## Revised presentation (15 slides)

[Manually refined PowerPoint](topic-46b-revised.pptx) · [Earlier static PDF export](topic-46b-revised.pdf) · [Script (Markdown)](storyboard-revised.md) · [Script (PDF)](storyboard-revised.pdf) · [Separate builder](build_revised.ps1)

## Original presentation (18 slides)

[Editable PowerPoint](topic-46b.pptx) · [Presentation PDF](topic-46b.pdf) · [Timed English script and Q&A notes](storyboard.md)

Slides 1–11 form the English talk, with a rehearsal target of 9 minutes 35 seconds within the ten-minute slot. Slide 2 introduces the scratchpad and filler studies that motivate the controls. The numbers in the side annotations on slide 4 reappear on cards beside the corresponding experiments. Slide 10 reports the register-program replication, and slide 11 discusses what the string and register results establish. Slide 12 lists the references and links to the appendix on slides 13–18, which includes individual register seeds and a worked edit.

The [PowerShell source](build.ps1) reads slide titles, English notes and source links from the [storyboard](storyboard.md). Slide 4 uses the text, shapes and connectors from [slide 5 of the original PowerPoint](assets/overview-slide5.pptx). The string-rule [illustration and provenance](assets/image-prompts.md) accompany the worked example on slide 3. Rebuild from the repository root on Windows with PowerShell 7 and Microsoft PowerPoint installed.

```powershell
pwsh -NoProfile -File submissions/presentation/build.ps1
```

The script exports the native PPTX, a one-slide-per-page PDF and slide PNGs in `qa-render/`.

Design reference: [jiji262/claude-design-skill](https://github.com/jiji262/claude-design-skill), read without installation. Its Swiss editorial demo informed the aligned folio and restrained grid; its design principles informed the single accent and readable hierarchy. Research values and caveats link to primary result summaries.

The cover uses the official HKU identity from the university website: [HKU identity specifications](https://www.hku.hk/en/about-hku/university-identity/basic-specifications).
