"""Synthetic check of weighting and empty-subset boundary."""
from analyze_unexposed import rates

rows = [dict(length=2, function='a', correct=True), dict(length=2, function='a', correct=False),
        dict(length=2, function='b', correct=True), dict(length=4, function='c', correct=False)]
result = rates(rows)
assert result['count'] == 4 and result['answer_exact_match'] == 0.5
assert result['length_balanced_function_macro_answer_em'] == 0.375
assert result['count_by_length'] == {'2': 3, '4': 1}
try:
    rates([])
except ValueError:
    pass
else:
    raise AssertionError('empty subset accepted')
print('Synthetic subset weighting and empty-boundary checks passed')
