from pathlib import Path
import csv, statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

def rows(path):
    with (ROOT / path).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))

def write(name, lines):
    (OUT / name).write_text('\n'.join(lines) + '\n' + r'\bottomrule' + '\n', encoding='utf-8')

def paired(data, key, split, cohort=None):
    selected = [r for r in data if r['split'] == split and (cohort is None or r['cohort'] == cohort)]
    result = {}
    for r in selected:
        result.setdefault(int(r['seed']), {})[r['condition']] = 100 * float(r[key])
    return result

f0 = paired(rows('submissions/figures/f0-ten-seed-replication-20261125/source-data.csv'), 'answer_exact_match', 'heldout')
reg = paired(rows('submissions/figures/register-six-seed-replication-20261114/source-data.csv'), 'answer_exact_match', 'test_heldout', 'replication')
lines=[]
for label, cohort in [('F0',f0),('Register',reg)]:
    for seed, v in sorted(cohort.items()):
        assert set(v) == {'direct','filler','state'}
        lines.append(f"{label} & {seed} & {v['direct']:.2f} & {v['filler']:.2f} & {v['state']:.2f} & {v['state']-v['direct']:+.2f} & {v['state']-v['filler']:+.2f} \\\\")
write('appendix-paired.tex',lines)

models=rows('results/mechanistic_study/data/diag3b_models.csv')
original=[r for r in models if r['cohort']=='corrected_mixture' and int(r['seed']) in (102,103,104)]
assert len(original)==36 and len({r['checkpoint_sha256'] for r in original})==36
bydose={}
for r in original: bydose.setdefault(round(float(r['dose'])*8192),[]).append(r)
assert len(bydose)==12 and all(len(g)==3 for g in bydose.values())
lines=[]
for count,g in sorted(bydose.items()):
    g=sorted(g,key=lambda r:int(r['seed'])); held=[100*float(r['heldout_weighted_rate']) for r in g]; follow=[100*float(r['intervention_follow_weighted_rate']) for r in g]
    lines.append(f"{count} & {count/8192*100:.2f} & " + ' & '.join(f'{v:.2f}' for v in held) + f" & {statistics.mean(held):.2f} & {min(follow):.1f}--{max(follow):.1f} \\\\")
write('appendix-dose.tex',lines)
fig,ax=plt.subplots(figsize=(6.6,2.3),layout='constrained')
xs=list(range(len(bydose))); labels=[str(k) for k in sorted(bydose)]
for seed,color,marker in [(102,'#185e83','o'),(103,'#b45125','s'),(104,'#477535','^')]:
    vals=[100*float(next(r for r in bydose[k] if int(r['seed'])==seed)['heldout_weighted_rate']) for k in sorted(bydose)]
    ax.plot(xs,vals,marker=marker,markersize=4,linewidth=1.5,label=f'Seed {seed}',color=color)
ax.set_xticks(xs,labels); ax.set_ylim(-3,105); ax.set_ylabel('Held-out answer EM (%)'); ax.set_xlabel('Late-C rows in 8,192 training rows'); ax.grid(axis='y',alpha=.25); ax.legend(ncol=3,loc='upper left',frameon=False,fontsize=8); fig.savefig(OUT/'appendix-dose.pdf'); plt.close(fig)

q2=rows('results/core_three_questions/data/eval_q2_models.csv')
nat=rows('results/core_three_questions/data/eval_baseline_natural_v2.csv')
lines=[]
for cohort in ('narrow','broad'):
    for seed in (102,103,104):
        q=next(r for r in q2 if r['cohort']==cohort and int(r['seed'])==seed)
        n=next(r for r in nat if r['cohort']==cohort and r['condition']=='state' and int(r['seed'])==seed and r['split']=='heldout' and r['group']=='all')
        assert int(q['target_n'])==int(q['reset_n'])==int(n['n'])==15552
        lines.append(f"{cohort.title()} & {seed} & {100*float(n['weighted_accuracy']):.2f} & {100*float(q['single_correct_weight']):.2f} & {100*float(q['reset_correct_weight']):.2f} \\\\")
write('appendix-q2.tex',lines)
q3=rows('results/core_three_questions/data/eval_q3_heldout.csv')
lines=[]
for model in ('broad','masked'):
    for seed in (102,103,104):
        def get(tier):
            r=next(r for r in q3 if r['model']==f'{model}-{seed}' and r['scope']=='common_eligible' and r['case_scope']=='first_rc_r_output' and r['tier']==tier and r['category']=='y_prime')
            assert int(r['eligible_n'])==1067
            return 100*float(r['fraction'])
        lines.append(f"{model.title()} & {seed} & {get('surgical'):.2f} & {get('swap'):.2f} & {get('consistent'):.2f} \\\\")
write('appendix-q3.tex',lines)
