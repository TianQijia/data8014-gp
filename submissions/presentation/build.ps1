$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $root 'topic-46b.pptx'
$app = New-Object -ComObject PowerPoint.Application
$app.Visible = -1
$candidate = Join-Path $root ('candidate-' + [guid]::NewGuid().ToString() + '.pptx')
$pres = $app.Presentations.Add()
$pres.PageSetup.SlideWidth = 960; $pres.PageSetup.SlideHeight = 540
$paper=0xF2FAFF; $ink=0x2B1710; $rust=0x2D52E0; $blue=0x825A46; $grey=0x706C69
function Box($s,$x,$y,$w,$h,$text,$size,$color,$font='Arial',$bold=$false) {
 $sh=$s.Shapes.AddTextbox(1,$x,$y,$w,$h); $sh.TextFrame.MarginLeft=0; $sh.TextFrame.MarginRight=0; $sh.TextFrame.MarginTop=0; $sh.TextFrame.MarginBottom=0
 $tr=$sh.TextFrame.TextRange; $tr.Text=$text; $tr.Font.Name=$font; $tr.Font.Size=$size; $tr.Font.Color.RGB=$color; $tr.Font.Bold=if($bold){-1}else{0}; return $sh
}
function Rect($s,$x,$y,$w,$h,$color) { $sh=$s.Shapes.AddShape(1,$x,$y,$w,$h); $sh.Fill.ForeColor.RGB=$color; $sh.Line.Visible=0; return $sh }
function Line($s,$x1,$y1,$x2,$y2,$color,$weight=1) { $z=$s.Shapes.AddLine($x1,$y1,$x2,$y2); $z.Line.ForeColor.RGB=$color; $z.Line.Weight=$weight }
function Dot($s,$x,$y,$color,$d=8) { $z=$s.Shapes.AddShape(9,($x-$d/2),($y-$d/2),$d,$d); $z.Fill.ForeColor.RGB=$color; $z.Line.Visible=0 }
function Base($title,$tag,$citation,$notes) {
 $s=$pres.Slides.Add($pres.Slides.Count+1,12); $s.FollowMasterBackground=0; $s.Background.Fill.ForeColor.RGB=$paper
 [void](Box $s 42 23 800 22 $tag 11 $rust 'Arial' $true)
 [void](Box $s 42 52 875 74 $title 31 $ink 'Georgia' $true)
 [void](Rect $s 42 481 876 1 $ink)
 $foot=Box $s 42 490 815 30 $citation 9 $grey
 $paths=@('', '', 'docs/register-programs.md', 'submissions/figures/f0-ten-seed-replication-20261125/results.md', 'submissions/figures/paired-2d-conditions-20261110/results.md', 'results/core_three_questions/data/brief_findings.md', 'results/core_three_questions/data/brief_findings.md', 'results/core_three_questions/data/brief_findings.md', 'submissions/experiments/results/local/semantic-followup-20261117/README.md', 'results/core_three_questions/data/brief_findings.md', 'submissions/figures/register-six-seed-replication-20261114/results.md', 'submissions/figures/paired-2d-conditions-20261110/results.md', 'results/core_three_questions/data/brief_findings.md', 'results/mechanistic_study/data/diag3b_tables.md', 'results/mechanistic_study/data/diag3b_tables.md', 'results/core_three_questions/data/tables.md')
 $path=$paths[$pres.Slides.Count-1]; if ($path) { $url='https://github.com/TianQijia/data8014-gp/blob/main/'+$path; $foot.ActionSettings(1).Hyperlink.Address=$url; $notes += "`r`nSource: $url" }
 [void](Box $s 888 490 30 20 ('{0:D2}' -f $pres.Slides.Count) 10 $grey)
 $s.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text=$notes
 return $s
}
function Label($s,$x,$y,$text,$size=18,$color=$ink,$bold=$false) { [void](Box $s $x $y 830 55 $text $size $color 'Arial' $bold) }
function Bar($s,$x,$y,$value,$label,$color) { [void](Box $s 54 $y 145 24 $label 15 $ink); [void](Rect $s $x ($y+2) ($value*5.2) 17 $color); [void](Box $s ($x+$value*5.2+9) ($y-2) 95 25 (('{0:N2}' -f $value)+'%') 15 $ink 'Arial' $true) }
$s=Base 'When do intermediate execution steps improve compositional generalization?' 'DATA8014  /  TOPIC 4.6b' 'Group 22 · MedAI2 · Xinfeng Zhang and Qijia Tian' '课程问题：中间执行步骤是否改善未见组合？我们比较不同监督方式，并检验失败和状态使用。示例来源：https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md'
[void](Box $s 42 190 750 75 'A controlled study of strings and register programs' 25 $blue 'Arial')
[void](Box $s 42 274 850 40 'bdcdaabdca   → R   acdbaadcdb   → C   acdbbadcdb' 20 $rust 'Consolas' $true)
[void](Rect $s 42 327 150 4 $rust)
[void](Box $s 42 349 800 35 'Evidence, failure modes, and causal tests of state use' 19 $ink)
[void](Box $s 42 408 800 30 'Xinfeng Zhang  ·  Qijia Tian' 17 $blue)
$s=Base 'Three questions, one experimental design' 'RESEARCH QUESTIONS' 'Source: ProjectGuidelines.pdf §4.6b.' '课程原文提出三问：什么条件下监督有帮助？能否区分单步错误与组合错误？什么证据支持模型使用状态而非生成看似合理的轨迹？随后以对照实验、匹配操作和状态替换分别回答。'
Label $s 55 150 'INPUT + PROGRAM' 14 $rust $true
Label $s 55 184 'bdcdaabdca  +  R → C' 19
Line $s 300 205 335 205 $ink 2
Label $s 355 150 'THREE TRAINING TARGETS' 14 $rust $true
Label $s 355 184 'Direct   /   Filler   /   State' 19
Line $s 635 205 670 205 $ink 2
Label $s 690 150 'HELD-OUT ANSWER' 14 $rust $true
Label $s 690 184 'acdbbadcdb' 19
Line $s 55 270 900 270 $grey 1
Label $s 55 300 '01  Compare accuracy' 19 $ink $true
Label $s 350 300 '02  Reset context' 19 $ink $true
Label $s 650 300 '03  Edit state' 19 $ink $true
Label $s 55 350 'When does State help?' 15
Label $s 350 350 'Where does execution fail?' 15
Label $s 650 350 'Does continuation use it?' 15
$s=Base 'The control is not merely a shorter answer' 'DESIGN  /  TWO EXECUTABLE TASKS' 'Sources: docs/register-programs.md; results/core_three_questions/data/examples.md' '字符串任务使用 reverse、rotate 与条件替换，在熟悉长度上保留未见 RC 组合；寄存器任务为模7的三寄存器程序，保留乘法到加法依赖。State 与 Filler 目标长度匹配，但不保证计算量或学习难度完全一致。字符串示例来源：https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md'
Label $s 55 150 'STRING' 14 $rust $true; Label $s 55 180 'bdcdaabdca → acdbaadcdb' 18
Label $s 55 210 'R: reverse; then C → acdbbadcdb' 16
Label $s 55 280 'REGISTER' 14 $rust $true; Label $s 55 310 'multiply → add dependency' 22
[void](Rect $s 535 160 3 230 $rust)
Label $s 565 160 'DIRECT    answer only' 20
Label $s 565 230 'FILLER     placeholders + answer' 20
Label $s 565 300 'STATE       execution states + answer' 20
$s=Base 'F0 replication: the average hides seed variation' 'Q1  /  WEIGHTED HELD-OUT ANSWER EM' 'Source: submissions/figures/f0-ten-seed-replication-20261125/results.md' '十个独立新配对 seed，原 F0 设定，30k 更新。State 平均54.30%，但单个 seed 范围27.58–85.20%；State 对 Direct 的差为负的 seed 有五个，对 Filler 为负的 seed 有五个。均值和样本标准差描述 seed 变异，不是置信区间。固定更新次数也不等于目标 token 相等。原三 seed 预设稳定性判据未通过，不能用这十个 seed 改写原结果。'
Label $s 52 135 'Ten paired seeds · each row is one matched triplet' 16 $ink $true
Label $s 55 170 'SEED' 11 $grey $true; Label $s 310 170 '0%' 11 $grey; Label $s 560 170 '50%' 11 $grey; Label $s 812 170 '100%' 11 $grey
Line $s 320 197 840 197 $grey 1
$rows=@(@(109972,49.94,46.69,47.01),@(138782,43.57,62.98,85.20),@(290379,43.14,59.99,40.44),@(356837,45.92,42.39,76.05),@(430356,35.66,54.65,47.32),@(515983,32.22,45.77,84.01),@(574653,43.55,47.02,42.14),@(646456,39.62,53.09,48.35),@(687998,50.63,41.96,44.91),@(985617,52.89,53.38,27.58))
for($i=0;$i -lt 10;$i++){ $r=$rows[$i]; $y=210+$i*19; [void](Box $s 55 ($y-7) 100 15 ([string]$r[0]) 10 $grey); Line $s (320+5.2*$r[1]) $y (320+5.2*$r[2]) $y $grey 1; Line $s (320+5.2*$r[2]) $y (320+5.2*$r[3]) $y $grey 1; Dot $s (320+5.2*$r[1]) $y $blue 7; Dot $s (320+5.2*$r[2]) $y $grey 7; Dot $s (320+5.2*$r[3]) $y $rust 8 }
Dot $s 55 433 $blue 8; Label $s 66 424 'Direct' 12; Dot $s 155 433 $grey 8; Label $s 166 424 'Filler' 12; Dot $s 250 433 $rust 8; Label $s 261 424 'State' 12
[void](Box $s 545 421 350 34 'State beats both in 3 of 10 seeds' 17 $rust 'Arial' $true)
$s=Base 'In 2D studies, State can outperform both controls' 'Q1  /  HELD-OUT EXACT MATCH' 'Sources: paired-2d-conditions-20261110/results.md; register-six-seed-replication-20261114/results.md' '字符串 fresh 面板沿用同类未见函数，不是新的训练 seed；三配对 seed 的 State、Direct、Filler 均值分别约98.65%、40.66%、24.51%。寄存器新六 seed 均值89.33%、33.72%、25.91%，每个 seed State 均领先。寄存器 seen 基线尚未充分拟合，因此收益不能纯粹归因于组合泛化。寄存器复现来源：https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md'
Label $s 55 140 'Same scale · held-out exact match (%)' 16 $ink $true
Label $s 55 175 'STRING · 3 SEEDS' 14 $rust $true; Label $s 515 175 'REGISTER · 6 SEEDS' 14 $blue $true
Line $s 190 208 435 208 $grey 1; Line $s 650 208 895 208 $grey 1
$vals=@(@('Direct',40.66,33.72),@('Filler',24.51,25.91),@('State',98.65,89.33))
for($i=0;$i -lt 3;$i++){ $r=$vals[$i]; $y=230+$i*65; [void](Box $s 55 $y 120 24 $r[0] 16 $ink); [void](Box $s 515 $y 120 24 $r[0] 16 $ink); $c=if($i -eq 2){$rust}else{$blue}; [void](Rect $s 190 ($y+2) ($r[1]*2.45) 14 $c); [void](Rect $s 650 ($y+2) ($r[2]*2.45) 14 $c); [void](Box $s (195+$r[1]*2.45) ($y-3) 60 24 (('{0:N1}' -f $r[1])+'%') 12 $ink); [void](Box $s (655+$r[2]*2.45) ($y-3) 60 24 (('{0:N1}' -f $r[2])+'%') 12 $ink) }
Label $s 55 437 'Register controls also have incomplete seen accuracy; gains are not purely compositional.' 14
$s=Base 'Training mixtures coincide with different outcomes' 'Q1  /  CONDITIONS' 'Source: results/core_three_questions/data/brief_findings.md; results/mechanistic_study/README.md' '共同纯 RC 模板上，State 的 k=0、TC-only、CC-only、Broad 分别为0.04±0.04、77.36±22.36、49.30±44.13、98.68±2.16%。同时训练中 C 的数量和位置分布也改变；这是 State 条件间比较，并不能单独识别覆盖的因果作用，也没有证明何时 State 相对 Direct/Filler 有优势。'
Label $s 55 140 'Common pure-RC templates · each dot is a trained seed' 16 $ink $true
Label $s 230 177 '0%' 12 $grey; Label $s 490 177 '50%' 12 $grey; Label $s 740 177 '100%' 12 $grey
$vals=@(@('k = 0',0.044,0.073,0.000),@('TC-only',76.908,55.222,99.942),@('CC-only',8.883,42.639,96.379),@('Broad',96.190,100.000,99.848))
for($i=0;$i -lt 4;$i++){ $r=$vals[$i]; $y=230+$i*49; [void](Box $s 55 ($y-10) 130 24 $r[0] 17 $ink); Line $s 240 $y 760 $y $grey 1; for($j=1;$j -le 3;$j++){ Dot $s (240+5.2*$r[$j]) ($y+($j-2)*4) $rust 9 } }
Label $s 55 437 'Mixtures also change C frequency and position; this is not an isolated coverage effect.' 14
$s=Base 'A familiar operation can fail inside a program' 'Q2  /  INDIVIDUAL VS COMPOSITION' 'Source: results/core_three_questions/data/brief_findings.md and tables.md' 'Narrow State 三 seed，held-out 每 seed 15,552 行。自然最终 EM 为0.08±0.11%，但给定黄金前驱的目标 C 单步99.63±0.62%，完整程序外部重置97.60±2.19%。这些目标和提示不同，不能把差距视为单一机制的因果估计；结果支持存在上下文或组合相关的失败。'
Label $s 55 144 'Narrow State · same held-out task family' 16 $ink $true
Label $s 55 195 'FULL PROGRAM' 14 $rust $true; Label $s 55 230 'input → R → C → answer' 21
Line $s 470 245 570 245 $rust 2; Label $s 620 220 '0.08%' 33 $rust $true; Label $s 620 263 'natural final EM' 15
Line $s 55 305 900 305 $grey 1
Label $s 55 330 'ORACLE PREDECESSOR' 14 $blue $true; Label $s 55 365 'given R output → C only' 21
Line $s 470 380 570 380 $blue 2; Label $s 620 355 '99.63%' 33 $blue $true; Label $s 620 398 'isolated C accuracy' 15
[void](Box $s 55 444 820 25 'External resets: 97.60% final EM. Prompts and targets differ.' 14 $ink)
$s=Base 'Counterfactual edits test whether state matters' 'Q3  /  CONTROLLED INTERVENTION' 'Source: results/core_three_questions/data/brief_findings.md and tables.md' '在首次 RC 的 R 输出处，对六个模型共同正确前缀的1067个案例进行干预。State 一字符和整串替换的反事实跟随率分别98.27±2.24%、96.56±1.77%；Masked 分别0.02±0.04%、0%。Masked 在每层对最终答案查询屏蔽中间段，包含边界位置；State 则可访问。其余参数、目标与数据顺序保持一致。这些是共同 eligible 面板上的受控续写，并不说明所有自然轨迹忠实，也不能量化状态使用对总训练收益的贡献。'
Label $s 55 140 'Shared eligible panel · 1,067 cases · 3 paired seeds' 16 $ink $true
Label $s 55 185 'INPUT + R' 14 $grey $true; Label $s 300 185 'EDIT ONE CHARACTER' 14 $rust $true; Label $s 620 185 'CONTINUE WITH C' 14 $grey $true
Label $s 55 225 'correct prefix' 18; Line $s 210 238 280 238 $ink 2
Label $s 300 225 'state → altered state' 18 $rust $true; Line $s 530 238 600 238 $ink 2
Label $s 620 225 'oracle predicts change' 18
Line $s 55 300 900 300 $grey 1
Label $s 55 340 'STATE MODEL' 14 $rust $true; Label $s 55 372 '98.27% follows edit' 25 $rust $true
Label $s 495 340 'MASKED MODEL' 14 $blue $true; Label $s 495 372 '0.02% follows edit' 25 $blue $true
Label $s 55 435 'Masked: final-answer queries cannot attend to intermediate segments.' 14
$s=Base 'A second task supports controlled state use' 'Q3  /  REGISTER INTERVENTION' 'Source: submissions/experiments/results/local/semantic-followup-20261117/README.md' '模7寄存器案例中原状态[6,0,5]的答案为4；相关编辑[6,0,6]预测答案5，无关编辑[6,1,5]答案仍为4。2D seed43和44在30k时各144个 held-out 案例同时通过两种编辑和完整反事实后缀。另一个 seed 的历史依赖结果提示更早前缀也可能重要。'
Label $s 55 160 'Original' 16 $grey $true; Label $s 55 200 '[6, 0, 5]   →   4' 28
Label $s 55 265 'Relevant edit' 16 $rust $true; [void](Box $s 55 305 92 35 '[6, 0,' 28 $ink); [void](Box $s 147 305 24 35 '6' 28 $rust 'Arial' $true); [void](Box $s 171 305 100 35 ']  →  5' 28 $ink)
Label $s 515 265 'Irrelevant edit' 16 $blue $true; [void](Box $s 515 305 48 35 '[6,' 28 $ink); [void](Box $s 563 305 24 35 '1' 28 $blue 'Arial' $true); [void](Box $s 587 305 150 35 ', 5]  →  4' 28 $ink)
Label $s 55 390 'Remaining: R1 ← R0 − R2; R1 ← R0 + R2; query R1 (mod 7)' 15
Label $s 55 430 'Two 30k checkpoints: 144 / 144 held-out cases each.' 15
$s=Base 'Execution traces help in some settings—not all' 'TAKEAWAYS' 'Sources: F0 replication; core_three_questions; register replication and semantic follow-up.' '总结：第一，F0 多 seed 不稳定；受控2D和寄存器中 State 优势明显，但受协议限制。第二，黄金前驱和重置对比揭示上下文敏感失败。第三，反事实编辑显示受控条件下状态会影响后续输出。尚未测量这些因果效应解释了多少总体训练收益。组员需确认实际贡献及 AI 使用说明。'
Label $s 55 150 '01  WHEN?' 14 $rust $true; Label $s 55 183 'Gains depend on training conditions.' 20 $ink $true
Label $s 55 219 'F0 varies by seed; later 2D and register studies show gains.' 15
Line $s 55 265 900 265 $grey 1
Label $s 55 280 '02  WHY FAIL?' 14 $blue $true; Label $s 55 313 'An isolated step can succeed while a full program fails.' 20 $ink $true
Line $s 55 355 900 355 $grey 1
Label $s 55 370 '03  IS STATE USED?' 14 $rust $true; Label $s 55 403 'Controlled edits change continuations as the executor predicts.' 20 $ink $true
Label $s 55 449 'Open: how much of the total training gain does state use explain?' 14 $grey

$s=Base 'Each new register seed favors State' 'BACKUP  /  SIX PAIRED REPLICATIONS' 'Source: register-six-seed-replication-20261114/results.md' '六个新配对 seed，18个模型。每个 seed State 都高于两种对照。每模型 held-out 6144 行，逐行 EM；结果的 seen 基线拟合不足，不能把全部增益归因于组合泛化。'
Label $s 55 140 'Each row connects three matched models · held-out raw EM' 16 $ink $true
Label $s 55 176 'SEED' 11 $grey $true; Label $s 230 176 '0%' 11 $grey; Label $s 490 176 '50%' 11 $grey; Label $s 745 176 '100%' 11 $grey
$rows=@(@(45,24.95,28.06,89.40),@(46,37.78,31.49,93.34),@(47,41.60,27.78,89.50),@(48,36.57,27.46,85.07),@(49,35.95,21.06,80.32),@(50,25.46,19.63,98.32))
for($i=0;$i -lt 6;$i++){ $r=$rows[$i]; $y=222+$i*36; [void](Box $s 55 ($y-9) 80 18 ([string]$r[0]) 14 $ink); Line $s (240+5.2*$r[1]) $y (240+5.2*$r[2]) $y $grey 1; Line $s (240+5.2*$r[2]) $y (240+5.2*$r[3]) $y $grey 1; Dot $s (240+5.2*$r[1]) $y $blue 9; Dot $s (240+5.2*$r[2]) $y $grey 9; Dot $s (240+5.2*$r[3]) $y $rust 10 }
Label $s 55 445 'Blue: Direct    Gray: Filler    Rust: State  ·  6,144 cases per model' 14
$s=Base 'Fresh strings reproduce the same ordering' 'BACKUP  /  ORIGINAL VS FRESH INPUTS' 'Source: paired-2d-conditions-20261110/results.md' '原始与 fresh 是同一组模型的不同输入面板，不是新的训练 seed。各列按相同顺序 Direct、Filler、State。fresh 数据没有引入新函数种类。'
Label $s 55 140 'Each triplet: Direct / Filler / State, weighted held-out EM (%)' 16 $ink $true
Label $s 55 195 'SEED' 14 $grey $true; Label $s 235 195 'ORIGINAL INPUTS' 14 $blue $true; Label $s 585 195 'FRESH INPUTS' 14 $rust $true
$rows=@(@('102','25.81 / 21.23 / 96.34','25.36 / 20.98 / 96.04'),@('103','49.44 / 38.18 / 99.99','49.08 / 38.01 / 100.00'),@('104','47.90 / 14.73 / 99.82','47.55 / 14.54 / 99.90'))
for($i=0;$i -lt 3;$i++){ $r=$rows[$i]; $y=250+$i*65; Label $s 55 $y $r[0] 19 $ink $true; Label $s 235 $y $r[1] 19; Label $s 585 $y $r[2] 19; Line $s 55 ($y+38) 900 ($y+38) $grey 1 }
Label $s 55 445 'New inputs evaluate existing models; they are not new training seeds.' 14
$s=Base 'Correct-looking traces do not ensure a correct answer' 'BACKUP  /  MASKED VS STATE' 'Source: results/core_three_questions/data/brief_findings.md' '相同 held-out 面板，Masked 中间轨迹37.66±2.95%，最终11.05±6.18%；State 最终98.72±2.06%。六模型共同正确前缀1067例中，单字符和整串反事实跟随率分别为 State 98.27和96.56%，Masked 0.02和0%。这些均为三 seed 均值，不能视为独立测试集或独立训练 seed。'
Label $s 55 145 'NATURAL OUTPUT  ·  weighted held-out mean' 14 $rust $true
Label $s 55 183 'Masked intermediate  37.66%' 18; Label $s 360 183 'Masked final  11.05%' 18; Label $s 660 183 'State final  98.72%' 18
Line $s 55 245 900 245 $grey 1
Label $s 55 280 'COUNTERFACTUAL FOLLOW  ·  shared eligible cases' 14 $blue $true
Label $s 55 320 'One-character edit' 17; Label $s 55 355 'State 98.27%   /   Masked 0.02%' 22 $ink $true
Label $s 500 320 'Whole-state replacement' 17; Label $s 500 355 'State 96.56%   /   Masked 0.00%' 22 $ink $true
Label $s 55 435 '1,067 cases, 1,055 input clusters; interventions are not new model seeds.' 14
$s=Base 'Dose outcomes vary substantially between seeds' 'BACKUP  /  12 CORRECTED MIXTURES' 'Source: results/mechanistic_study/data/diag3b_tables.md' '横轴为12个实际 late-C 训练比例；每组3点对应原始 seed 102、103、104，共36个不同 checkpoint。主汇总另加15个模型，共51个 checkpoint；不是51个独立数据集。seen状态替换只测后续R/T，不测 held-out C；关联为探索性，并非因果或交叉验证预测。'
Label $s 55 140 'Held-out EM by dose · seeds 102, 103, 104' 16 $ink $true
Label $s 55 180 '100%' 11 $grey; Label $s 55 290 '50%' 11 $grey; Label $s 55 400 '0%' 11 $grey
Line $s 100 190 885 190 $grey 1; Line $s 100 300 885 300 $grey 1; Line $s 100 410 885 410 $grey 1
$doses=@('0','.5','1','2','5','10','16.6','20','25','33.3','40','50')
$vals=@(@(.20,.05,0),@(54.83,.31,68.71),@(68.90,56,96.15),@(88.99,36.82,11.71),@(99.72,91.35,99.95),@(99.94,62.64,99.98),@(99.95,62.15,99.91),@(95.78,56.13,99.92),@(99.96,66.16,97.45),@(94.46,74.06,99.63),@(94.81,99.95,3.26),@(91.77,98.59,96.53))
for($i=0;$i -lt 12;$i++){ $x=120+$i*66; [void](Box $s ($x-14) 420 45 20 $doses[$i] 10 $grey); for($j=0;$j -lt 3;$j++){ Dot $s ($x+($j-1)*5) (410-2.2*$vals[$i][$j]) $rust 7 } }
Label $s 55 455 'Actual late-C %  ·  36 checkpoints / 3 seed IDs  ·  51-checkpoint analysis adds 15 models' 13


$s=Base 'The checkpoint association is weak and exploratory' 'BACKUP  /  51 VS 36 CHECKPOINTS' 'Source: results/mechanistic_study/data/diag3b_tables.md' '跨 checkpoint：常见支持面板上，seen 条件的干预跟随率与 held-out weighted EM 的 Pearson r 为51个模型0.2166，原三个 seed 在12剂量的36个 checkpoint 为0.2734；Spearman 分别0.1427和0.1467。36个 checkpoint 只有3个 seed 身份，非36个独立数据集。seen 干预测试R/T续写而不是 held-out C；这是探索性关联，并非因果证据或交叉验证预测。'
Label $s 55 150 'Seen intervention follow vs held-out answer EM' 18 $ink $true
Label $s 55 205 'CHECKPOINT SET' 14 $grey $true; Label $s 430 205 'PEARSON r' 14 $grey $true; Label $s 680 205 'SPEARMAN ρ' 14 $grey $true
Label $s 55 260 'All corrected-mixture models  ·  51' 18; Label $s 430 260 '0.217' 26 $rust $true; Label $s 680 260 '0.143' 26 $blue $true
Line $s 55 315 900 315 $grey 1
Label $s 55 345 'Original seed IDs × 12 doses  ·  36' 18; Label $s 430 345 '0.273' 26 $rust $true; Label $s 680 345 '0.147' 26 $blue $true
Label $s 55 430 'Same-support exploratory association; 36 checkpoints share three seed identities.' 14


$s=Base 'Partial states help differently across program seams' 'BACKUP  /  PARTIAL SUPERVISION' 'Source: results/core_three_questions/data/tables.md' 'Coarse State 只在部分步骤给出状态；Coarse Filler 在对应位置给等长占位符。各三模型配对 seed 102–104。切中首个RC接缝的模板中 Coarse State 平均62.36%，Coarse Filler 8.91%，每模型4608行；未切中的模板中分别为37.22%与22.99%，每模型10368行。两组是不同模板，不可把组间差异解释为在同一模板随机改变监督位置的因果效应；固定更新也不保证 Direct 的目标token预算相同。完整 State、Direct 与等长 Filler 对照在前述页显示。后续受控干预包括可达且无关的寄存器编辑及一致 donor；状态使用证据不能视为总收益的因果分解。'
Label $s 55 145 'Three paired seeds · weighted held-out answer EM' 16 $ink $true
Label $s 55 190 'STATE BOUNDARY' 13 $grey $true; Label $s 325 190 'COARSE FILLER' 13 $blue $true; Label $s 620 190 'COARSE STATE' 13 $rust $true
Label $s 55 245 'Cuts R → C seam' 18 $ink $true; Label $s 55 276 '4,608 cases / model' 13 $grey
Label $s 325 245 '8.91%' 28 $blue $true; Label $s 620 245 '62.36%' 28 $rust $true
Line $s 55 320 900 320 $grey 1
Label $s 55 350 'Leaves seam uncut' 18 $ink $true; Label $s 55 381 '10,368 cases / model' 13 $grey
Label $s 325 350 '22.99%' 28 $blue $true; Label $s 620 350 '37.22%' 28 $rust $true
Label $s 55 435 'Different templates: the seam comparison is descriptive, not causal.' 14

foreach($idx in @(1,10)) { $dark=$pres.Slides.Item($idx); $dark.Background.Fill.ForeColor.RGB=$ink; foreach($shape in $dark.Shapes) { if($shape.HasTextFrame -and $shape.TextFrame.HasText) { $fc=$shape.TextFrame.TextRange.Font.Color.RGB; if($fc -ne $rust) { $shape.TextFrame.TextRange.Font.Color.RGB=$paper } } } }
$pres.SaveAs($candidate,24)
$render=Join-Path $root 'qa-render'; if (!(Test-Path $render)) { New-Item -ItemType Directory $render | Out-Null }
$pres.Export($render,'PNG',1280,720)
$pres.Close()
Move-Item -LiteralPath $candidate -Destination $out -Force
Write-Output "Saved $out"
