import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'
sys.path.insert(0, str(TOOLS))
import prestage_corrected_mixture_amendment as stage


def test_donor_exception_is_narrow_and_program_shape_checked(monkeypatch):
    program = stage.donor_archive_program()
    assert "raise ValueError('STOP missing')" in program
    assert "if before!=after: raise ValueError('root changed during backup')" in program
    monkeypatch.setattr(stage.archive, 'REMOTE', 'unexpected source')
    with pytest.raises(ValueError):
        stage.donor_archive_program()


def test_context_rejects_unpinned_input(tmp_path):
    plan = tmp_path / 'global.json'; plan.write_bytes(b'{}')
    with pytest.raises(ValueError, match='Input pin'):
        stage.load_context(plan, '0'*64, plan, '0'*64, plan, '0'*64, tmp_path)
