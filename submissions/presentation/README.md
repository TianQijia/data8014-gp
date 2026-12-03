# Topic 4.6b presentation

[Editable PowerPoint](topic-46b.pptx) · [Presentation PDF](topic-46b.pdf) · [Timed English script and Q&A notes](storyboard.md)

Slides 1–11 form the English talk, with a rehearsal target of 9 minutes 35 seconds within the ten-minute slot. Slide 2 introduces the scratchpad and filler studies that motivate the controls. The numbers in the side annotations on slide 4 reappear on cards beside the corresponding experiments. Slide 10 reports the register-program replication, and slide 11 discusses what the string and register results establish. Slide 12 lists the references and links to the appendix on slides 13–18, which includes individual register seeds and a worked edit.

The [PowerShell source](build.ps1) reads slide titles, English notes and source links from the [storyboard](storyboard.md). Slide 4 uses the text, shapes and connectors from [slide 5 of the original PowerPoint](assets/overview-slide5.pptx). The string-rule [illustration and provenance](assets/image-prompts.md) accompany the worked example on slide 3. Rebuild from the repository root on Windows with PowerShell 7 and Microsoft PowerPoint installed.

```powershell
pwsh -NoProfile -File submissions/presentation/build.ps1
```

The script exports the native PPTX, a one-slide-per-page PDF and slide PNGs in `qa-render/`.

Design reference: [jiji262/claude-design-skill](https://github.com/jiji262/claude-design-skill), read without installation. Its Swiss editorial demo informed the aligned folio and restrained grid; its design principles informed the single accent and readable hierarchy. Research values and caveats link to primary result summaries.

The cover uses the official HKU identity from the university website: [HKU identity specifications](https://www.hku.hk/en/about-hku/university-identity/basic-specifications).

## Slidev source

The native PowerPoint, PDF and storyboard are the current revision. The [Slidev source](slidev/slides.md) and its exports remain an earlier revision and have not been synchronized with these changes. It shares the HKU logo and string illustration with the native deck. Its overview uses the [original Slidev diagram](assets/transformer-study-map.svg) at the size and position of slide 5 in the earlier presentation. To rehearse with Python 3 and Node.js 22.12 or newer, run the following commands from the repository root.

```powershell
cd submissions/presentation/slidev
npm ci
npm run dev
```

Open the local URL printed by Slidev and use `/presenter/` for presenter view. Starting Slidev, building the site with `npm run build`, or exporting a deck copies the storyboard notes into the Slidev source. Running these commands now would pair the earlier Slidev layouts with the current native speaker notes. From slide 2 onward, the shared [frame](slidev/components/DeckFrame.vue) centers the section navigation and puts the slide number at the right. The map on slide 4 carries its own title. Its title and model specifications link to the source map and training details.

To regenerate the Slidev [PDF](topic-46b-slidev.pdf) and [PowerPoint](topic-46b-slidev.pptx), install the Playwright browser once with `npx playwright install chromium`, then run `npm run export:pdf` and `npm run export:pptx` from the Slidev directory. The PPTX export restores internal slide jumps and the editable numbered cards. When Slidev is updated, compare its rendered pages and speaker notes with the native deck, including chart marks, arrow directions and source links.
