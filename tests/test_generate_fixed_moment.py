import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1]/'scripts/generate_fixed_moment.py'
spec=importlib.util.spec_from_file_location('fixed_moment_generator_test',SCRIPT)
generator=importlib.util.module_from_spec(spec); spec.loader.exec_module(generator)


def test_balanced_slots_minimum_changes_and_deterministic():
    counts={1:2006,2:2093,3:2023,4:2070}
    rows=[{'sample_id':f'train:{i}','program':'T'*length}
          for i,length in enumerate(length for length,count in counts.items() for _ in range(count))]
    assigned,old,changed=generator.balanced_lengths(rows,20261112)
    assert old==counts and Counter(assigned.values())=={1:2048,2:2048,3:2048,4:2048}
    assert len(changed)==67 and sum(assigned[i]!=len(r['program']) for i,r in enumerate(rows))==67
    assert generator.balanced_lengths(rows,20261112)==(assigned,old,changed)
    assert all(assigned[i]==len(r['program']) for i,r in enumerate(rows) if i not in changed)
    rows.pop()
    with pytest.raises(ValueError): generator.balanced_lengths(rows,20261112)


def test_source_reader_checks_hash_count_and_independent_executor(tmp_path):
    row={'input':'abcd','program':'R','states':['dcba'],'answer':'dcba'}
    path=tmp_path/'panel.jsonl'; raw=(json.dumps(row)+'\n').encode(); path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert generator.read_rows(path,pin,1)==[row]
    with pytest.raises(ValueError): generator.read_rows(path,'0'*64,1)
    with pytest.raises(ValueError): generator.read_rows(path,pin,2)
    row['answer']='abcd'; raw=(json.dumps(row)+'\n').encode(); path.write_bytes(raw)
    with pytest.raises(ValueError): generator.read_rows(path,hashlib.sha256(raw).hexdigest(),1)
