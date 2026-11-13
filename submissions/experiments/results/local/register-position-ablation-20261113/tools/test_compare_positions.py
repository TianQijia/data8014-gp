"""Synthetic check of subset weighting and signed paired descriptives."""
from compare_positions import describe,subset_rates
from data8014.register_formatting import TOKEN_IDS

data={};predictions=[]
for name,length,function,correct in [('a',2,'x',True),('b',2,'x',False),('c',2,'y',True),('d',4,'z',False)]:
    data[name]={'program':[{}]*length,'answer':0,'metadata':{'query_function_id':function}}
    tokens=(['0','0','0','|']*(length-1))+[('0' if correct else '1'),'EOS']
    predictions.append({'id':name,'prediction_ids':[TOKEN_IDS[t] for t in tokens]})
values=subset_rates(predictions,data,set(data))
assert values['count']==4 and values['answer_exact_match']==0.5 and values['length_balanced_function_macro_answer_em']==0.375
stats=describe([0.1,-0.2,0.4])
assert abs(stats['mean']-0.1)<1e-12 and abs(stats['sample_sd']-0.3)<1e-12 and stats['min']==-0.2 and stats['max']==0.4
print('Subset weighting and signed paired descriptives passed')
