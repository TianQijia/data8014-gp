# Topic 4.6b presentation

[Editable PowerPoint](topic-46b.pptx) · [Presentation PDF](topic-46b.pdf) · [English slide copy and Chinese speaking notes](storyboard.md)

The seventeen-slide deck presents the string experiments, including the frozen-model length comparison and single-state placement comparison; register programs are a separate short supplement. Slides 14–17 are Q&A backups after the references. The native [architecture map](assets/transformer-study-map.pptx) on slide 5 contains editable text, shapes and connectors. The presentation also uses editable data marks, generated explanatory illustrations (not experimental evidence) and the official HKU mark. Image provenance and prompts are in [assets/image-prompts.md](assets/image-prompts.md). To rebuild on Windows with PowerShell 7 and Microsoft PowerPoint installed, from the repository root:

```powershell
pwsh -NoProfile -File submissions/presentation/build.ps1
```

The script reads the native map from the repository-relative asset path for its palette and rebuilds slide 5 with editable PowerPoint shapes, requests TrueType font embedding, exports a full 16:9, one-slide-per-page PDF using PowerPoint, stages both files before replacing the deck and PDF, and exports fresh slide PNGs to the managed `qa-render/` folder. It preserves image aspect ratios, closes only the presentation it creates and does not quit PowerPoint. The teaching team's notice shared by the user sets a 10-minute presentation limit.

Design reference: [jiji262/claude-design-skill](https://github.com/jiji262/claude-design-skill), read without installation. Its Swiss editorial demo informed the aligned folio and restrained grid; its design principles informed the single accent and readable hierarchy. Research values and caveats link to primary result summaries.

The cover uses the official HKU identity from the university website: [HKU identity specifications](https://www.hku.hk/en/about-hku/university-identity/basic-specifications).

## Slidev source

The [Slidev deck](slidev/slides.md) follows the 17-slide presentation from [PR #48, commit 38a1a3f](https://github.com/TianQijia/data8014-gp/pull/48), with Q&A backup on slides 14–17. Its text, diagrams and chart marks are HTML/SVG. The logo and three illustrations are shared with the original assets. Slide 5 uses the editable, transparent [SVG architecture map](assets/transformer-study-map.svg). Speaker notes are in the comments after each slide. To rehearse or edit, install Node.js 22.12 or newer and run:

```powershell
cd submissions/presentation/slidev
npm ci
npm run dev
```

Open the local URL printed by Slidev. Use `/presenter/` for presenter view with notes and `/notes-edit` to edit notes during development. Edit slide copy and notes in `slides.md`, shared framing in `components/DeckFrame.vue`, and styling in `style.css`. Build the static site with `npm run build`.

To regenerate the same-version [PDF](topic-46b-slidev.pdf) and [PowerPoint](topic-46b-slidev.pptx), install the Playwright browser once with `npx playwright install chromium`, then run `npm run export:pdf` and `npm run export:pptx` from the Slidev directory. The PowerPoint export includes speaker notes and editable text and shapes. SVG artwork and some SVG lines are pictures. The PPTX command uses Python and repairs Slidev's local print-page links into internal slide jumps.
