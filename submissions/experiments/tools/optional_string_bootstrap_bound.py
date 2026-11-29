"""Bound conditional bootstrap quantiles using audited input-cluster weights."""
import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from data8014.analysis import _clusters, sha256
from data8014.task import audit_templates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--panel', required=True)
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--split', choices=('test_seen', 'test_heldout'), required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if sha256(args.panel) != args.expected_sha256:
        raise ValueError('Panel hash mismatch')
    rows = [json.loads(line) for line in Path(args.panel).read_text(encoding='utf-8').splitlines() if line]
    if len({row['id'] for row in rows}) != len(rows) or any(row['split'] != args.split for row in rows):
        raise ValueError('Duplicate IDs or split mismatch')
    clusters = _clusters(rows, args.split, audit_templates())
    index = {row['id']: row for row in rows}
    weights = [math.fsum(index[row_id]['weight'] for row_id in group)
               for stratum in clusters for group in stratum]
    if not math.isclose(math.fsum(weights), 1.0, abs_tol=1e-10):
        raise ValueError('Cluster weights do not sum to one')
    sum_squares = math.fsum(weight * weight for weight in weights)
    bounds = {name: scale * math.sqrt(math.log(40) * sum_squares / 2)
              for name, scale in [('accuracy', 1), ('state_gain', 2), ('broad_minus_narrow_gain', 4)]}
    result = {'schema': 'optional-string-bootstrap-bound-v1', 'panel_sha256': args.expected_sha256,
              'split': args.split, 'clusters': len(weights), 'sum_squared_cluster_weights': sum_squares,
              'half_widths_fraction': bounds,
              'interpretation': 'Conservative Hoeffding bounds for each fixed-panel paired bootstrap 2.5% and 97.5% quantile around its point estimate, not reconstructed empirical confidence intervals.',
              'assumptions': 'Independent with-replacement draws within audited function-or-template by input-length strata; all conditions and three fitted seeds share each drawn input cluster.',
              'not_covered': 'Seed-population uncertainty, model-selection uncertainty, and training-data uncertainty.',
              'code_sha256': sha256(__file__), 'command': sys.argv}
    with Path(args.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
