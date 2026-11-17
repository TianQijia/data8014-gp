"""Produce small shareable tables from completed, independently rescored runs."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import shutil


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def pct(x):return f'{100*x:.2f}%'


def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--runs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    reg=a.runs/'register-causal-v1';rtc=a.runs/'rtc-evaluation-v1'
    reg_a=json.loads((reg/'independent-audit.json').read_text());rtc_a=json.loads((rtc/'independent-audit.json').read_text())
    assert reg_a['status']==rtc_a['status']=='passed'
    rsum=json.loads((reg/'inference/summary.json').read_text())
    scores=[json.loads(s) for s in (reg/'inference/scores.jsonl').read_text().splitlines()]
    four=[]
    for model in sorted({x['model'] for x in scores}):
        by=defaultdict(dict)
        for row in scores:
            if row['model']==model and row['split']=='test_heldout' and row['remaining'] in (2,4) and row['arm'] in ('gold','suffix_restart'):
                by[row['case_id']][row['arm']]=row['next_segment_exact']
        c=[0,0,0,0]
        for row in by.values():c[(0 if row['gold'] else 2)+(0 if row['suffix_restart'] else 1)]+=1
        four.append(dict(model=model,n=len(by),both=c[0],full_only=c[1],restart_only=c[2],neither=c[3]))
    a.output.mkdir(parents=True,exist_ok=False)
    for src,name in ((reg/'independent-audit.json','register-independent-audit.json'),(rtc/'independent-audit.json','rtc-independent-audit.json'),(reg/'illustrative-case.json','illustrative-register-case.json')):shutil.copyfile(src,a.output/name)
    concise=dict(status='complete',rtc=rtc_a['results'],register_heldout=[x for x in reg_a['metrics'] if x['split']=='test_heldout'],
        register_same_format_next_state_four_cells=four,natural_coverage=reg_a['natural_coverage'],
        rtc_initialization=rtc_a['initialization_audit'],
        counts={'register_cases':reg_a['cases'],'register_scored_segments':reg_a['scored_segments'],'register_repeat_rows':reg_a['repeated_raw_rows_checked'],'rtc_prediction_rows':rtc_a['prediction_rows_checked']},
        provenance={'register_protocol_sha256':reg_a['protocol_sha256'],'register_algorithm_sha256':reg_a['algorithm_sha256'],'register_audit_sha256':reg_a['audit_sha256'],'rtc_audit_sha256':rtc_a['audit_sha256'],'rtc_evaluation_summary_sha256':rtc_a['evaluation_summary_sha256']},
        limitations=['RTC new pair has one seed identity (102), not a multi-seed confirmation.','12 register checkpoints are 6 runs at 2 milestones, with 3 seed identities.','Diagnostic panel rates are not full-population estimates.','No training-advantage mediation fraction was estimated.','Independent rescoring is not an independent model/training reproduction.'])
    (a.output/'summary.json').write_text(json.dumps(concise,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    rtc_rows=[]
    for enc in ('learned_absolute','segment_reset_2d'):
        for step in (30000,60000):
            rs={r['split']:r for r in rtc_a['results'] if r['encoding']==enc and r['step']==step}
            relevant=rs['test_heldout']['strata'].get('C/answer_relevant')
            rtc_rows.append([enc,step,pct(rs['validation_seen']['answer']),pct(rs['test_seen']['answer']),pct(rs['test_heldout']['answer']),pct(relevant['answer']) if relevant else 'N/A'])
    reg_rows=[]
    models=sorted({x['model'] for x in reg_a['metrics']})
    for model in models:
        rs={x['arm']:x for x in reg_a['metrics'] if x['model']==model and x['split']=='test_heldout' and x['scope']=='all'}
        reg_rows.append([model,rs['gold']['n'],pct(rs['gold']['answer_correct']),pct(rs['live_local']['answer_correct']),pct(rs['dead_local']['answer_correct']),pct(rs['live_coherent']['answer_correct']),pct(rs['live_local']['full_suffix_exact'])])
    q4_rows=[]
    for r in four:
        q4_rows.append([r['model'],r['n'],pct((r['both']+r['full_only'])/r['n']),pct((r['both']+r['restart_only'])/r['n']),r['restart_only'],r['full_only']])
    text='''# 2026-11-17：Q1–Q5 后续实验与结论修正

本文沿用用户所列五个问句的 Q1–Q5 编号，而不是旧记录中三个指南追问的编号。本轮新增实际推理与训练；原实验未删除、seed 未替换。

## 1. Q1：字符串任务后来的改进必须报告

此前回答只拿早期 F0 的 State≈Filler 概括字符串任务，不准确。后期固定 2D/Broad 的 fresh 留出面板中，State seed102/103/104 为 96.04%、100%、99.90%，并均优于配对 Direct/Filler。原始负结果限制的是早期设置，不否定后期成功。

### 本轮普通编码与 2D 的固定预算配对

在同一 RTX5060、同一固定 Broad 数据、相同模型骨架、batch128、lr3e-4、BF16、相同 seed102 下，从头分别训练 absolute/2D 到60k，并固定保留30k/60k。两组均关闭 CUDA graph，使用相同缓存批处理；没有根据测试集选 checkpoint。模型共享初始张量核对见 summary.json。2D 额外的位置表使参数量有差异，不将其称为严格等参数消融。

本表使用原固定数据的生成器权重：validation12960例、seen24192例、heldout15552例；不是此前 fresh 面板。仅此一对 seed 的预算诊断不能当作多个独立种子重复。C-relevant 指第一个 RC 中的 C 确实影响最终答案，按同一解释器预先分类，避免跳过 C 的简单答案混入解释。

'''+table(['编码','更新','validation seen','test seen','test heldout','heldout C-relevant'],rtc_rows)+'''

百分比保留两位小数；显示100.00%不必然表示精确满分，精确值保存在JSON。

固定60k是本次检查的预算，不等于证明已经达到任意意义的充分训练；也不能从一个失败 seed 宣称普通编码永远无法组合泛化。寄存器旧结果中普通编码也有成功 seed。

## 2. Q2/Q5：寄存器现在有自己的语义干预证据

此前已完成的6336对 donor 干预属于字符串任务；不能移作寄存器结果。本轮重新为寄存器构建288个输入选择案例（seen/heldout各144），覆盖18个长度/干预位置格，每格16例。来自六条 State 训练轨迹、三个 seed 身份、12k/30k里程碑，共12份checkpoint，不能称作12个独立seed。

每例保持原程序和查询，给最后一个中间状态作两种一-token编辑：一个是改变最终答案的有效寄存器，一个是对最终查询结构上无关的寄存器；两者使用相同模7变化量。两种编辑状态均能由相同前缀程序从某个合法初态产生。新反事实答案与原答案不同，也与编辑状态中的三个数都不同，所以不能直接复制当前状态得到该答案。

同时测原始正确前缀、局部有效/无关编辑、完整一致donor输入和历史、从同一当前状态重启剩余程序，共8个条件。所有格式错误留在分母。局部编辑不改变token数量、分隔符和2D位置坐标。完整一致donor对照衡量早期上下文冲突，但不能代替只改一个状态的局部干预。

以下为 heldout 固定诊断面板上的结果，不是完整heldout总体准确率。有效编辑列要求精确执行器反事实答案；无关编辑列要求原答案。原始gold列提供对应基线；全后缀EM要求每个剩余状态及答案均精确匹配。

'''+table(['checkpoint','n','gold答案','有效编辑→新答案','无关编辑→原答案','一致donor→新答案','有效编辑全后缀EM'],reg_rows)+'''

30k的2D seed43/44均在144/144案例上同时满足“有效改变得到精确新答案、无关改变保持原答案”，且有效编辑后的完整后缀也全部正确。seed42不是满分：局部有效编辑88.89%，一致donor100%，说明上下文一致性仍影响其响应。

### 一个真实被测例子

heldout四步程序初态[0,0,5]，依次为 R0=R2*R2、R0=R0*R2、R1=R0-R2、R1=R0+R2（全取模7），最终查询R1。第二步后真实状态为[6,0,5]。

- 不编辑：后续[6,1,5]，答案4。
- 把有效R2从5改6：[6,0,6]，后续[6,0,6]，答案5；5不在编辑状态的三个数中。
- 把无关旧R1从0改1：[6,1,5]，它下一步被覆盖，最终答案仍为4。

30k的2D seed43在上述三个条件均给出这些精确输出。原始caseID和tokens见 illustrative-register-case.json。这个例子只作解释，不替代全体面板统计。

### 与自然生成轨迹连接

额外执行自由生成，检查模型自行产生的干预前缀，再验证从相同前缀续写与原自然轨迹一致。所有自然正确前缀的续写重放差异为0。30k的2D seed43/44在heldout各144/144例均自然产生正确前缀；seed42为143/144。条件于seed42这143例，有效编辑正确127/143=88.81%，无关编辑正确139/143=97.20%。覆盖分母和所有模型结果保存在独立审计中。这使证据不局限于模型不会自行产生的理想前缀；但仍不覆盖任意错误自然前缀。

## 3. Q4：减少原单步/上下文对照的输出格式混杂

旧A/C比较有标量对三个寄存器的差异。本轮增加 suffix restart：把当前真实状态当初态，只执行同一个剩余程序，最终查询不变，两边都输出相同宽度的完整状态和同一最终答案。

预先限定主要非末步比较的剩余长度为2或4，即训练支持的长度。剩余3/5的重启另作长度外推描述，未混入主表；这些原始输出仍保留。每模型heldout主表48例，下一状态指标要求三个值及分隔符全部正确。

'''+table(['checkpoint','n','完整历史下一状态EM','重启下一状态EM','完整错/重启对','完整对/重启错'],q4_rows)+'''

例如普通编码seed42/12k存在10/48例完整历史下失败、重启后成功，反方向0例；30k仍有4/48例。2D seed44/12k为4/48，30k为0。说明这些失败不能仅归于不会执行同一局部更新，也不能归于输出一个数与三个数的差异。重启仍同时改变提示、历史和位置，因此不唯一定位内部注意力寻址机制。

## 4. Q3：用经验条件和文献汇总，而不是充要定理

详见 [条件与文献记录](../../../../../docs/project-records/intermediate-supervision-conditions-literature-20261117.md)。重点是训练上下文覆盖、状态表示/位置结构、优化预算、执行深度与历史干扰，以及显式状态是否被使用。Ramesh2024最直接研究未见函数组合；Kazemnejad2023和Anil2022主要研究长度泛化，引用时明确区分。Power2022支持检查训练饱和后的泛化，不意味着本项目已经证明grokking。Pfau2024说明Filler可承载隐式计算，不能把Filler当作理论上无能力的基线。Lanham2023支持干预证据与性能证据分开。

## 5. 可直接写入报告的结论

中间步骤监督在本项目后期字符串设置和寄存器重复实验中能改善未见组合表现，但早期负结果也成立。额外训练与表示选择影响结果，二者不能互相替代为一个普遍保证。新寄存器实验显示，可见中间状态并非仅是无作用的装饰：有效的一-token状态变化可以引出精确且非复制的反事实后续计算，而同幅度无关变化大体保持答案。配对状态重启表明，部分错误发生在能够执行相同局部更新的模型中，且并非仅由输出宽度不同造成。

这里被反驳的是“长度本身足以解释本协议全部收益”“可见状态完全无作用”“只复制状态或无差别受扰动”等具体解释。没有把任何学到的规则都排除在广义模式学习之外，也未估计训练优势被可见状态使用中介的百分比。已有State/Filler等长训练继续承担监督收益对照；本轮没有新训练Direct/Filler，不能把新的60k State直接塞进旧12k/30k三条件表。

## 6. 验证与复现

寄存器：8项新增测试及5项已有matched-op测试通过（13项）；全部30,336行原始批次输出重复生成两次，零token差异；独立算术/提示/解析复核了27,648个计分短段、193,536个评分字段，并检查无关寄存器全部7种替换值。不是重新训练复现。

RTC：完整自由生成的每一条预测均由独立字符解释器和token解析重新计分；精确行数、权重、状态转移与哈希见 rtc-independent-audit.json。本轮没有声称运行全仓库测试或GitHub CI。

原始大型工件保留在guideline工作树的 runs/semantic-followup-20261117/；本目录仅含小型汇总和审计。代码入口为 submissions/experiments/tools/register_causal_followup.py、audit_register_causal_followup.py、rtc_long_budget_followup.py、evaluate_rtc_long_budget.py、audit_rtc_long_budget.py。冻结协议、代码快照、case清单、完整raw/repeat tokens及checkpoint都在原始run目录。两个技术训练检查中第一次因缺tqdm在模型加载前失败，安装固定tqdm4.67.1后200步检查通过；它们不是科学重复。GPU训练和诊断有部分并行，运行时间不是硬件基准。

'''
    (a.output/'README.md').write_text(text.rstrip()+'\n',encoding='utf-8')
    files={f.name:{'sha256':sha(f),'bytes':f.stat().st_size} for f in a.output.iterdir() if f.is_file()}
    (a.output/'inventory.json').write_text(json.dumps(files,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(a.output)

if __name__=='__main__':main()
