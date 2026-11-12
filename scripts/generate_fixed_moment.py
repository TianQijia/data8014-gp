"""Generate fixed-C-moment arms from pinned historical inputs and panels."""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from data8014.fixed_moment import PRECISION, SNAP, THETAS, allocate, distribution, late
from data8014.formatting import prompt_ids, target_ids
from data8014.task import audit_templates, execute, intervention_stratum, template_probabilities


def sha(data):
    return hashlib.sha256(data).hexdigest()


def keyed(seed, label, value):
    return hashlib.sha256(f'{seed}:{label}:{value}'.encode('utf-8')).hexdigest()


def read_pinned(path, expected):
    raw = path.read_bytes()
    if sha(raw) != expected: raise ValueError('Input SHA differs: '+path.name)
    return raw


def read_rows(path, pin, count):
    rows = [json.loads(line) for line in read_pinned(path, pin).splitlines()]
    if len(rows) != count: raise ValueError('Input row count differs: '+path.name)
    for row in rows:
        states = execute(row['input'], row['program'])
        if not states or row['states'] != states or row['answer'] != states[-1]:
            raise ValueError('Executor truth differs: '+path.name)
    return rows


def budgets(rows, seeds):
    counts = [(len(row['program'])+1)*len(row['input'])+2*len(row['program'])+3 for row in rows]
    if any(count != len(prompt_ids(row))+len(target_ids(row, 'state')[0]) for count,row in zip(counts,rows,strict=True)):
        raise ValueError('Independent token count differs from formatter')
    result = {}
    for seed in seeds:
        order = list(range(len(rows))); random.Random(seed+468).shuffle(order)
        result[str(seed)] = {'total':468*sum(counts)+sum(counts[i] for i in order[:6144]),
                             'epoch':468, 'offset':6144, 'step':30000,
                             'prefix_index_sha256':sha(json.dumps(order[:6144],ensure_ascii=True,separators=(',',':')).encode())}
    return result


def balanced_lengths(train, seed):
    lengths = {i:len(row['program']) for i,row in enumerate(train)}
    original_counts = Counter(lengths.values())
    if original_counts != {1:2006,2:2093,3:2023,4:2070}:
        raise ValueError('Original program-length counts differ')
    changed = []
    for length in range(1,5):
        excess = max(original_counts[length]-2048,0)
        candidates = sorted((i for i in lengths if lengths[i]==length),
                            key=lambda i:(keyed(seed,f'length-excess:{length}',train[i]['sample_id']),i))
        changed.extend(candidates[:excess])
    changed.sort(key=lambda i:(keyed(seed,'length-reassignment',train[i]['sample_id']),i))
    deficits = [length for length in range(1,5) for _ in range(max(2048-original_counts[length],0))]
    if len(changed) != 67 or len(deficits) != len(changed): raise ValueError('Length balancing differs')
    for i,length in zip(changed,deficits,strict=True): lengths[i]=length
    return lengths, original_counts, changed


def generate(config_path, source_manifest, train_path, validation_path, seen_path, heldout_path, fresh_path, output):
    config = json.loads(config_path.read_bytes())
    expected_keys = {'schema','reference_manifest_sha256','source_train_sha256','validation_sha256','seen_sha256',
                     'heldout_sha256','fresh_sha256','seed','rows_per_length','c_tokens_per_length','thetas','model_seeds'}
    if (set(config) != expected_keys or config['schema'] != 'fixed-moment-c-coverage-config-v1'
            or config['rows_per_length'] != 2048 or config['c_tokens_per_length'] != 1024
            or config['thetas'] != ['narrow',-8,-6,-4,-2,0,2,4] or config['model_seeds'] != [102,103,104]
            or type(config['seed']) is not int): raise ValueError('Configuration differs')
    manifest = json.loads(read_pinned(source_manifest,config['reference_manifest_sha256']),parse_float=Decimal)
    for filename,key in (('train_narrow.jsonl','source_train_sha256'),('validation_seen.jsonl','validation_sha256'),
                         ('test_seen.jsonl','seen_sha256'),('test_heldout.jsonl','heldout_sha256')):
        if manifest['files'][filename]['sha256'] != config[key]: raise ValueError('Reference manifest file binding differs: '+filename)
    train = read_rows(train_path,config['source_train_sha256'],8192)
    panels = {'validation':read_rows(validation_path,config['validation_sha256'],12960),
              'seen':read_rows(seen_path,config['seen_sha256'],24192),
              'heldout':read_rows(heldout_path,config['heldout_sha256'],15552),
              'fresh':read_rows(fresh_path,config['fresh_sha256'],15552)}
    if any(row.get('sample_id') != f'train:{i}' or row.get('split') != 'train_narrow' for i,row in enumerate(train)):
        raise ValueError('Original training slot identity differs')
    sets = {k:{row['input'] for row in v} for k,v in panels.items()}
    inputs = {row['input'] for row in train}
    if any(inputs & values for values in sets.values()): raise ValueError('Training input overlaps a panel')
    pairs = [(a,b) for i,a in enumerate(sets) for b in list(sets)[i+1:]]
    overlap = {}
    for a,b in pairs:
        common = sorted(sets[a]&sets[b])
        if (a,b)==('seen','heldout'):
            if len(common)!=82: raise ValueError('Historical overlap differs')
            overlap['seen_heldout']={'unique_inputs':len(common),'sha256':sha(('\n'.join(common)+'\n').encode())}
        elif common: raise ValueError('Unexpected panel input overlap')
    audit = audit_templates()
    broad = manifest['training_template_probabilities']['broad']; narrow = manifest['training_template_probabilities']['narrow']
    if (set(broad)!=set(audit['broad']) or set(narrow)!=set(audit['narrow']) or len(broad)!=86
            or any('RC' in p or p in audit['excluded_training_aliases'] for p in broad)):
        raise ValueError('Reference template support differs')
    for name, reference in (('broad',broad),('narrow',narrow)):
        recomputed = template_probabilities(audit[name])
        if any(abs(Decimal(str(reference[p]))-Decimal(str(recomputed[p]))) > Decimal('1e-15') for p in reference):
            raise ValueError('Reference template probabilities differ: '+name)
    lengths, original_counts, changed = balanced_lengths(train,config['seed'])
    vector = [lengths[i] for i in range(8192)]
    theoretical = {}; quotas = {}
    for arm in config['thetas']:
        theta = None if arm == 'narrow' else arm; label = str(arm)
        theoretical[label]={}; quotas[label]={}
        for length in range(1,5):
            lam, values = distribution(broad,length,theta); counts = allocate(values)
            with localcontext() as ctx:
                ctx.prec=PRECISION
                errors={p:Decimal(counts[p])/2048-q for p,q in values.items()}
                theoretical[label][str(length)]={'lambda':str(lam),'conditional_probabilities':{p:str(q) for p,q in values.items()},
                                                'rounding_errors':{p:str(error) for p,error in errors.items()},
                                                'rounding_l1':str(sum(abs(error) for error in errors.values()))}
            quotas[label][str(length)] = counts
            if theta is None or theta == 0:
                reference = narrow if theta is None else broad
                with localcontext() as ctx:
                    ctx.prec=PRECISION
                    if any(abs(q/4-Decimal(str(reference[p]))) > Decimal('1e-15') for p,q in values.items()):
                        raise ValueError('Reference distribution differs')
    if output.exists(): raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.'+output.name+'-partial-',dir=output.parent))
    all_budgets = None; files = {}
    for arm in config['thetas']:
        label=str(arm); assigned={}
        for length in range(1,5):
            slots=sorted((i for i in range(8192) if lengths[i]==length),key=lambda i:(keyed(config['seed'],f'{label}:slots:{length}',train[i]['sample_id']),i))
            programs=[p for p,n in sorted(quotas[label][str(length)].items()) for _ in range(n)]
            if len(slots)!=len(programs): raise AssertionError('Allocation slot count differs')
            for i,p in zip(slots,programs,strict=True): assigned[i]=p
        rows=[]
        for i,old in enumerate(train):
            p=assigned[i]; value=old['input']; states=execute(value,p)
            row={'id':old['sample_id']+':'+p,'sample_id':old['sample_id'],'input':value,'program':p,'states':states,
                 'answer':states[-1],'function_id':audit['function_ids'][p],'length':len(value),'program_length':len(p),
                 'weight':old['weight'],'stratum':intervention_stratum(value,p),'split':'train_narrow'}
            rows.append(row)
        if [len(row['program']) for row in rows]!=vector: raise AssertionError('Slot length differs')
        programs = [row['program'] for row in rows]
        cpositions = {str(j):sum(len(p)>=j and p[j-1]=='C' for p in programs) for j in range(1,5)}
        ccounts = {str(j):sum(p.count('C')==j for p in programs) for j in range(5)}
        joint = {str(length):dict(sorted(Counter(str(len(row['input'])) for row in rows if len(row['program'])==length).items())) for length in range(1,5)}
        census = {'late_c_rows':sum(late(p) for p in programs), 'late_c_fraction':sum(late(p) for p in programs)/8192,
                  'c_event_positions':cpositions, 'c_count_distribution':ccounts,
                  'primitive_totals':{letter:sum(p.count(letter) for p in programs) for letter in 'RTC'},
                  'multiple_c_rows':sum(p.count('C')>1 for p in programs),
                  'earlier_r_rows':sum(any(char=='C' and 'R' in p[:i] for i,char in enumerate(p)) for p in programs),
                  'program_length_input_length_joint':joint}
        if census['primitive_totals']['C'] != 4096: raise AssertionError('C token total differs')
        budget = budgets(rows,config['model_seeds'])
        if all_budgets is None: all_budgets=budget
        elif all_budgets!=budget: raise ValueError('Token budgets differ across arms')
        arm_dir=temp/label;arm_dir.mkdir()
        payload=(''.join(json.dumps(row,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n' for row in rows)).encode('utf-8')
        (arm_dir/'train_narrow.jsonl').write_bytes(payload)
        arm_manifest={'schema':'fixed-moment-c-coverage-arm-v1','arm':label,'files':{'train_narrow.jsonl':{'sha256':sha(payload),'rows':len(rows)}},
                      'reference_manifest_sha256':config['reference_manifest_sha256'],'expected_tokens':budget,'quotas':quotas[label],
                      'theoretical':theoretical[label], 'census':census}
        manifest_bytes=(json.dumps(arm_manifest,indent=2,sort_keys=True)+'\n').encode('utf-8')
        (arm_dir/'manifest.json').write_bytes(manifest_bytes)
        files[label]={'data_sha256':sha(payload),'manifest_sha256':sha(manifest_bytes),'census':census}
    result={'schema':'fixed-moment-c-coverage-v1','config_sha256':sha(config_path.read_bytes()),'config':config,
            'reference_manifest_sha256':config['reference_manifest_sha256'],'panel_overlap':overlap,
            'slot_length_sha256':sha(json.dumps(vector,separators=(',',':')).encode()),
            'original_program_length_counts':dict(sorted(original_counts.items())), 'reassigned_slots':len(changed),
            'reassigned_slot_sha256':sha(json.dumps(sorted(changed),separators=(',',':')).encode()),'expected_tokens':all_budgets,
            'generator_sha256':sha(Path(__file__).read_bytes()),'allocator_sha256':sha((ROOT/'src/data8014/fixed_moment.py').read_bytes()),
            'task_sha256':sha((ROOT/'src/data8014/task.py').read_bytes()),
            'formatting_sha256':sha((ROOT/'src/data8014/formatting.py').read_bytes()),'python_version':sys.version,
            'decimal_precision':PRECISION,'integer_snap_tolerance':str(SNAP),'rounding':'minimum total absolute error; lexicographic selected-program tie',
            'files':files}
    (temp/'fixed-moment.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
    temp.rename(output)
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('config','source-manifest','train','validation','seen','heldout','fresh','output'):
        parser.add_argument('--'+name,required=True,type=Path)
    a=parser.parse_args()
    print(json.dumps(generate(a.config,a.source_manifest,a.train,a.validation,a.seen,a.heldout,a.fresh,a.output),indent=2))
