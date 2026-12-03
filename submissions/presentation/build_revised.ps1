param(
    [switch]$StaticPdf,
    [string]$OutPptx = "",
    [string]$OutPdf = ""
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent (Split-Path -Parent $here)
$assets = Join-Path $here "assets"
$media = Join-Path $here "visual-assets\media"
$notesPath = Join-Path $here "storyboard-revised.md"

if (-not $OutPptx) { $OutPptx = Join-Path $here "topic-46b-revised.pptx" }
if (-not $OutPdf)  { $OutPdf  = Join-Path $here "topic-46b-revised.pdf" }

# Pure ASCII Unicode symbols
$ARR  = [string][char]0x2192
$APX  = [string][char]0x2248
$DOT  = [string][char]0x00B7
$CHK  = [string][char]0x2713
$CRS  = [string][char]0x2717
$DASH = [string][char]0x2014

# Warm Swiss-Editorial Palette (BGR hex for PowerPoint COM: 0xBBGGRR)
$C_BG       = 0xF2FAFF   # #FFFAF2 Warm Paper
$C_WHITE    = 0xFFFFFF
$C_CARD     = 0xE4EEF5   # #F5EEE4 Soft Warm Card
$C_BORDER   = 0xBCC6CD   # #CDC6BC Border
$C_INK      = 0x2B1710   # #10172B Deep Ink
$C_MUTED    = 0x706C69   # #696C70 Muted Grey
$C_RUST     = 0x2D52E0   # #E0522D Terracotta
$C_RUST_BG  = 0xE4EAFC   # #FCEAE4 Soft Terracotta
$C_BLUE     = 0x825A46   # #465A82 Slate Blue
$C_BLUE_BG  = 0xF8EFE8   # #E8EFF8 Soft Slate
$C_TEAL     = 0x697A2B   # #2B7A69 Sage Teal
$C_TEAL_BG  = 0xEFF4E5   # #E5F4EF Soft Teal
$C_GOLD     = 0x0953B4   # #B45309 Warm Amber
$C_GOLD_BG  = 0xC7F3FE   # #FEF3C7 Soft Amber
$C_PURP     = 0x9A346B   # #6B349A Royal Purple
$C_PURP_BG  = 0xFAEAEE   # #EEEAFA Soft Purple

# Parse bullet speaker notes per slide from storyboard-revised.md
$slideNotes = @{}
if (Test-Path $notesPath) {
    $rawNotes = [System.IO.File]::ReadAllText($notesPath, [System.Text.Encoding]::UTF8)
    $blocks = $rawNotes -split "(?m)^## Slide "
    for ($b = 1; $b -lt $blocks.Count; $b++) {
        if ($blocks[$b] -match "^(\d+)") {
            $idx = [int]$Matches[1]
            $slideNotes[$idx] = ("Slide " + $blocks[$b]).Trim()
        }
    }
}

function Set-SlideBg($slide, $color) {
    $slide.FollowMasterBackground = 0
    $slide.Background.Fill.Solid()
    $slide.Background.Fill.ForeColor.RGB = [int]$color
}

function Set-Notes($slide, [string]$text) {
    if (-not $text) { return }
    try {
        $ns = $slide.NotesPage.Shapes
        for ($i = 1; $i -le $ns.Count; $i++) {
            $sh = $ns.Item($i)
            if ($sh.HasTextFrame -eq -1 -and $sh.PlaceholderFormat.Type -eq 2) {
                $sh.TextFrame.TextRange.Text = $text
                return
            }
        }
    } catch {}
}

function Add-Box($slide, $l, $t, $w, $h, $fill, $border = -1, $bw = 1.2, $round = $true) {
    $stype = if ($round) { 5 } else { 1 }
    $sh = $slide.Shapes.AddShape($stype, [single]$l, [single]$t, [single]$w, [single]$h)
    if ($round) {
        try { $sh.Adjustments.Item(1) = [single]0.08 } catch {}
    }
    if ([int]$fill -ge 0) {
        $sh.Fill.Visible = -1
        $sh.Fill.Solid()
        $sh.Fill.ForeColor.RGB = [int]$fill
    } else {
        $sh.Fill.Visible = 0
    }
    if ([int]$border -ge 0) {
        $sh.Line.Visible = -1
        $sh.Line.ForeColor.RGB = [int]$border
        $sh.Line.Weight = [single]$bw
    } else {
        $sh.Line.Visible = 0
    }
    return $sh
}

function Add-Txt($slide, $l, $t, $w, $h, [string]$text, $size = 13, $color = 0x2B1710, $bold = $false, $align = 1, $font = "Arial") {
    $sh = $slide.Shapes.AddTextbox(1, [single]$l, [single]$t, [single]$w, [single]$h)
    $tf = $sh.TextFrame
    $tf.WordWrap = -1
    $tf.MarginLeft   = [single]4
    $tf.MarginRight  = [single]4
    $tf.MarginTop    = [single]2
    $tf.MarginBottom = [single]2
    $tr = $tf.TextRange
    $tr.Text = $text
    $tr.Font.Name = $font
    $tr.Font.Size = [single]$size
    $tr.Font.Color.RGB = [int]$color
    $tr.Font.Bold = if ($bold) { -1 } else { 0 }
    $tr.ParagraphFormat.Alignment = [int]$align
    return $sh
}

function Add-Line($slide, $x1, $y1, $x2, $y2, $color = 0xBCC6CD, $weight = 1.2, $arrow = $false) {
    $ln = $slide.Shapes.AddLine([single]$x1, [single]$y1, [single]$x2, [single]$y2)
    $ln.Line.ForeColor.RGB = [int]$color
    $ln.Line.Weight = [single]$weight
    if ($arrow) { $ln.Line.EndArrowheadStyle = 2 }
    return $ln
}

function Add-Header($slide, [string]$tag, [string]$title, [string]$slideNum) {
    Set-SlideBg $slide $C_BG
    $pill = Add-Box $slide 36 20 236 21 $C_RUST_BG $C_RUST 1.0 $true
    try { $pill.Adjustments.Item(1) = [single]0.35 } catch {}
    Add-Txt $slide 42 21 224 19 $tag 9.5 $C_RUST $true 2 | Out-Null
    Add-Txt $slide 36 45 860 34 $title 21.5 $C_INK $true 1 | Out-Null
    Add-Line $slide 36 83 924 83 $C_BORDER 1.0 | Out-Null
    Add-Txt $slide 36 512 520 18 ("HKU DATA8014 $DOT Group 22 (MedAI2) $DOT Topic 4.6b") 9.0 $C_MUTED $false 1 | Out-Null
    Add-Txt $slide 830 512 94 18 $slideNum 9.5 $C_MUTED $true 3 | Out-Null
}

function Add-PicFit($slide, [string]$path, $bx, $by, $bw, $bh) {
    $img = [System.Drawing.Image]::FromFile($path)
    $iw = [double]$img.Width
    $ih = [double]$img.Height
    $img.Dispose()
    $scale = [Math]::Min($bw / $iw, $bh / $ih)
    $fw = $iw * $scale
    $fh = $ih * $scale
    $fx = $bx + ($bw - $fw) / 2.0
    $fy = $by + ($bh - $fh) / 2.0
    return $slide.Shapes.AddPicture($path, 0, -1, [single]$fx, [single]$fy, [single]$fw, [single]$fh)
}

function Add-Media($slide, [string]$baseName, $bx, $by, $bw, $bh) {
    $ext = if ($StaticPdf) { "_final.png" } else { ".gif" }
    $p = Join-Path $media ($baseName + $ext)
    return Add-PicFit $slide $p $bx $by $bw $bh
}

function Add-AnimGroup($slide, $shapes, [bool]$onClick = $true) {
    if ($StaticPdf) { return }
    $seq = $slide.TimeLine.MainSequence
    $first = $true
    foreach ($sh in $shapes) {
        if ($null -eq $sh) { continue }
        $trig = if ($first -and $onClick) { 1 } else { 2 }
        $seq.AddEffect($sh, 1, 0, $trig) | Out-Null
        $first = $false
    }
}

$keepArchNames = @(
    "decoder-frame","decoder-title","pre-ln","input","input-label",
    "embedding","embedding-title","embedding-detail",
    "ln1","ln1-text","attention","attention-title","attention-detail",
    "add-attention","plus1-text","ln2","ln2-text","ffn","ffn-title","ffn-detail",
    "add-ffn","plus2-text","final-ln","final-ln-text","vocab-head","head-text",
    "logits","logits-text","input-embed","embed-ln1","ln1-attention","attention-add",
    "add-ln2","ln2-ffn","ffn-add","add-final","final-head","head-logits",
    "residual-attention-top","residual-attention-side","residual-attention",
    "residual-ffn-top","residual-ffn-side","residual-ffn","residual-label-1","residual-label-2"
)

function Add-ArchSlide($pres, [int]$insertIndex, [bool]$highlightPE) {
    $archFile = Join-Path $assets "overview-slide5.pptx"
    $pres.Slides.InsertFromFile($archFile, $insertIndex, 1, 1) | Out-Null
    $sl = $pres.Slides.Item($insertIndex + 1)

    for ($i = $sl.Shapes.Count; $i -ge 1; $i--) {
        $nm = $sl.Shapes.Item($i).Name
        if ($keepArchNames -notcontains $nm) {
            $sl.Shapes.Item($i).Delete()
        }
    }

    $dx = -255.0
    $dy = 4.0
    for ($i = 1; $i -le $sl.Shapes.Count; $i++) {
        $sh = $sl.Shapes.Item($i)
        $sh.Left = [single]($sh.Left + $dx)
        $sh.Top  = [single]($sh.Top + $dy)
        if ($sh.Name -eq "input-label") {
            $sh.Left  = [single](316.0 + $dx)
            $sh.Width = [single]315.0
            $sh.TextFrame.TextRange.ParagraphFormat.Alignment = 2
        }
        if ($sh.Name -eq "embedding-detail" -and (-not $highlightPE)) {
            $sh.TextFrame.TextRange.Text = "Token + positional vectors (d = 128)"
        }
        if ($highlightPE) {
            if ($sh.Name -eq "embedding") {
                $sh.Fill.Solid()
                $sh.Fill.ForeColor.RGB = [int]$C_RUST_BG
                $sh.Line.Visible = -1
                $sh.Line.ForeColor.RGB = [int]$C_RUST
                $sh.Line.Weight = [single]2.6
            }
            if ($sh.Name -eq "embedding-title") {
                $sh.TextFrame.TextRange.Text = "Token + Positional Embedding  [ABLATED]"
                $sh.TextFrame.TextRange.Font.Color.RGB = [int]$C_RUST
                $sh.TextFrame.TextRange.Font.Bold = -1
            }
            if ($sh.Name -eq "embedding-detail") {
                $sh.TextFrame.TextRange.Text = "1D Absolute -> 1D RoPE -> 2D Positional"
                $sh.TextFrame.TextRange.Font.Color.RGB = [int]$C_INK
            }
        }
    }
    return $sl
}

$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Add()
$pres.PageSetup.SlideWidth  = [single]960
$pres.PageSetup.SlideHeight = [single]540

# ==============================================================================
# SLIDE 1: HKU Title Cover
# ==============================================================================
$s1 = $pres.Slides.Add(1, 12)
Set-SlideBg $s1 $C_BG
Add-Box $s1 0 0 14 540 $C_RUST -1 0 $false | Out-Null

$hkuLogo = Join-Path $assets "hku-logo.png"
if (Test-Path $hkuLogo) {
    Add-PicFit $s1 $hkuLogo 48 36 165 56 | Out-Null
}
$pill1 = Add-Box $s1 48 116 335 26 $C_RUST_BG $C_RUST 1.2 $true
try { $pill1.Adjustments.Item(1) = [single]0.35 } catch {}
Add-Txt $s1 56 119 319 20 ("DATA8014 Fall 2026 $DOT Group 22 (MedAI2) $DOT Topic 4.6b") 10.5 $C_RUST $true 2 | Out-Null

Add-Txt $s1 48 160 850 118 "Do Intermediate Execution Steps`r`nImprove Compositional Generalization?" 34 $C_INK $true 1 | Out-Null
Add-Txt $s1 48 288 810 54 "Controlled evidence from exact string transformations and modulo-7 register programs:`r`nwhen intermediate states unlock new combinations, why they fail, and whether models truly read them." 14.5 $C_MUTED $false 1 | Out-Null

Add-Line $s1 48 368 900 368 $C_BORDER 1.2 | Out-Null
Add-Txt $s1 48 386 460 52 "Xinfeng Zhang  &  Qijia Tian`r`nThe University of Hong Kong" 14 $C_INK $true 1 | Out-Null

$bCard = Add-Box $s1 580 384 320 68 $C_WHITE $C_BORDER 1.2 $true
Add-Txt $s1 594 394 292 48 ("Core Benchmark  $DOT  0.83M Causal Transformer`r`n3 Paired Modes: Direct  |  State  |  '#' Filler") 11.5 $C_BLUE $true 1 | Out-Null
Set-Notes $s1 $slideNotes[1]

# ==============================================================================
# SLIDE 2: Introduction — CoT Intuition, 4 Draft Pitfalls & Q1-Q3
# ==============================================================================
$s2 = $pres.Slides.Add(2, 12)
Add-Header $s2 "INTRODUCTION" "Background: Four Pitfalls of CoT & Our Three Questions" "2 / 13"

# Top Intuition Strip (directly from Draft Section 1)
Add-Box $s2 36 90 888 46 $C_CARD $C_BORDER 1.2 $true | Out-Null
Add-Txt $s2 50 95 860 36 ("Problem: LMs fail when familiar ops appear in unseen orders.   CoT Intuition: Split unseen f3(f2(f1(s0))) into single steps s1 = f1(s0), s2 = f2(s1)...`r`nWhy high test accuracy alone can mislead — 4 confounding factors in standard evaluations:") 11.2 $C_INK $true 1 | Out-Null

$conf = @(
    @("1. Extra Compute", "Longer '#' token traces give more Transformer forward steps.", $C_RUST, $C_RUST_BG, 36),
    @("2. Function Aliases", "Disguised training sequences equal test ops (e.g., TRTC = RC).", $C_BLUE, $C_BLUE_BG, 261),
    @("3. No-Op Dilution", "Many random inputs never trigger a rule, inflating raw scores.", $C_GOLD, $C_GOLD_BG, 486),
    @("4. Unused Traces", "Model writes nice steps via aux loss, yet predicts y from s0.", $C_PURP, $C_PURP_BG, 711)
)
foreach ($c in $conf) {
    Add-Box $s2 $c[4] 144 213 112 $C_WHITE $c[2] 1.6 $true | Out-Null
    Add-Box $s2 ($c[4]+12) 154 189 26 $c[3] -1 0 $true | Out-Null
    Add-Txt $s2 ($c[4]+16) 157 181 20 $c[0] 11.2 $c[2] $true 2 | Out-Null
    Add-Txt $s2 ($c[4]+14) 188 185 60 $c[1] 11.0 $C_INK $false 1 | Out-Null
}

# [Click 1]: Strip away pitfalls with Exact Rule-Checked Tasks -> Ask Q1, Q2, Q3
$g2 = @()
$g2 += Add-Line $s2 480 262 480 288 $C_TEAL 2.6 $true
$g2 += Add-Box $s2 36 292 888 206 $C_WHITE $C_TEAL 2.2 $true
$g2 += Add-Box $s2 52 306 460 28 $C_TEAL -1 0 $true
$g2 += Add-Txt $s2 60 310 444 20 "Our Approach: Two Exact Rule-Checked Symbolic Tasks" 12.0 $C_WHITE $true 2
$g2 += Add-Txt $s2 526 310 384 22 "(1) String Transformations   +   (2) Mod-7 Registers" 11.5 $C_TEAL $true 1
$g2 += Add-Txt $s2 52 340 856 22 "Exact rule executors eliminate ambiguity & leakage, letting us answer three core questions:" 12.0 $C_INK $true 1

$rqList = @(
    @("Q1  When Do Steps Help?", "Under what conditions do intermediate steps improve unseen combinations?", $C_TEAL, $C_TEAL_BG, 52),
    @("Q2  Single or Multi-Step?", "When composition fails, is the error in single ops or multi-step rollout?", $C_BLUE, $C_BLUE_BG, 346),
    @("Q3  Truly Use States?", "Do models genuinely read their written states to predict the final answer?", $C_RUST, $C_RUST_BG, 640)
)
foreach ($rq in $rqList) {
    $g2 += Add-Box $s2 $rq[4] 370 268 112 $rq[3] $rq[2] 1.4 $true
    $g2 += Add-Txt $s2 ($rq[4]+12) 380 244 24 $rq[0] 12.2 $rq[2] $true 1
    $g2 += Add-Txt $s2 ($rq[4]+12) 410 244 64 $rq[1] 11.0 $C_INK $false 1
}
Add-AnimGroup $s2 $g2 $true
Set-Notes $s2 $slideNotes[2]

# ==============================================================================
# SLIDE 3: String Task Setup (Looping R/T/C + Click-1 T->C->R)
# ==============================================================================
$s3 = $pres.Slides.Add(3, 12)
Add-Header $s3 "TASK SANDBOX" "Equal-Length String Transformations: R, T, C" "3 / 13"

Add-Txt $s3 36 89 888 20 ("Alphabet {a, b, c, d}, length n = 8..16  $DOT  Three exact operations composed into 1-to-4 step programs:") 12.0 $C_MUTED $true 1 | Out-Null
Add-Media $s3 "anim_rtc_once" 36 112 888 196 | Out-Null

$g3 = @()
$g3 += Add-Media $s3 "anim_tcr_once" 36 318 888 178
Add-AnimGroup $s3 $g3 $true
Set-Notes $s3 $slideNotes[3]

# ==============================================================================
# SLIDE 4: Model Architecture & How We Train (Direct -> State -> Filler)
# ==============================================================================
$s4 = Add-ArchSlide $pres 3 $false
Add-Header $s4 "MODEL & TRAINING" "Shared Transformer Architecture & Three Training Modes" "4 / 13"

Add-Txt $s4 36 88 365 18 ("0.83M Decoder-Only Transformer  $DOT  4 Layers, 4 Heads, d = 128") 10.5 $C_BLUE $true 2 | Out-Null
Add-Box $s4 102 490 232 20 $C_BLUE_BG $C_BLUE 1.0 $true | Out-Null
Add-Txt $s4 106 491 224 18 ("Objective: Next-Token Cross-Entropy Loss") 9.5 $C_BLUE $true 2 | Out-Null

Add-Txt $s4 424 90 500 24 "Same model & prompt; only supervised target tokens change:" 12.5 $C_INK $true 1 | Out-Null

# Mode 1: Direct (Initial)
Add-Box $s4 424 122 500 112 $C_WHITE $C_BLUE 1.8 $true | Out-Null
Add-Box $s4 438 134 260 24 $C_BLUE -1 0 $true | Out-Null
Add-Txt $s4 446 136 244 20 "1. Direct  (Intuitive Baseline)" 11.5 $C_WHITE $true 1 | Out-Null
Add-Txt $s4 708 136 204 20 "No intermediate steps" 10.5 $C_MUTED $true 3 | Out-Null
Add-Box $s4 438 166 472 34 $C_CARD $C_BORDER 1.0 $true | Out-Null
Add-Txt $s4 446 173 456 22 ("Prompt: abadbc | T C R   $ARR   Target (Loss):  acbdbb") 11.5 $C_INK $true 1 "Consolas" | Out-Null
Add-Txt $s4 438 205 472 22 "Predicts final answer y directly from input s0 and program p." 10.5 $C_MUTED $false 1 | Out-Null

# Mode 2: State ([Click 1])
$g4a = @()
$g4a += Add-Box $s4 424 248 500 116 $C_WHITE $C_TEAL 2.2 $true
$g4a += Add-Box $s4 438 260 285 24 $C_TEAL -1 0 $true
$g4a += Add-Txt $s4 446 262 269 20 "2. State  (Step-by-Step Supervision)" 11.5 $C_WHITE $true 1
$g4a += Add-Txt $s4 730 262 182 20 "Supervises s1, s2, y" 10.5 $C_TEAL $true 3
$g4a += Add-Box $s4 438 292 472 36 $C_TEAL_BG $C_TEAL 1.2 $true
$g4a += Add-Txt $s4 446 300 456 22 ("Prompt: abadbc | T C R  $ARR  Target: badbca | bbdbca | acbdbb") 10.8 $C_INK $true 1 "Consolas"
$g4a += Add-Txt $s4 438 334 472 22 "Trains the model to emit every intermediate string state before y." 10.5 $C_INK $false 1
Add-AnimGroup $s4 $g4a $true

# Mode 3: Filler ([Click 2])
$g4b = @()
$g4b += Add-Box $s4 424 378 500 116 $C_WHITE $C_MUTED 1.8 $true
$g4b += Add-Box $s4 438 390 295 24 $C_MUTED -1 0 $true
$g4b += Add-Txt $s4 446 392 279 20 "3. '#' Filler  (Compute-Matched Control)" 11.5 $C_WHITE $true 1
$g4b += Add-Txt $s4 740 392 172 20 "Same extra token count!" 10.5 $C_MUTED $true 3
$g4b += Add-Box $s4 438 422 472 36 $C_CARD $C_BORDER 1.0 $true
$g4b += Add-Txt $s4 446 430 456 22 ("Prompt: abadbc | T C R  $ARR  Target: ###### | ###### | acbdbb") 10.8 $C_INK $true 1 "Consolas"
$g4b += Add-Txt $s4 438 464 472 22 "Tests whether extra forward-pass tokens help even with zero state info." 10.5 $C_MUTED $false 1
Add-AnimGroup $s4 $g4b $true
Set-Notes $s4 $slideNotes[4]

# ==============================================================================
# SLIDE 5: Benchmark Split (100% Click-Controlled: Color = Same Function, Red Box = RC Test Set)
# ==============================================================================
$s5 = $pres.Slides.Add(5, 12)
Add-Header $s5 "BENCHMARK SPLIT" "Preventing Function Leakage & Holding Out Unseen RC" "5 / 13"

Add-Box $s5 36 96 574 396 $C_WHITE $C_BORDER 1.4 $true | Out-Null
Add-Txt $s5 52 106 540 24 "Representative 1-to-4 Step Operation Sequences (120 Total)" 13.0 $C_INK $true 1 | Out-Null
Add-Txt $s5 52 128 540 18 "Click 1: Same color = exact same input->output function   |   Click 2: Red box = Unseen RC Test Set" 10.0 $C_MUTED $false 1 | Out-Null

$chips = @(
    @("R",    0, 0, $C_CARD,    $C_BORDER, $false, $false),
    @("T",    1, 0, $C_CARD,    $C_BORDER, $false, $false),
    @("C",    2, 0, $C_CARD,    $C_BORDER, $false, $false),
    @("TC",   3, 0, $C_TEAL_BG, $C_TEAL,   $false, $false),
    @("RRTC", 4, 0, $C_TEAL_BG, $C_TEAL,   $false, $false),

    @("CR",   0, 1, $C_BLUE_BG, $C_BLUE,   $false, $false),
    @("RRCR", 1, 1, $C_BLUE_BG, $C_BLUE,   $false, $false),
    @("CT",   2, 1, $C_GOLD_BG, $C_GOLD,   $false, $false),
    @("RRCT", 3, 1, $C_GOLD_BG, $C_GOLD,   $false, $false),
    @("CC",   4, 1, $C_CARD,    $C_BORDER, $false, $false),

    @("TCT",  0, 2, $C_CARD,    $C_BORDER, $false, $false),
    @("TCRT", 1, 2, $C_CARD,    $C_BORDER, $false, $false),
    @("TRTC", 2, 2, $C_PURP_BG, $C_PURP,   $false, $true),
    @("RC",   3, 2, $C_PURP_BG, $C_PURP,   $true,  $false),
    @("RCT",  4, 2, $C_CARD,    $C_BORDER, $true,  $false),

    @("TRC",  0, 3, $C_CARD,    $C_BORDER, $true,  $false),
    @("RCR",  1, 3, $C_CARD,    $C_BORDER, $true,  $false),
    @("RRC",  2, 3, $C_CARD,    $C_BORDER, $true,  $false),
    @("RCC",  3, 3, $C_CARD,    $C_BORDER, $true,  $false),
    @("CRCT", 4, 3, $C_CARD,    $C_BORDER, $true,  $false)
)

$g5_color = @()
$g5_split = @()

foreach ($ch in $chips) {
    $lbl = $ch[0]
    $cx  = 54 + $ch[1] * 109
    $cy  = 162 + $ch[2] * 78

    Add-Box $s5 $cx $cy 95 48 $C_CARD $C_BORDER 1.2 $true | Out-Null
    Add-Txt $s5 $cx ($cy + 11) 95 26 $lbl 14.0 $C_INK $true 2 "Consolas" | Out-Null

    if ($ch[3] -ne $C_CARD) {
        $cBox = Add-Box $s5 $cx $cy 95 48 $ch[3] $ch[4] 2.0 $true
        $cTxt = Add-Txt $s5 $cx ($cy + 7) 95 24 $lbl 14.0 $ch[4] $true 2 "Consolas"
        $eqTag = if ($ch[4] -eq $C_TEAL) { "fn #1" } elseif ($ch[4] -eq $C_BLUE) { "fn #2" } elseif ($ch[4] -eq $C_GOLD) { "fn #3" } else { "fn #4 (=RC)" }
        $cSub = Add-Txt $s5 $cx ($cy + 29) 95 16 $eqTag 8.5 $ch[4] $true 2
        $g5_color += @($cBox, $cTxt, $cSub)
    }

    if ($ch[5]) {
        $rBox = Add-Box $s5 ($cx - 4) ($cy - 5) 103 58 -1 $C_RUST 2.8 $true
        $rTag = Add-Box $s5 ($cx + 49) ($cy - 11) 48 16 $C_RUST -1 0 $true
        $rLbl = Add-Txt $s5 ($cx + 49) ($cy - 11) 48 16 "TEST" 8.0 $C_WHITE $true 2
        $g5_split += @($rBox, $rTag, $rLbl)
    }

    if ($ch[6]) {
        $xLn1 = Add-Line $s5 ($cx + 6) ($cy + 6) ($cx + 89) ($cy + 42) $C_RUST 2.5
        $xLn2 = Add-Line $s5 ($cx + 6) ($cy + 42) ($cx + 89) ($cy + 6) $C_RUST 2.5
        $xTag = Add-Box $s5 ($cx + 10) ($cy - 11) 82 16 $C_PURP -1 0 $true
        $xLbl = Add-Txt $s5 ($cx + 10) ($cy - 11) 82 16 "DROP (=RC)" 8.0 $C_WHITE $true 2
        $g5_split += @($xLn1, $xLn2, $xTag, $xLbl)
    }
}

Add-Box $s5 626 96 298 96 $C_WHITE $C_BORDER 1.4 $true | Out-Null
Add-Txt $s5 640 106 270 22 "Step 1: Enumerate Programs" 12.5 $C_INK $true 1 | Out-Null
Add-Txt $s5 640 130 270 54 "List all 120 programs of length 1-4 built from R, T, and C. Each single op is simple on its own." 11.0 $C_MUTED $false 1 | Out-Null

$cCard2 = Add-Box $s5 626 204 298 116 $C_WHITE $C_PURP 1.8 $true
$cTit2  = Add-Txt $s5 640 214 270 22 "Step 2: Same Color = Same Function" 12.5 $C_PURP $true 1
$cBod2  = Add-Txt $s5 640 238 270 76 ("Closed-world trap: different sequences compute the exact same output on ALL inputs!`r`n$DOT TC = RRTC,  CR = RRCR`r`n$DOT TRTC = RC  (disguised RC!)") 10.8 $C_INK $false 1
$g5_color += @($cCard2, $cTit2, $cBod2)
Add-AnimGroup $s5 $g5_color $true

$cCard3 = Add-Box $s5 626 332 298 160 $C_WHITE $C_RUST 2.2 $true
$cTit3  = Add-Txt $s5 640 342 270 22 "Step 3: Train vs. Unseen RC Test" 12.5 $C_RUST $true 1
$cBod3  = Add-Txt $s5 640 366 270 118 ("$DOT Unboxed = Training Set (8,192 rows)`r`n  Learns R, T, C well, zero RC!`r`n$DOT Red Box = Unseen RC Test (15,552)`r`n  Tests true composition of R + C!`r`n$DOT TRTC dropped so train cannot cheat.") 10.8 $C_INK $false 1
$g5_split += @($cCard3, $cTit3, $cBod3)
Add-AnimGroup $s5 $g5_split $true
Set-Notes $s5 $slideNotes[5]

# ==============================================================================
# SLIDE 6: Direct Conclusion Title + PE Ablation Chart + Reused State Box!
# ==============================================================================
$s6 = Add-ArchSlide $pres 5 $true
Add-Header $s6 "POSITIONAL ABLATION" "2D Positional Encoding Unlocks 98.7% Generalization" "6 / 13"

Add-Txt $s6 36 88 365 18 ("Highlighted Module Ablation  $DOT  Same 0.83M Model & Broad Split") 10.5 $C_RUST $true 2 | Out-Null
Add-Box $s6 44 490 350 20 $C_CARD $C_BORDER 1.0 $true | Out-Null
Add-Txt $s6 48 491 342 18 ("Split Sizes:  Train 8,192  $DOT  Seen 24,192  $DOT  Unseen RC 15,552") 9.2 $C_INK $true 2 | Out-Null

# Right Side ([Click 1]): Top = PE Ablation Chart; Bottom = Reused Slide-4 State Box showing 2D State Split!
$g6 = @()
$g6 += Add-Box $s6 418 92 506 254 $C_WHITE $C_BORDER 1.2 $true
$p6  = Join-Path $media "c6_pe_ablation.png"
$g6 += Add-PicFit $s6 $p6 424 96 494 246

# Reused State Box from Slide 4 with explicit 2D segment split tags!
$g6 += Add-Box $s6 418 356 506 146 $C_WHITE $C_TEAL 2.2 $true
$g6 += Add-Box $s6 432 367 308 24 $C_TEAL -1 0 $true
$g6 += Add-Txt $s6 440 369 292 20 "State Supervision  +  2D Positional Encoding" 11.2 $C_WHITE $true 1
$g6 += Add-Txt $s6 746 369 166 20 "Splits every state!" 10.5 $C_TEAL $true 3

$g6 += Add-Box $s6 432 398 478 34 $C_TEAL_BG $C_TEAL 1.2 $true
$g6 += Add-Txt $s6 440 405 462 22 ("Prompt: abadbc | T C R  $ARR  Target: badbca | bbdbca | acbdbb") 10.8 $C_INK $true 1 "Consolas"

# 3 clean 2D segment pills aligned right below badbca | bbdbca | acbdbb
$g6 += Add-Box $s6 604 437 66 20 $C_RUST_BG $C_RUST 1.0 $true
$g6 += Add-Txt $s6 604 438 66 18 "2D: Row 1" 8.8 $C_RUST $true 2
$g6 += Add-Box $s6 676 437 66 20 $C_RUST_BG $C_RUST 1.0 $true
$g6 += Add-Txt $s6 676 438 66 18 "2D: Row 2" 8.8 $C_RUST $true 2
$g6 += Add-Box $s6 748 437 66 20 $C_RUST_BG $C_RUST 1.0 $true
$g6 += Add-Txt $s6 748 438 66 18 "2D: Row 3" 8.8 $C_RUST $true 2

$g6 += Add-Txt $s6 432 465 478 32 ("2D separates each state cleanly (Col 0..n-1) $ARR frees the model from locating state boundaries so it learns state info itself!") 10.5 $C_INK $true 1
Add-AnimGroup $s6 $g6 $true
Set-Notes $s6 $slideNotes[6]

# ==============================================================================
# SLIDE 7: Roadmap — Contrasting Q2 (Failed Models) vs Q3 (Best-Performing Models)
# ==============================================================================
$s7 = $pres.Slides.Add(7, 12)
Add-Header $s7 "RESEARCH ROADMAP" "Locking In Our 2D Model to Probe Three Core Questions" "7 / 13"

Add-Box $s7 36 102 888 74 $C_TEAL_BG $C_TEAL 2.0 $true | Out-Null
Add-Txt $s7 54 111 852 28 ("2D Baseline Locked In:  98.7% Accuracy on Unseen RC Combinations") 16.0 $C_TEAL $true 2 | Out-Null
Add-Txt $s7 54 141 852 24 "Does that mean intermediate steps ALWAYS work? On this 2D model, we ask three contrasting questions:" 12.5 $C_INK $false 2 | Out-Null

$qCards = @(
    @("Q1", "BOUNDARIES", "When Do Steps Help —`r`nand Where Do They Fail?", "1. What if we supervise only ONE coarse state on 3-step unseen programs?`r`n2. What happens when C position, string width, or depth goes out of bounds?", $C_TEAL, $C_TEAL_BG, 36),
    @("Q2", "ON FAILED MODELS", "Why Do Failed Models Break:`r`nSingle Step or Multi-Step?", "When a model gets 0% on unseen combinations, did it fail to learn single ops R/T/C — or fail only in continuous multi-step rollout?", $C_BLUE, $C_BLUE_BG, 342),
    @("Q3", "ON BEST MODELS", "Do Best-Performing Models`r`nTruly Use Their States?", "In our highest-scoring models, does the final answer genuinely read intermediate states — or rely on shortcuts from input s0?", $C_RUST, $C_RUST_BG, 648)
)
foreach ($qc in $qCards) {
    $qx = $qc[6]
    Add-Line $s7 ($qx + 138) 176 ($qx + 138) 212 $qc[4] 2.4 $true | Out-Null
    Add-Box $s7 $qx 216 276 264 $C_WHITE $qc[4] 2.0 $true | Out-Null
    Add-Box $s7 ($qx + 18) 232 56 30 $qc[4] -1 0 $true | Out-Null
    Add-Txt $s7 ($qx + 18) 235 56 24 $qc[0] 14.5 $C_WHITE $true 2 | Out-Null
    Add-Box $s7 ($qx + 82) 235 176 24 $qc[5] -1 0 $true | Out-Null
    Add-Txt $s7 ($qx + 86) 238 168 18 $qc[1] 9.5 $qc[4] $true 2 | Out-Null
    Add-Txt $s7 ($qx + 18) 274 240 54 $qc[2] 14.5 $C_INK $true 1 | Out-Null
    Add-Line $s7 ($qx + 18) 336 ($qx + 258) 336 $C_BORDER 1.0 | Out-Null
    Add-Txt $s7 ($qx + 18) 348 240 116 $qc[3] 11.5 $C_MUTED $false 1 | Out-Null
}
Set-Notes $s7 $slideNotes[7]

# ==============================================================================
# SLIDE 8: Q1 (2x2 Layout: Setup on Top, Results Below + Explicit Answer)
# ==============================================================================
$s8 = $pres.Slides.Add(8, 12)
Add-Header $s8 "QUESTION 1  (BOUNDARIES)" "Q1: When Do Intermediate Steps Help — and Where Do They Fail?" "8 / 13"

Add-Box $s8 36 92 434 352 $C_WHITE $C_TEAL 1.6 $true | Out-Null
Add-Media $s8 "anim_q1_setup_once" 44 98 418 136 | Out-Null
$p8L = Join-Path $media "q1_res_left.png"
Add-PicFit $s8 $p8L 44 238 418 200 | Out-Null

$g8 = @()
$g8 += Add-Box $s8 490 92 434 352 $C_WHITE $C_RUST 1.6 $true
$p8RT = Join-Path $media "q1_setup_right.png"
$p8RB = Join-Path $media "q1_res_right.png"
$g8 += Add-PicFit $s8 $p8RT 498 98 418 136
$g8 += Add-PicFit $s8 $p8RB 498 238 418 200

$g8 += Add-Box $s8 36 452 888 52 $C_TEAL_BG $C_TEAL 2.0 $true
$g8 += Add-Txt $s8 50 458 860 40 ("Answer to Q1:  Intermediate steps help ONLY when a state directly splits the unseen RC seam (79.1% vs. 3.3%), AND C was trained in Step 2+ positions within trained string width (<=16) and depth (<=4).") 11.5 $C_INK $true 1
Add-AnimGroup $s8 $g8 $true
Set-Notes $s8 $slideNotes[8]

# ==============================================================================
# SLIDE 9: Q2 (Clear Narrow & Broad L=8 Setup + Concrete Failure Mechanism + Answer)
# ==============================================================================
$s9 = $pres.Slides.Add(9, 12)
Add-Header $s9 "QUESTION 2  (FAILED MODELS)" "Q2: Why Do Failed Models Break — Single Step or Multi-Step?" "9 / 13"

Add-Box $s9 36 92 444 352 $C_WHITE $C_BLUE 1.6 $true | Out-Null
Add-Box $s9 48 102 420 122 $C_BLUE_BG $C_BLUE 1.0 $true | Out-Null
Add-Txt $s9 58 108 400 20 "Test Two 0% Models (Weights 100% Frozen!):" 11.5 $C_BLUE $true 1 | Out-Null
Add-Txt $s9 58 130 400 90 ("1. Narrow: C trained ONLY at Step 1 $ARR tested on unseen RC.`r`n2. Broad (L = 8): 4-step model tested on 8-step programs.`r`nCompare Continuous Prompt (all ops at once) vs. Step-by-Step Reset (re-feed current string + 1 op per step).") 10.3 $C_INK $false 1 | Out-Null

$p9L = Join-Path $media "q2_res_left.png"
Add-PicFit $s9 $p9L 46 230 424 208 | Out-Null

$g9 = @()
$g9 += Add-Box $s9 496 92 428 168 $C_WHITE $C_RUST 1.8 $true
$g9 += Add-Box $s9 510 104 290 24 $C_RUST -1 0 $true
$g9 += Add-Txt $s9 518 106 274 20 "Bug 1: Prompt Interference at Step 1" 11.2 $C_WHITE $true 1
$g9 += Add-Txt $s9 510 134 400 44 "Even though Step 1 only asks for R (Reverse), seeing the unfamiliar '<program> R C' header makes attention corrupt Step 1!" 10.8 $C_INK $false 1
$g9 += Add-Box $s9 510 182 400 66 $C_CARD $C_BORDER 1.0 $true
$g9 += Add-Txt $s9 518 188 384 54 ("Alone  [s0 | R]   $ARR  s1 = Exact R(s0)   (99.6% $CHK)`r`nUnseen [s0 | R C] $ARR  s1 = Wrong R(s0)!  (corrupted early $CRS)") 10.2 $C_INK $true 1 "Consolas"

$g9 += Add-Box $s9 496 272 428 172 $C_WHITE $C_RUST 1.8 $true
$g9 += Add-Box $s9 510 284 290 24 $C_RUST -1 0 $true
$g9 += Add-Txt $s9 518 286 274 20 "Bug 2: Step 2 Ignores s1 & Copies s0" 11.2 $C_WHITE $true 1
$g9 += Add-Txt $s9 510 314 400 48 "When Step 1 DOES write the right s1, Narrow never learned to apply C at Step 2 — in 280 / 282 errors, Step 2 copies input s0!" 10.8 $C_INK $false 1
$g9 += Add-Box $s9 510 366 400 66 $C_RUST_BG $C_RUST 1.0 $true
$g9 += Add-Txt $s9 518 372 384 54 ("Expected Step 2:  apply C to state s1`r`nActual (280/282): ignores s1 $ARR copies old input s0!") 10.5 $C_RUST $true 1 "Consolas"

$g9 += Add-Box $s9 36 452 888 52 $C_BLUE_BG $C_BLUE 2.0 $true
$g9 += Add-Txt $s9 50 458 860 40 ("Answer to Q2:  Failed models did NOT fail on individual operations (99.6% single-step accuracy). Failure happens ONLY in continuous multi-step generation due to prompt interference & broken step handoff (97.6%-99.8% with Step Reset).") 11.2 $C_INK $true 1
Add-AnimGroup $s9 $g9 $true
Set-Notes $s9 $slideNotes[9]

# ==============================================================================
# SLIDE 10: Q3 (Looping GIF w/ 4s Final Pause + Minimal Key Numbers Only!)
# ==============================================================================
$s10 = $pres.Slides.Add(10, 12)
Add-Header $s10 "QUESTION 3  (BEST MODELS)" "Q3: Do Best-Performing Models Truly Use Their States?" "10 / 13"

# Left Column (Initial): Test A — Looping 4s-Pause GIF + 3 Crisp Key-Number Pills (Zero Wall of Text!)
Add-Box $s10 36 92 450 352 $C_WHITE $C_TEAL 1.8 $true | Out-Null
Add-Txt $s10 50 100 422 22 "Test A: Edit 1 Letter in State s1  (s0 Locked)" 12.5 $C_TEAL $true 1 | Out-Null
Add-Media $s10 "anim_q3_edit_once" 46 125 430 182 | Out-Null

# 3 Big-Number Metric Tiles (Minimal Words!)
$mTiles = @(
    @("98.3%", "Best 2D State`r`nfollows edited s1", $C_TEAL, $C_TEAL_BG, 48),
    @("0.1%",  "RC acc if s1 is`r`nhidden at test",   $C_RUST, $C_RUST_BG, 192),
    @("0.02%", "Follow when s1`r`nattention blocked", $C_MUTED, $C_CARD,   336)
)
foreach ($mt in $mTiles) {
    Add-Box $s10 $mt[4] 318 136 112 $mt[3] $mt[2] 1.4 $true | Out-Null
    Add-Txt $s10 ($mt[4]+6) 328 124 38 $mt[0] 21.0 $mt[2] $true 2 | Out-Null
    Add-Txt $s10 ($mt[4]+6) 372 124 48 $mt[1] 10.2 $C_INK $true 2 | Out-Null
}

# Right Column ([Click 1]): Test B — Minimal 2-Line Setup Box + Big Chart + Crisp Answer
$g10 = @()
$g10 += Add-Box $s10 502 92 422 352 $C_WHITE $C_RUST 1.8 $true
$g10 += Add-Box $s10 514 102 398 76 $C_RUST_BG $C_RUST 1.0 $true
$g10 += Add-Txt $s10 524 108 378 22 ("Test B: Replace Whole s1 $ARR New s1'  (s0 Locked)") 12.0 $C_RUST $true 1
$g10 += Add-Txt $s10 524 134 378 38 ("[ Old s0  |  Program  |  New s1' ]  $ARR  Does next op follow s1'?") 10.5 $C_INK $true 1 "Consolas"

$p10R = Join-Path $media "q3_res_right.png"
$g10 += Add-PicFit $s10 $p10R 512 188 402 246

$g10 += Add-Box $s10 36 452 888 50 $C_TEAL_BG $C_TEAL 2.0 $true
$g10 += Add-Txt $s10 50 462 860 30 ("Answer to Q3:  Yes — best models read s1 (98.3% follow; 0.1% if hidden), though global op R still partially looks back at s0 (41.7%).") 11.5 $C_INK $true 1
Add-AnimGroup $s10 $g10 $true
Set-Notes $s10 $slideNotes[10]

# ==============================================================================
# SLIDE 11: Cross-Task Check — Modulo-7 Register Programs
# ==============================================================================
$s11 = $pres.Slides.Add(11, 12)
Add-Header $s11 "CROSS-TASK CHECK" "Replication on Modulo-7 Register Arithmetic Programs" "11 / 13"

Add-Box $s11 36 96 888 64 $C_CARD $C_BORDER 1.2 $true | Out-Null
Add-Txt $s11 52 104 856 48 ("Second Exact Sandbox:  3 registers (r0, r1, r2) over Z_7 updated by ADD, SUB, MUL  $DOT  6 fresh replication seeds (45-50)`r`nTraining excludes MUL $ARR ADD dependency; Held-Out Test evaluates unseen MUL $ARR ADD compositions.") 11.8 $C_INK $true 1 | Out-Null

Add-Box $s11 36 172 888 320 $C_WHITE $C_BORDER 1.4 $true | Out-Null
$p11 = Join-Path $media "c11_registers.png"
Add-PicFit $s11 $p11 48 182 864 298 | Out-Null
Set-Notes $s11 $slideNotes[11]

# ==============================================================================
# SLIDE 12: Conclusions, Limitations & Future Outlook
# ==============================================================================
$s12 = $pres.Slides.Add(12, 12)
Add-Header $s12 "CONCLUSIONS & OUTLOOK" "Summary: Do Intermediate Execution Steps Improve Generalization?" "12 / 13"

Add-Box $s12 36 92 888 66 $C_RUST_BG $C_RUST 2.2 $true | Out-Null
Add-Txt $s12 52 99 856 52 ("Overall Answer:  Intermediate steps do NOT automatically grant compositional generalization via extra tokens.`r`nThey work (up to 98.7%) ONLY when they decompose an unseen combination into aligned, well-covered single-step handoffs.") 12.5 $C_INK $true 1 | Out-Null

$sumCards = @(
    @("Q1 $DOT When They Help", "State must split the unseen seam (79.1% vs 3.3%), use 2D column alignment (98.7% vs 53.2% 1D), and stay inside trained position, width & depth.", $C_TEAL, $C_TEAL_BG, 36),
    @("Q2 $DOT Why Failures Happen", "0% models still retain 99.6% single-op skill! Continuous prompts cause Step-1 interference & Step-2 handoff copy bugs; Step Reset restores 97.6-99.8%.", $C_BLUE, $C_BLUE_BG, 342),
    @("Q3 $DOT Real State Use", "Best-performing models genuinely read written states (98.3% edit follow; 0.1% if hidden), though global ops still partially attend to early input s0.", $C_RUST, $C_RUST_BG, 648)
)
foreach ($sc in $sumCards) {
    $sx = $sc[4]
    Add-Box $s12 $sx 168 276 146 $C_WHITE $sc[2] 1.8 $true | Out-Null
    Add-Box $s12 ($sx + 12) 178 252 26 $sc[3] -1 0 $true | Out-Null
    Add-Txt $s12 ($sx + 18) 181 240 20 $sc[0] 11.8 $sc[2] $true 1 | Out-Null
    Add-Txt $s12 ($sx + 14) 212 248 96 $sc[1] 10.8 $C_INK $false 1 | Out-Null
}

Add-Box $s12 36 326 434 166 $C_WHITE $C_BORDER 1.5 $true | Out-Null
Add-Txt $s12 50 336 406 22 "Limitations of This Study" 12.5 $C_MUTED $true 1 | Out-Null
Add-Txt $s12 50 362 406 116 ("$DOT Compact 0.83M Transformers in clean symbolic sandboxes, not web-scale natural-language LLMs.`r`n$DOT Explicit 2D (Row, Col) coordinates require known step boundaries & equal-length state grids.`r`n$DOT Coverage slices co-vary template diversity with step position.") 10.8 $C_INK $false 1 | Out-Null

Add-Box $s12 490 326 434 166 $C_WHITE $C_TEAL 1.8 $true | Out-Null
Add-Txt $s12 504 336 406 22 "Future Extensions: Larger Models & Agents" 12.5 $C_TEAL $true 1 | Out-Null
Add-Txt $s12 504 362 406 116 ("$DOT Structured State Scratchpads: Bring 2D alignment priors to larger code, math & state-tracking models.`r`n$DOT Multi-Step LLM Agent Loops: Our Q2 Step-Reset result (0% $ARR 99.8%) motivates resetting agent context per step — passing clean current state instead of growing history!") 10.8 $C_INK $false 1 | Out-Null
Set-Notes $s12 $slideNotes[12]

# ==============================================================================
# SLIDE 13: Dedicated Thank You & Q&A Slide (With Group Members' Names!)
# ==============================================================================
$s13 = $pres.Slides.Add(13, 12)
Set-SlideBg $s13 $C_BG
Add-Box $s13 0 0 14 540 $C_RUST -1 0 $false | Out-Null

if (Test-Path $hkuLogo) {
    Add-PicFit $s13 $hkuLogo 54 40 165 56 | Out-Null
}
$pill13 = Add-Box $s13 54 118 335 26 $C_RUST_BG $C_RUST 1.2 $true
try { $pill13.Adjustments.Item(1) = [single]0.35 } catch {}
Add-Txt $s13 62 121 319 20 ("DATA8014 Fall 2026 $DOT Group 22 (MedAI2) $DOT Topic 4.6b") 10.5 $C_RUST $true 2 | Out-Null

Add-Txt $s13 54 166 840 72 "Thank You!" 44 $C_INK $true 1 | Out-Null
Add-Txt $s13 54 236 840 42 "Questions & Discussion Welcome" 22 $C_TEAL $true 1 | Out-Null

Add-Line $s13 54 298 906 298 $C_BORDER 1.2 | Out-Null

# Group Members Cards
Add-Box $s13 54 322 410 108 $C_WHITE $C_BLUE 1.8 $true | Out-Null
Add-Txt $s13 74 336 370 30 "Xinfeng Zhang" 19 $C_INK $true 1 | Out-Null
Add-Txt $s13 74 368 370 46 ("Group 22 (MedAI2)  $DOT  DATA8014`r`nThe University of Hong Kong") 12 $C_MUTED $false 1 | Out-Null

Add-Box $s13 496 322 410 108 $C_WHITE $C_TEAL 1.8 $true | Out-Null
Add-Txt $s13 516 336 370 30 "Qijia Tian" 19 $C_INK $true 1 | Out-Null
Add-Txt $s13 516 368 370 46 ("Group 22 (MedAI2)  $DOT  DATA8014`r`nThe University of Hong Kong") 12 $C_MUTED $false 1 | Out-Null

Add-Box $s13 54 452 852 44 $C_CARD $C_BORDER 1.0 $true | Out-Null
Add-Txt $s13 70 462 820 24 ("Repository, Reproducible Checkpoints & Audits:   github.com/TianQijia/data8014-gp") 12.0 $C_BLUE $true 2 | Out-Null
Add-Txt $s13 830 512 94 18 "13 / 13" 9.5 $C_MUTED $true 3 | Out-Null
Set-Notes $s13 $slideNotes[13]

# ==============================================================================
# BACKUP SLIDE B1 & B2 (After Q&A Slide for Live Defense)
# ==============================================================================
$s14 = $pres.Slides.Add(14, 12)
Add-Header $s14 "Q&A BACKUP  B1" "Late-C Training Dose Sweep & Markovianity Phase Transition" "Backup B1"
$figB1 = Join-Path $repo "results\mechanistic_study\figures\fig3_markovianity_and_phase_transition.png"
if (Test-Path $figB1) {
    Add-Box $s14 36 96 888 396 $C_WHITE $C_BORDER 1.2 $true | Out-Null
    Add-PicFit $s14 $figB1 48 106 864 376 | Out-Null
}

$s15 = $pres.Slides.Add(15, 12)
Add-Header $s15 "Q&A BACKUP  B2" "Full Q1 Condition Breakdown (Seam, Predecessor & Multi-C)" "Backup B2"
$figB2 = Join-Path $repo "results\core_three_questions\figures\fig1_q1_conditions.png"
if (Test-Path $figB2) {
    Add-Box $s15 36 96 888 396 $C_WHITE $C_BORDER 1.2 $true | Out-Null
    Add-PicFit $s15 $figB2 48 106 864 376 | Out-Null
}

try {
    if ($StaticPdf) {
        $pres.SaveAs($OutPdf, 32)
        Write-Host "Saved complete-frame PDF to $OutPdf"
    } else {
        try {
            $pres.SaveAs($OutPptx)
            Write-Host "Saved click-controlled PPTX to $OutPptx"
        } catch {
            $fallback = Join-Path $here "topic-46b-latest.pptx"
            $pres.SaveAs($fallback)
            Write-Host "Target $OutPptx is open/locked; saved updated PPTX to $fallback"
        }
    }
} finally {
    try { $pres.Saved = -1; $pres.Close() } catch {}
    try {
        if ($ppt.Presentations.Count -eq 0) { $ppt.Quit() }
    } catch {}
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($pres) | Out-Null
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt) | Out-Null
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
