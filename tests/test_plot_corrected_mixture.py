import importlib.util
from pathlib import Path
import statistics
import pytest

PATH=Path(__file__).resolve().parents[1]/'submissions/figures/corrected-mixture-20261112/render_lazy.py'
spec=importlib.util.spec_from_file_location('corrected_figure_test',PATH)
figure=importlib.util.module_from_spec(spec);spec.loader.exec_module(figure)


def test_summary_uses_seed_level_sample_sd_and_retains_range():
    rows=[]
    for group,counts in [('corrected',figure.COUNTS),('old_tc',figure.COUNTS),('broad',(None,))]:
        for count in counts:
            for seed,value in zip(figure.SEEDS,(0.0,0.4,0.9)):
                rows.append({'group':group,'late_rows':count,'seed':seed,**{key:value for key in figure.METRICS}})
    result=figure.summarize(rows)[0]
    assert result['n_seeds']==3
    assert result['mean']==pytest.approx(statistics.mean([0.,.4,.9]))
    assert result['sample_sd']==pytest.approx(statistics.stdev([0.,.4,.9]))
    assert (result['min'],result['max'])==(0.,.9)


def test_rejects_incomplete_or_unapproved_accepted_results():
    with pytest.raises(ValueError): figure.matrix({'schema':'other','old_reference_sha256':'wrong'})


def test_csv_uses_lf_only(tmp_path):
    path=tmp_path/'values.csv'
    figure.write_csv(path,[{'seed':102,'value':0.5}])
    assert path.read_bytes()==b'seed,value\n102,0.5\n'
