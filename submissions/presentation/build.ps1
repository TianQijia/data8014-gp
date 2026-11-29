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
function Slide($title, $notes, $source, $url) {
    $slide = $pres.Slides.Add($pres.Slides.Count+1, 12)
    $slide.FollowMasterBackground = 0
    $slide.Background.Fill.ForeColor.RGB = $paper
    $sections = @('COVER','CONTENTS','PRIOR','SETUP','RESULTS','DISCUSSION','REFERENCES')
    if ($pres.Slides.Count -ge 14) { $sections[6] = 'APPENDIX' }
    $sectionBySlide = @(0,1,2,3,3,4,4,4,4,4,4,5,6,6,6,6,6)
    for ($j=0; $j -lt $sections.Count; $j++) {
        $current = $j -eq $sectionBySlide[$pres.Slides.Count-1]
        $color = if ($current) { $rust } else { $grey }
        [void](Box $slide (32+116*$j) 19 110 18 $sections[$j] 9 $color 'Arial' $current)
    }
    [void](Box $slide 850 18 90 20 ('{0:D2} / 17' -f $pres.Slides.Count) 11 $ink 'Arial' $true)
    Rule $slide 36 43 924 43 $ink 1
    [void](Box $slide 40 58 880 76 $title 29 $ink 'Georgia' $true)
    Rule $slide 40 489 920 489 $line 1
    $foot = Box $slide 40 497 875 22 $source 9 $grey
    if ($url) {
        $foot.ActionSettings(1).Hyperlink.Address = $url
        $notes += "`r`nSource: $url"
    }
    $slide.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text = $notes
    return $slide
}
$s=Slide '' '研究主题：中间执行步骤与组合泛化。DATA8014 Principles of Deep Representation Learning，Group 22。' 'HKU · DATA8014 · Group 22 / MedAI2' ''
Art $s 'hku-logo.png' 40 65 350 75 'Official University of Hong Kong logo.'
Text $s 40 165 850 40 'DATA8014 Principles of Deep Representation Learning' 19 $blue $true
[void](Box $s 40 220 870 120 "When do intermediate execution steps`nimprove compositional generalization?" 37 $ink 'Georgia' $true)
Text $s 40 385 850 40 'Xinfeng Zhang  ·  Qijia Tian  ·  Group 22 / MedAI2' 18 $grey
$s=Slide 'Contents' '课程研究问题及对应页面：一、中间状态是否优于仅增加输出长度（第6–7页）；二、在哪些条件下有帮助（第8、12页）；三、错误来自基本操作还是组合（第9页）；四、模型是否使用中间状态（第10页）。第3–5页介绍先前工作、任务和模型；第11页为寄存器补充验证，第13页为参考文献；第14–17页为问答备用。' 'Course guideline · topic 4.6b' ''
$s=Slide 'What might break as strings get longer?' 'Weiss等在RASP反转例子中选择位置n−1−i的token，依赖序列长度及镜像位置；我们的C规则只依赖原字符串中左邻字符。这启发一个可证伪预测：给定正确前驱时C可能比R更能保持精确率，不能由RASP程序直接推断训练模型会学到该算法。Zhou等发现带位置索引的parity scratchpad可帮助长度泛化，而在mode中输出排序后的计数会增加任务难度并伤害泛化。我们的长度比较检验该启发，控制Filler和状态替换仍分别针对额外输出及状态使用。完整文献见末页。' 'Weiss et al. 2021, supplementary Fig. 10 · Zhou et al. 2024, §5' 'https://proceedings.mlr.press/v139/weiss21a/weiss21a-supp.pdf'
Text $s 48 145 405 25 'WEISS · REVERSE ADDRESS' 14 $rust $true
Text $s 48 183 405 105 'Reverse selects position n−1−i. Our C rule uses the original left neighbor.' 19 $ink $true
Text $s 500 145 400 25 'ZHOU · SCRATCHPAD FORMAT' 14 $blue $true
Text $s 500 183 400 105 'Indexed parity steps help; sorted mode counts hurt length generalization.' 19 $ink $true
Rule $s 48 320 912 320 $line 1
Text $s 48 350 850 90 'Prediction to test: given the correct predecessor, C may outlast reversal on longer inputs.' 20 $ink $true
$s=Slide 'String task and supervision targets' '主任务是字符串操作的未见组合；新增分析在模型支持的上下文内交叉比较训练内长度与更长输入。R反转；C同时把前一个字符为b的a变为b，首位不变。例子是执行器记录中的真实轨迹；图为示意图而非实验数据。Direct只监督答案，Filler与State均输出等长的中间段及答案。' 'DATA8014 · Topic 4.6b · Group 22 / MedAI2' 'https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md'
Text $s 45 145 510 45 'Training excludes adjacent R → C.' 21 $blue $true
Text $s 45 208 510 30 'bdcdaabdca  → R  acdbaadcdb' 19 $ink $true
Text $s 45 245 510 30 'acdbaadcdb  → C  acdbbadcdb' 19 $rust $true
Text $s 45 307 505 65 'R: reverse. C: change a to b when the original left neighbor is b.' 17
Text $s 45 352 510 28 'Direct:  acdbbadcdb' 15 $ink
Text $s 45 382 510 28 'Filler:  ########## | acdbbadcdb' 15 $blue
Text $s 45 412 510 28 'State:  acdbaadcdb | acdbbadcdb' 15 $rust
Art $s 'string-rule.png' 590 150 300 260 'Illustration of the C rule changing the adjacent letters ba to bb; explanatory artwork, not evidence.'
# Slide 5: explicit editable geometry, using the standalone map as the scientific master.
$mapNotes = "Markers 2a, 2b and 2c show where we vary training coverage, position encoding and target density. The prefix edit (4a) and masked attention (4b) test whether the decoder uses its intermediate state.`r`n`r`n2a、2b、2c 分别标出训练覆盖范围、位置编码和监督密度。4a 改写中间状态，4b 屏蔽对它的注意力，用来检验模型是否依赖这一状态。`r`n`r`nLength transfer varies input length (slide 9); state placement varies the supervised step (slide 12). 长度迁移改变输入长度（第9页）；状态位置改变受监督的步骤（第12页）。"
$s = Slide 'Decoder-only Transformer' $mapNotes 'Length transfer varies input length (slide 9) · State placement varies the supervised step (slide 12)' ''
Text $s 40 100 265 18 'd_model = 128  ·  pre-LN  ·  four decoder blocks' 11 $grey
# All figure text is freshly created in Arial. Badge fills match the source palette.
$mapPath=Join-Path $root 'assets/transformer-study-map.pptx'
if (!(Test-Path -LiteralPath $mapPath)) { throw "Required native master missing: $mapPath" }
if ($pres.Slides.InsertFromFile($mapPath,$pres.Slides.Count,1,1) -ne 1) { throw 'Expected one native master slide' }
$master=$pres.Slides.Item($pres.Slides.Count)
$green=$master.Shapes.Item('note-coverage').Fill.ForeColor.RGB
$pink=$master.Shapes.Item('note-training').Fill.ForeColor.RGB
$sky=$master.Shapes.Item('note-reprompt').Fill.ForeColor.RGB
$orange=$master.Shapes.Item('note-edit').Fill.ForeColor.RGB
$purple=$master.Shapes.Item('note-register').Fill.ForeColor.RGB
$nodeBlue=$master.Shapes.Item('node-attention').Fill.ForeColor.RGB
$master.Delete()
function MapText($s,$name,$x,$y,$w,$h,$value,$size,$bold=$false,$align=1) {
    $shape=Box $s $x $y $w $h $value $size $ink 'Arial' $bold
    $shape.Name=$name
    $shape.TextFrame2.TextRange.Font.Spacing=0
    $shape.TextFrame.AutoSize=0; $shape.TextFrame.WordWrap=0
    $shape.TextFrame.TextRange.ParagraphFormat.Alignment=$align
    $shape.TextFrame.TextRange.ParagraphFormat.SpaceWithin=1
    return $shape
}
function Badge($s,$name,$x,$y,$label,$fill,$d=20) {
    $shape=$s.Shapes.AddShape(9,$x,$y,$d,$d); $shape.Name=$name
    $shape.Fill.ForeColor.RGB=$fill; $shape.Line.Visible=0
    $shape.TextFrame.MarginLeft=0; $shape.TextFrame.MarginRight=0; $shape.TextFrame.MarginTop=0; $shape.TextFrame.MarginBottom=0
    $shape.TextFrame.VerticalAnchor=3
    $shape.TextFrame2.TextRange.Font.Spacing=0
    $r=$shape.TextFrame.TextRange; $r.Text=$label; $r.Font.Name='Arial'; $r.Font.Size=11; $r.Font.Bold=-1; $r.Font.Color.RGB=$ink; $r.ParagraphFormat.Alignment=2
    return $shape
}
function Callout($s,$x,$y,$label,$fill,$title,$body) {
    $key=@{'1'='training'; '2a'='coverage'; '2b'='position'; '2c'='density'; '3'='reprompt'; '4a'='edit'; '4b'='mask'; '5'='register'}[$label]
    [void](Badge $s ("note-$key") $x $y $label $fill)
    $heading=MapText $s ("head-$key") ($x+26) ($y+1) 210 19 $title 14 $true
    # Increase only word spaces; preserve the lettering and searchable ASCII text.
    for ($i=0; $i -lt $title.Length; $i++) {
        if ($title[$i] -eq ' ') { $heading.TextFrame2.TextRange.Characters($i+1,1).Font.Spacing=[single]2.5 }
    }
    [void](MapText $s ("body-$key") ($x+26) ($y+21) 215 48 $body 12)
}
Callout $s 40 128 '1' $pink 'Training targets' "Direct: answer only.`rFiller: length-matched # + answer.`rState: intermediate states + answer."
Callout $s 40 210 '2a' $green 'Training input coverage' "Narrow or Broad inputs;`rR → C is held out."
Callout $s 40 292 '2b' $green 'Position encoding' "Learned absolute or segment-reset`r2D position embeddings."
Callout $s 40 374 '2c' $green 'Target density' "Dense: every state. Coarse:`rstep 2 in 3–4-step programs."
Callout $s 697 128 '3' $sky 'Frozen re-prompt' "Run C on gold predecessor, or`rreset each step to prior prediction."
Callout $s 697 210 '4a' $orange 'Inference intervention' "Edit the generated R-state prefix`rand re-decode."
Callout $s 697 292 '4b' $orange 'Masked State attention' "Separate model blocks final queries`rfrom trace keys in every layer."
Callout $s 697 374 '5' $purple 'Supplementary register task' "14 string / 22 register tokens.`rFresh decoder, own vocab and head;`rheld out: live MUL → ADD."
[void](MapText $s 'legend-forward' 40 449 67 14 'Forward path' 10)
$leg=$s.Shapes.AddLine(110,456,136,456); $leg.Name='legend-arrow'; $leg.Line.ForeColor.RGB=$ink; $leg.Line.EndArrowheadStyle=2
[void](MapText $s 'legend-residual' 40 468 85 14 'Residual bypass' 10)
Rule $s 129 475 155 475 $ink 1
function Node($s,$name,$x,$y,$w,$h,$fill=0xFFFFFF) {
    $q=$s.Shapes.AddShape(5,$x,$y,$w,$h); $q.Name=$name
    $q.Fill.ForeColor.RGB=$fill; $q.Line.ForeColor.RGB=$ink; $q.Line.Weight=1
    $q.Adjustments.Item(1)=0.025
    return $q
}
function Center($s,$name,$x,$y,$w,$h,$value,$size=12,$bold=$true) {
    [void](MapText $s $name $x $y $w $h $value $size $bold 2)
}
function Arrow($s,$name,$from,$fromSite,$to,$toSite) {
    $q=$s.Shapes.AddConnector(1,0,0,10,10); $q.Name=$name
    $q.Line.ForeColor.RGB=$ink; $q.Line.Weight=[single]1.2; $q.Line.EndArrowheadStyle=2; $q.Line.EndArrowheadLength=1; $q.Line.EndArrowheadWidth=2
    $q.ConnectorFormat.BeginConnect($from,$fromSite); $q.ConnectorFormat.EndConnect($to,$toSite)
    return $q
}
# Decoder stack: the two residual bypasses are editable paths, labelled in place.
$frame=Node $s 'decoder-frame' 291 165 365 225 0xF7F7F7
Center $s 'decoder-title' 302 167 154 18 'Decoder block ×4' 12 $true
Center $s 'pre-ln' 563 168 70 16 'pre-LN' 10 $false
$input=Node $s 'input' 316 100 315 20
[void](Badge $s 'loc-2a' 320 100 '2a' $green 19); [void](Badge $s 'loc-reprompt' 342 100 '3' $sky 19); [void](Badge $s 'loc-4a' 364 100 '4a' $orange 19)
Center $s 'input-label' 396 102 220 17 'Input token sequence' 12
$embed=Node $s 'embedding' 328 133 291 26
Center $s 'embedding-title' 335 133 277 15 'Token embedding + positional embedding' 11
Center $s 'embedding-detail' 335 147 277 12 '2D: token + segment + local offset' 10 $false
[void](Badge $s 'loc-2b' 629 136 '2b' $green 20)
$ln1=Node $s 'ln1' 371 187 205 19
Center $s 'ln1-text' 375 189 197 15 'LayerNorm' 12
$attn=Node $s 'attention' 371 219 205 30 $nodeBlue
Center $s 'attention-title' 375 220 197 15 'Causal self-attention' 12
Center $s 'attention-detail' 375 234 197 12 'Q, K, V  ·  4 heads' 10 $false
[void](Badge $s 'loc-4b' 586 224 '4b' $orange 20)
$plus1=Node $s 'add-attention' 465 262 17 17
$plus1.AutoShapeType=9; Center $s 'plus1-text' 465 262 17 17 '+' 14
$ln2=Node $s 'ln2' 371 292 205 19
Center $s 'ln2-text' 375 294 197 15 'LayerNorm' 12
$ffn=Node $s 'ffn' 371 324 205 30 $nodeBlue
Center $s 'ffn-title' 375 325 197 15 'Feed-forward network' 12
Center $s 'ffn-detail' 375 339 197 12 '128 → 512 → 128  ·  GELU' 10 $false
$plus2=Node $s 'add-ffn' 465 367 17 17
$plus2.AutoShapeType=9; Center $s 'plus2-text' 465 367 17 17 '+' 14
$final=Node $s 'final-ln' 371 399 205 19
Center $s 'final-ln-text' 375 401 197 15 'Final LayerNorm' 12
$head=Node $s 'vocab-head' 371 431 205 20
Center $s 'head-text' 375 433 197 15 'Linear vocabulary head' 12
[void](Badge $s 'loc-register' 586 431 '5' $purple 20)
$logits=Node $s 'logits' 371 464 205 20
Center $s 'logits-text' 375 466 197 15 'Next-token logits' 12
$loss=Node $s 'loss' 697 462 221 24
[void](Badge $s 'loc-training' 704 464 '1' $pink 18); [void](Badge $s 'loc-2c' 726 464 '2c' $green 18)
Center $s 'loss-title' 749 462 165 15 'Training targets / loss' 11
Center $s 'loss-detail' 749 475 165 11 'Logits + labels → cross-entropy' 9 $false
[void](Arrow $s 'input-embed' $input 3 $embed 1)
[void](Arrow $s 'embed-ln1' $embed 3 $ln1 1)
[void](Arrow $s 'ln1-attention' $ln1 3 $attn 1)
[void](Arrow $s 'attention-add' $attn 3 $plus1 1)
[void](Arrow $s 'add-ln2' $plus1 5 $ln2 1)
[void](Arrow $s 'ln2-ffn' $ln2 3 $ffn 1)
[void](Arrow $s 'ffn-add' $ffn 3 $plus2 1)
[void](Arrow $s 'add-final' $plus2 5 $final 1)
[void](Arrow $s 'final-head' $final 3 $head 1)
[void](Arrow $s 'head-logits' $head 3 $logits 1)
[void](Arrow $s 'logits-loss' $logits 4 $loss 2)
# Residual branches start on the forward path and meet the add-node centres.
$r=$s.Shapes.AddLine(339,184,473.5,184); $r.Name='residual-attention-top'; $r.Line.ForeColor.RGB=$ink
$r=$s.Shapes.AddLine(339,184,339,270.5); $r.Name='residual-attention-side'; $r.Line.ForeColor.RGB=$ink
$r=$s.Shapes.AddLine(339,270.5,465,270.5); $r.Name='residual-attention'; $r.Line.ForeColor.RGB=$ink; $r.Line.EndArrowheadStyle=2
$r=$s.Shapes.AddLine(473.5,285,610,285); $r.Name='residual-ffn-top'; $r.Line.ForeColor.RGB=$ink
$r=$s.Shapes.AddLine(610,285,610,375.5); $r.Name='residual-ffn-side'; $r.Line.ForeColor.RGB=$ink
$r=$s.Shapes.AddLine(610,375.5,482,375.5); $r.Name='residual-ffn'; $r.Line.ForeColor.RGB=$ink; $r.Line.EndArrowheadStyle=2
[void](MapText $s 'residual-label-1' 296 228 42 12 'residual' 9)
[void](MapText $s 'residual-label-2' 612 330 43 12 'residual' 9)
$s=Slide 'F0 string replication varies sharply by seed' '独立十个配对seed的原F0复现，固定更新，heldout加权最终答案EM。每一行的三个模型共享seed：State范围27.58至85.20%，State超过Direct和Filler共3/10 seed。配对点展示全部30个模型；均值和样本标准差不是置信区间。实验不能改写原三seed未过稳定性判据的结果。' 'Original F0 replication · 10 matched seeds · weighted held-out answer EM' 'https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/f0-ten-seed-replication-20261125/results.md'
[void](Badge $s 'result-position-f0' 45 138 '2b' $green)
[void](MapText $s 'result-position-f0-label' 71 138 794 24 'Original learned-absolute positions; each row is one paired seed.' 15 $true)
Text $s 260 168 70 20 '0%' 11 $grey
Text $s 520 168 70 20 '50%' 11 $grey
Text $s 780 168 70 20 '100%' 11 $grey
Rule $s 270 193 790 193 $grey 1
$rows = @(@(109972,49.94,46.69,47.01),@(138782,43.57,62.98,85.20),@(290379,43.14,59.99,40.44),@(356837,45.92,42.39,76.05),@(430356,35.66,54.65,47.32),@(515983,32.22,45.77,84.01),@(574653,43.55,47.02,42.14),@(646456,39.62,53.09,48.35),@(687998,50.63,41.96,44.91),@(985617,52.89,53.38,27.58))
for ($i=0; $i -lt 10; $i++) {
    $row=$rows[$i]
    $y=210+$i*20
    Text $s 45 ($y-8) 120 18 ([string]$row[0]) 12 $grey
    Rule $s (270+5.2*$row[1]) $y (270+5.2*$row[2]) $y $line 1
    Rule $s (270+5.2*$row[2]) $y (270+5.2*$row[3]) $y $line 1
    Dot $s (270+5.2*$row[1]) ($y-2) $ink 8
    Dot $s (270+5.2*$row[2]) ($y+2) $blue 8
    Dot $s (270+5.2*$row[3]) $y $rust 9
}
[void](Badge $s 'result-targets-f0' 45 425 '1' $pink)
[void](MapText $s 'result-targets-f0-label' 71 425 834 27 'Dark: Direct   Blue: Filler   Rust: State  ·  State range 27.58–85.20%; wins both in 3/10.' 14 $true)
$s=Slide 'Broad 2D State beats both controls on all 3 seeds' '字符串Broad 2D fresh heldout：每模型15552行，seed102、103、104配对。State分别96.04、100.00、99.90；Direct为25.36、49.08、47.55；Filler为20.98、38.01、14.54。所有三个State均超过两个对照；新输入不构成新训练seed。原F0独立十seed复现只有3/10同时胜过两对照。例子中真实目标：Direct只输出最终串，Filler使用十个#和分隔符，State输出R状态和分隔符；EOS省略。目标长度匹配不保证FLOPs或固定更新下Direct目标token相等。F0和2D使用不同seed队列与测试输入，不能将差异单独归因于位置编码。首个RC的C影响最终答案的子集占fresh面板权重39.31%，不是样本比例；State在该子集93.46–100%，Direct 9.22–22.45%，Filler 3.55–17.72%，均为三seed范围。' 'Fresh held-out strings · 15,552 rows/model · paired seeds 102–104' 'https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md'
[void](Badge $s 'result-position-2d' 45 137 '2b' $green)
[void](MapText $s 'result-position-2d-label' 71 137 814 28 '2D = separate within-state and state-index positions · held-out EM (%)' 15 $true)
Text $s 235 172 70 20 '0' 11 $grey
Text $s 500 172 70 20 '50' 11 $grey
Text $s 760 172 70 20 '100' 11 $grey
Rule $s 250 196 780 196 $grey 1
$vals = @(@(25.36,20.98,96.04), @(49.08,38.01,100), @(47.55,14.54,99.90))
for ($i=0; $i -lt 3; $i++) {
    $v = $vals[$i]
    $y = 225 + $i*38
    Text $s 45 ($y-9) 130 20 ("Seed "+(102+$i)) 14 $grey
    Rule $s (250+5.3*$v[1]) $y (250+5.3*$v[2]) $y $line 1
    Dot $s (250+5.3*$v[0]) ($y-4) $ink 9
    Dot $s (250+5.3*$v[1]) ($y+4) $blue 9
    Dot $s (250+5.3*$v[2]) $y $rust 10
}
[void](Badge $s 'result-targets-2d' 45 324 '1' $pink)
[void](MapText $s 'result-targets-2d-label' 71 325 834 22 'Dark: Direct     Blue: Filler     Rust: State' 13)
Text $s 45 354 860 28 'Deleting C from first RC changes answer: 39.31% of panel weight' 15 $ink $true
Text $s 45 385 860 30 'State 93.46–100% · Direct 9.22–22.45% · Filler 3.55–17.72%' 15 $ink
Text $s 45 432 870 35 'Same Broad training data; fresh inputs and different seed cohort. Encoding is not isolated.' 14 $grey
$s=Slide 'Coverage and sparse states show conditional effects' '共同纯RC模板：k=0、TC-only、Broad下State三个seed分别为0.044/0.073/0%、76.908/55.222/99.942%、96.190/100/99.848%。训练集也改变C频率和位置，不能分离覆盖因素。Coarse State和Coarse Filler在接缝切中组为62.36%与8.91%，未切中组37.22%与22.99%；每seed分别4608和10368例。两个组是不同模板，差异不是状态位置的随机因果效应。' 'String held-out · 3 paired seeds · weighted answer EM' 'https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/tables.md'
[void](Badge $s 'result-coverage' 45 137 '2a' $green)
$label=Box $s 71 138 384 26 'COVERAGE · STATE ONLY' 14 $blue 'Arial' $true; $label.Name='result-coverage-label'
[void](Badge $s 'result-density-sparse' 520 137 '2c' $green)
$label=Box $s 546 138 364 26 'SPARSE TARGETS' 14 $rust 'Arial' $true; $label.Name='result-density-sparse-label'
Text $s 45 170 430 30 'Coverage = which training contexts include C; each dot a seed' 14
Text $s 165 192 65 18 '0%' 11 $grey
Text $s 420 192 65 18 '100%' 11 $grey
$vals = @(@('k = 0',.044,.073,0), @('TC-only',76.908,55.222,99.942), @('Broad',96.190,100,99.848))
for ($i=0; $i -lt 3; $i++) {
    $row = $vals[$i]
    $y = 222 + $i*62
    Text $s 45 ($y-9) 120 22 $row[0] 15
    Rule $s 170 $y 445 $y $line 1
    for ($j=1; $j -le 3; $j++) {
        Dot $s (170+2.75*$row[$j]) ($y+($j-2)*4) $rust 9
    }
}
Text $s 520 172 380 45 'One state at step 2; matched filler' 15
Text $s 520 225 390 28 'Seam cut · State 62.36% / Filler 8.91%' 17 $ink $true
Text $s 520 270 390 25 '4,608 rows / model' 14 $grey
Text $s 520 325 390 28 'Uncut · State 37.22% / Filler 22.99%' 17 $ink $true
Text $s 520 370 390 25 '10,368 rows / model' 14 $grey
Text $s 45 440 870 30 'Training mixtures differ; seam groups use different templates. Neither contrast isolates a cause.' 14
$s=Slide 'Long answers stop after 16 characters' '同一批Broad 2D State冻结权重，seed 102、103、104；每个长度组每模型每任务192例，每种长度64例，C在每个长度组有96个活跃例。训练范围内长度14至16的新输入：R单步188、192、192；给定正确R的孤立C为191、192、192；自由RC为186、192、192；已见TC和RT范围188至192，分母均为192。长度17至19时这些完整EM全为0，原上下文给正确R前缀的RC也为0。所有长输入的终答均在16字符后终止；长RC上Direct和Filler每seed也均为0/192，即使给State正确R前缀也为0/192。自由RC轨迹包含两个16字符段及分隔符。事后前16字符诊断：长R中187、192、191例等于输入前16字符的反转，但都不等于完整正确反转的前16字符；正确R前驱下的C有184、192、192例与正确C答案前16字符一致。seed102的17字符例子：输入baabdaaaabbabdacc，正确R为ccadbabbaaaadbaab，生成cadbabbaaaadbaab，即前16字符的反转。该诊断不等于完整任务成功；预测没有在完整EM上得到支持。长输入相对位置17至19未见于非填充训练序列，最大总长度67低于模型支持的128。换输入是评估而非独立训练。' 'Frozen Broad 2D State · seeds 102–104 · exact match' 'https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json'
Text $s 45 137 860 24 'Broad 2D State · exact matches / 192 per seed; ranges across three models' 15 $ink $true
Text $s 45 177 200 24 'Input length' 15 $grey $true
Text $s 260 177 140 24 'R alone' 15 $grey $true
[void](Badge $s 'result-gold-predecessor' 390 176 '3' $sky)
$label=Box $s 415 177 160 24 'C on gold R' 15 $grey 'Arial' $true; $label.Name='result-gold-predecessor-label'
Text $s 600 177 135 24 'Free RC' 15 $grey $true
Text $s 750 177 155 24 'Seen TC / RT' 15 $grey $true
Rule $s 45 205 910 205 $line 1
Text $s 45 222 200 28 '14–16 · in range' 17 $ink $true
Text $s 260 222 140 28 '188–192' 17 $ink $true
Text $s 415 222 160 28 '191–192' 17 $ink $true
Text $s 600 222 135 28 '186–192' 17 $ink $true
Text $s 750 222 155 28 '188–192' 17 $ink $true
Text $s 45 260 200 28 '17–19 · longer' 17 $rust $true
Text $s 260 260 140 28 '0' 17 $rust $true
Text $s 415 260 160 28 '0' 17 $rust $true
Text $s 600 260 135 28 '0' 17 $rust $true
Text $s 750 260 155 28 '0' 17 $rust $true
Rule $s 45 306 910 306 $line 1
Text $s 45 322 860 24 'POST-HOC 16-CHARACTER DIAGNOSTIC · not full exact match' 14 $blue $true
Text $s 45 356 860 28 'R equals reverse(first 16 of input): 187 / 192 / 191 of 192' 16 $ink
Text $s 45 390 860 28 'C on gold R equals first 16 of correct C: 184 / 192 / 192 of 192' 16 $ink
Text $s 45 438 860 30 'On long RC, Direct and Filler also scored 0/192 per seed. State scored 0/192 even with the correct reversal.' 14 $grey
$s=Slide 'String state edits change continuations' '在首次RC的R输出处，对六个模型共同正确前缀的1067个案例进行单字符干预。State反事实跟随率98.27%，Masked为0.02%，均为三配对seed的加权均值。Masked最终答案query被屏蔽，不能读取中间段。跟随要求最终答案精确匹配改写状态后的执行器答案。插图仅为示意；不能推广为所有自然轨迹忠实。' 'String · 1,067 shared correct-prefix cases · 3 paired seeds' 'https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md'
[void](Badge $s 'result-state-edit' 45 145 '4a' $orange)
[void](MapText $s 'result-state-edit-label' 71 145 824 28 'Same one-character state edit · oracle final answer must change' 17 $true)
Text $s 45 200 460 30 'State sees edited prefix' 19 $ink $true
Text $s 45 240 450 42 '98.27% follows edit' 26 $rust $true
[void](Badge $s 'result-masked-attention' 45 316 '4b' $orange)
[void](MapText $s 'result-masked-attention-label' 71 315 434 30 'Masked final query cannot see it' 19 $true)
Text $s 45 355 450 42 '0.02% follows edit' 26 $blue $true
Art $s 'state-access.png' 560 175 330 230 'Illustration of one token sequence with its middle-state window visible or covered; conceptual only.'
Text $s 45 442 840 30 'Follow = exact agreement with the edited-state oracle answer.' 14 $grey
$s=Slide 'Register programs provide secondary validation' '六个新paired seeds 45至50每模型6144 heldout行，State分别89.40、93.34、89.50、85.07、80.32、98.32，均超过对应Direct和Filler；均值分别89.33、33.72、25.91%。Direct和Filler的seen均值72.66%、65.55%，拟合不充分，不能将收益全部归因组合泛化。另一个干预面板的程序初态[0,0,5]，第二步后[6,0,5]，最终R1=(R0+R2) mod7=4；改变R2到6使答案5，改变被覆盖的旧R1不改变答案。该干预来自另两份30k发现seed43和44的checkpoint，不属于六seed复制中的因果统计。' 'Register replication · 6 paired seeds · 6,144 held-out rows/model' 'https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md'
[void](Badge $s 'result-register' 45 140 '5' $purple)
[void](MapText $s 'result-register-label' 71 140 464 24 'Held-out live MUL → ADD · exact match' 15 $true)
Text $s 185 172 45 18 '0%' 11 $grey
Text $s 430 172 55 18 '100%' 11 $grey
$rows = @(@(45,24.95,28.06,89.40),@(46,37.78,31.49,93.34),@(47,41.60,27.78,89.50),@(48,36.57,27.46,85.07),@(49,35.95,21.06,80.32),@(50,25.46,19.63,98.32))
for ($i=0; $i -lt 6; $i++) {
    $row=$rows[$i]
    $y=210+$i*34
    Text $s 45 ($y-8) 50 20 ([string]$row[0]) 13 $grey
    Rule $s (190+2.5*$row[1]) $y (190+2.5*$row[2]) $y $line 1
    Rule $s (190+2.5*$row[2]) $y (190+2.5*$row[3]) $y $line 1
    Dot $s (190+2.5*$row[1]) ($y-2) $ink 8
    Dot $s (190+2.5*$row[2]) ($y+2) $blue 8
    Dot $s (190+2.5*$row[3]) $y $rust 9
}
[void](Badge $s 'result-register-targets' 45 404 '1' $pink)
$label=Box $s 71 405 454 24 'Dark: Direct   Blue: Filler   Rust: State' 13 $grey; $label.Name='result-register-targets-label'
Text $s 45 435 480 42 'State > both in 6/6. Means: State 89.33% · Direct 33.72% · Filler 25.91%' 14 $ink $true
Rule $s 535 145 535 445 $line 1
Text $s 570 145 325 25 'CONTROLLED EDIT · MOD 7' 14 $blue $true
Text $s 570 180 330 28 'After step 2: [6, 0, 5]' 19 $ink $true
Text $s 570 220 335 50 'Final R1 = (R0 + R2) mod 7 = 4' 16
Text $s 570 275 335 55 'R2 → 6 gives 5; R1 → 1 still gives 4.' 16 $rust $true
Art $s 'register-bank.png' 620 325 220 105 'Illustration of three registers containing six, zero and five; explanatory artwork, not evidence.'
Text $s 570 445 325 22 'Seen baselines were not fully fitted.' 13 $grey
$s=Slide 'A state after step 1 helps on this held-out panel' '新训练的三组配对seed 102、103、104共享4091条RC-free训练例及顺序，每模型6000次更新；一个状态加终答，状态分别监督在第1步或第2步。保长操作令状态长度相同，共享一个等长Filler。评估同一别名审计的heldout面板，每模型6912行，RC位于第1、2步。逐seed加权终答EM：step1为65.75、66.97、32.07%，step2为1.21、0.10、11.03%，共享Filler为13.61、16.44、3.66%；step1减step2为64.54、66.87、21.04个百分点。删去目标C会改变答案的2434行上，step1也在三个seed领先。每模型20736行seen评估中step2在seed102和104超过step1，因此效果依赖测试组合。此前接缝切中与未切中组使用不同模板，不能隔离位置；新实验在同一测试面板比较独立训练的监督策略，但step1学习首个基本操作，而step2在测试时必须写出已组合的RC，所以结果不能归因于单一推理机制，且只支持该面板与训练预算。' 'New matched triplets · weighted held-out final EM · 6,912 rows/model' 'https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json'
Text $s 45 140 860 30 'Same 4,091 training examples and order · 6,000 updates per model' 16 $ink $true
[void](Badge $s 'result-placement-targets' 45 178 '1' $pink)
[void](MapText $s 'result-placement-targets-label' 71 178 435 25 'Step 1, step 2 or shared length-matched Filler' 15)
[void](Badge $s 'result-placement-density' 520 178 '2c' $green)
[void](MapText $s 'result-placement-density-label' 546 178 364 25 'Density fixed at one intermediate segment' 15)
Rule $s 45 220 910 220 $line 1
Text $s 45 238 140 25 'SEED' 14 $grey $true
Text $s 210 238 190 25 'STEP 1' 14 $rust $true
Text $s 415 238 180 25 'STEP 2' 14 $blue $true
Text $s 610 238 215 25 'SHARED FILLER' 14 $grey $true
$placement = @(@('102','65.75%','1.21%','13.61%'), @('103','66.97%','0.10%','16.44%'), @('104','32.07%','11.03%','3.66%'))
for ($i=0; $i -lt 3; $i++) {
    $row=$placement[$i]
    $y=273+$i*42
    Text $s 45 $y 140 28 $row[0] 17 $ink $true
    Text $s 210 $y 190 28 $row[1] 18 $rust $true
    Text $s 415 $y 180 28 $row[2] 18 $blue $true
    Text $s 610 $y 215 28 $row[3] 18 $ink $true
}
Text $s 45 414 860 52 'Step 1 − step 2: +64.54, +66.87, +21.04 pp. Effect is specific to this panel and budget.' 15 $ink $true
$s=Slide 'References' '以下为本项目相关工作的完整标题和可点击来源；实验数值与可复核记录见各数据页链接及报告。' 'Full publication citations · click titles to open' ''
Link $s 45 132 870 42 'Weiss, Goldberg & Yahav (2021). Thinking Like Transformers. ICML / PMLR 139.' 15 'https://proceedings.mlr.press/v139/weiss21a.html'
Link $s 45 186 870 45 'Zhou et al. (2024). What Algorithms Can Transformers Learn? A Study in Length Generalization. ICLR.' 15 'https://proceedings.iclr.cc/paper_files/paper/2024/file/45ed1a72597594c097152ef9cc187762-Paper-Conference.pdf'
Link $s 45 245 870 38 'Nye et al. (2021). Show Your Work: Scratchpads for Intermediate Computation with Language Models.' 14 'https://arxiv.org/abs/2112.00114'
Link $s 45 295 870 38 "Pfau, Merrill & Bowman (2024). Let's Think Dot by Dot: Hidden Computation in Transformer Language Models." 14 'https://arxiv.org/abs/2404.15758'
Link $s 45 345 870 40 'Ramesh et al. (2024). Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks. ICML / PMLR 235.' 14 'https://proceedings.mlr.press/v235/ramesh24a.html'
Link $s 45 395 870 38 'Lanham et al. (2023). Measuring Faithfulness in Chain-of-Thought Reasoning.' 14 'https://arxiv.org/abs/2307.13702'
$s=Slide 'The 2D run fits its training batches sooner' '事后配对预算诊断：Broad State，seed 102，相同训练数据、顺序和batch 128；两次独立从头训练，2D具有额外位置参数。日志每500次更新记录一次小批次总训练损失；表中是首次记录低于阈值的更新次数，不是完整数据集损失，也不是墙钟速度。1000次更新时2D与absolute损失分别0.060和0.534；2000次时分别0.009和0.159。30k和60k留出终答加权EM为独立评估指标。只有一个配对seed，不能推广为普遍训练速度或将差异完全归因于位置编码。' 'Post hoc Broad State · seed 102 · saved training logs and held-out evaluation' 'https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/semantic-followup-20261117/README.md'
Text $s 45 137 860 25 'UPDATES TO FIRST LOGGED LOSS BELOW EACH THRESHOLD' 13 $rust $true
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
$s=Slide 'A readable state conditions the next token' '训练采用teacher forcing：每个目标token以前面的真实目标为条件；推理时使用模型已生成的前缀。在首次RC的R状态处，对六个模型共同正确的1067个前缀做单字符编辑；原始终答不必正确。随后贪心解码，跟随表示整条终答精确等于编辑后状态的执行器答案。State和独立训练的Masked模型分别为98.27%和0.02%，为seed 102–104的加权均值。Masked在每层屏蔽最终答案查询对中间轨迹的注意力；这一结果不证明所有自然轨迹都忠实。执行器示例中，两条答案均以bb开头，第三个字符从b变为a；示例并非模型预测，独立于下方的整串跟随测试。' 'Q3 · held-out strings · seeds 102–104 · weighted means' 'https://github.com/TianQijia/data8014-gp/blob/25f419674c8bdeeb890e5c15a7243db291abb882/results/core_three_questions/data/brief_findings.md'
Text $s 45 138 850 25 'AUTOREGRESSIVE DECODING' 13 $rust $true
Text $s 45 170 850 35 'p(next token | input, program, prefix so far)' 24 $ink $true
Text $s 45 216 410 50 'Training: gold prefix (teacher forcing)' 16 $blue $true
Text $s 495 216 410 50 'Inference: generated prefix' 16 $rust $true
Rule $s 45 255 915 255 $line 1
Text $s 45 270 850 28 'THE EXECUTOR APPLIES C TO THE SUPPLIED STATE' 13 $rust $true
Text $s 45 301 850 35 'Oracle example: R-state bbacddcc → C bbbcddcc' 17 $ink $true
Text $s 45 335 850 35 'Edit b→a:       baacddcc → C bbacddcc' 17 $blue $true
Text $s 45 369 870 28 'After the same answer prefix bb, the third token changes from b to a.' 15 $ink $true
Rule $s 45 402 915 402 $line 1
Text $s 45 411 870 25 'Exact match to the edited-state answer in 1,067 cases' 15 $grey $true
Text $s 45 440 870 30 'Readable state 98.27%      Masked access 0.02%' 16 $rust $true
$s=Slide 'Knowing when to stop helps on familiar programs' '冻结的Narrow interleaved State模型，seed 102、103、104；每个模型在相同样本上比较自然生成和程序长度oracle控制。每段恰好生成n个合法字符后，只有模型提出EOS或分隔符时，oracle才依据已知程序长度纠正边界；它不生成或替换字符。Seen每模型378例，RC held-out每模型243例，表为原设计权重的终答精确匹配，三个seed等权均值。逐seed seen自然到控制为24.78到99.81、17.49到96.18、24.29到97.81%；held-out为0.00到0.62、0.00到0.00、0.15到0.31%。控制对这些checkpoint的已见程序帮助很大，对未见RC组合帮助很小；这是额外oracle控制，并非原模型自然分数。' 'Frozen Narrow interleaved State · weighted final-answer EM · seeds 102–104' 'https://github.com/TianQijia/data8014-gp/blob/7c851341155e4a0e50ac09d3736cdd16492f5ab5/results/mechanistic_study/data/narrow_stop_diagnostic.md'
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
Text $s 45 377 860 28 'Weighted final-answer EM · equal-seed means · same weights and examples' 15 $grey
Rule $s 45 411 910 411 $line 1
Text $s 45 426 860 42 'On unseen reversal followed by substitution, the same rule adds less than one percentage point.' 17 $ink $true
$s=Slide 'Models can follow edits and still fail on a new order' '历史Narrow State基线与DoAugment比较，配对seed 102–104，完整三seed队列。DoAugment对每个合格多步训练样本以25%的概率随机替换中间状态，并由执行器重标后续状态和答案；保留原程序顺序及训练覆盖范围。Narrow训练中，替换后的状态可以被反转或旋转，但不会接在字符替换操作之前。Seen编辑状态跟随为编辑后最终答案的精确匹配，按面板抽样权重计算，每seed有756个合格例；自然生成的未见RC终答EM每seed有15552例。三个seed等权均值分别为72.15%到100.00%，以及0.08%到0.10%。熟悉程序中恢复编辑状态与未见操作顺序上的失败可以同时存在。' 'Narrow State · paired seeds 102–104 · weighted outcomes, mean across seeds' 'https://github.com/TianQijia/data8014-gp/blob/7c851341155e4a0e50ac09d3736cdd16492f5ab5/results/mechanistic_study/data/narrow_tables.md'
Text $s 45 137 860 58 'Some training states are replaced. The remaining targets are recomputed from each replacement.' 18 $ink
Text $s 45 209 330 30 'Outcome' 15 $grey $true
Text $s 470 209 180 30 'Baseline' 15 $grey $true
Text $s 700 209 190 30 'DoAugment' 15 $rust $true
Rule $s 45 244 910 244 $line 1
Text $s 45 260 390 60 "Follows the edit on familiar programs`n756 eligible / seed" 17 $ink $true
Text $s 470 267 180 40 '72.15%' 22 $blue $true
Text $s 700 267 190 40 '100.00%' 22 $rust $true
Text $s 45 337 390 60 "Solves unseen RC without help`n15,552 / seed" 17 $ink $true
Text $s 470 344 180 40 '0.08%' 22 $blue $true
Text $s 700 344 190 40 '0.10%' 22 $rust $true
Rule $s 45 405 910 405 $line 1
Text $s 45 421 865 48 'In Narrow training, an edited state can be reversed or rotated, but never precedes substitution.' 17 $ink $true
# Group ranges use actual slide indices; both the number and label link to the first slide.
$contents=$pres.Slides.Item(2)
$groups=@(
    @{First=3; Last=5; Label='Background and setup'},
    @{First=6; Last=9; Label='String generalization'},
    @{First=10; Last=12; Label='State use and register programs'},
    @{First=13; Last=13; Label='References'},
    @{First=14; Last=17; Label='Q&A backup'}
)
for ($index=0; $index -lt $groups.Count; $index++) {
    $group=$groups[$index]
    $target=$pres.Slides.Item($group.First)
    $end=$pres.Slides.Item($group.Last)
    $page=if ($target.SlideIndex -eq $end.SlideIndex) { '{0:D2}' -f $target.SlideIndex } else { '{0:D2}–{1:D2}' -f $target.SlideIndex,$end.SlideIndex }
    $y=150+$index*62
    $number=Box $contents 55 $y 100 30 $page 20 $rust 'Arial' $true
    $number.Name=('contents-page-{0:D2}' -f $target.SlideIndex)
    $entry=Box $contents 170 $y 700 30 $group.Label 20 $ink 'Arial'
    $entry.Name=('contents-title-{0:D2}' -f $target.SlideIndex)
    $entry.TextFrame.AutoSize=0; $entry.TextFrame.WordWrap=0
    if ($entry.TextFrame.TextRange.BoundWidth -gt $entry.Width -or $entry.TextFrame.TextRange.BoundHeight -gt $entry.Height) { throw "Contents entry for slide $($target.SlideIndex) does not fit" }
    foreach ($link in @($number,$entry)) {
        $link.ActionSettings(1).Action=7
        $link.ActionSettings(1).Hyperlink.SubAddress=('{0},{1},{2}' -f $target.SlideID,$target.SlideIndex,$target.Name)
    }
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
