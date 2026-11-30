$ErrorActionPreference='Stop'
$root=Split-Path -Parent $MyInvocation.MyCommand.Path
$out=Join-Path $root 'topic-46b.pptx'
$candidate=Join-Path $root ('candidate-'+[guid]::NewGuid().ToString()+'.pptx')
$pdfOut=Join-Path $root 'topic-46b.pdf'
$pdfCandidate=Join-Path $root ('candidate-'+[guid]::NewGuid().ToString()+'.pdf')
$renderTemp=Join-Path $root ('qa-candidate-'+[guid]::NewGuid().ToString())
$app=New-Object -ComObject PowerPoint.Application
$app.Visible=-1
$pres=$app.Presentations.Add()
$pres.PageSetup.SlideWidth=960
$pres.PageSetup.SlideHeight=540
$paper=0xF2FAFF
$ink=0x2B1710
$rust=0x2D52E0
$blue=0x825A46
$grey=0x706C69
$line=0xCDC8C1
function Box($s, $x, $y, $w, $h, $text, $size, $color, $font='Arial', $bold=$false) {
    $shape = $s.Shapes.AddTextbox(1, $x, $y, $w, $h)
    $shape.TextFrame.MarginLeft = 0
    $shape.TextFrame.MarginRight = 0
    $shape.TextFrame.MarginTop = 0
    $shape.TextFrame.MarginBottom = 0
    $shape.TextFrame.WordWrap = -1
    $range = $shape.TextFrame.TextRange
    $range.Text = $text
    $shape.TextFrame2.TextRange.Font.Spacing = 0
    $range.ParagraphFormat.Alignment = 1
    $range.Font.Name = $font
    $range.Font.Size = $size
    $range.Font.Color.RGB = $color
    $range.Font.Bold = if ($bold) { -1 } else { 0 }
    return $shape
}
function Text($s, $x, $y, $w, $h, $value, $size=18, $color=$ink, $bold=$false) {
    [void](Box $s $x $y $w $h $value $size $color 'Arial' $bold)
}
function Rule($s, $x1, $y1, $x2, $y2, $color=$line, $weight=1) {
    $shape = $s.Shapes.AddLine($x1, $y1, $x2, $y2)
    $shape.Line.ForeColor.RGB = $color
    $shape.Line.Weight = $weight
}
function Dot($s, $x, $y, $color, $d=9) {
    $shape = $s.Shapes.AddShape(9, ($x-$d/2), ($y-$d/2), $d, $d)
    $shape.Fill.ForeColor.RGB = $color
    $shape.Line.Visible = 0
}
function Link($s, $x, $y, $w, $h, $value, $size, $url) {
    $shape = Box $s $x $y $w $h $value $size $blue 'Arial' $true
    $shape.ActionSettings(1).Hyperlink.Address = $url
}
function Art($s, $name, $x, $y, $w, $h, $alt) {
    $path = Join-Path (Join-Path $root 'assets') $name
    if (!(Test-Path -LiteralPath $path)) { throw "Required image missing: $path" }
    $shape = $s.Shapes.AddPicture($path, 0, -1, $x, $y, -1, -1)
    $shape.LockAspectRatio = -1
    $factor = [Math]::Min($w/$shape.Width, $h/$shape.Height)
    $shape.Width = $shape.Width * $factor
    $shape.Left = $x + ($w-$shape.Width)/2
    $shape.Top = $y + ($h-$shape.Height)/2
    $shape.AlternativeText = $alt
}
$story = Get-Content -LiteralPath (Join-Path $root 'storyboard.md') -Raw -Encoding UTF8
$parts = [regex]::Matches($story, '(?ms)^##\s+(\d+)\.\s+(.+?)\s*\r?\n(.*?)(?=^##\s+\d+\.\s+|\z)')
if ($parts.Count -ne 18) { throw "Expected 18 numbered storyboard sections; got $($parts.Count)" }
$storyTitles=@(); $storyNotes=@(); $storyLinks=@()
for ($i=0; $i -lt 18; $i++) {
    if ([int]$parts[$i].Groups[1].Value -ne ($i+1)) { throw 'Storyboard sections are out of order' }
    $storyTitles += $parts[$i].Groups[2].Value.Trim()
    $m=[regex]::Match($parts[$i].Groups[3].Value, '(?ms)^\*\*Speaker notes\*\*\s*\r?\n(.*?)(?=\r?\n\s*\r?\n\*\*Sources\*\*)')
    if (!$m.Success -or !$m.Groups[1].Value.Trim()) { throw "Missing speaker notes or Sources for slide $($i+1)" }
    $note=$m.Groups[1].Value.Trim()
    if ($note -match 'https?://') { throw "URL in spoken notes for slide $($i+1)" }
    $storyNotes += $note
    $sourcePart=[regex]::Match($parts[$i].Groups[3].Value, '(?ms)^\*\*Sources\*\*\s*\r?\n(.*)$')
    if (!$sourcePart.Success) { throw "Missing Sources for slide $($i+1)" }
    $links=@([regex]::Matches($sourcePart.Groups[1].Value, '\[([^\]]+)\]\((https?://[^)]+)\)') | ForEach-Object { @{Label=$_.Groups[1].Value; Url=$_.Groups[2].Value} })
    if ($links.Count -eq 0) { throw "No Markdown source link for slide $($i+1)" }
    $storyLinks += ,$links
}
function New-TalkSlide {
    $index=$pres.Slides.Count
    $slide = $pres.Slides.Add($index+1, 12)
    $slide.FollowMasterBackground = 0
    $slide.Background.Fill.ForeColor.RGB = $paper
    if ($index -gt 0) {
        $sections = @('Background & setup','Results','Discussion','References','Appendix')
        $section=if ($index -lt 4) {0} elseif ($index -lt 10) {1} elseif ($index -eq 10) {2} elseif ($index -eq 11) {3} else {4}
        for ($j=0; $j -lt $sections.Count; $j++) {
            $current=$j -eq $section
            $color=if ($current) {$rust} else {$grey}
            $nav=Box $slide (115+146*$j) 19 146 18 $sections[$j] 9 $color 'Arial' $current
            $nav.TextFrame.TextRange.ParagraphFormat.Alignment=2
        }
        [void](Box $slide 850 18 90 20 ('{0:D2} / 18' -f ($index+1)) 11 $ink 'Arial' $true)
        Rule $slide 36 43 924 43 $ink 1
        if ($index -ne 3) {
            [void](Box $slide 40 58 880 66 $storyTitles[$index] 28 $ink 'Georgia' $true)
        }
    }
    if ($index -ne 3) {
        Rule $slide 40 489 920 489 $line 1
        $links=$storyLinks[$index]
        $width=[Math]::Min(210,875/$links.Count)
        for ($k=0; $k -lt $links.Count; $k++) {
            $foot=Box $slide (40+$k*$width) 497 ($width-5) 22 $links[$k].Label 8 $blue
            $foot.ActionSettings(1).Hyperlink.Address=$links[$k].Url
        }
    }
    $slide.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text=$storyNotes[$index]
    return $slide
}
if ($storyTitles[0] -ne 'When do intermediate execution steps improve compositional generalization?') { throw 'Unexpected cover title' }
$s = New-TalkSlide
Art $s 'hku-logo.png' 40 65 350 75 'Official University of Hong Kong logo.'
Text $s 40 165 850 40 'DATA8014 Principles of Deep Representation Learning' 19 $blue $true
[void](Box $s 40 220 870 120 "When do intermediate execution steps`nimprove compositional generalization?" 37 $ink 'Georgia' $true)
Text $s 40 385 850 40 'Xinfeng Zhang  ·  Qijia Tian  ·  Group 22 / MedAI2' 18 $grey
Text $s 40 340 850 38 'Written states reached 96–100% at familiar lengths in one training setup.' 18 $rust $true
$s = New-TalkSlide
Text $s 45 145 390 25 'Nye et al. · 2021' 14 $rust $true
Text $s 45 185 390 100 'Writing intermediate results improved long addition and program execution.' 20 $ink $true
Text $s 505 145 390 25 'Pfau et al. · 2024' 14 $blue $true
Text $s 505 185 390 100 'With suitable training, even filler dots helped on two algorithmic tasks.' 20 $ink $true
Rule $s 45 310 910 310 $line 1
Text $s 45 340 850 110 'When familiar operations appear in a new order, what do the written values contribute beyond extra tokens?' 22 $ink $true
$s = New-TalkSlide
Text $s 45 145 510 45 'Training excludes adjacent R → C.  T: rotate left.' 19 $blue $true
Text $s 45 208 510 30 'bdcdaabdca  → R  acdbaadcdb' 19 $ink $true
Text $s 45 245 510 30 'acdbaadcdb  → C  acdbbadcdb' 19 $rust $true
Text $s 45 307 505 65 'R: reverse. C: change a to b when the original left neighbor is b.' 17
Text $s 45 352 510 28 'Direct:  acdbbadcdb' 15 $ink
Text $s 45 382 510 28 'Filler:  ########## | acdbbadcdb' 15 $blue
Text $s 45 412 510 28 'State:  acdbaadcdb | acdbbadcdb' 15 $rust
Art $s 'string-rule.png' 590 150 300 260 'Illustration of the C rule changing the adjacent letters ba to bb; explanatory artwork, not evidence.'
# Import the exact original page body directly. Its title, nodes and
# connectors keep their original coordinates and remain independently editable.
$mapPath=Join-Path $root 'assets/overview-slide5.pptx'
if (!(Test-Path -LiteralPath $mapPath)) { throw "Required overview slide missing: $mapPath" }
if ($pres.Slides.InsertFromFile($mapPath,$pres.Slides.Count,1,1) -ne 1) { throw 'Expected one native overview slide' }
$s=$pres.Slides.Item($pres.Slides.Count)
$s.FollowMasterBackground=0
$s.Background.Fill.ForeColor.RGB=$paper
$green=$s.Shapes.Item('note-coverage').Fill.ForeColor.RGB
$pink=$s.Shapes.Item('note-training').Fill.ForeColor.RGB
$sky=$s.Shapes.Item('note-reprompt').Fill.ForeColor.RGB
$orange=$s.Shapes.Item('note-edit').Fill.ForeColor.RGB
$purple=$s.Shapes.Item('note-register').Fill.ForeColor.RGB
$sections=@('Background & setup','Results','Discussion','References','Appendix')
for ($j=0; $j -lt $sections.Count; $j++) {
    $current=$j -eq 0
    $color=if ($current) {$rust} else {$grey}
    $nav=Box $s (115+146*$j) 19 146 18 $sections[$j] 9 $color 'Arial' $current
    $nav.TextFrame.TextRange.ParagraphFormat.Alignment=2
}
[void](Box $s 850 18 90 20 '04 / 18' 11 $ink 'Arial' $true)
Rule $s 36 43 924 43 $ink 1
$s.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text=$storyNotes[3]
$linkBounds=@(@(40,58,430,35),@(40,100,270,18))
for ($i=0; $i -lt 2; $i++) {
    $r=$linkBounds[$i]
    $hit=$s.Shapes.AddShape(1,$r[0],$r[1],$r[2],$r[3])
    $hit.Name="map-source-link-$($i+1)"
    $hit.Fill.Visible=0
    $hit.Line.Visible=0
    $hit.ActionSettings(1).Hyperlink.Address=$storyLinks[3][$i].Url
}
# Native freeforms preserve straight 5-point chamfers and editable text.
function ChamferPolygon($s,$points,$name,$fill,$outline) {
    $path=$s.Shapes.BuildFreeform(0,[single]$points[0][0],[single]$points[0][1])
    for ($i=1; $i -lt $points.Count; $i++) {
        $path.AddNodes(0,0,[single]$points[$i][0],[single]$points[$i][1])
    }
    $shape=$path.ConvertToShape()
    $shape.Name=$name
    $shape.Fill.ForeColor.RGB=$fill
    if ($outline) { $shape.Line.ForeColor.RGB=$line } else { $shape.Line.Visible=0 }
    return $shape
}
function Tag($s,$x,$y,$id,$fill,$label) {
    $width=[Math]::Min(360, 47+8*$label.Length)
    $right=$x+$width
    $cardPoints=@(@(($x+5),$y),@(($right-5),$y),@($right,($y+5)),@($right,($y+25)),@(($right-5),($y+30)),@(($x+5),($y+30)),@($x,($y+25)),@($x,($y+5)),@(($x+5),$y))
    [void](ChamferPolygon $s $cardPoints ("tag-card-$id-$x-$y") 0xFAFAFA $true)
    $tilePoints=@(@(($x+5),$y),@(($x+30),$y),@(($x+30),($y+30)),@(($x+5),($y+30)),@($x,($y+25)),@($x,($y+5)),@(($x+5),$y))
    [void](ChamferPolygon $s $tilePoints ("tag-$id-$x-$y") $fill $false)
    $number=Box $s $x $y 30 30 $id 15 $ink 'Arial' $true
    $number.Name="tag-number-$id-$x-$y"
    $number.TextFrame.WordWrap=0; $number.TextFrame.AutoSize=0
    $number.Left=[single]$x; $number.Top=[single]$y; $number.Width=[single]30; $number.Height=[single]30
    $number.TextFrame.VerticalAnchor=3
    $number.TextFrame.TextRange.ParagraphFormat.Alignment=2
    $heading=Box $s ($x+39) $y ($width-43) 30 $label 14 $ink 'Arial' $true
    $heading.Name="tag-label-$id-$x-$y"
    $heading.TextFrame.WordWrap=0; $heading.TextFrame.AutoSize=0
    $heading.Left=[single]($x+39); $heading.Top=[single]$y; $heading.Width=[single]($width-43); $heading.Height=[single]30
    $heading.TextFrame.VerticalAnchor=3
}

$s = New-TalkSlide
Tag $s 45 99 '1' $pink 'Training targets'
Tag $s 390 99 '2b' $green 'Position encoding'
Text $s 45 146 315 22 'Learned absolute positions · 10 seeds' 12 $blue $true
Text $s 45 166 315 22 'State − Filler · percentage points' 12 $grey
$delta=@(@(0.32,0),@(22.22,1),@(-19.55,0),@(33.66,1),@(-7.33,0),@(38.23,1),@(-4.89,0),@(-4.75,0),@(2.95,0),@(-25.79,0))
$zero=150
$scale=3.3
Rule $s $zero 199 $zero 347 $ink 2
for ($i=0; $i -lt $delta.Count; $i++) {
    $r=$delta[$i]
    $x=$zero+$scale*$r[0]
    $y=204+13.5*$i
    $dot=$s.Shapes.AddShape(9,($x-4),($y-4),8,8)
    $dot.Line.ForeColor.RGB=if ($r[1]) {$rust} else {$blue}
    $dot.Line.Weight=1.5
    if ($r[1]) { $dot.Fill.ForeColor.RGB=$rust } else { $dot.Fill.Visible=0 }
}
Rule $s 51 347 282 347 $ink 1
foreach ($tick in @(-30,0,40)) {
    $x=$zero+$scale*$tick
    Rule $s $x 344 $x 351 $ink 1
    Text $s ($x-12) 353 35 16 ([string]$tick) 10 $grey
}
Text $s 45 377 315 50 "● beats both: 3/10 · 5/10 beat each`nState range: 27.58–85.20%" 12 $ink $true
Rule $s 365 132 365 385 $line 1
Text $s 390 146 510 22 'Broad training · segment-reset 2D · fresh panel' 12 $rust $true
Text $s 390 166 510 22 '15,552 rows/model · weighted final exact match (%)' 12 $grey
$values=@(@(96.04,25.36,20.98),@(100.00,49.08,38.01),@(99.90,47.55,14.54))
$colors=@($rust,$ink,$blue)
$names=@('State','Direct','Filler')
for ($j=0; $j -lt 3; $j++) {
    $swatch=$s.Shapes.AddShape(1,(405+150*$j),190,13,13)
    if ($j -eq 2) {
        $swatch.Fill.ForeColor.RGB=$paper
        $swatch.Line.ForeColor.RGB=$blue
        $swatch.Line.Weight=2
    } else {
        $swatch.Fill.ForeColor.RGB=$colors[$j]
        $swatch.Line.Visible=0
    }
    Text $s (423+150*$j) 189 120 18 $names[$j] 11 $ink $true
}
$base=365
$height=130
foreach ($tick in @(0,50,100)) {
    $y=$base-$height*$tick/100
    Rule $s 430 $y 900 $y $line 1
    Text $s 390 ($y-7) 36 16 ([string]$tick) 10 $grey
}
for ($i=0; $i -lt 3; $i++) {
    for ($j=0; $j -lt 3; $j++) {
        $value=[double]$values[$i][$j]
        $x=448+150*$i+44*$j
        $h=$height*$value/100
        $bar=$s.Shapes.AddShape(1,$x,($base-$h),34,$h)
        if ($j -eq 2) {
            $bar.Fill.ForeColor.RGB=$paper
            $bar.Line.ForeColor.RGB=$blue
            $bar.Line.Weight=2
        } else {
            $bar.Fill.ForeColor.RGB=$colors[$j]
            $bar.Line.ForeColor.RGB=$colors[$j]
        }
        Text $s ($x-3) ($base-$h-15) 43 16 ('{0:F2}' -f $value) 9 $ink $true
    }
    Text $s (486+150*$i) 370 70 18 ('Seed '+(102+$i)) 12 $ink $true
}
Text $s 45 425 870 18 'Removing C changes the answer on 39.31% of the panel weight.' 11 $ink $true
Text $s 45 443 870 18 'State 93.46–100% · Direct 9.22–22.45% · Filler 3.55–17.72%' 11 $ink $true
Text $s 45 463 870 18 'One matched pair first logged loss <0.1 at 1,000 (2D) vs 2,500 (absolute) updates.' 11 $grey
$s = New-TalkSlide
Tag $s 45 99 '1' $pink 'Training targets'
Tag $s 505 99 '2c' $green 'Target density'
Text $s 45 141 425 24 'One state · 4,091 rows · 6,000 updates' 12 $rust $true
Text $s 45 160 425 24 'Held-out RC · 6,912 rows/model · weighted exact match (%)' 11 $grey
Dot $s 52 193 $blue 9
Text $s 62 184 90 20 'Step 2' 12 $ink $true
Dot $s 160 193 $rust 9
Text $s 170 184 90 20 'Step 1' 12 $ink $true
Text $s 263 184 150 20 '□ Filler · pp = points' 12 $ink $true
$scale=3.5
$origin=110
Rule $s $origin 215 ($origin+70*$scale) 215 $ink 1
foreach ($tick in @(0,20,40,60,70)) {
    $x=$origin+$tick*$scale
    Rule $s $x 211 $x 219 $ink 1
    Text $s ($x-7) 220 30 16 ([string]$tick) 10 $grey
}
$place=@(@('102',1.21,65.75,13.61,'+64.54'),@('103',0.10,66.97,16.44,'+66.87'),@('104',11.03,32.07,3.66,'+21.04'))
for ($i=0; $i -lt 3; $i++) {
    $r=$place[$i]
    $y=255+$i*57
    Text $s 45 ($y-8) 64 20 ('Seed '+$r[0]) 10 $grey
    $a=$origin+$scale*$r[1]
    $b=$origin+$scale*$r[2]
    Rule $s $a $y $b $y $line 2
    Dot $s $a $y $blue 9
    Dot $s $b $y $rust 9
    $q=$s.Shapes.AddShape(1,($origin+$scale*$r[3]-4),($y-4),8,8)
    $q.Fill.Visible=0
    $q.Line.ForeColor.RGB=$ink
    Text $s 360 ($y-10) 105 20 ($r[4]+' pp') 13 $rust $true
    Text $s 110 ($y+10) 250 15 ('{0:F2}% → {1:F2}%   □ {2:F2}%' -f $r[1],$r[2],$r[3]) 10 $grey
}
Text $s 45 442 415 30 'Seen: step 2 higher in seeds 102 and 104.' 12 $grey
Rule $s 480 140 480 460 $line 1
Text $s 505 141 405 24 'Separate granularity comparison' 12 $blue $true
Text $s 505 174 405 55 'After every operation: ≈99% in both groups' 16 $ink $true
Text $s 505 243 400 55 "Boundary between R and C`nEvery two: 62.36%  ·  Filler: 8.91%" 15 $rust $true
Text $s 505 315 400 55 "Boundary elsewhere`nEvery two: 37.22%  ·  Filler: 22.99%" 15 $blue $true
Text $s 505 400 400 45 'Groups differ in template and depth; this contrast does not isolate position.' 12 $grey
$s = New-TalkSlide
Tag $s 45 99 '4a' $orange 'State edit'
Tag $s 500 99 '4b' $orange 'Masked attention'
Text $s 45 144 860 22 'Executor example · C applied to a supplied state' 12 $grey $true
$first=Box $s 45 174 850 32 'Original:  bbacddcc  →  bbbcddcc' 21 $ink 'Consolas' $true
$second=Box $s 45 211 850 32 'Edited:    baacddcc  →  bbacddcc' 21 $ink 'Consolas' $true
$first.TextFrame.TextRange.Characters(13,1).Font.Color.RGB=$rust
$first.TextFrame.TextRange.Characters(27,1).Font.Color.RGB=$rust
$second.TextFrame.TextRange.Characters(13,1).Font.Color.RGB=$rust
$second.TextFrame.TextRange.Characters(27,1).Font.Color.RGB=$rust
Text $s 45 257 850 34 'Edit the second state character b → a; the third output character changes.' 15 $ink
Rule $s 45 305 915 305 $line 1
Text $s 45 322 850 28 'Edited-answer exact match · all six models had the correct original prefix in 1,067 cases' 15 $grey $true
Text $s 45 365 400 45 '98.27%' 30 $rust $true
Text $s 500 365 400 45 '0.02%' 30 $blue $true
Text $s 45 414 400 45 'State can read the edited prefix' 16 $ink $true
Text $s 500 414 400 45 'Masked model trained with state access blocked' 16 $ink $true
$s = New-TalkSlide
Tag $s 45 99 '2a' $green 'Same Narrow training coverage'
Tag $s 500 99 '4a' $orange 'Familiar edit test (evaluation)'
Text $s 45 145 860 55 'Narrow training: some states are replaced and later targets are recomputed.' 18 $ink
Text $s 45 209 330 30 'Outcome' 15 $grey $true
Text $s 470 209 180 30 'Baseline' 15 $grey $true
Text $s 700 209 190 30 'With state replacements' 14 $rust $true
Rule $s 45 244 910 244 $line 1
Text $s 45 260 390 60 "Follows the edit on familiar programs`n756 eligible / seed" 17 $ink $true
Text $s 470 267 180 40 '72.15%' 22 $blue $true
Text $s 700 267 190 40 '100.00%' 22 $rust $true
Text $s 45 337 390 60 "Solves unseen RC without help`n15,552 / seed" 17 $ink $true
Text $s 470 344 180 40 '0.08%' 22 $blue $true
Text $s 700 344 190 40 '0.10%' 22 $rust $true
Rule $s 45 405 910 405 $line 1
Text $s 45 421 865 48 'In Narrow training, an edited state can be reversed or rotated, but never precedes substitution.' 17 $ink $true

$s = New-TalkSlide
Text $s 45 145 860 40 'At lengths 17–19, every tested cell scored 0 / 192 per seed.' 21 $rust $true
Text $s 45 190 860 28 'This includes familiar TC and RT as well as unseen RC.' 16 $ink
Text $s 45 235 860 22 'One archived 17-character example · seed 102' 12 $blue $true
[void](Box $s 45 268 860 95 "Input       baabdaaaabbabdacc`rFull R      ccadbabbaaaadbaab`rGenerated   cadbabbaaaadbaab  (missing leading c)" 19 $ink 'Consolas')
Tag $s 45 345 '3' $sky 'Re-prompt on correct reversal'
Text $s 345 351 570 24 'C alone, given the correct reversal as a new input, also scored 0/192.' 13 $ink $true
Text $s 45 395 860 65 'Post hoc: generated R equalled reversal of the first 16 input characters in 187 / 192, 192 / 192 and 191 / 192 cases.' 16 $ink $true

$s = New-TalkSlide
Tag $s 45 99 '5' $purple 'Register programs'
Text $s 45 145 870 53 'Three registers hold values modulo 7. A later addition must read an earlier product that contributes to the answer.' 17 $ink
Text $s 45 218 865 25 'Mean answer exact match (%) · six paired seeds 45–50' 15 $grey $true
Text $s 45 260 260 25 'Program panel' 14 $grey $true
Text $s 345 260 150 25 'State' 15 $rust $true
Text $s 535 260 150 25 'Direct' 15 $ink $true
Text $s 725 260 150 25 'Filler' 15 $blue $true
Rule $s 45 292 910 292 $line 1
Text $s 45 310 260 30 'Held-out dependency' 17 $ink $true
Text $s 345 310 150 30 '89.33%' 20 $rust $true
Text $s 535 310 150 30 '33.72%' 20 $ink $true
Text $s 725 310 150 30 '25.91%' 20 $blue $true
Text $s 45 366 260 30 'Familiar programs' 17 $ink $true
Text $s 345 366 150 30 '96.09%' 20 $rust $true
Text $s 535 366 150 30 '72.66%' 20 $ink $true
Text $s 725 366 150 30 '65.55%' 20 $blue $true
Text $s 45 434 860 35 'State beat both controls in 6/6 seeds · 12,000 updates · 6,144 held-out rows/model' 14 $ink $true
$s = New-TalkSlide
Text $s 45 141 390 28 'String programs' 16 $rust $true
Text $s 45 190 395 90 'Writing the reversal first gained 21–67 percentage points on the tested unseen order.' 18 $ink
Text $s 45 300 395 105 'With edit training, Narrow models followed every familiar edit but solved only 0.10% of unseen RC.' 17 $ink
Rule $s 475 145 475 390 $line 1
Tag $s 510 140 '5' $purple 'Register programs'
Text $s 510 190 390 90 'Written states also helped on a new arithmetic dependency.' 18 $ink
Text $s 510 280 390 115 'Controls fit familiar programs less well, so some gap may reflect general execution. Next compare models at similar familiar accuracy.' 17 $ink
Text $s 45 435 865 35 'Written values can help, while the source of the gain depends on the task.' 16 $blue $true
$s = New-TalkSlide
Link $s 45 128 870 35 'Weiss, Goldberg & Yahav (2021). Thinking Like Transformers. ICML / PMLR 139.' 15 'https://proceedings.mlr.press/v139/weiss21a.html'
Link $s 45 176 870 38 'Zhou et al. (2024). What Algorithms Can Transformers Learn? A Study in Length Generalization. ICLR.' 15 'https://proceedings.iclr.cc/paper_files/paper/2024/file/45ed1a72597594c097152ef9cc187762-Paper-Conference.pdf'
Link $s 45 224 870 35 'Nye et al. (2021). Show Your Work: Scratchpads for Intermediate Computation with Language Models.' 14 'https://arxiv.org/abs/2112.00114'
Link $s 45 272 870 35 "Pfau, Merrill & Bowman (2024). Let's Think Dot by Dot: Hidden Computation in Transformer Language Models." 14 'https://arxiv.org/abs/2404.15758'
Link $s 45 320 870 40 'Ramesh et al. (2024). Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks. ICML / PMLR 235.' 14 'https://proceedings.mlr.press/v235/ramesh24a.html'
Link $s 45 370 870 35 'Lanham et al. (2023). Measuring Faithfulness in Chain-of-Thought Reasoning.' 14 'https://arxiv.org/abs/2307.13702'
$s = New-TalkSlide
Tag $s 45 99 '2a' $green 'Training coverage'
Text $s 45 145 850 45 'Shared pure-RC templates · three State seeds (102–104)' 17 $ink $true
Text $s 45 210 240 24 'Training coverage' 15 $grey $true
Text $s 335 210 150 24 '102' 15 $grey $true
Text $s 510 210 150 24 '103' 15 $grey $true
Text $s 685 210 150 24 '104' 15 $grey $true
Rule $s 45 240 910 240 $line 1
$cov=@(@('C only first','0.044%','0.073%','0%'),@('Late C only after T','76.908%','55.222%','99.942%'),@('Broad C contexts','96.190%','100%','99.848%'))
for ($i=0; $i -lt 3; $i++) {
    $r=$cov[$i]
    $y=260+50*$i
    Text $s 45 $y 240 25 $r[0] 17 $ink $true
    for ($j=1; $j -le 3; $j++) {
        Text $s (160+175*$j) $y 150 25 $r[$j] 17 $rust $true
    }
}
Text $s 45 431 850 35 'No Direct or Filler controls in this comparison; training mixtures also differ.' 14 $grey
$s = New-TalkSlide
Tag $s 45 99 '2b' $green 'Position encoding'
Text $s 45 137 860 25 'Updates to first logged loss below each threshold' 13 $rust $true
Text $s 45 177 300 30 'Mini-batch total loss' 17 $grey $true
Text $s 390 177 230 30 'Segment-reset 2D' 16 $rust $true
Text $s 650 177 240 30 'Learned absolute' 16 $blue $true
Rule $s 45 213 910 213 $line 1
Text $s 45 230 300 32 '< 0.1' 21 $ink $true
Text $s 410 230 190 32 '1,000' 21 $rust $true
Text $s 650 230 210 32 '2,500' 21 $blue $true
Text $s 45 275 300 32 '< 0.01' 21 $ink $true
Text $s 410 275 190 32 '2,000' 21 $rust $true
Text $s 650 275 210 32 '7,000' 21 $blue $true
Text $s 45 320 865 36 'Loss recorded every 500 updates for one matched pair (seed 102).' 15 $grey
Rule $s 45 361 910 361 $line 1
Text $s 45 375 865 55 "Held-out weighted final EM · 2D / absolute`n30k updates  99.85% / 58.80%    ·    60k updates  99.80% / 60.24%" 16 $ink $true
Link $s 45 444 860 25 'Training logs: rtc-budget-followup-20261117-v1' 12 'https://github.com/TianQijia/data8014-gp/releases/tag/rtc-budget-followup-20261117-v1'

$s = New-TalkSlide
Tag $s 45 99 '1' $pink 'Training targets'
Text $s 45 140 860 28 'Seen: 20,736 rows/model · Held-out RC: 6,912 rows/model' 15 $ink $true
Text $s 45 190 100 24 'Seed' 13 $grey $true
Text $s 145 190 340 24 'Seen · step 1 / step 2 / filler' 13 $blue $true
Text $s 495 190 410 24 'Held out · step 1 / step 2 / filler' 13 $rust $true
Rule $s 45 220 910 220 $line 1
$rows=@(@('102','90.46 / 95.45 / 67.02','65.75 / 1.21 / 13.61'),@('103','94.43 / 86.59 / 84.77','66.97 / 0.10 / 16.44'),@('104','84.17 / 86.43 / 87.98','32.07 / 11.03 / 3.66'))
for ($i=0; $i -lt 3; $i++) {
    $r=$rows[$i]
    $y=245+52*$i
    Text $s 45 $y 90 25 $r[0] 16 $ink $true
    Text $s 145 $y 340 25 $r[1] 16 $blue
    Text $s 495 $y 410 25 $r[2] 16 $rust
}
Text $s 45 424 860 35 'Percentages · 4,091 training rows · 6,000 updates · one intermediate segment' 13 $grey

$s = New-TalkSlide
Tag $s 45 99 '3' $sky 'C-only re-prompt on correct reversal'
Text $s 45 145 850 25 'Input length 14–16 · each seed and cell has 192 examples' 15 $ink $true
$labels=@('Seed','R alone','C alone on gold R','RC with gold R','Seen TC','Seen RT','Held-out RC')
for ($j=0; $j -lt 7; $j++) {
    Text $s (45+123*$j) 198 120 37 $labels[$j] 12 $grey $true
}
Rule $s 45 238 910 238 $line 1
$rows=@(@('102','188','191','190','191','188','186'),@('103','192','192','192','192','192','192'),@('104','192','192','192','192','192','192'))
for ($i=0; $i -lt 3; $i++) {
    for ($j=0; $j -lt 7; $j++) {
        Text $s (45+123*$j) (255+45*$i) 115 25 $rows[$i][$j] 16 $ink $true
    }
}
Text $s 45 420 860 35 'At 17–19 characters: 0 / 192 in every cell, for every seed.' 17 $rust $true
$s = New-TalkSlide
Tag $s 45 99 '5' $purple 'Register programs'
Text $s 45 140 470 23 'Held-out live MUL → ADD · exact match (%)' 12 $blue $true
Text $s 45 174 75 20 'Seed' 13 $grey $true
Text $s 140 174 95 20 'State' 13 $rust $true
Text $s 250 174 95 20 'Direct' 13 $ink $true
Text $s 360 174 95 20 'Filler' 13 $blue $true
Rule $s 45 201 500 201 $line 1
$rows=@(@(45,89.40,24.95,28.06),@(46,93.34,37.78,31.49),@(47,89.50,41.60,27.78),@(48,85.07,36.57,27.46),@(49,80.32,35.95,21.06),@(50,98.32,25.46,19.63))
for ($i=0; $i -lt 6; $i++) {
    $row=$rows[$i]
    $y=211+29*$i
    Text $s 45 $y 75 22 ([string]$row[0]) 14 $ink $true
    Text $s 140 $y 95 22 ('{0:F2}' -f $row[1]) 14 $rust $true
    Text $s 250 $y 95 22 ('{0:F2}' -f $row[2]) 14 $ink
    Text $s 360 $y 95 22 ('{0:F2}' -f $row[3]) 14 $blue
}
Text $s 45 400 470 52 "State beat both in 6/6. Means (%)`nState 89.33 · Direct 33.72 · Filler 25.91" 13 $ink $true
Rule $s 535 145 535 445 $line 1
Text $s 570 145 325 25 'Controlled edit · mod 7' 14 $blue $true
Text $s 570 180 330 28 'After step 2: [6, 0, 5]' 19 $ink $true
Text $s 570 220 335 50 'Final R1 = (R0 + R2) mod 7 = 4' 16
Text $s 570 275 335 55 'R2 → 6 gives 5; R1 → 1 still gives 4.' 16 $rust $true
Text $s 570 340 330 65 'Separate intervention: discovery seeds 43 and 44, 30k updates.' 14 $grey
Text $s 570 430 330 40 'Seen Direct 72.66% · Filler 65.55%' 13 $grey
$s = New-TalkSlide
Text $s 45 137 860 50 'The model writes every letter. After a full state, if it proposes a boundary, the rule uses program length to select continue or stop.' 17 $ink
Text $s 45 204 300 30 'Evaluation panel' 16 $grey $true
Text $s 435 204 190 30 'Natural' 16 $grey $true
Text $s 690 204 200 30 'Program-length rule' 16 $rust $true
Rule $s 45 239 910 239 $line 1
Text $s 45 260 350 52 'Seen · 378 / model' 17 $ink $true
Text $s 435 260 190 40 '22.19%' 22 $blue $true
Text $s 690 260 200 40 '97.93%' 22 $rust $true
Text $s 45 325 350 52 'RC held-out · 243 / model' 17 $ink $true
Text $s 435 325 190 40 '0.05%' 22 $blue $true
Text $s 690 325 200 40 '0.31%' 22 $rust $true
Text $s 45 377 860 28 'Frozen Narrow interleaved models · seeds 102–104 · weighted EM, equal-seed means' 15 $grey
Rule $s 45 411 910 411 $line 1
Text $s 45 426 860 42 'On unseen reversal followed by substitution, the same rule adds less than one percentage point.' 17 $ink $true

$ref=$pres.Slides.Item(12)
Text $ref 45 443 150 22 'Q&A backups:' 12 $grey $true
$backupLabels=@('13 Coverage','14 Loss','15 Placement','16 Length','17 Registers','18 Stopping')
for ($i=13; $i -le 18; $i++) {
    $target=$pres.Slides.Item($i)
    $link=Box $ref (155+120*($i-13)) 443 118 22 $backupLabels[$i-13] 10 $blue 'Arial' $true
    $link.ActionSettings(1).Action=7
    $link.ActionSettings(1).Hyperlink.SubAddress=('{0},{1},{2}' -f $target.SlideID,$target.SlideIndex,$target.Name)
}
$pres.SaveAs($candidate,24,-1)
$pres.SaveCopyAs($pdfCandidate,32)
New-Item -ItemType Directory -Path $renderTemp|Out-Null
$pres.Export($renderTemp,'PNG',1280,720)
$pres.Close()
$qa=Join-Path $root 'qa-render'
if(!(Test-Path -LiteralPath $qa)){New-Item -ItemType Directory -Path $qa|Out-Null}
$resolvedRoot=(Resolve-Path -LiteralPath $root).Path
$resolvedQa=(Resolve-Path -LiteralPath $qa).Path
if($resolvedQa -ne (Join-Path $resolvedRoot 'qa-render')){throw 'Unexpected QA directory'}
Get-ChildItem -LiteralPath $qa -File|Where-Object {$_.Extension -in @('.png','.PNG')}|ForEach-Object {Remove-Item -LiteralPath $_.FullName}
Get-ChildItem -LiteralPath $renderTemp -File|Copy-Item -Destination $qa
Get-ChildItem -LiteralPath $renderTemp -File|ForEach-Object {Remove-Item -LiteralPath $_.FullName}
Remove-Item -LiteralPath $renderTemp
Move-Item -LiteralPath $candidate -Destination $out -Force
Move-Item -LiteralPath $pdfCandidate -Destination $pdfOut -Force
Write-Output "Saved $out and $pdfOut"
