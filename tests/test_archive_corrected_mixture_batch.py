import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import pytest

TOOLS=Path(__file__).resolve().parents[1]/'submissions/experiments/tools'; sys.path.insert(0,str(TOOLS))
spec=importlib.util.spec_from_file_location('corrected_archive_test',TOOLS/'archive_corrected_mixture_batch.py')
archive=importlib.util.module_from_spec(spec);spec.loader.exec_module(archive)


def make_archive(path, payload, declared):
    index={'files':[{'path':'code/source.py','bytes':len(declared),'sha256':hashlib.sha256(declared).hexdigest()}]}
    with tarfile.open(path,'w:gz') as tar:
        for name,data in [('archive-index.json',json.dumps(index).encode()),('code/source.py',payload)]:
            info=tarfile.TarInfo(name);info.size=len(data);tar.addfile(info,io.BytesIO(data))
    return {'code/source.py':{'size':len(declared),'sha256':hashlib.sha256(declared).hexdigest()}}


def test_verifies_member_content_and_transfer_size(tmp_path):
    path=tmp_path/'backup.tar.gz'; files=make_archive(path,b'original',b'original')
    archive.verify_index(path,files,archive.sha(path),path.stat().st_size)
    with pytest.raises(ValueError): archive.verify_index(path,files,archive.sha(path),path.stat().st_size+1)
    files=make_archive(path,b'changed!',b'original')
    with pytest.raises(ValueError): archive.verify_index(path,files,archive.sha(path),path.stat().st_size)
