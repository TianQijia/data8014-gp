---
theme: default
layout: none
fonts:
  provider: none
background: "#FFFAF2"
canvasWidth: 960
aspectRatio: 16/9
title: Intermediate execution steps and compositional generalization
transition: none
---

<!-- Slide 01: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="COVER" :page="1" title="" caption="HKU · DATA8014 · Group 22 / MedAI2" source="" />
<Artwork name="hku-logo.png" alt="Official University of Hong Kong logo." style="left:40.0px;top:68.85px;width:350.0px;height:67.31px;" />
<div class="obj text" style="left:40.0px;top:165.0px;width:850.0px;height:23.02px;font-size:19.0px;font-weight:700;color:#465A82;">DATA8014 Principles of Deep Representation Learning</div>
<div class="obj text" style="left:40.0px;top:220.0px;width:870.0px;height:89.67px;font-family:Georgia,sans-serif;font-size:37.0px;font-weight:700;">When do intermediate execution steps<br>improve compositional generalization?</div>
<div class="obj text" style="left:40.0px;top:385.0px;width:850.0px;height:21.81px;font-size:18px;color:#696C70;">Xinfeng Zhang  ·  Qijia Tian  ·  Group 22 / MedAI2</div>
</div>

<!--
研究主题：中间执行步骤与组合泛化。DATA8014 Principles of Deep Representation Learning，Group 22。
-->

---
layout: none
title: "Contents"
---

<!-- Slide 02: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="CONTENTS" :page="2" title="Contents" caption="Course guideline · topic 4.6b" source="" />
<Link class="obj text" to="3" style="left:55.0px;top:150.0px;width:100.0px;height:24.23px;font-size:20.0px;font-weight:700;color:#E0522D;">03–05</Link>
<Link class="obj text" to="3" style="left:170.0px;top:150.0px;width:700.0px;height:24.23px;font-size:20.0px;">Background and setup</Link>
<Link class="obj text" to="6" style="left:55.0px;top:212.0px;width:100.0px;height:24.23px;font-size:20.0px;font-weight:700;color:#E0522D;">06–09</Link>
<Link class="obj text" to="6" style="left:170.0px;top:212.0px;width:700.0px;height:24.23px;font-size:20.0px;">String generalization</Link>
<Link class="obj text" to="10" style="left:55.0px;top:274.0px;width:100.0px;height:24.23px;font-size:20.0px;font-weight:700;color:#E0522D;">10–12</Link>
<Link class="obj text" to="10" style="left:170.0px;top:274.0px;width:700.0px;height:24.23px;font-size:20.0px;">State use and register programs</Link>
<Link class="obj text" to="13" style="left:55.0px;top:336.0px;width:100.0px;height:24.23px;font-size:20.0px;font-weight:700;color:#E0522D;">13</Link>
<Link class="obj text" to="13" style="left:170.0px;top:336.0px;width:700.0px;height:24.23px;font-size:20.0px;">References</Link>
</div>

<!--
课程研究问题及对应页面：一、中间状态是否优于仅增加输出长度（第6–7页）；二、在哪些条件下有帮助（第8、12页）；三、错误来自基本操作还是组合（第9页）；四、模型是否使用中间状态（第10页）。第3–5页介绍先前工作、任务和模型；第11页为寄存器补充验证，第13页为参考文献。
-->

---
layout: none
title: "What might break as strings get longer?"
---

<!-- Slide 03: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="PRIOR" :page="3" title="What might break as strings get longer?" caption="Weiss et al. 2021, supplementary Fig. 10 · Zhou et al. 2024, §5" source="https://proceedings.mlr.press/v139/weiss21a/weiss21a-supp.pdf" />
<div class="obj text" style="left:48.0px;top:145.0px;width:405.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#E0522D;">WEISS · REVERSE ADDRESS</div>
<div class="obj text" style="left:48.0px;top:183.0px;width:405.0px;height:46.05px;font-size:19.0px;font-weight:700;">Reverse selects position n−1−i. Our C rule uses the original left neighbor.</div>
<div class="obj text" style="left:500.0px;top:145.0px;width:400.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">ZHOU · SCRATCHPAD FORMAT</div>
<div class="obj text" style="left:500.0px;top:183.0px;width:400.0px;height:46.05px;font-size:19.0px;font-weight:700;">Indexed parity steps help; sorted mode counts hurt length generalization.</div>
<svg class="obj line" style="left:48.0px;top:320.0px;width:864.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="864.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj text" style="left:48.0px;top:350.0px;width:850.0px;height:24.23px;font-size:20.0px;font-weight:700;">Prediction to test: given the correct predecessor, C may outlast reversal on longer inputs.</div>
</div>

<!--
Weiss等在RASP反转例子中选择位置n−1−i的token，依赖序列长度及镜像位置；我们的C规则只依赖原字符串中左邻字符。这启发一个可证伪预测：给定正确前驱时C可能比R更能保持精确率，不能由RASP程序直接推断训练模型会学到该算法。Zhou等发现带位置索引的parity scratchpad可帮助长度泛化，而在mode中输出排序后的计数会增加任务难度并伤害泛化。我们的长度比较检验该启发，控制Filler和状态替换仍分别针对额外输出及状态使用。完整文献见末页。
Source: https://proceedings.mlr.press/v139/weiss21a/weiss21a-supp.pdf
-->

---
layout: none
title: "String task and supervision targets"
---

<!-- Slide 04: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="SETUP" :page="4" title="String task and supervision targets" caption="DATA8014 · Topic 4.6b · Group 22 / MedAI2" source="https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md" />
<div class="obj text" style="left:45.0px;top:145.0px;width:510.0px;height:25.45px;font-size:21.0px;font-weight:700;color:#465A82;">Training excludes adjacent R → C.</div>
<div class="obj text" style="left:45.0px;top:208.0px;width:510.0px;height:23.02px;font-size:19.0px;font-weight:700;">bdcdaabdca  → R  acdbaadcdb</div>
<div class="obj text" style="left:45.0px;top:245.0px;width:510.0px;height:23.02px;font-size:19.0px;font-weight:700;color:#E0522D;">acdbaadcdb  → C  acdbbadcdb</div>
<div class="obj text" style="left:45.0px;top:307.0px;width:505.0px;height:20.6px;font-size:17.0px;">R: reverse. C: change a to b when the original left neighbor is b.</div>
<div class="obj text" style="left:45.0px;top:352.0px;width:510.0px;height:18.18px;font-size:15.0px;">Direct:  acdbbadcdb</div>
<div class="obj text" style="left:45.0px;top:382.0px;width:510.0px;height:18.18px;font-size:15.0px;color:#465A82;">Filler:  ########## | acdbbadcdb</div>
<div class="obj text" style="left:45.0px;top:412.0px;width:510.0px;height:18.18px;font-size:15.0px;color:#E0522D;">State:  acdbaadcdb | acdbbadcdb</div>
<Artwork name="string-rule.png" alt="Illustration of the C rule changing adjacent letters ba to bb; explanatory artwork, not evidence." style="left:590.0px;top:167.5px;width:300.0px;height:225.0px;" />
</div>

<!--
主任务是字符串操作的未见组合；新增分析在模型支持的上下文内交叉比较训练内长度与更长输入。R反转；C同时把前一个字符为b的a变为b，首位不变。例子是执行器记录中的真实轨迹；图为示意图而非实验数据。Direct只监督答案，Filler与State均输出等长的中间段及答案。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md
-->

---
layout: none
title: "Decoder-only Transformer"
---

<!-- Slide 05: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="SETUP" :page="5" title="Decoder-only Transformer" caption="Length transfer varies input length (slide 9) · State placement varies the supervised step (slide 12)" source="" />
<div class="obj text" style="left:40.0px;top:100.0px;width:265.0px;height:13.33px;font-size:11.0px;color:#696C70;">d_model = 128  ·  pre-LN  ·  four decoder blocks</div>
<div class="obj shape" title="note-training" style="left:40.0px;top:128.0px;width:20.0px;height:20.0px;background:#DAA8A5;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">1</div>
<div class="obj text" style="left:66.0px;top:129.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Training targets</div>
<div class="obj text" style="left:66.0px;top:149.0px;width:215.0px;height:43.62px;font-size:12.0px;">Direct: answer only.<br>Filler: length-matched # + answer.<br>State: intermediate states + answer.</div>
<div class="obj shape" title="note-coverage" style="left:40.0px;top:210.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2a</div>
<div class="obj text" style="left:66.0px;top:211.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Training input coverage</div>
<div class="obj text" style="left:66.0px;top:231.0px;width:215.0px;height:29.08px;font-size:12.0px;">Narrow or Broad inputs;<br>R → C is held out.</div>
<div class="obj shape" title="note-position" style="left:40.0px;top:292.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2b</div>
<div class="obj text" style="left:66.0px;top:293.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Position encoding</div>
<div class="obj text" style="left:66.0px;top:313.0px;width:215.0px;height:29.08px;font-size:12.0px;">Learned absolute or segment-reset<br>2D position embeddings.</div>
<div class="obj shape" title="note-density" style="left:40.0px;top:374.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2c</div>
<div class="obj text" style="left:66.0px;top:375.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Target density</div>
<div class="obj text" style="left:66.0px;top:395.0px;width:215.0px;height:29.08px;font-size:12.0px;">Dense: every state. Coarse:<br>step 2 in 3–4-step programs.</div>
<div class="obj shape" title="note-reprompt" style="left:697.0px;top:128.0px;width:20.0px;height:20.0px;background:#A7CAE2;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">3</div>
<div class="obj text" style="left:723.0px;top:129.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Frozen re-prompt</div>
<div class="obj text" style="left:723.0px;top:149.0px;width:215.0px;height:29.08px;font-size:12.0px;">Run C on gold predecessor, or<br>reset each step to prior prediction.</div>
<div class="obj shape" title="note-edit" style="left:697.0px;top:210.0px;width:20.0px;height:20.0px;background:#F4C694;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">4a</div>
<div class="obj text" style="left:723.0px;top:211.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Inference intervention</div>
<div class="obj text" style="left:723.0px;top:231.0px;width:215.0px;height:29.08px;font-size:12.0px;">Edit the generated R-state prefix<br>and re-decode.</div>
<div class="obj shape" title="note-mask" style="left:697.0px;top:292.0px;width:20.0px;height:20.0px;background:#F4C694;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">4b</div>
<div class="obj text" style="left:723.0px;top:293.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Masked State attention</div>
<div class="obj text" style="left:723.0px;top:313.0px;width:215.0px;height:29.08px;font-size:12.0px;">Separate model blocks final queries<br>from trace keys in every layer.</div>
<div class="obj shape" title="note-register" style="left:697.0px;top:374.0px;width:20.0px;height:20.0px;background:#D0BAE6;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">5</div>
<div class="obj text" style="left:723.0px;top:375.0px;width:210.0px;height:16.96px;font-size:14.0px;font-weight:700;">Supplementary register task</div>
<div class="obj text" style="left:723.0px;top:395.0px;width:215.0px;height:43.62px;font-size:12.0px;">14 string / 22 register tokens.<br>Fresh decoder, own vocab and head;<br>held out: live MUL → ADD.</div>
<div class="obj text" style="left:40.0px;top:449.0px;width:67.0px;height:12.12px;font-size:10.0px;">Forward path</div>
<svg class="obj line" style="left:110.0px;top:456.0px;width:26.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="26.0" y2="0.0" stroke="#10172B" stroke-width="1" marker-end="url(#arrow-5)"/></svg>
<div class="obj text" style="left:40.0px;top:468.0px;width:85.0px;height:12.12px;font-size:10.0px;">Residual bypass</div>
<svg class="obj line" style="left:129.0px;top:475.0px;width:26.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="26.0" y2="0.0" stroke="#10172B" stroke-width="1.0"/></svg>
<div class="obj shape" title="decoder-frame" style="left:291.0px;top:165.0px;width:365.0px;height:225.0px;background:#F7F7F7;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:302.0px;top:167.0px;width:154.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Decoder block ×4</div>
<div class="obj text" style="left:563.0px;top:168.0px;width:70.0px;height:12.12px;font-size:10.0px;text-align:center;">pre-LN</div>
<div class="obj shape" title="input" style="left:316.0px;top:100.0px;width:315.0px;height:20.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj shape" title="loc-2a" style="left:320.0px;top:100.0px;width:19.0px;height:19.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2a</div>
<div class="obj shape" title="loc-reprompt" style="left:342.0px;top:100.0px;width:19.0px;height:19.0px;background:#A7CAE2;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">3</div>
<div class="obj shape" title="loc-4a" style="left:364.0px;top:100.0px;width:19.0px;height:19.0px;background:#F4C694;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">4a</div>
<div class="obj text" style="left:396.0px;top:102.0px;width:220.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Input token sequence</div>
<div class="obj shape" title="embedding" style="left:328.0px;top:133.0px;width:291.0px;height:26.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:335.0px;top:133.0px;width:277.0px;height:13.33px;font-size:11.0px;font-weight:700;text-align:center;">Token embedding + positional embedding</div>
<div class="obj text" style="left:335.0px;top:147.0px;width:277.0px;height:12.12px;font-size:10.0px;text-align:center;">2D: token + segment + local offset</div>
<div class="obj shape" title="loc-2b" style="left:629.0px;top:136.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2b</div>
<div class="obj shape" title="ln1" style="left:371.0px;top:187.0px;width:205.0px;height:19.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:189.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">LayerNorm</div>
<div class="obj shape" title="attention" style="left:371.0px;top:219.0px;width:205.0px;height:30.0px;background:#B3D1E6;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:220.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Causal self-attention</div>
<div class="obj text" style="left:375.0px;top:234.0px;width:197.0px;height:12.12px;font-size:10.0px;text-align:center;">Q, K, V  ·  4 heads</div>
<div class="obj shape" title="loc-4b" style="left:586.0px;top:224.0px;width:20.0px;height:20.0px;background:#F4C694;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">4b</div>
<div class="obj shape" title="add-attention" style="left:465.0px;top:262.0px;width:17.0px;height:17.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:50%;"></div>
<div class="obj text" style="left:465.0px;top:262.0px;width:17.0px;height:16.96px;font-size:14.0px;font-weight:700;text-align:center;">+</div>
<div class="obj shape" title="ln2" style="left:371.0px;top:292.0px;width:205.0px;height:19.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:294.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">LayerNorm</div>
<div class="obj shape" title="ffn" style="left:371.0px;top:324.0px;width:205.0px;height:30.0px;background:#B3D1E6;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:325.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Feed-forward network</div>
<div class="obj text" style="left:375.0px;top:339.0px;width:197.0px;height:12.12px;font-size:10.0px;text-align:center;">128 → 512 → 128  ·  GELU</div>
<div class="obj shape" title="add-ffn" style="left:465.0px;top:367.0px;width:17.0px;height:17.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:50%;"></div>
<div class="obj text" style="left:465.0px;top:367.0px;width:17.0px;height:16.96px;font-size:14.0px;font-weight:700;text-align:center;">+</div>
<div class="obj shape" title="final-ln" style="left:371.0px;top:399.0px;width:205.0px;height:19.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:401.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Final LayerNorm</div>
<div class="obj shape" title="vocab-head" style="left:371.0px;top:431.0px;width:205.0px;height:20.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:433.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Linear vocabulary head</div>
<div class="obj shape" title="loc-register" style="left:586.0px;top:431.0px;width:20.0px;height:20.0px;background:#D0BAE6;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">5</div>
<div class="obj shape" title="logits" style="left:371.0px;top:464.0px;width:205.0px;height:20.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj text" style="left:375.0px;top:466.0px;width:197.0px;height:14.54px;font-size:12.0px;font-weight:700;text-align:center;">Next-token logits</div>
<div class="obj shape" title="loss" style="left:697.0px;top:462.0px;width:221.0px;height:24.0px;background:#FFFFFF;border:1px solid #10172B;border-radius:4px;"></div>
<div class="obj shape" title="loc-training" style="left:704.0px;top:464.0px;width:18.0px;height:18.0px;background:#DAA8A5;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">1</div>
<div class="obj shape" title="loc-2c" style="left:726.0px;top:464.0px;width:18.0px;height:18.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2c</div>
<div class="obj text" style="left:749.0px;top:462.0px;width:165.0px;height:13.33px;font-size:11.0px;font-weight:700;text-align:center;">Training targets / loss</div>
<div class="obj text" style="left:749.0px;top:475.0px;width:165.0px;height:10.91px;font-size:9.0px;text-align:center;">Logits + labels → cross-entropy</div>
<svg class="obj line" style="left:473.5px;top:120.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:159.0px;width:1.0px;height:28.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="28.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:206.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:249.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:279.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:311.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:354.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:384.0px;width:1.0px;height:15.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="15.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:418.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:451.0px;width:1.0px;height:13.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="13.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:576.0px;top:474.0px;width:121.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="121.0" y2="0.0" stroke="#10172B" stroke-width="1.2" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:339.0px;top:184.0px;width:134.5px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="134.5" y2="0.0" stroke="#10172B" stroke-width="0.5"/></svg>
<svg class="obj line" style="left:339.0px;top:184.0px;width:1.0px;height:86.5px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="86.5" stroke="#10172B" stroke-width="0.5"/></svg>
<svg class="obj line" style="left:339.0px;top:270.5px;width:126.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="126.0" y2="0.0" stroke="#10172B" stroke-width="1" marker-end="url(#arrow-5)"/></svg>
<svg class="obj line" style="left:473.5px;top:285.0px;width:136.5px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="136.5" y2="0.0" stroke="#10172B" stroke-width="0.5"/></svg>
<svg class="obj line" style="left:610.0px;top:285.0px;width:1.0px;height:90.5px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="90.5" stroke="#10172B" stroke-width="0.5"/></svg>
<svg class="obj line" style="left:482.0px;top:375.5px;width:128.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="128.0" y1="0" x2="0" y2="0.0" stroke="#10172B" stroke-width="1" marker-end="url(#arrow-5)"/></svg>
<div class="obj text" style="left:296.0px;top:228.0px;width:42.0px;height:10.91px;font-size:9.0px;">residual</div>
<div class="obj text" style="left:612.0px;top:330.0px;width:43.0px;height:10.91px;font-size:9.0px;">residual</div>
</div>

<!--
Markers 2a, 2b and 2c show where we vary training coverage, position encoding and target density. The prefix edit (4a) and masked attention (4b) test whether the decoder uses its intermediate state.

2a、2b、2c 分别标出训练覆盖范围、位置编码和监督密度。4a 改写中间状态，4b 屏蔽对它的注意力，用来检验模型是否依赖这一状态。

Length transfer varies input length (slide 9); state placement varies the supervised step (slide 12). 长度迁移改变输入长度（第9页）；状态位置改变受监督的步骤（第12页）。
-->

---
layout: none
title: "F0 string replication varies sharply by seed"
---

<!-- Slide 06: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="RESULTS" :page="6" title="F0 string replication varies sharply by seed" caption="Original F0 replication · 10 matched seeds · weighted held-out answer EM" source="https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/f0-ten-seed-replication-20261125/results.md" />
<div class="obj text" style="left:71.0px;top:138.0px;width:794.0px;height:18.18px;font-size:15.0px;font-weight:700;">Original learned-absolute positions; each row is one paired seed.</div>
<div class="obj text" style="left:260.0px;top:168.0px;width:70.0px;height:13.33px;font-size:11.0px;color:#696C70;">0%</div>
<div class="obj text" style="left:520.0px;top:168.0px;width:70.0px;height:13.33px;font-size:11.0px;color:#696C70;">50%</div>
<div class="obj text" style="left:780.0px;top:168.0px;width:70.0px;height:13.33px;font-size:11.0px;color:#696C70;">100%</div>
<svg class="obj line" style="left:270.0px;top:193.0px;width:520.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="520.0" y2="0.0" stroke="#696C70" stroke-width="1.0"/></svg>
<div class="obj text" style="left:45.0px;top:202.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">109972</div>
<svg class="obj line" style="left:512.79px;top:210.0px;width:16.9px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="16.9" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:512.79px;top:210.0px;width:1.66px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="1.66" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 21" style="left:525.69px;top:204.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 22" style="left:508.79px;top:208.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 23" style="left:509.95px;top:205.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:222.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">138782</div>
<svg class="obj line" style="left:496.56px;top:230.0px;width:100.93px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="100.93" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:597.5px;top:230.0px;width:115.54px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="115.54" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 27" style="left:492.56px;top:224.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 28" style="left:593.5px;top:228.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 29" style="left:708.54px;top:225.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:242.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">290379</div>
<svg class="obj line" style="left:494.33px;top:250.0px;width:87.62px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="87.62" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:480.29px;top:250.0px;width:101.66px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="101.66" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 33" style="left:490.33px;top:244.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 34" style="left:577.95px;top:248.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 35" style="left:475.79px;top:245.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:262.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">356837</div>
<svg class="obj line" style="left:490.43px;top:270.0px;width:18.36px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="18.36" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:490.43px;top:270.0px;width:175.03px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="175.03" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 39" style="left:504.78px;top:264.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 40" style="left:486.43px;top:268.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 41" style="left:660.96px;top:265.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:282.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">430356</div>
<svg class="obj line" style="left:455.43px;top:290.0px;width:98.75px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="98.75" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:516.06px;top:290.0px;width:38.12px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="38.12" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 45" style="left:451.43px;top:284.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 46" style="left:550.18px;top:288.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 47" style="left:511.56px;top:285.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:302.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">515983</div>
<svg class="obj line" style="left:437.54px;top:310.0px;width:70.46px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="70.46" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:508.0px;top:310.0px;width:198.85px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="198.85" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 51" style="left:433.54px;top:304.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 52" style="left:504.0px;top:308.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 53" style="left:702.35px;top:305.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:322.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">574653</div>
<svg class="obj line" style="left:496.46px;top:330.0px;width:18.04px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="18.04" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:489.13px;top:330.0px;width:25.38px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="25.38" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 57" style="left:492.46px;top:324.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 58" style="left:510.5px;top:328.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 59" style="left:484.63px;top:325.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:342.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">646456</div>
<svg class="obj line" style="left:476.02px;top:350.0px;width:70.04px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="70.04" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:521.42px;top:350.0px;width:24.65px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="24.65" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 63" style="left:472.02px;top:344.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 64" style="left:542.07px;top:348.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 65" style="left:516.92px;top:345.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:362.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">687998</div>
<svg class="obj line" style="left:488.19px;top:370.0px;width:45.08px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="45.08" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:488.19px;top:370.0px;width:15.34px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="15.34" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 69" style="left:529.28px;top:364.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 70" style="left:484.19px;top:368.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 71" style="left:499.03px;top:365.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:382.0px;width:120.0px;height:14.54px;font-size:12.0px;color:#696C70;">985617</div>
<svg class="obj line" style="left:545.03px;top:390.0px;width:2.55px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="2.55" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:413.42px;top:390.0px;width:134.16px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="134.16" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 75" style="left:541.03px;top:384.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 76" style="left:543.58px;top:388.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 77" style="left:408.92px;top:385.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:71.0px;top:425.0px;width:834.0px;height:16.96px;font-size:14.0px;font-weight:700;">Dark: Direct   Blue: Filler   Rust: State  ·  State range 27.58–85.20%; wins both in 3/10.</div>
<div class="obj shape" title="result-position-f0" style="left:45.0px;top:138.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2b</div>
<div class="obj shape" title="result-targets-f0" style="left:45.0px;top:425.0px;width:20.0px;height:20.0px;background:#DAA8A5;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">1</div>
</div>

<!--
独立十个配对seed的原F0复现，固定更新，heldout加权最终答案EM。每一行的三个模型共享seed：State范围27.58至85.20%，State超过Direct和Filler共3/10 seed。配对点展示全部30个模型；均值和样本标准差不是置信区间。实验不能改写原三seed未过稳定性判据的结果。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/f0-ten-seed-replication-20261125/results.md
-->

---
layout: none
title: "Broad 2D State beats both controls on all 3 seeds"
---

<!-- Slide 07: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="RESULTS" :page="7" title="Broad 2D State beats both controls on all 3 seeds" caption="Fresh held-out strings · 15,552 rows/model · paired seeds 102–104" source="https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md" />
<div class="obj text" style="left:71.0px;top:137.0px;width:814.0px;height:18.18px;font-size:15.0px;font-weight:700;">2D = separate within-state and state-index positions · held-out EM (%)</div>
<div class="obj text" style="left:235.0px;top:172.0px;width:70.0px;height:13.33px;font-size:11.0px;color:#696C70;">0</div>
<div class="obj text" style="left:500.0px;top:172.0px;width:70.0px;height:13.33px;font-size:11.0px;color:#696C70;">50</div>
<div class="obj text" style="left:760.0px;top:172.0px;width:70.0px;height:13.33px;font-size:11.0px;color:#696C70;">100</div>
<svg class="obj line" style="left:250.0px;top:196.0px;width:530.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="530.0" y2="0.0" stroke="#696C70" stroke-width="1.0"/></svg>
<div class="obj text" style="left:45.0px;top:216.0px;width:130.0px;height:16.96px;font-size:14.0px;color:#696C70;">Seed 102</div>
<svg class="obj line" style="left:361.19px;top:225.0px;width:397.82px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="397.82" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 20" style="left:379.91px;top:216.5px;width:9.0px;height:9.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 21" style="left:356.69px;top:224.5px;width:9.0px;height:9.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 22" style="left:754.01px;top:220.0px;width:10.0px;height:10.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:254.0px;width:130.0px;height:16.96px;font-size:14.0px;color:#696C70;">Seed 103</div>
<svg class="obj line" style="left:451.45px;top:263.0px;width:328.55px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="328.55" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 25" style="left:505.62px;top:254.5px;width:9.0px;height:9.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 26" style="left:446.95px;top:262.5px;width:9.0px;height:9.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 27" style="left:775.0px;top:258.0px;width:10.0px;height:10.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:292.0px;width:130.0px;height:16.96px;font-size:14.0px;color:#696C70;">Seed 104</div>
<svg class="obj line" style="left:327.06px;top:301.0px;width:452.41px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="452.41" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 30" style="left:497.52px;top:292.5px;width:9.0px;height:9.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 31" style="left:322.56px;top:300.5px;width:9.0px;height:9.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 32" style="left:774.47px;top:296.0px;width:10.0px;height:10.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:71.0px;top:325.0px;width:834.0px;height:15.75px;font-size:13.0px;">Dark: Direct     Blue: Filler     Rust: State</div>
<div class="obj text" style="left:45.0px;top:354.0px;width:860.0px;height:18.18px;font-size:15.0px;font-weight:700;">Deleting C from first RC changes answer: 39.31% of panel weight</div>
<div class="obj text" style="left:45.0px;top:385.0px;width:860.0px;height:18.18px;font-size:15.0px;">State 93.46–100% · Direct 9.22–22.45% · Filler 3.55–17.72%</div>
<div class="obj text" style="left:45.0px;top:432.0px;width:870.0px;height:16.96px;font-size:14.0px;color:#696C70;">Same Broad training data; fresh inputs and different seed cohort. Encoding is not isolated.</div>
<div class="obj shape" title="result-position-2d" style="left:45.0px;top:137.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2b</div>
<div class="obj shape" title="result-targets-2d" style="left:45.0px;top:324.0px;width:20.0px;height:20.0px;background:#DAA8A5;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">1</div>
</div>

<!--
字符串Broad 2D fresh heldout：每模型15552行，seed102、103、104配对。State分别96.04、100.00、99.90；Direct为25.36、49.08、47.55；Filler为20.98、38.01、14.54。所有三个State均超过两个对照；新输入不构成新训练seed。原F0独立十seed复现只有3/10同时胜过两对照。例子中真实目标：Direct只输出最终串，Filler使用十个#和分隔符，State输出R状态和分隔符；EOS省略。目标长度匹配不保证FLOPs或固定更新下Direct目标token相等。F0和2D使用不同seed队列与测试输入，不能将差异单独归因于位置编码。首个RC的C影响最终答案的子集占fresh面板权重39.31%，不是样本比例；State在该子集93.46–100%，Direct 9.22–22.45%，Filler 3.55–17.72%，均为三seed范围。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md
-->

---
layout: none
title: "Coverage and sparse states show conditional effects"
---

<!-- Slide 08: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="RESULTS" :page="8" title="Coverage and sparse states show conditional effects" caption="String held-out · 3 paired seeds · weighted answer EM" source="https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/tables.md" />
<div class="obj text" style="left:71.0px;top:138.0px;width:384.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">COVERAGE · STATE ONLY</div>
<div class="obj text" style="left:546.0px;top:138.0px;width:364.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#E0522D;">SPARSE TARGETS</div>
<div class="obj text" style="left:45.0px;top:170.0px;width:430.0px;height:16.96px;font-size:14.0px;">Coverage = which training contexts include C; each dot a seed</div>
<div class="obj text" style="left:165.0px;top:192.0px;width:65.0px;height:13.33px;font-size:11.0px;color:#696C70;">0%</div>
<div class="obj text" style="left:420.0px;top:192.0px;width:65.0px;height:13.33px;font-size:11.0px;color:#696C70;">100%</div>
<div class="obj text" style="left:45.0px;top:213.0px;width:120.0px;height:18.18px;font-size:15.0px;">k = 0</div>
<svg class="obj line" style="left:170.0px;top:222.0px;width:275.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="275.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 20" style="left:165.62px;top:213.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 21" style="left:165.7px;top:217.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 22" style="left:165.5px;top:221.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:275.0px;width:120.0px;height:18.18px;font-size:15.0px;">TC-only</div>
<svg class="obj line" style="left:170.0px;top:284.0px;width:275.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="275.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 25" style="left:377.0px;top:275.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 26" style="left:317.36px;top:279.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 27" style="left:440.34px;top:283.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:337.0px;width:120.0px;height:18.18px;font-size:15.0px;">Broad</div>
<svg class="obj line" style="left:170.0px;top:346.0px;width:275.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="275.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 30" style="left:430.02px;top:337.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 31" style="left:440.5px;top:341.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 32" style="left:440.08px;top:345.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:520.0px;top:172.0px;width:380.0px;height:18.18px;font-size:15.0px;">One state at step 2; matched filler</div>
<div class="obj text" style="left:520.0px;top:225.0px;width:390.0px;height:20.6px;font-size:17.0px;font-weight:700;">Seam cut · State 62.36% / Filler 8.91%</div>
<div class="obj text" style="left:520.0px;top:270.0px;width:390.0px;height:16.96px;font-size:14.0px;color:#696C70;">4,608 rows / model</div>
<div class="obj text" style="left:520.0px;top:325.0px;width:390.0px;height:20.6px;font-size:17.0px;font-weight:700;">Uncut · State 37.22% / Filler 22.99%</div>
<div class="obj text" style="left:520.0px;top:370.0px;width:390.0px;height:16.96px;font-size:14.0px;color:#696C70;">10,368 rows / model</div>
<div class="obj text" style="left:45.0px;top:440.0px;width:870.0px;height:16.96px;font-size:14.0px;">Training mixtures differ; seam groups use different templates. Neither contrast isolates a cause.</div>
<div class="obj shape" title="result-coverage" style="left:45.0px;top:137.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2a</div>
<div class="obj shape" title="result-density-sparse" style="left:520.0px;top:137.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2c</div>
</div>

<!--
共同纯RC模板：k=0、TC-only、Broad下State三个seed分别为0.044/0.073/0%、76.908/55.222/99.942%、96.190/100/99.848%。训练集也改变C频率和位置，不能分离覆盖因素。Coarse State和Coarse Filler在接缝切中组为62.36%与8.91%，未切中组37.22%与22.99%；每seed分别4608和10368例。两个组是不同模板，差异不是状态位置的随机因果效应。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/tables.md
-->

---
layout: none
title: "Long answers stop after 16 characters"
---

<!-- Slide 09: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="RESULTS" :page="9" title="Long answers stop after 16 characters" caption="Frozen Broad 2D State · seeds 102–104 · exact match" source="https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json" />
<div class="obj text" style="left:45.0px;top:137.0px;width:860.0px;height:18.18px;font-size:15.0px;font-weight:700;">Broad 2D State · exact matches / 192 per seed; ranges across three models</div>
<div class="obj text" style="left:45.0px;top:177.0px;width:200.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#696C70;">Input length</div>
<div class="obj text" style="left:260.0px;top:177.0px;width:140.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#696C70;">R alone</div>
<div class="obj text" style="left:415.0px;top:177.0px;width:160.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#696C70;">C on gold R</div>
<div class="obj text" style="left:600.0px;top:177.0px;width:135.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#696C70;">Free RC</div>
<div class="obj text" style="left:750.0px;top:177.0px;width:155.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#696C70;">Seen TC / RT</div>
<svg class="obj line" style="left:45.0px;top:205.0px;width:865.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="865.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj text" style="left:45.0px;top:222.0px;width:200.0px;height:20.6px;font-size:17.0px;font-weight:700;">14–16 · in range</div>
<div class="obj text" style="left:260.0px;top:222.0px;width:140.0px;height:20.6px;font-size:17.0px;font-weight:700;">188–192</div>
<div class="obj text" style="left:415.0px;top:222.0px;width:160.0px;height:20.6px;font-size:17.0px;font-weight:700;">191–192</div>
<div class="obj text" style="left:600.0px;top:222.0px;width:135.0px;height:20.6px;font-size:17.0px;font-weight:700;">186–192</div>
<div class="obj text" style="left:750.0px;top:222.0px;width:155.0px;height:20.6px;font-size:17.0px;font-weight:700;">188–192</div>
<div class="obj text" style="left:45.0px;top:260.0px;width:200.0px;height:20.6px;font-size:17.0px;font-weight:700;color:#E0522D;">17–19 · longer</div>
<div class="obj text" style="left:260.0px;top:260.0px;width:140.0px;height:20.6px;font-size:17.0px;font-weight:700;color:#E0522D;">0</div>
<div class="obj text" style="left:415.0px;top:260.0px;width:160.0px;height:20.6px;font-size:17.0px;font-weight:700;color:#E0522D;">0</div>
<div class="obj text" style="left:600.0px;top:260.0px;width:135.0px;height:20.6px;font-size:17.0px;font-weight:700;color:#E0522D;">0</div>
<div class="obj text" style="left:750.0px;top:260.0px;width:155.0px;height:20.6px;font-size:17.0px;font-weight:700;color:#E0522D;">0</div>
<svg class="obj line" style="left:45.0px;top:306.0px;width:865.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="865.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj text" style="left:45.0px;top:322.0px;width:860.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">POST-HOC 16-CHARACTER DIAGNOSTIC · not full exact match</div>
<div class="obj text" style="left:45.0px;top:356.0px;width:860.0px;height:19.39px;font-size:16.0px;">R equals reverse(first 16 of input): 187 / 192 / 191 of 192</div>
<div class="obj text" style="left:45.0px;top:390.0px;width:860.0px;height:19.39px;font-size:16.0px;">C on gold R equals first 16 of correct C: 184 / 192 / 192 of 192</div>
<div class="obj text" style="left:45.0px;top:438.0px;width:860.0px;height:16.96px;font-size:14.0px;color:#696C70;">On long RC, Direct and Filler also scored 0/192 per seed. State scored 0/192 even with the correct reversal.</div>
<div class="obj shape" title="result-gold-predecessor" style="left:390.0px;top:176.0px;width:20.0px;height:20.0px;background:#A7CAE2;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">3</div>
</div>

<!--
同一批Broad 2D State冻结权重，seed 102、103、104；每个长度组每模型每任务192例，每种长度64例，C在每个长度组有96个活跃例。训练范围内长度14至16的新输入：R单步188、192、192；给定正确R的孤立C为191、192、192；自由RC为186、192、192；已见TC和RT范围188至192，分母均为192。长度17至19时这些完整EM全为0，原上下文给正确R前缀的RC也为0。所有长输入的终答均在16字符后终止；长RC上Direct和Filler每seed也均为0/192，即使给State正确R前缀也为0/192。自由RC轨迹包含两个16字符段及分隔符。事后前16字符诊断：长R中187、192、191例等于输入前16字符的反转，但都不等于完整正确反转的前16字符；正确R前驱下的C有184、192、192例与正确C答案前16字符一致。seed102的17字符例子：输入baabdaaaabbabdacc，正确R为ccadbabbaaaadbaab，生成cadbabbaaaadbaab，即前16字符的反转。该诊断不等于完整任务成功；预测没有在完整EM上得到支持。长输入相对位置17至19未见于非填充训练序列，最大总长度67低于模型支持的128。换输入是评估而非独立训练。
Source: https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json
-->

---
layout: none
title: "String state edits change continuations"
---

<!-- Slide 10: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="RESULTS" :page="10" title="String state edits change continuations" caption="String · 1,067 shared correct-prefix cases · 3 paired seeds" source="https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md" />
<div class="obj text" style="left:71.0px;top:145.0px;width:824.0px;height:20.6px;font-size:17.0px;font-weight:700;">Same one-character state edit · oracle final answer must change</div>
<div class="obj text" style="left:45.0px;top:200.0px;width:460.0px;height:23.02px;font-size:19.0px;font-weight:700;">State sees edited prefix</div>
<div class="obj text" style="left:45.0px;top:240.0px;width:450.0px;height:31.5px;font-size:26.0px;font-weight:700;color:#E0522D;">98.27% follows edit</div>
<div class="obj text" style="left:71.0px;top:315.0px;width:434.0px;height:23.02px;font-size:19.0px;font-weight:700;">Masked final query cannot see it</div>
<div class="obj text" style="left:45.0px;top:355.0px;width:450.0px;height:31.5px;font-size:26.0px;font-weight:700;color:#465A82;">0.02% follows edit</div>
<Artwork name="state-access.png" alt="Token sequence with its middle-state window visible or covered; conceptual illustration." style="left:560.0px;top:180.0px;width:330.0px;height:220.0px;" />
<div class="obj text" style="left:45.0px;top:442.0px;width:840.0px;height:16.96px;font-size:14.0px;color:#696C70;">Follow = exact agreement with the edited-state oracle answer.</div>
<div class="obj shape" title="result-state-edit" style="left:45.0px;top:145.0px;width:20.0px;height:20.0px;background:#F4C694;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">4a</div>
<div class="obj shape" title="result-masked-attention" style="left:45.0px;top:316.0px;width:20.0px;height:20.0px;background:#F4C694;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">4b</div>
</div>

<!--
在首次RC的R输出处，对六个模型共同正确前缀的1067个案例进行单字符干预。State反事实跟随率98.27%，Masked为0.02%，均为三配对seed的加权均值。Masked最终答案query被屏蔽，不能读取中间段。跟随要求最终答案精确匹配改写状态后的执行器答案。插图仅为示意；不能推广为所有自然轨迹忠实。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md
-->

---
layout: none
title: "Register programs provide secondary validation"
---

<!-- Slide 11: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="RESULTS" :page="11" title="Register programs provide secondary validation" caption="Register replication · 6 paired seeds · 6,144 held-out rows/model" source="https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md" />
<div class="obj text" style="left:71.0px;top:140.0px;width:464.0px;height:18.18px;font-size:15.0px;font-weight:700;">Held-out live MUL → ADD · exact match</div>
<div class="obj text" style="left:185.0px;top:172.0px;width:45.0px;height:13.33px;font-size:11.0px;color:#696C70;">0%</div>
<div class="obj text" style="left:430.0px;top:172.0px;width:55.0px;height:13.33px;font-size:11.0px;color:#696C70;">100%</div>
<div class="obj text" style="left:45.0px;top:202.0px;width:50.0px;height:15.75px;font-size:13.0px;color:#696C70;">45</div>
<svg class="obj line" style="left:252.38px;top:210.0px;width:7.77px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="7.77" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:260.15px;top:210.0px;width:153.35px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="153.35" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 19" style="left:248.38px;top:204.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 20" style="left:256.15px;top:208.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 21" style="left:409.0px;top:205.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:236.0px;width:50.0px;height:15.75px;font-size:13.0px;color:#696C70;">46</div>
<svg class="obj line" style="left:268.73px;top:244.0px;width:15.72px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="15.72" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:268.73px;top:244.0px;width:154.62px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="154.62" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 25" style="left:280.45px;top:238.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 26" style="left:264.73px;top:242.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 27" style="left:418.85px;top:239.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:270.0px;width:50.0px;height:15.75px;font-size:13.0px;color:#696C70;">47</div>
<svg class="obj line" style="left:259.45px;top:278.0px;width:34.55px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="34.55" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:259.45px;top:278.0px;width:154.3px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="154.3" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 31" style="left:290.0px;top:272.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 32" style="left:255.45px;top:276.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 33" style="left:409.25px;top:273.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:304.0px;width:50.0px;height:15.75px;font-size:13.0px;color:#696C70;">48</div>
<svg class="obj line" style="left:258.65px;top:312.0px;width:22.77px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="22.77" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:258.65px;top:312.0px;width:144.02px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="144.02" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 37" style="left:277.42px;top:306.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 38" style="left:254.65px;top:310.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 39" style="left:398.17px;top:307.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:338.0px;width:50.0px;height:15.75px;font-size:13.0px;color:#696C70;">49</div>
<svg class="obj line" style="left:242.65px;top:346.0px;width:37.23px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="37.23" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:242.65px;top:346.0px;width:148.15px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="148.15" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 43" style="left:275.88px;top:340.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 44" style="left:238.65px;top:344.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 45" style="left:386.3px;top:341.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:45.0px;top:372.0px;width:50.0px;height:15.75px;font-size:13.0px;color:#696C70;">50</div>
<svg class="obj line" style="left:239.07px;top:380.0px;width:14.58px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="14.58" y1="0" x2="0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<svg class="obj line" style="left:239.07px;top:380.0px;width:196.73px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="196.73" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj shape" title="椭圆 49" style="left:249.65px;top:374.0px;width:8.0px;height:8.0px;background:#10172B;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 50" style="left:235.07px;top:378.0px;width:8.0px;height:8.0px;background:#465A82;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj shape" title="椭圆 51" style="left:431.3px;top:375.5px;width:9.0px;height:9.0px;background:#E0522D;border:1px solid transparent;border-radius:50%;"></div>
<div class="obj text" style="left:71.0px;top:405.0px;width:454.0px;height:15.75px;font-size:13.0px;color:#696C70;">Dark: Direct   Blue: Filler   Rust: State</div>
<div class="obj text" style="left:45.0px;top:435.0px;width:480.0px;height:16.96px;font-size:14.0px;font-weight:700;">State &gt; both in 6/6. Means: State 89.33% · Direct 33.72% · Filler 25.91%</div>
<svg class="obj line" style="left:535.0px;top:145.0px;width:1.0px;height:300.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="0.0" y2="300.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj text" style="left:570.0px;top:145.0px;width:325.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">CONTROLLED EDIT · MOD 7</div>
<div class="obj text" style="left:570.0px;top:180.0px;width:330.0px;height:23.02px;font-size:19.0px;font-weight:700;">After step 2: [6, 0, 5]</div>
<div class="obj text" style="left:570.0px;top:220.0px;width:335.0px;height:19.39px;font-size:16.0px;">Final R1 = (R0 + R2) mod 7 = 4</div>
<div class="obj text" style="left:570.0px;top:275.0px;width:335.0px;height:19.39px;font-size:16.0px;font-weight:700;color:#E0522D;">R2 → 6 gives 5; R1 → 1 still gives 4.</div>
<Artwork name="register-bank.png" alt="Three registers containing six, zero and five; explanatory artwork, not evidence." style="left:660.0px;top:325.0px;width:140.0px;height:105.0px;" />
<div class="obj text" style="left:570.0px;top:445.0px;width:325.0px;height:15.75px;font-size:13.0px;color:#696C70;">Seen baselines were not fully fitted.</div>
<div class="obj shape" title="result-register" style="left:45.0px;top:140.0px;width:20.0px;height:20.0px;background:#D0BAE6;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">5</div>
<div class="obj shape" title="result-register-targets" style="left:45.0px;top:404.0px;width:20.0px;height:20.0px;background:#DAA8A5;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">1</div>
</div>

<!--
六个新paired seeds 45至50每模型6144 heldout行，State分别89.40、93.34、89.50、85.07、80.32、98.32，均超过对应Direct和Filler；均值分别89.33、33.72、25.91%。Direct和Filler的seen均值72.66%、65.55%，拟合不充分，不能将收益全部归因组合泛化。另一个干预面板的程序初态[0,0,5]，第二步后[6,0,5]，最终R1=(R0+R2) mod7=4；改变R2到6使答案5，改变被覆盖的旧R1不改变答案。该干预来自另两份30k发现seed43和44的checkpoint，不属于六seed复制中的因果统计。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md
-->

---
layout: none
title: "A state after step 1 helps on this held-out panel"
---

<!-- Slide 12: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="DISCUSSION" :page="12" title="A state after step 1 helps on this held-out panel" caption="New matched triplets · weighted held-out final EM · 6,912 rows/model" source="https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json" />
<div class="obj text" style="left:45.0px;top:140.0px;width:860.0px;height:19.39px;font-size:16.0px;font-weight:700;">Same 4,091 training examples and order · 6,000 updates per model</div>
<div class="obj text" style="left:71.0px;top:178.0px;width:435.0px;height:18.18px;font-size:15.0px;">Step 1, step 2 or shared length-matched Filler</div>
<svg class="obj line" style="left:45.0px;top:220.0px;width:865.0px;height:1.0px;overflow:visible" aria-hidden="true"><line x1="0" y1="0" x2="865.0" y2="0.0" stroke="#C1C8CD" stroke-width="1.0"/></svg>
<div class="obj text" style="left:45.0px;top:238.0px;width:140.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#696C70;">SEED</div>
<div class="obj text" style="left:210.0px;top:238.0px;width:190.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#E0522D;">STEP 1</div>
<div class="obj text" style="left:415.0px;top:238.0px;width:180.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">STEP 2</div>
<div class="obj text" style="left:610.0px;top:238.0px;width:215.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#696C70;">SHARED FILLER</div>
<div class="obj text" style="left:45.0px;top:273.0px;width:140.0px;height:20.6px;font-size:17.0px;font-weight:700;">102</div>
<div class="obj text" style="left:210.0px;top:273.0px;width:190.0px;height:21.81px;font-size:18px;font-weight:700;color:#E0522D;">65.75%</div>
<div class="obj text" style="left:415.0px;top:273.0px;width:180.0px;height:21.81px;font-size:18px;font-weight:700;color:#465A82;">1.21%</div>
<div class="obj text" style="left:610.0px;top:273.0px;width:215.0px;height:21.81px;font-size:18px;font-weight:700;">13.61%</div>
<div class="obj text" style="left:45.0px;top:315.0px;width:140.0px;height:20.6px;font-size:17.0px;font-weight:700;">103</div>
<div class="obj text" style="left:210.0px;top:315.0px;width:190.0px;height:21.81px;font-size:18px;font-weight:700;color:#E0522D;">66.97%</div>
<div class="obj text" style="left:415.0px;top:315.0px;width:180.0px;height:21.81px;font-size:18px;font-weight:700;color:#465A82;">0.10%</div>
<div class="obj text" style="left:610.0px;top:315.0px;width:215.0px;height:21.81px;font-size:18px;font-weight:700;">16.44%</div>
<div class="obj text" style="left:45.0px;top:357.0px;width:140.0px;height:20.6px;font-size:17.0px;font-weight:700;">104</div>
<div class="obj text" style="left:210.0px;top:357.0px;width:190.0px;height:21.81px;font-size:18px;font-weight:700;color:#E0522D;">32.07%</div>
<div class="obj text" style="left:415.0px;top:357.0px;width:180.0px;height:21.81px;font-size:18px;font-weight:700;color:#465A82;">11.03%</div>
<div class="obj text" style="left:610.0px;top:357.0px;width:215.0px;height:21.81px;font-size:18px;font-weight:700;">3.66%</div>
<div class="obj text" style="left:45.0px;top:414.0px;width:860.0px;height:18.18px;font-size:15.0px;font-weight:700;">Step 1 − step 2: +64.54, +66.87, +21.04 pp. Effect is specific to this panel and budget.</div>
<div class="obj shape" title="result-placement-targets" style="left:45.0px;top:178.0px;width:20.0px;height:20.0px;background:#DAA8A5;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">1</div>
<div class="obj shape" title="result-placement-density" style="left:520.0px;top:178.0px;width:20.0px;height:20.0px;background:#C4DAB0;border:1px solid transparent;border-radius:50%;font-size:11.0px;font-weight:700;text-align:center;">2c</div>
<div class="obj text" style="left:546.0px;top:178.0px;width:364.0px;height:18.18px;font-size:15.0px;">Density fixed at one intermediate segment</div>
</div>

<!--
新训练的三组配对seed 102、103、104共享4091条RC-free训练例及顺序，每模型6000次更新；一个状态加终答，状态分别监督在第1步或第2步。保长操作令状态长度相同，共享一个等长Filler。评估同一别名审计的heldout面板，每模型6912行，RC位于第1、2步。逐seed加权终答EM：step1为65.75、66.97、32.07%，step2为1.21、0.10、11.03%，共享Filler为13.61、16.44、3.66%；step1减step2为64.54、66.87、21.04个百分点。删去目标C会改变答案的2434行上，step1也在三个seed领先。每模型20736行seen评估中step2在seed102和104超过step1，因此效果依赖测试组合。此前接缝切中与未切中组使用不同模板，不能隔离位置；新实验在同一测试面板比较独立训练的监督策略，但step1学习首个基本操作，而step2在测试时必须写出已组合的RC，所以结果不能归因于单一推理机制，且只支持该面板与训练预算。
Source: https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json
-->

---
layout: none
title: "References"
---

<!-- Slide 13: each object below is independently editable. -->
<div class="deck-canvas">
<DeckFrame section="REFERENCES" :page="13" title="References" caption="Full publication citations · click titles to open" source="" />
<a class="obj text" href="https://proceedings.mlr.press/v139/weiss21a.html" style="left:45.0px;top:132.0px;width:870.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#465A82;">Weiss, Goldberg &amp; Yahav (2021). Thinking Like Transformers. ICML / PMLR 139.</a>
<a class="obj text" href="https://proceedings.iclr.cc/paper_files/paper/2024/file/45ed1a72597594c097152ef9cc187762-Paper-Conference.pdf" style="left:45.0px;top:186.0px;width:870.0px;height:18.18px;font-size:15.0px;font-weight:700;color:#465A82;">Zhou et al. (2024). What Algorithms Can Transformers Learn? A Study in Length Generalization. ICLR.</a>
<a class="obj text" href="https://arxiv.org/abs/2112.00114" style="left:45.0px;top:245.0px;width:870.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">Nye et al. (2021). Show Your Work: Scratchpads for Intermediate Computation with Language Models.</a>
<a class="obj text" href="https://arxiv.org/abs/2404.15758" style="left:45.0px;top:295.0px;width:870.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">Pfau, Merrill &amp; Bowman (2024). Let&#x27;s Think Dot by Dot: Hidden Computation in Transformer Language Models.</a>
<a class="obj text" href="https://proceedings.mlr.press/v235/ramesh24a.html" style="left:45.0px;top:345.0px;width:870.0px;height:33.93px;font-size:14.0px;font-weight:700;color:#465A82;">Ramesh et al. (2024). Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks. ICML / PMLR 235.</a>
<a class="obj text" href="https://arxiv.org/abs/2307.13702" style="left:45.0px;top:395.0px;width:870.0px;height:16.96px;font-size:14.0px;font-weight:700;color:#465A82;">Lanham et al. (2023). Measuring Faithfulness in Chain-of-Thought Reasoning.</a>
</div>

<!--
以下为本项目相关工作的完整标题和可点击来源；实验数值与可复核记录见各数据页链接及报告。
-->
