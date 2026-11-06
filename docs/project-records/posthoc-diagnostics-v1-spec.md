# Posthoc diagnostics v1 — accepted execution specification

日期：2026-11-06（Asia/Shanghai）。研究交接原文及已接受补充；未启动新训练。

Posthoc诊断v1执行规格：研究设计已定；不重训、不扩模型、不覆盖正式test、manifest或results。这里记录分析前固定的探索性诊断方案，不代表运行结果。

A. 旧predictions全量误差分解（18份正式输出，0新增模型推断）
1) 以原evaluation的数据行id配对同seed的D/S/F；核对同id原始字段相同。保留原weight、function_id、program、length、program_length、sample_id、stratum及checkpoint身份。heldout按function×length内sample_id为簇，簇含全部alias；不把alias当独立样本、不把函数重加权为等模板。test_seen按program×length内sample_id。
2) 首要输出每seed×function×program_length，以及每seed×function、每seed×program_length三张全表；另给长度和heldout的first-RC stratum(inactive/active_erased/answer_relevant)、format_valid/EOS。seen没有first RC的样本记not_applicable，不伪造相同C分层。
3) 每格给原始行数、独立输入簇数、原权重质量Wg、各条件weighted EM、S−D与S−F、对全局差值的贡献Cg=Σi∈g wi*(correctS−correctB)。条件准确率除Wg，贡献不除Wg（若原split总权重非1，统一先规范化一次）。互斥分组贡献必须求和还原正式每seed总差；seed23−seed11的贡献差用于定位方向反转。函数与depth交叉时同一row只进入一个交叉格，跨表不能重复相加。
4) 同seed全体及上述主要分组输出D/S/F三位正确性掩码000…111的8格加权质量、行数和簇数，给出State/Filler共同错误、S独错、F独错。解释均值相同是否来自相同失败样本；别只报两个错误集合的Jaccard。保留全部函数，摘要可按|C23−C11|排序展示首几项，不能据此重新定义primary子集。最小版不新增bootstrap/p值，报告三个seed及分母即可。

B. 三个State checkpoint的natural vs gold-prefix推断（无参数更新）
面板在看模型错误分组之前以数据字段固定：
• heldout：24 functions × n∈{8,12,16} ×32共享sample_id；每簇保留所有alias，预计2304输入簇、2592行。
• test_seen控制必须保留，最小采用42模板×同3长度×16 sample_id，预计2016簇/行。它用于判断gold续写收益是否heldout特有，并不是重新执行validation门槛；不需另加train/validation面板。
• 每个split/group/length内，将unique sample_id按sha256(UTF-8紧凑JSON数组["posthoc-oracle-v1",split,group,length,sample_id])的十六进制摘要升序排列，取前32或16；并列按sample_id字典序。group heldout=function_id，seen=program。不得使用模型输出、正确与否、seed来选择；三seed共用同一清单。生成独立panel manifest，写入源数据SHA、选择规则、原id列表、权重及其SHA，正式数据文件不变。任何不足固定数量直接报缺失，不补挑/缩小面板。
• Panel权重=原正式row weight / 该split面板原weight总和（heldout与seen分别归一化），保留函数/alias和相对depth权重。只代表这3个长度的固定面板，不能冒充正式9长度总体；不得把seen与heldout混成一个分数。

每行程序长L：执行k=0,1,…,L−1。k=0是自然生成；k>0输入为原prompt + gold states[0:k]逐段加'|'，然后自由greedy生成剩余L−k段及EOS。绝不能传入states[L−1]、record.answer或任何最终答案token作为模型输入；k必须严格小于L。gold states由独立executor/已校验数据获取，不能从模型成功前缀反选。
• k=0用同一新诊断入口重放，作为本次配对基线，并与旧正式自然预测对照记录一致性。模型eval、无梯度、精度/设备/生成规则沿用正式评估。若k=0不同，报告数量/位置并先核实数值或实现原因；不得将旧natural与新oracle偷偷混配，也不覆盖旧预测。
• 续写上限按剩余gold suffix长度+原extra_tokens=4，仅使用长度，不使用答案内容做约束；context上限128，禁止截断正确长度。评分要求生成suffix有L−k段、最终段长度/字母合法且EOS；最终EM只取自由生成最终段。辅助错误不附加为final EM失败，沿用正式endpoint规则。
• 记录next_generated_state_correct（与states[k]比较，k=L−1时它就是自由生成的最终答案）、suffix格式/EOS、final EM、生成token ids、seed/k/L和checkpoint SHA。不能把已强制提供的gold状态计入“模型生成状态准确率”。

报告：
a) 每seed×split×k×L给natural与oracle最终EM、净差、natural错→oracle对、natural对→oracle错、未恢复错误；同k汇总仅用L>k共同eligible行，双方同权重同分母。不能把不同k重复行pool后偏重长程序，也不能比较k变化时不同样本总体而声称单调恢复。
b) 在同一eligible集合报告自然前k段是否全对；gold恢复和自然前缀错误重叠是有用描述，选子集的结果必须保留完整面板主表及分母。原自然前缀全正确的行，强制相同前缀理论上应给相同greedy续写，可作实现/数值一致性参照。
c) 主看seed11/23/37分别变化，再看heldout vs test_seen对照，不只看seed均值。暂不执行donor反事实state替换，等gold续写可处理性结果出来再定，避免第一轮过大。

预算上界：4608面板行×3 State种子，每行最多4种k，≤55,296条生成（含k=0，实际因L<4更少）；无训练。旧数据A全量分析先出，不等待B。

解释边界：oracle大幅恢复仅说明“在该位置提供正确中间状态后，固定模型有条件地更能完成后续”，支持早期状态错误/传播参与，但不证明自然轨迹忠实、内部算法唯一或Filler不使用隐藏计算。oracle不恢复说明只纠正前缀不足；可能涉及上下文操作执行/选择、原输入与状态的依赖等，不能直接断言容量不足或否定组合能力。Gold前缀是外部信息干预，oracle EM不可替代自然生成的正式结果；所有新分析明确posthoc探索。

C. 已接受的必要补充：答案已出现标记

对每个 k>0 记录：
- answer_in_forced_states = any(s == answer for s in states[:k])
- last_forced_equals_answer = states[k-1] == answer

R/T/C 可让合法中间状态恰好等于最终答案，例如抵消操作或不活跃 C。k<L 避免直接提供最终答案段，但不保证模型没有看到一个与答案相同的字符串。以上比较仅供评分/分层，禁止把 answer 传入模型。完整面板照常报告，并单列 answer_in_forced_states=false 的恢复率及分母；这是由数据和 executor 在推断前固定的分层，不按模型结果挑选，不增加模型调用。不能将复制已给出的答案字符串解释为后续执行能力已掌握。

D. 冻结格式与旧诊断字段的实施边界

已复核正式 source 7a5ec458c3211fcfdaf96318d589ad34c0916c6d 的 formatting.py 和 evaluate.py：
- 精确 token 布局为 s1|…|s_(L−1)|answer<EOS>，答案后直接 EOS，没有字面“|”。L=1 为 answer<EOS>。
- 正式 answer_correct 保持为最终 endpoint。state_correct 仅表示逐段内容相符，不保证 EOS、总段数或整体格式有效。辅助状态只含位置 1…L−1；位置 L 的最终内容单列。first_incorrect_aux_state 只搜索前 L−1 段；原 first_incorrect_state 可包含最终答案位置，不称为首次中间状态错误。
- 分开输出 format_valid、terminated/EOS、extra_segment_count、missing_segment_count、invalid_token，以及段长度/字符错误。这些标记可重叠，不强行视为互斥错误分桶。自然 State/Filler 期望 L 段、Direct 期望 1 段；oracle 生成 suffix 期望 L−k 段。
- 原 score_output 没有单独返回 invalid_token 字段，可从 generated_token_ids 重建：移除实际终止 EOS 后检查正式允许 token 集合。State 中的 # 另算非法状态字符，不能仅检查通用 token 白名单。
- transition_consistent 检查预测前驱到预测后继的执行一致性，不代表 gold 前驱能力。保留 True/False/None；一致率分母仅含可评分转移，同时报告 None 的权重质量及数量，不能将 None 填成 False。
- Oracle 一次提供固定的前 k 个 gold 中间状态；之后到答案和 EOS 全部自由生成，不逐步纠正，不全程 teacher forcing。强制提供的状态不得计入模型生成状态准确率。
- 第一阶段不实施 donor 反事实状态替换，不新增训练，不改变正式资格门槛，不根据测试结果续训或挑选 checkpoint。

E. 交接与结论状态

本文件记录已接受的 posthoc v1 执行口径，不是运行结果。A 的全量误差分解先交付，B 的固定面板推断随后；所有新结论标为 posthoc 探索，不能覆盖预声明 primary 分析。

