import importlib.util
from pathlib import Path
from types import SimpleNamespace

SCRIPT=Path(__file__).resolve().parents[1]/'submissions/experiments/tools/benchmark_fixed_moment_graph.py'
spec=importlib.util.spec_from_file_location('fixed_graph_test',SCRIPT)
benchmark=importlib.util.module_from_spec(spec); spec.loader.exec_module(benchmark)


def test_comparison_fails_if_any_state_or_loss_differs():
    checker=SimpleNamespace(checkpoint_comparison=lambda a,b:['optimizer'] if a!=b else [],
                            metric_values=lambda path:[{'loss':1.0 if str(path)=='same' else 2.0}])
    assert benchmark.verify_comparisons(checker,1,1,'same','same')==[]
    assert benchmark.verify_comparisons(checker,1,2,'same','different')==['optimizer','logged_loss_or_tokens']


def test_graph_benchmark_contract_is_bounded():
    assert (benchmark.SEED,benchmark.STEPS,benchmark.RESUME)==(88024,300,53)
