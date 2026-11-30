---
theme: default
layout: none
fonts:
  provider: none
background: "#FFFAF2"
canvasWidth: 960
aspectRatio: 16/9
title: "When do intermediate execution steps improve compositional generalization?"
transition: none
---

<!-- Slide 01: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Background &amp; setup" :page="1" title="" :sources='[{"label": "Research report", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf"}]' />
<Artwork name="hku-logo.png" alt="Official University of Hong Kong logo." style="left:40.0px;top:68.85px;width:350.0px;height:67.31px;" />
<div class="obj text" style="left:40.0px;top:165.0px;width:850.0px;height:23.02px;font-family:Arial,sans-serif;font-size:19.0px;font-weight:700;color:#465A82;text-align:left;">DATA8014 Principles of Deep Representation Learning</div>
<div class="obj text" style="left:40.0px;top:220.0px;width:870.0px;height:89.67px;font-family:Georgia,sans-serif;font-size:37.0px;font-weight:700;color:#10172B;text-align:left;">When do intermediate execution steps<br>improve compositional generalization?</div>
<div class="obj text" style="left:40.0px;top:385.0px;width:850.0px;height:21.81px;font-family:Arial,sans-serif;font-size:18px;font-weight:400;color:#696C70;text-align:left;">Xinfeng Zhang  ·  Qijia Tian  ·  Group 22 / MedAI2</div>
<div class="obj text" style="left:40.0px;top:340.0px;width:850.0px;height:21.81px;font-family:Arial,sans-serif;font-size:18px;font-weight:700;color:#E0522D;text-align:left;">Written states reached 96–100% at familiar lengths in one training setup.</div>
</div>

<!--
A model can reverse a string. It can also change letters according to a rule. Can it do both in an order it has never seen? At familiar lengths, one training setup solved 96 to 100 percent of those cases when the model wrote its intermediate results.
-->

---
layout: none
title: "Why compare written steps with filler tokens?"
---

<!-- Slide 02: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Background &amp; setup" :page="2" title="Why compare written steps with filler tokens?" :sources='[{"label": "Nye et al. (2021)", "url": "https://arxiv.org/abs/2112.00114"}, {"label": "Pfau et al. (2024)", "url": "https://arxiv.org/abs/2404.15758"}]' />
<div class="obj text" style="left:45.0px;top:145.0px;width:390.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">Nye et al. · 2021</div>
<div class="obj text" style="left:45.0px;top:185.0px;width:390.0px;height:48.47px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#10172B;text-align:left;">Writing intermediate results improved long addition and program execution.</div>
<div class="obj text" style="left:505.0px;top:145.0px;width:390.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#465A82;text-align:left;">Pfau et al. · 2024</div>
<div class="obj text" style="left:505.0px;top:185.0px;width:390.0px;height:48.47px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#10172B;text-align:left;">With suitable training, even filler dots helped on two algorithmic tasks.</div>
<div class="obj shape" style="left:45.0px;top:309.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:340.0px;width:850.0px;height:53.32px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#10172B;text-align:left;">When familiar operations appear in a new order, what do the written values contribute beyond extra tokens?</div>
</div>

<!--
That question is about compositional generalization. We take operations a model knows and put them together in a new way. Two earlier studies explain our choice of controls. Nye and colleagues found that training models to write intermediate results improved long addition and program execution. Pfau and colleagues found that, with dense supervision, even meaningless dots helped on two algorithmic tasks. So we gave two models equally many places to write. How much difference does it make if those places contain the actual values?
-->

---
layout: none
title: "The test is a familiar pair in a new order"
---

<!-- Slide 03: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Background &amp; setup" :page="3" title="The test is a familiar pair in a new order" :sources='[{"label": "Worked string example", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/examples.md"}, {"label": "Training design", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf"}]' />
<div class="obj text" style="left:45.0px;top:145.0px;width:510.0px;height:23.02px;font-family:Arial,sans-serif;font-size:19.0px;font-weight:700;color:#465A82;text-align:left;">Training excludes adjacent R → C.  T: rotate left.</div>
<div class="obj text" style="left:45.0px;top:208.0px;width:510.0px;height:23.02px;font-family:Arial,sans-serif;font-size:19.0px;font-weight:700;color:#10172B;text-align:left;">bdcdaabdca  → R  acdbaadcdb</div>
<div class="obj text" style="left:45.0px;top:245.0px;width:510.0px;height:23.02px;font-family:Arial,sans-serif;font-size:19.0px;font-weight:700;color:#E0522D;text-align:left;">acdbaadcdb  → C  acdbbadcdb</div>
<div class="obj text" style="left:45.0px;top:307.0px;width:505.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:400;color:#10172B;text-align:left;">R: reverse. C: change a to b when the original left neighbor is b.</div>
<div class="obj text" style="left:45.0px;top:352.0px;width:510.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:400;color:#10172B;text-align:left;">Direct:  acdbbadcdb</div>
<div class="obj text" style="left:45.0px;top:382.0px;width:510.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:400;color:#465A82;text-align:left;">Filler:  ########## | acdbbadcdb</div>
<div class="obj text" style="left:45.0px;top:412.0px;width:510.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:400;color:#E0522D;text-align:left;">State:  acdbaadcdb | acdbbadcdb</div>
<Artwork name="string-rule.png" alt="Illustration of the C rule changing the adjacent letters ba to bb; explanatory artwork, not evidence." style="left:590.0px;top:167.5px;width:300.0px;height:225.0px;" />
</div>

<!--
Read the first string backwards. That gives the middle string, the result of R, or reversal. Find the two a’s after the first b. Our rule C changes an a to b when its original left neighbor is b. Only the first of those two a’s changes. A third operation, T, rotates a string one place to the left. Training includes all three operations on strings of eight to sixteen letters. It always excludes R immediately followed by C.

Direct writes only the final answer. Filler first writes hash marks. State writes the actual letters in those same positions. We score the whole final string.
-->

---
layout: none
title: "Decoder-only Transformer"
---

<!-- Slide 04: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Background &amp; setup" :page="4" title="Decoder-only Transformer" :sources='[{"label": "Original overview (slide 5)", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/presentation/topic-46b.pptx"}, {"label": "Model and training", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf"}]' :hide-title="true" caption="Length transfer varies input length (slide 9) · State placement varies the supervised step (slide 6)" />
<Artwork name="transformer-study-map.svg" alt="Decoder-only Transformer architecture and numbered study callouts" style="left:89px;top:47px;width:782px;height:440px;" />
<a class="obj map-source" href="https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/presentation/topic-46b.pptx" aria-label="Original overview source" style="left:105px;top:53px;width:230px;height:22px;"></a>
<a class="obj map-source" href="https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf" aria-label="Model and training source" style="left:105px;top:75px;width:260px;height:17px;"></a>
</div>

<!--
Follow a token through our four-layer decoder. These numbers reappear beside the results. Green 2b marks how positions are counted. Orange 4a marks an edit to a written state, and 4b blocks the answer from reading it. Purple 5 takes the same question to a second task using registers.
-->

---
layout: none
title: "Written states reached 96–100% in one training setup"
---

<!-- Slide 05: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Results" :page="5" title="Written states reached 96–100% in one training setup" :sources='[{"label": "Ten-seed replication", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/f0-ten-seed-replication-20261125/results.md"}, {"label": "Fresh-panel scores", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/paired-2d-conditions-20261110/results.md"}, {"label": "Training-loss comparison", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:175.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#DAA8A5;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">1</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:132.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Training targets</div>
<div class="obj shape reference-card" style="left:390.0px;top:99.0px;width:183.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:390.0px;top:99.0px;width:30.0px;height:30.0px;background:#C4DAB0;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:390.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">2b</div>
<div class="obj text" style="left:429.0px;top:106.44px;width:140.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Position encoding</div>
<div class="obj text" style="left:45.0px;top:146.0px;width:315.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#465A82;text-align:left;">Learned absolute positions · 10 seeds</div>
<div class="obj text" style="left:45.0px;top:166.0px;width:315.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:400;color:#696C70;text-align:left;">State − Filler · percentage points</div>
<div class="obj shape" style="left:149.0px;top:199.0px;width:2.0px;height:148.0px;background:#10172B;border:0;"></div>
<div class="obj shape" style="left:147.06px;top:200.0px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:219.33px;top:213.5px;width:8.0px;height:8.0px;background:#E0522D;border:1.5px solid #E0522D;border-radius:50%;"></div>
<div class="obj shape" style="left:81.49px;top:227.0px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:257.08px;top:240.5px;width:8.0px;height:8.0px;background:#E0522D;border:1.5px solid #E0522D;border-radius:50%;"></div>
<div class="obj shape" style="left:121.81px;top:254.0px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:272.16px;top:267.5px;width:8.0px;height:8.0px;background:#E0522D;border:1.5px solid #E0522D;border-radius:50%;"></div>
<div class="obj shape" style="left:129.86px;top:281.0px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:130.32px;top:294.5px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:155.74px;top:308.0px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:60.89px;top:321.5px;width:8.0px;height:8.0px;background:transparent;border:1.5px solid #465A82;border-radius:50%;"></div>
<div class="obj shape" style="left:51.0px;top:346.5px;width:231.0px;height:1.0px;background:#10172B;border:0;"></div>
<div class="obj shape" style="left:50.5px;top:344.0px;width:1.0px;height:7.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:39.0px;top:353.0px;width:35.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">-30</div>
<div class="obj shape" style="left:149.5px;top:344.0px;width:1.0px;height:7.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:138.0px;top:353.0px;width:35.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">0</div>
<div class="obj shape" style="left:281.5px;top:344.0px;width:1.0px;height:7.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:270.0px;top:353.0px;width:35.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">40</div>
<div class="obj text" style="left:45.0px;top:377.0px;width:315.0px;height:29.08px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">● beats both: 3/10 · 5/10 beat each<br>State range: 27.58–85.20%</div>
<div class="obj shape" style="left:364.5px;top:132.0px;width:1.0px;height:253.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:390.0px;top:146.0px;width:510.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#E0522D;text-align:left;">Broad training · segment-reset 2D · fresh panel</div>
<div class="obj text" style="left:390.0px;top:166.0px;width:510.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:400;color:#696C70;text-align:left;">15,552 rows/model · weighted final exact match (%)</div>
<div class="obj shape" style="left:405.0px;top:190.0px;width:13.0px;height:13.0px;background:#E0522D;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:423.0px;top:189.0px;width:120.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:700;color:#10172B;text-align:left;">State</div>
<div class="obj shape" style="left:555.0px;top:190.0px;width:13.0px;height:13.0px;background:#10172B;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:573.0px;top:189.0px;width:120.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:700;color:#10172B;text-align:left;">Direct</div>
<div class="obj shape" style="left:705.0px;top:190.0px;width:13.0px;height:13.0px;background:#FFFAF2;border:2.0px solid #465A82;border-radius:0;"></div>
<div class="obj text" style="left:723.0px;top:189.0px;width:120.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:700;color:#10172B;text-align:left;">Filler</div>
<div class="obj shape" style="left:430.0px;top:364.5px;width:470.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:390.0px;top:358.0px;width:36.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">0</div>
<div class="obj shape" style="left:430.0px;top:299.5px;width:470.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:390.0px;top:293.0px;width:36.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">50</div>
<div class="obj shape" style="left:430.0px;top:234.5px;width:470.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:390.0px;top:228.0px;width:36.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">100</div>
<div class="obj shape" style="left:448.0px;top:240.15px;width:34.0px;height:124.85px;background:#E0522D;border:1px solid #E0522D;border-radius:0;"></div>
<div class="obj text" style="left:445.0px;top:225.15px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">96.04</div>
<div class="obj shape" style="left:492.0px;top:332.03px;width:34.0px;height:32.97px;background:#10172B;border:1px solid #10172B;border-radius:0;"></div>
<div class="obj text" style="left:489.0px;top:317.03px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">25.36</div>
<div class="obj shape" style="left:536.0px;top:337.73px;width:34.0px;height:27.27px;background:#FFFAF2;border:2.0px solid #465A82;border-radius:0;"></div>
<div class="obj text" style="left:533.0px;top:322.73px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">20.98</div>
<div class="obj text" style="left:486.0px;top:370.0px;width:70.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">Seed 102</div>
<div class="obj shape" style="left:598.0px;top:235.0px;width:34.0px;height:130.0px;background:#E0522D;border:1px solid #E0522D;border-radius:0;"></div>
<div class="obj text" style="left:595.0px;top:220.0px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">100.00</div>
<div class="obj shape" style="left:642.0px;top:301.2px;width:34.0px;height:63.8px;background:#10172B;border:1px solid #10172B;border-radius:0;"></div>
<div class="obj text" style="left:639.0px;top:286.2px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">49.08</div>
<div class="obj shape" style="left:686.0px;top:315.59px;width:34.0px;height:49.41px;background:#FFFAF2;border:2.0px solid #465A82;border-radius:0;"></div>
<div class="obj text" style="left:683.0px;top:300.59px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">38.01</div>
<div class="obj text" style="left:636.0px;top:370.0px;width:70.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">Seed 103</div>
<div class="obj shape" style="left:748.0px;top:235.13px;width:34.0px;height:129.87px;background:#E0522D;border:1px solid #E0522D;border-radius:0;"></div>
<div class="obj text" style="left:745.0px;top:220.13px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">99.90</div>
<div class="obj shape" style="left:792.0px;top:303.18px;width:34.0px;height:61.82px;background:#10172B;border:1px solid #10172B;border-radius:0;"></div>
<div class="obj text" style="left:789.0px;top:288.18px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">47.55</div>
<div class="obj shape" style="left:836.0px;top:346.1px;width:34.0px;height:18.9px;background:#FFFAF2;border:2.0px solid #465A82;border-radius:0;"></div>
<div class="obj text" style="left:833.0px;top:331.1px;width:43.0px;height:10.91px;font-family:Arial,sans-serif;font-size:9.0px;font-weight:700;color:#10172B;text-align:left;">14.54</div>
<div class="obj text" style="left:786.0px;top:370.0px;width:70.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">Seed 104</div>
<div class="obj text" style="left:45.0px;top:425.0px;width:870.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:700;color:#10172B;text-align:left;">Removing C changes the answer on 39.31% of the panel weight.</div>
<div class="obj text" style="left:45.0px;top:443.0px;width:870.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:700;color:#10172B;text-align:left;">State 93.46–100% · Direct 9.22–22.45% · Filler 3.55–17.72%</div>
<div class="obj text" style="left:45.0px;top:463.0px;width:870.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:400;color:#696C70;text-align:left;">One matched pair first logged loss &lt;0.1 at 1,000 (2D) vs 2,500 (absolute) updates.</div>
</div>

<!--
Start with the bars on the right. Each group is one training seed. Substitution appeared in several positions during training, and the position count restarted at each segment. On fresh strings of familiar lengths, State scored 96, 100 and almost 100 percent. Direct ranged from 25 to 49 percent, and Filler from 15 to 38. Skipping substitution would change the answer in about 39 percent of the panel by weight. State still scored at least 93 percent on those cases.

On the left, ten other seeds used the same training file and a single position count. State beat each control in five seeds and both together in three. Test inputs and position parameter counts also differed. One matched pair reached low training loss sooner with segment resets. How much of the gap comes from position encoding remains open. Which step should a model write?
-->

---
layout: none
title: "Writing the reversal first helped on the unseen order"
---

<!-- Slide 06: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Results" :page="6" title="Writing the reversal first helped on the unseen order" :sources='[{"label": "Matched placement", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json"}, {"label": "State granularity", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/eval_seam_groups.csv"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:175.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#DAA8A5;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">1</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:132.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Training targets</div>
<div class="obj shape reference-card" style="left:505.0px;top:99.0px;width:159.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:505.0px;top:99.0px;width:30.0px;height:30.0px;background:#C4DAB0;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:505.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">2c</div>
<div class="obj text" style="left:544.0px;top:106.44px;width:116.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Target density</div>
<div class="obj text" style="left:45.0px;top:141.0px;width:425.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#E0522D;text-align:left;">One state · 4,091 rows · 6,000 updates</div>
<div class="obj text" style="left:45.0px;top:160.0px;width:425.0px;height:13.33px;font-family:Arial,sans-serif;font-size:11.0px;font-weight:400;color:#696C70;text-align:left;">Held-out RC · 6,912 rows/model · weighted exact match (%)</div>
<div class="obj shape" style="left:47.5px;top:188.5px;width:9.0px;height:9.0px;background:#465A82;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:62.0px;top:184.0px;width:90.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">Step 2</div>
<div class="obj shape" style="left:155.5px;top:188.5px;width:9.0px;height:9.0px;background:#E0522D;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:170.0px;top:184.0px;width:90.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">Step 1</div>
<div class="obj text" style="left:263.0px;top:184.0px;width:150.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#10172B;text-align:left;">□ Filler · pp = points</div>
<div class="obj shape" style="left:110.0px;top:214.5px;width:245.0px;height:1.0px;background:#10172B;border:0;"></div>
<div class="obj shape" style="left:109.5px;top:211.0px;width:1.0px;height:8.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:103.0px;top:220.0px;width:30.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">0</div>
<div class="obj shape" style="left:179.5px;top:211.0px;width:1.0px;height:8.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:173.0px;top:220.0px;width:30.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">20</div>
<div class="obj shape" style="left:249.5px;top:211.0px;width:1.0px;height:8.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:243.0px;top:220.0px;width:30.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">40</div>
<div class="obj shape" style="left:319.5px;top:211.0px;width:1.0px;height:8.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:313.0px;top:220.0px;width:30.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">60</div>
<div class="obj shape" style="left:354.5px;top:211.0px;width:1.0px;height:8.0px;background:#10172B;border:0;"></div>
<div class="obj text" style="left:348.0px;top:220.0px;width:30.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">70</div>
<div class="obj text" style="left:45.0px;top:247.0px;width:64.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">Seed 102</div>
<div class="obj shape" style="left:114.24px;top:254.0px;width:225.89px;height:2.0px;background:#C1C8CD;border:0;"></div>
<div class="obj shape" style="left:109.74px;top:250.5px;width:9.0px;height:9.0px;background:#465A82;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj shape" style="left:335.63px;top:250.5px;width:9.0px;height:9.0px;background:#E0522D;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj shape" style="left:153.63px;top:251.0px;width:8.0px;height:8.0px;background:transparent;border:1.0px solid #10172B;border-radius:0;"></div>
<div class="obj text" style="left:360.0px;top:245.0px;width:105.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#E0522D;text-align:left;">+64.54 pp</div>
<div class="obj text" style="left:110.0px;top:265.0px;width:250.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">1.21% → 65.75%   □ 13.61%</div>
<div class="obj text" style="left:45.0px;top:304.0px;width:64.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">Seed 103</div>
<div class="obj shape" style="left:110.35px;top:311.0px;width:234.04px;height:2.0px;background:#C1C8CD;border:0;"></div>
<div class="obj shape" style="left:105.85px;top:307.5px;width:9.0px;height:9.0px;background:#465A82;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj shape" style="left:339.89px;top:307.5px;width:9.0px;height:9.0px;background:#E0522D;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj shape" style="left:163.54px;top:308.0px;width:8.0px;height:8.0px;background:transparent;border:1.0px solid #10172B;border-radius:0;"></div>
<div class="obj text" style="left:360.0px;top:302.0px;width:105.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#E0522D;text-align:left;">+66.87 pp</div>
<div class="obj text" style="left:110.0px;top:322.0px;width:250.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">0.10% → 66.97%   □ 16.44%</div>
<div class="obj text" style="left:45.0px;top:361.0px;width:64.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">Seed 104</div>
<div class="obj shape" style="left:148.6px;top:368.0px;width:73.64px;height:2.0px;background:#C1C8CD;border:0;"></div>
<div class="obj shape" style="left:144.1px;top:364.5px;width:9.0px;height:9.0px;background:#465A82;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj shape" style="left:217.74px;top:364.5px;width:9.0px;height:9.0px;background:#E0522D;border:1.0px solid transparent;border-radius:50%;"></div>
<div class="obj shape" style="left:118.81px;top:365.0px;width:8.0px;height:8.0px;background:transparent;border:1.0px solid #10172B;border-radius:0;"></div>
<div class="obj text" style="left:360.0px;top:359.0px;width:105.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#E0522D;text-align:left;">+21.04 pp</div>
<div class="obj text" style="left:110.0px;top:379.0px;width:250.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:400;color:#696C70;text-align:left;">11.03% → 32.07%   □ 3.66%</div>
<div class="obj text" style="left:45.0px;top:442.0px;width:415.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:400;color:#696C70;text-align:left;">Seen: step 2 higher in seeds 102 and 104.</div>
<div class="obj shape" style="left:479.5px;top:140.0px;width:1.0px;height:320.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:505.0px;top:141.0px;width:405.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#465A82;text-align:left;">Separate granularity comparison</div>
<div class="obj text" style="left:505.0px;top:174.0px;width:405.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">After every operation: ≈99% in both groups</div>
<div class="obj text" style="left:505.0px;top:243.0px;width:400.0px;height:36.35px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#E0522D;text-align:left;">Boundary between R and C<br>Every two: 62.36%  ·  Filler: 8.91%</div>
<div class="obj text" style="left:505.0px;top:315.0px;width:400.0px;height:36.35px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#465A82;text-align:left;">Boundary elsewhere<br>Every two: 37.22%  ·  Filler: 22.99%</div>
<div class="obj text" style="left:505.0px;top:400.0px;width:400.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:400;color:#696C70;text-align:left;">Groups differ in template and depth; this contrast does not isolate position.</div>
</div>

<!--
Here we trained models to write one intermediate string. Within each seed, they started from identical weights, saw the same examples in the same order, and ran for 6,000 updates. The test programs all began with reversal then substitution. A step-one target asks for the reversal. Step two already requires the unfamiliar pair.

Follow each line from step two to step one. The gains were about 65, 67 and 21 percentage points. Step one also beat Filler in all three seeds. On familiar programs, step two won twice.

On the right, a separate experiment varied how often the model wrote. Writing after every operation gave about 99 percent in both groups. Writing every two operations gave 62 percent when the break fell between R and C, and 37 elsewhere. Those groups contained different programs and depths. Does the model actually read the letters?
-->

---
layout: none
title: "One edited letter changed the continuation"
---

<!-- Slide 07: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Results" :page="7" title="One edited letter changed the continuation" :sources='[{"label": "One-character intervention", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/brief_findings.md"}, {"label": "Worked example", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:127.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#F4C694;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">4a</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:84.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">State edit</div>
<div class="obj shape reference-card" style="left:500.0px;top:99.0px;width:175.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:500.0px;top:99.0px;width:30.0px;height:30.0px;background:#F4C694;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:500.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">4b</div>
<div class="obj text" style="left:539.0px;top:106.44px;width:132.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Masked attention</div>
<div class="obj text" style="left:45.0px;top:144.0px;width:860.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">Executor example · C applied to a supplied state</div>
<div class="obj text" style="left:45.0px;top:174.0px;width:850.0px;height:25.45px;font-family:Consolas,sans-serif;font-size:21.0px;font-weight:700;color:#10172B;text-align:left;">Original:&nbsp;&nbsp;b<span style="color:#E0522D">b</span>acddcc&nbsp;&nbsp;→&nbsp;&nbsp;bb<span style="color:#E0522D">b</span>cddcc</div>
<div class="obj text" style="left:45.0px;top:211.0px;width:850.0px;height:25.45px;font-family:Consolas,sans-serif;font-size:21.0px;font-weight:700;color:#10172B;text-align:left;">Edited:&nbsp;&nbsp;&nbsp;&nbsp;b<span style="color:#E0522D">a</span>acddcc&nbsp;&nbsp;→&nbsp;&nbsp;bb<span style="color:#E0522D">a</span>cddcc</div>
<div class="obj text" style="left:45.0px;top:257.0px;width:850.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:400;color:#10172B;text-align:left;">Edit the second state character b → a; the third output character changes.</div>
<div class="obj shape" style="left:45.0px;top:304.5px;width:870.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:322.0px;width:850.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">Edited-answer exact match · all six models had the correct original prefix in 1,067 cases</div>
<div class="obj text" style="left:45.0px;top:365.0px;width:400.0px;height:36.35px;font-family:Arial,sans-serif;font-size:30.0px;font-weight:700;color:#E0522D;text-align:left;">98.27%</div>
<div class="obj text" style="left:500.0px;top:365.0px;width:400.0px;height:36.35px;font-family:Arial,sans-serif;font-size:30.0px;font-weight:700;color:#465A82;text-align:left;">0.02%</div>
<div class="obj text" style="left:45.0px;top:414.0px;width:400.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">State can read the edited prefix</div>
<div class="obj text" style="left:500.0px;top:414.0px;width:400.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">Masked model trained with state access blocked</div>
</div>

<!--
Watch the third letter of the answer. In the top row, its left neighbor in the supplied state is b, so C changes the a to b. Now change just the second letter of that state from b to a. Both answers still begin with two b’s. The third letter should now be a.

We tested 1,067 cases where all six models had generated the correct original prefix. With a readable state, the weighted rate of exact agreement with the edited answer was 98.27 percent. For separately trained models whose answer could not attend to the state, it was 0.02 percent. Those models often got the original answer wrong too.
-->

---
layout: none
title: "Models followed familiar edits and still missed the new order"
---

<!-- Slide 08: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Results" :page="8" title="Models followed familiar edits and still missed the new order" :sources='[{"label": "Paired augmentation results", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/mechanistic_study/data/narrow_tables.md"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:279.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#C4DAB0;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">2a</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:236.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Same Narrow training coverage</div>
<div class="obj shape reference-card" style="left:500.0px;top:99.0px;width:295.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:500.0px;top:99.0px;width:30.0px;height:30.0px;background:#F4C694;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:500.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">4a</div>
<div class="obj text" style="left:539.0px;top:106.44px;width:252.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Familiar edit test (evaluation)</div>
<div class="obj text" style="left:45.0px;top:145.0px;width:860.0px;height:21.81px;font-family:Arial,sans-serif;font-size:18px;font-weight:400;color:#10172B;text-align:left;">Narrow training: some states are replaced and later targets are recomputed.</div>
<div class="obj text" style="left:45.0px;top:209.0px;width:330.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">Outcome</div>
<div class="obj text" style="left:470.0px;top:209.0px;width:180.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">Baseline</div>
<div class="obj text" style="left:700.0px;top:209.0px;width:190.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">With state replacements</div>
<div class="obj shape" style="left:45.0px;top:243.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:260.0px;width:390.0px;height:41.2px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Follows the edit on familiar programs<br>756 eligible / seed</div>
<div class="obj text" style="left:470.0px;top:267.0px;width:180.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#465A82;text-align:left;">72.15%</div>
<div class="obj text" style="left:700.0px;top:267.0px;width:190.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#E0522D;text-align:left;">100.00%</div>
<div class="obj text" style="left:45.0px;top:337.0px;width:390.0px;height:41.2px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Solves unseen RC without help<br>15,552 / seed</div>
<div class="obj text" style="left:470.0px;top:344.0px;width:180.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#465A82;text-align:left;">0.08%</div>
<div class="obj text" style="left:700.0px;top:344.0px;width:190.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#E0522D;text-align:left;">0.10%</div>
<div class="obj shape" style="left:45.0px;top:404.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:421.0px;width:865.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">In Narrow training, an edited state can be reversed or rotated, but never precedes substitution.</div>
</div>

<!--
Could practice with edits teach a model the missing order? In this narrower training set, substitution appeared only as the first operation. Sometimes we replaced an intermediate string and recomputed everything that followed. The replacement could then be reversed or rotated, but it never fed into substitution during training.

On familiar programs, the models went from following 72 percent of edits to following every one we scored. On unseen programs containing R then C, unaided accuracy went from 0.08 to 0.10 percent. The very same models still missed almost every new combination.
-->

---
layout: none
title: "At 17–19 characters, familiar orders failed too"
---

<!-- Slide 09: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Results" :page="9" title="At 17–19 characters, familiar orders failed too" :sources='[{"label": "Length panel and predictions", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json"}]' />
<div class="obj text" style="left:45.0px;top:145.0px;width:860.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#E0522D;text-align:left;">At lengths 17–19, every tested cell scored 0 / 192 per seed.</div>
<div class="obj text" style="left:45.0px;top:190.0px;width:860.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#10172B;text-align:left;">This includes familiar TC and RT as well as unseen RC.</div>
<div class="obj text" style="left:45.0px;top:235.0px;width:860.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#465A82;text-align:left;">One archived 17-character example · seed 102</div>
<div class="obj text" style="left:45.0px;top:268.0px;width:860.0px;height:69.07px;font-family:Consolas,sans-serif;font-size:19.0px;font-weight:400;color:#10172B;text-align:left;">Input       baabdaaaabbabdacc<br>Full R      ccadbabbaaaadbaab<br>Generated   cadbabbaaaadbaab  (missing leading c)</div>
<div class="obj shape reference-card" style="left:45.0px;top:345.0px;width:279.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:345.0px;width:30.0px;height:30.0px;background:#A7CAE2;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:351.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">3</div>
<div class="obj text" style="left:84.0px;top:352.44px;width:236.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Re-prompt on correct reversal</div>
<div class="obj text" style="left:345.0px;top:351.0px;width:570.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#10172B;text-align:left;">C alone, given the correct reversal as a new input, also scored 0/192.</div>
<div class="obj text" style="left:45.0px;top:395.0px;width:860.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">Post hoc: generated R equalled reversal of the first 16 input characters in 187 / 192, 192 / 192 and 191 / 192 cases.</div>
</div>

<!--
What happens past the training length? At fourteen to sixteen letters, State solved 186 to 192 of the 192 unseen RC cases. At seventeen to nineteen, even familiar orders scored zero. Giving substitution the full, correct reversal as a fresh input still gave zero. Look at the missing c. This model reversed only the first sixteen input letters, dropping the character that should have come first. That pattern appeared in at least 187 of 192 long cases per seed.
-->

---
layout: none
title: "Writing register values improved accuracy in all six seeds"
---

<!-- Slide 10: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Results" :page="10" title="Writing register values improved accuracy in all six seeds" :sources='[{"label": "Register protocol", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/docs/register-programs.md"}, {"label": "Six-seed replication", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:183.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#D0BAE6;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">5</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:140.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Register programs</div>
<div class="obj text" style="left:45.0px;top:145.0px;width:870.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:400;color:#10172B;text-align:left;">Three registers hold values modulo 7. A later addition must read an earlier product that contributes to the answer.</div>
<div class="obj text" style="left:45.0px;top:218.0px;width:865.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">Mean answer exact match (%) · six paired seeds 45–50</div>
<div class="obj text" style="left:45.0px;top:260.0px;width:260.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#696C70;text-align:left;">Program panel</div>
<div class="obj text" style="left:345.0px;top:260.0px;width:150.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#E0522D;text-align:left;">State</div>
<div class="obj text" style="left:535.0px;top:260.0px;width:150.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:left;">Direct</div>
<div class="obj text" style="left:725.0px;top:260.0px;width:150.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#465A82;text-align:left;">Filler</div>
<div class="obj shape" style="left:45.0px;top:291.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:310.0px;width:260.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Held-out dependency</div>
<div class="obj text" style="left:345.0px;top:310.0px;width:150.0px;height:24.23px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#E0522D;text-align:left;">89.33%</div>
<div class="obj text" style="left:535.0px;top:310.0px;width:150.0px;height:24.23px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#10172B;text-align:left;">33.72%</div>
<div class="obj text" style="left:725.0px;top:310.0px;width:150.0px;height:24.23px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#465A82;text-align:left;">25.91%</div>
<div class="obj text" style="left:45.0px;top:366.0px;width:260.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Familiar programs</div>
<div class="obj text" style="left:345.0px;top:366.0px;width:150.0px;height:24.23px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#E0522D;text-align:left;">96.09%</div>
<div class="obj text" style="left:535.0px;top:366.0px;width:150.0px;height:24.23px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#10172B;text-align:left;">72.66%</div>
<div class="obj text" style="left:725.0px;top:366.0px;width:150.0px;height:24.23px;font-family:Arial,sans-serif;font-size:20.0px;font-weight:700;color:#465A82;text-align:left;">65.55%</div>
<div class="obj text" style="left:45.0px;top:434.0px;width:860.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">State beat both controls in 6/6 seeds · 12,000 updates · 6,144 held-out rows/model</div>
</div>

<!--
Does the advantage extend beyond strings? In our second task, a program updates three registers, each holding a value from zero to six. Imagine a multiplication writes a value that a later addition needs. That value helps determine the final answer. Training includes both operations but holds out this particular dependency.

State writes the register values after each intermediate instruction. Filler writes the same number of hash marks, and Direct goes straight to the answer. On the held-out programs, six paired seeds averaged 89 percent for State, 34 for Direct and 26 for Filler. State won all six comparisons against both controls. Now look at the familiar-program row.
-->

---
layout: none
title: "What carries over from strings to registers?"
---

<!-- Slide 11: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Discussion" :page="11" title="What carries over from strings to registers?" :sources='[{"label": "Research report", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf"}, {"label": "Register replication", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md"}]' />
<div class="obj text" style="left:45.0px;top:141.0px;width:390.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#E0522D;text-align:left;">String programs</div>
<div class="obj text" style="left:45.0px;top:190.0px;width:395.0px;height:43.62px;font-family:Arial,sans-serif;font-size:18px;font-weight:400;color:#10172B;text-align:left;">Writing the reversal first gained 21–67 percentage points on the tested unseen order.</div>
<div class="obj text" style="left:45.0px;top:300.0px;width:395.0px;height:41.2px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:400;color:#10172B;text-align:left;">With edit training, Narrow models followed every familiar edit but solved only 0.10% of unseen RC.</div>
<div class="obj shape" style="left:474.5px;top:145.0px;width:1.0px;height:245.0px;background:#C1C8CD;border:0;"></div>
<div class="obj shape reference-card" style="left:510.0px;top:140.0px;width:183.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:510.0px;top:140.0px;width:30.0px;height:30.0px;background:#D0BAE6;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:510.0px;top:146.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">5</div>
<div class="obj text" style="left:549.0px;top:147.44px;width:140.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Register programs</div>
<div class="obj text" style="left:510.0px;top:190.0px;width:390.0px;height:43.62px;font-family:Arial,sans-serif;font-size:18px;font-weight:400;color:#10172B;text-align:left;">Written states also helped on a new arithmetic dependency.</div>
<div class="obj text" style="left:510.0px;top:280.0px;width:390.0px;height:61.8px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:400;color:#10172B;text-align:left;">Controls fit familiar programs less well, so some gap may reflect general execution. Next compare models at similar familiar accuracy.</div>
<div class="obj text" style="left:45.0px;top:435.0px;width:865.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#465A82;text-align:left;">Written values can help, while the source of the gain depends on the task.</div>
</div>

<!--
On strings, moving the same supervision to the reversal gained 21 to 67 percentage points on the unseen order. Yet the Narrow models followed every familiar edit and still missed almost every new combination.

On registers, State also did better on familiar programs, scoring 96 percent against 73 and 66 for the controls. Some of its advantage may come from executing programs more reliably. We’d next compare models at similar familiar-program accuracy, then test how well each handles the unseen dependency. Thank you.
-->

---
layout: none
title: "References and Q&A"
---

<!-- Slide 12: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="References" :page="12" title="References and Q&amp;A" :sources='[{"label": "Research report", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/writeup/main.pdf"}]' />
<a class="obj text" href="https://proceedings.mlr.press/v139/weiss21a.html" style="left:45.0px;top:128.0px;width:870.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#465A82;text-align:left;">Weiss, Goldberg &amp; Yahav (2021). Thinking Like Transformers. ICML / PMLR 139.</a>
<a class="obj text" href="https://proceedings.iclr.cc/paper_files/paper/2024/file/45ed1a72597594c097152ef9cc187762-Paper-Conference.pdf" style="left:45.0px;top:176.0px;width:870.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#465A82;text-align:left;">Zhou et al. (2024). What Algorithms Can Transformers Learn? A Study in Length Generalization. ICLR.</a>
<a class="obj text" href="https://arxiv.org/abs/2112.00114" style="left:45.0px;top:224.0px;width:870.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#465A82;text-align:left;">Nye et al. (2021). Show Your Work: Scratchpads for Intermediate Computation with Language Models.</a>
<a class="obj text" href="https://arxiv.org/abs/2404.15758" style="left:45.0px;top:272.0px;width:870.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#465A82;text-align:left;">Pfau, Merrill &amp; Bowman (2024). Let&#x27;s Think Dot by Dot: Hidden Computation in Transformer Language Models.</a>
<a class="obj text" href="https://proceedings.mlr.press/v235/ramesh24a.html" style="left:45.0px;top:320.0px;width:870.0px;height:33.93px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#465A82;text-align:left;">Ramesh et al. (2024). Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks. ICML / PMLR 235.</a>
<a class="obj text" href="https://arxiv.org/abs/2307.13702" style="left:45.0px;top:370.0px;width:870.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#465A82;text-align:left;">Lanham et al. (2023). Measuring Faithfulness in Chain-of-Thought Reasoning.</a>
<div class="obj text" style="left:45.0px;top:443.0px;width:150.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">Q&amp;A backups:</div>
<Link class="obj text" to="13" style="left:155.0px;top:443.0px;width:118.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:700;color:#465A82;text-align:left;">13 Coverage</Link>
<Link class="obj text" to="14" style="left:275.0px;top:443.0px;width:118.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:700;color:#465A82;text-align:left;">14 Loss</Link>
<Link class="obj text" to="15" style="left:395.0px;top:443.0px;width:118.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:700;color:#465A82;text-align:left;">15 Placement</Link>
<Link class="obj text" to="16" style="left:515.0px;top:443.0px;width:118.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:700;color:#465A82;text-align:left;">16 Length</Link>
<Link class="obj text" to="17" style="left:635.0px;top:443.0px;width:118.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:700;color:#465A82;text-align:left;">17 Registers</Link>
<Link class="obj text" to="18" style="left:755.0px;top:443.0px;width:118.0px;height:12.12px;font-family:Arial,sans-serif;font-size:10.0px;font-weight:700;color:#465A82;text-align:left;">18 Stopping</Link>
</div>

<!--
Thank you for your questions. We can look at the individual register seeds and a worked edit, the two ways we supplied a correct reversal, or the full placement scores. The references here include the scratchpad and filler studies that motivated the controls.
-->

---
layout: none
title: "Which training programs included substitution?"
---

<!-- Slide 13: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Appendix" :page="13" title="Which training programs included substitution?" :sources='[{"label": "Training coverage scores", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/core_three_questions/data/tables.md"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:183.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#C4DAB0;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">2a</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:140.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Training coverage</div>
<div class="obj text" style="left:45.0px;top:145.0px;width:850.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Shared pure-RC templates · three State seeds (102–104)</div>
<div class="obj text" style="left:45.0px;top:210.0px;width:240.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">Training coverage</div>
<div class="obj text" style="left:335.0px;top:210.0px;width:150.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">102</div>
<div class="obj text" style="left:510.0px;top:210.0px;width:150.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">103</div>
<div class="obj text" style="left:685.0px;top:210.0px;width:150.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#696C70;text-align:left;">104</div>
<div class="obj shape" style="left:45.0px;top:239.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:260.0px;width:240.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">C only first</div>
<div class="obj text" style="left:335.0px;top:260.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">0.044%</div>
<div class="obj text" style="left:510.0px;top:260.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">0.073%</div>
<div class="obj text" style="left:685.0px;top:260.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">0%</div>
<div class="obj text" style="left:45.0px;top:310.0px;width:240.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Late C only after T</div>
<div class="obj text" style="left:335.0px;top:310.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">76.908%</div>
<div class="obj text" style="left:510.0px;top:310.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">55.222%</div>
<div class="obj text" style="left:685.0px;top:310.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">99.942%</div>
<div class="obj text" style="left:45.0px;top:360.0px;width:240.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Broad C contexts</div>
<div class="obj text" style="left:335.0px;top:360.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">96.190%</div>
<div class="obj text" style="left:510.0px;top:360.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">100%</div>
<div class="obj text" style="left:685.0px;top:360.0px;width:150.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">99.848%</div>
<div class="obj text" style="left:45.0px;top:431.0px;width:850.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#696C70;text-align:left;">No Direct or Filler controls in this comparison; training mixtures also differ.</div>
</div>

<!--
These rows vary where substitution appeared in training. In the narrowest set it could occur only first. In the middle set it could also follow rotation. The Broad set allowed a wider range of positions and contexts while still excluding adjacent R then C. We scored the same held-out templates for every row. All three Broad State models scored above 96 percent, while the middle row varied considerably by seed. We only compare State here. Frequencies and positions also changed with the training set, so this sweep cannot tell us the effect of one previous operation by itself.
-->

---
layout: none
title: "The segment-reset model fit its training batches sooner"
---

<!-- Slide 14: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Appendix" :page="14" title="The segment-reset model fit its training batches sooner" :sources='[{"label": "Matched training record", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md"}, {"label": "Archived logs", "url": "https://github.com/TianQijia/data8014-gp/releases/tag/rtc-budget-followup-20261117-v1"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:183.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#C4DAB0;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">2b</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:140.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Position encoding</div>
<div class="obj text" style="left:45.0px;top:137.0px;width:860.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#E0522D;text-align:left;">Updates to first logged loss below each threshold</div>
<div class="obj text" style="left:45.0px;top:177.0px;width:300.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#696C70;text-align:left;">Mini-batch total loss</div>
<div class="obj text" style="left:390.0px;top:177.0px;width:230.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#E0522D;text-align:left;">Segment-reset 2D</div>
<div class="obj text" style="left:650.0px;top:177.0px;width:240.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#465A82;text-align:left;">Learned absolute</div>
<div class="obj shape" style="left:45.0px;top:212.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:230.0px;width:300.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#10172B;text-align:left;">&lt; 0.1</div>
<div class="obj text" style="left:410.0px;top:230.0px;width:190.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#E0522D;text-align:left;">1,000</div>
<div class="obj text" style="left:650.0px;top:230.0px;width:210.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#465A82;text-align:left;">2,500</div>
<div class="obj text" style="left:45.0px;top:275.0px;width:300.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#10172B;text-align:left;">&lt; 0.01</div>
<div class="obj text" style="left:410.0px;top:275.0px;width:190.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#E0522D;text-align:left;">2,000</div>
<div class="obj text" style="left:650.0px;top:275.0px;width:210.0px;height:25.45px;font-family:Arial,sans-serif;font-size:21.0px;font-weight:700;color:#465A82;text-align:left;">7,000</div>
<div class="obj text" style="left:45.0px;top:320.0px;width:865.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:400;color:#696C70;text-align:left;">Loss recorded every 500 updates for one matched pair (seed 102).</div>
<div class="obj shape" style="left:45.0px;top:360.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:375.0px;width:865.0px;height:38.78px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">Held-out weighted final EM · 2D / absolute<br>30k updates  99.85% / 58.80%    ·    60k updates  99.80% / 60.24%</div>
<a class="obj text" href="https://github.com/TianQijia/data8014-gp/releases/tag/rtc-budget-followup-20261117-v1" style="left:45.0px;top:444.0px;width:860.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#465A82;text-align:left;">Training logs: rtc-budget-followup-20261117-v1</a>
</div>

<!--
For seed 102, two State models saw the same minibatches in the same order. The first recorded training-batch loss below 0.1 came at 1,000 updates with segment-reset positions and 2,500 with absolute positions. We logged once every 500 updates. The segment-reset model had an extra position table. Its held-out accuracy was also higher at 30,000 and 60,000 updates. These observations establish earlier fitting on these sampled batches for one pair. They leave open how much of the transfer gap comes from optimization.
-->

---
layout: none
title: "Placement scores on familiar and unseen programs"
---

<!-- Slide 15: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Appendix" :page="15" title="Placement scores on familiar and unseen programs" :sources='[{"label": "Placement scores", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json"}, {"label": "Test design", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/README.md"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:175.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#DAA8A5;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">1</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:132.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Training targets</div>
<div class="obj text" style="left:45.0px;top:140.0px;width:860.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:left;">Seen: 20,736 rows/model · Held-out RC: 6,912 rows/model</div>
<div class="obj text" style="left:45.0px;top:190.0px;width:100.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#696C70;text-align:left;">Seed</div>
<div class="obj text" style="left:145.0px;top:190.0px;width:340.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#465A82;text-align:left;">Seen · step 1 / step 2 / filler</div>
<div class="obj text" style="left:495.0px;top:190.0px;width:410.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#E0522D;text-align:left;">Held out · step 1 / step 2 / filler</div>
<div class="obj shape" style="left:45.0px;top:219.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:245.0px;width:90.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">102</div>
<div class="obj text" style="left:145.0px;top:245.0px;width:340.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#465A82;text-align:left;">90.46 / 95.45 / 67.02</div>
<div class="obj text" style="left:495.0px;top:245.0px;width:410.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#E0522D;text-align:left;">65.75 / 1.21 / 13.61</div>
<div class="obj text" style="left:45.0px;top:297.0px;width:90.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">103</div>
<div class="obj text" style="left:145.0px;top:297.0px;width:340.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#465A82;text-align:left;">94.43 / 86.59 / 84.77</div>
<div class="obj text" style="left:495.0px;top:297.0px;width:410.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#E0522D;text-align:left;">66.97 / 0.10 / 16.44</div>
<div class="obj text" style="left:45.0px;top:349.0px;width:90.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">104</div>
<div class="obj text" style="left:145.0px;top:349.0px;width:340.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#465A82;text-align:left;">84.17 / 86.43 / 87.98</div>
<div class="obj text" style="left:495.0px;top:349.0px;width:410.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#E0522D;text-align:left;">32.07 / 11.03 / 3.66</div>
<div class="obj text" style="left:45.0px;top:424.0px;width:860.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:400;color:#696C70;text-align:left;">Percentages · 4,091 training rows · 6,000 updates · one intermediate segment</div>
</div>

<!--
Each model saw the same 6,912 held-out test rows and 20,736 familiar test rows. On the held-out programs, writing the first state beat both writing the second state and writing filler for every seed. On familiar programs, the second state did better for seeds 102 and 104. For example, seed 102 reached 95.45 percent with the second state and 90.46 with the first. The later target on a held-out program already requires the unfamiliar composition. This experiment measures what changes when we assign the full training and output policy.
-->

---
layout: none
title: "Length results by operation and program"
---

<!-- Slide 16: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Appendix" :page="16" title="Length results by operation and program" :sources='[{"label": "Counts and token checks", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json"}, {"label": "Weiss et al. supplement", "url": "https://proceedings.mlr.press/v139/weiss21a/weiss21a-supp.pdf"}, {"label": "Zhou et al.", "url": "https://proceedings.iclr.cc/paper_files/paper/2024/file/45ed1a72597594c097152ef9cc187762-Paper-Conference.pdf"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:335.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#A7CAE2;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">3</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:292.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">C-only re-prompt on correct reversal</div>
<div class="obj text" style="left:45.0px;top:145.0px;width:850.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:left;">Input length 14–16 · each seed and cell has 192 examples</div>
<div class="obj text" style="left:45.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">Seed</div>
<div class="obj text" style="left:168.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">R alone</div>
<div class="obj text" style="left:291.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">C alone on gold R</div>
<div class="obj text" style="left:414.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">RC with gold R</div>
<div class="obj text" style="left:537.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">Seen TC</div>
<div class="obj text" style="left:660.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">Seen RT</div>
<div class="obj text" style="left:783.0px;top:198.0px;width:120.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#696C70;text-align:left;">Held-out RC</div>
<div class="obj shape" style="left:45.0px;top:237.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">102</div>
<div class="obj text" style="left:168.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">188</div>
<div class="obj text" style="left:291.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">191</div>
<div class="obj text" style="left:414.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">190</div>
<div class="obj text" style="left:537.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">191</div>
<div class="obj text" style="left:660.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">188</div>
<div class="obj text" style="left:783.0px;top:255.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">186</div>
<div class="obj text" style="left:45.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">103</div>
<div class="obj text" style="left:168.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:291.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:414.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:537.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:660.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:783.0px;top:300.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:45.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">104</div>
<div class="obj text" style="left:168.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:291.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:414.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:537.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:660.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:783.0px;top:345.0px;width:115.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#10172B;text-align:left;">192</div>
<div class="obj text" style="left:45.0px;top:420.0px;width:860.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#E0522D;text-align:left;">At 17–19 characters: 0 / 192 in every cell, for every seed.</div>
</div>

<!--
Reversal needs the length to locate the letter to copy. Substitution looks one letter to the left. Weiss and colleagues give a program for reversal, and Zhou and colleagues show that the format of intermediate steps can affect length generalization. That motivated checking individual letters as well as whole answers.

In C alone, the correct reversal becomes the input to a new one-operation prompt. In RC with gold R, we keep the two-operation prompt and supply its first state. For seed 102 at lengths fourteen to sixteen, these gave 191 and 190 exact answers out of 192. On longer strings both gave zero. Isolated C still got the first sixteen letters right in 184, 192 and 192 cases across seeds. Even with the decoding allowance, the prompts used at most 67 of the model’s 128 positions.
-->

---
layout: none
title: "Register scores by seed and a worked edit"
---

<!-- Slide 17: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Appendix" :page="17" title="Register scores by seed and a worked edit" :sources='[{"label": "Six-seed replication", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/figures/register-six-seed-replication-20261114/results.md"}, {"label": "Register interventions", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/submissions/experiments/results/local/semantic-followup-20261117/README.md"}]' />
<div class="obj shape reference-card" style="left:45.0px;top:99.0px;width:183.0px;height:30.0px;background:#FAFAFA;border:1px solid #C1C8CD;border-radius:0;"></div>
<div class="obj shape reference-tile" style="left:45.0px;top:99.0px;width:30.0px;height:30.0px;background:#D0BAE6;border:1.0px solid transparent;border-radius:0;"></div>
<div class="obj text" style="left:45.0px;top:105.9px;width:30.0px;height:30.0px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:700;color:#10172B;text-align:center;">5</div>
<div class="obj text" style="left:84.0px;top:106.44px;width:140.0px;height:30.0px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">Register programs</div>
<div class="obj text" style="left:45.0px;top:140.0px;width:470.0px;height:14.54px;font-family:Arial,sans-serif;font-size:12.0px;font-weight:700;color:#465A82;text-align:left;">Held-out live MUL → ADD · exact match (%)</div>
<div class="obj text" style="left:45.0px;top:174.0px;width:75.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#696C70;text-align:left;">Seed</div>
<div class="obj text" style="left:140.0px;top:174.0px;width:95.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#E0522D;text-align:left;">State</div>
<div class="obj text" style="left:250.0px;top:174.0px;width:95.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#10172B;text-align:left;">Direct</div>
<div class="obj text" style="left:360.0px;top:174.0px;width:95.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#465A82;text-align:left;">Filler</div>
<div class="obj shape" style="left:45.0px;top:200.5px;width:455.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:211.0px;width:75.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">45</div>
<div class="obj text" style="left:140.0px;top:211.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">89.40</div>
<div class="obj text" style="left:250.0px;top:211.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#10172B;text-align:left;">24.95</div>
<div class="obj text" style="left:360.0px;top:211.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#465A82;text-align:left;">28.06</div>
<div class="obj text" style="left:45.0px;top:240.0px;width:75.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">46</div>
<div class="obj text" style="left:140.0px;top:240.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">93.34</div>
<div class="obj text" style="left:250.0px;top:240.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#10172B;text-align:left;">37.78</div>
<div class="obj text" style="left:360.0px;top:240.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#465A82;text-align:left;">31.49</div>
<div class="obj text" style="left:45.0px;top:269.0px;width:75.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">47</div>
<div class="obj text" style="left:140.0px;top:269.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">89.50</div>
<div class="obj text" style="left:250.0px;top:269.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#10172B;text-align:left;">41.60</div>
<div class="obj text" style="left:360.0px;top:269.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#465A82;text-align:left;">27.78</div>
<div class="obj text" style="left:45.0px;top:298.0px;width:75.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">48</div>
<div class="obj text" style="left:140.0px;top:298.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">85.07</div>
<div class="obj text" style="left:250.0px;top:298.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#10172B;text-align:left;">36.57</div>
<div class="obj text" style="left:360.0px;top:298.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#465A82;text-align:left;">27.46</div>
<div class="obj text" style="left:45.0px;top:327.0px;width:75.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">49</div>
<div class="obj text" style="left:140.0px;top:327.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">80.32</div>
<div class="obj text" style="left:250.0px;top:327.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#10172B;text-align:left;">35.95</div>
<div class="obj text" style="left:360.0px;top:327.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#465A82;text-align:left;">21.06</div>
<div class="obj text" style="left:45.0px;top:356.0px;width:75.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#10172B;text-align:left;">50</div>
<div class="obj text" style="left:140.0px;top:356.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#E0522D;text-align:left;">98.32</div>
<div class="obj text" style="left:250.0px;top:356.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#10172B;text-align:left;">25.46</div>
<div class="obj text" style="left:360.0px;top:356.0px;width:95.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#465A82;text-align:left;">19.63</div>
<div class="obj text" style="left:45.0px;top:400.0px;width:470.0px;height:31.5px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:700;color:#10172B;text-align:left;">State beat both in 6/6. Means (%)<br>State 89.33 · Direct 33.72 · Filler 25.91</div>
<div class="obj shape" style="left:534.5px;top:145.0px;width:1.0px;height:300.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:570.0px;top:145.0px;width:325.0px;height:16.96px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:700;color:#465A82;text-align:left;">Controlled edit · mod 7</div>
<div class="obj text" style="left:570.0px;top:180.0px;width:330.0px;height:23.02px;font-family:Arial,sans-serif;font-size:19.0px;font-weight:700;color:#10172B;text-align:left;">After step 2: [6, 0, 5]</div>
<div class="obj text" style="left:570.0px;top:220.0px;width:335.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:400;color:#10172B;text-align:left;">Final R1 = (R0 + R2) mod 7 = 4</div>
<div class="obj text" style="left:570.0px;top:275.0px;width:335.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#E0522D;text-align:left;">R2 → 6 gives 5; R1 → 1 still gives 4.</div>
<div class="obj text" style="left:570.0px;top:340.0px;width:330.0px;height:33.93px;font-family:Arial,sans-serif;font-size:14.0px;font-weight:400;color:#696C70;text-align:left;">Separate intervention: discovery seeds 43 and 44, 30k updates.</div>
<div class="obj text" style="left:570.0px;top:430.0px;width:330.0px;height:15.75px;font-family:Arial,sans-serif;font-size:13.0px;font-weight:400;color:#696C70;text-align:left;">Seen Direct 72.66% · Filler 65.55%</div>
</div>

<!--
The table shows the six replication seeds at 12,000 updates. Each model faced 6,144 held-out programs. State’s exact-match scores ranged from 80 to 98 percent and beat both controls in every row. The worked example comes from separate discovery checkpoints, seeds 43 and 44 at 30,000 updates. Before the final addition, the registers hold six, zero and five. Adding six and five modulo seven gives four. If we change the five to six, the answer becomes five. If we change only the middle register, the addition overwrites it and the correct answer stays four.
-->

---
layout: none
title: "A stopping rule helped on familiar programs"
---

<!-- Slide 18: independently editable objects. -->
<div class="deck-canvas">
<DeckFrame section="Appendix" :page="18" title="A stopping rule helped on familiar programs" :sources='[{"label": "Stopping-rule comparison", "url": "https://github.com/TianQijia/data8014-gp/blob/fe70b855a54f5658946ab134d11cad1ccbdd1c25/results/mechanistic_study/data/narrow_stop_diagnostic.md"}]' />
<div class="obj text" style="left:45.0px;top:137.0px;width:860.0px;height:41.2px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:400;color:#10172B;text-align:left;">The model writes every letter. After a full state, if it proposes a boundary, the rule uses program length to select continue or stop.</div>
<div class="obj text" style="left:45.0px;top:204.0px;width:300.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#696C70;text-align:left;">Evaluation panel</div>
<div class="obj text" style="left:435.0px;top:204.0px;width:190.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#696C70;text-align:left;">Natural</div>
<div class="obj text" style="left:690.0px;top:204.0px;width:200.0px;height:19.39px;font-family:Arial,sans-serif;font-size:16.0px;font-weight:700;color:#E0522D;text-align:left;">Program-length rule</div>
<div class="obj shape" style="left:45.0px;top:238.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:260.0px;width:350.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">Seen · 378 / model</div>
<div class="obj text" style="left:435.0px;top:260.0px;width:190.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#465A82;text-align:left;">22.19%</div>
<div class="obj text" style="left:690.0px;top:260.0px;width:200.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#E0522D;text-align:left;">97.93%</div>
<div class="obj text" style="left:45.0px;top:325.0px;width:350.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">RC held-out · 243 / model</div>
<div class="obj text" style="left:435.0px;top:325.0px;width:190.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#465A82;text-align:left;">0.05%</div>
<div class="obj text" style="left:690.0px;top:325.0px;width:200.0px;height:26.66px;font-family:Arial,sans-serif;font-size:22.0px;font-weight:700;color:#E0522D;text-align:left;">0.31%</div>
<div class="obj text" style="left:45.0px;top:377.0px;width:860.0px;height:18.18px;font-family:Arial,sans-serif;font-size:15.0px;font-weight:400;color:#696C70;text-align:left;">Frozen Narrow interleaved models · seeds 102–104 · weighted EM, equal-seed means</div>
<div class="obj shape" style="left:45.0px;top:410.5px;width:865.0px;height:1.0px;background:#C1C8CD;border:0;"></div>
<div class="obj text" style="left:45.0px;top:426.0px;width:860.0px;height:20.6px;font-family:Arial,sans-serif;font-size:17.0px;font-weight:700;color:#10172B;text-align:left;">On unseen reversal followed by substitution, the same rule adds less than one percentage point.</div>
</div>

<!--
These are three frozen models trained with a different, interleaved output format on Narrow data. Once a full state has been written, a rule can tell the model whether to stop or continue if the model proposes a boundary. The model still generates every letter. On familiar programs, the rule raised exact match from 22.19 to 97.93 percent. On the held-out order, accuracy went from 0.05 to 0.31 percent. Fixing that decision explains many familiar errors, while most errors on the unseen composition persist.
-->
