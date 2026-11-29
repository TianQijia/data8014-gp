"""Explore rooted unordered binary-tree data designs; no model is trained.

A shape is a tuple of zero, one or two sorted child shapes. A query is a
shape with one distinguished depth-four leaf, modulo root-preserving tree
automorphisms. Whole unmarked shapes, not rows or labelings, define splits.
"""
import argparse
from collections import Counter, deque
from functools import lru_cache
import hashlib
import json
import platform
from pathlib import Path
import random
import subprocess
import sys
import time


@lru_cache(None)
def shapes(n):
    if n == 1:
        return ((),)
    result = []
    # One child, or two children with sizes in nondecreasing order.
    result.extend((child,) for child in shapes(n - 1))
    for left_size in range(1, (n - 1) // 2 + 1):
        right_size = n - 1 - left_size
        for left in shapes(left_size):
            for right in shapes(right_size):
                if left_size != right_size or left <= right:
                    result.append(tuple(sorted((left, right))))
    return tuple(result)


@lru_cache(None)
def size(shape):
    return 1 + sum(size(child) for child in shape)


def leaf_paths(shape, depth=0, path=()):
    if depth == 4:
        if not shape:
            yield path
        return
    for i, child in enumerate(shape):
        yield from leaf_paths(child, depth + 1, path + (i,))


def marked(shape, path):
    """Canonical colored tree encoding: marked goal is distinguishable."""
    if not path:
        return (1, ())
    children = [marked(child, path[1:]) if i == path[0] else unmarked(child)
                for i, child in enumerate(shape)]
    return (0, tuple(sorted(children)))


@lru_cache(None)
def unmarked(shape):
    return (0, tuple(sorted(unmarked(child) for child in shape)))


def query_info(shape, path):
    nodes = [shape]
    for i in path:
        nodes.append(nodes[-1][i])
    bits = ''.join('1' if len(nodes[d]) == 2 else '0' for d in (1, 2, 3))
    return size(nodes[1]), len(nodes[3]), bits


def histogram(counter):
    return dict(sorted(counter.items()))


def audit_shapes(n):
    totals = Counter()
    distributions = Counter()
    patterns = Counter()
    for shape in shapes(n):
        totals['all_shapes'] += 1
        if len(shape) != 2:
            continue
        totals['root_degree_2_shapes'] += 1
        paths = list(leaf_paths(shape))
        branches = {p[0] for p in paths}
        if len(branches) != 2:
            continue
        totals['paired_depth4_goal_shapes'] += 1
        unique = {}
        for path in paths:
            unique.setdefault(marked(shape, path), path)
        info = [query_info(shape, path) for path in unique.values()]
        totals['marked_goal_queries'] += len(info)
        for child_size, parent_degree, bits in info:
            distributions[(child_size, parent_degree, bits)] += 1
            patterns[bits] += 1
        bits_present = {x[2] for x in info}
        # Test trees have 110; strict training trees have 101/011 and no 110.
        if '110' in bits_present:
            totals['test_shapes_with_110'] += 1
        elif bits_present & {'101', '011'}:
            totals['strict_train_shapes_101_or_011_without_110'] += 1
        for bit in ('101', '011'):
            if bit in bits_present and '110' not in bits_present:
                totals[f'strict_train_shapes_with_{bit}'] += 1
        # Use physical branches here, since symmetry can merge marked queries.
        branch_bits = [{query_info(shape, p)[2] for p in paths if p[0] == b}
                       for b in (0, 1)]
        if all('110' in bits for bits in branch_bits):
            totals['shapes_110_in_both_root_branches'] += 1
    return {
        'counts': dict(totals),
        'query_pattern_counts': histogram(patterns),
        'query_distribution': [
            {'root_child_size': k[0], 'goal_parent_degree': k[1],
             'branch_bits_depth_1_2_3': k[2], 'queries': v}
            for k, v in sorted(distributions.items())],
    }


def canonical_from_edges(edges, root):
    children = {}
    for parent, child in edges:
        children.setdefault(parent, []).append(child)
    def build(node):
        return tuple(sorted(build(child) for child in children.get(node, [])))
    return build(root)


def motif_pair(first, second):
    # Each branch has four backbone nodes below root plus one side leaf.
    edges = []
    for prefix, motif in (('a', first), ('b', second)):
        chain = [f'{prefix}{i}' for i in range(1, 5)]
        edges.append(('root', chain[0]))
        edges.extend(zip(chain, chain[1:]))
        edges.append((chain[0 if motif == 'A' else 1], f'{prefix}side'))
    return canonical_from_edges(edges, 'root')


def backward(edges, root, goal):
    parents = {}
    for parent, child in edges:
        if child in parents:
            raise ValueError('not a unique-parent tree')
        parents[child] = parent
    reverse = [goal]
    while reverse[-1] != root:
        reverse.append(parents[reverse[-1]])
        if len(reverse) > len(edges) + 1:
            raise ValueError('cycle or disconnected goal')
    path = list(reversed(reverse))
    return path[1], list(reversed(path[2:-1])), path


def forward_bfs(edges, root, goal):
    children = {}
    for parent, child in edges:
        children.setdefault(parent, []).append(child)
    queue = deque([(root, [root])])
    while queue:
        node, path = queue.popleft()
        if node == goal:
            return path
        queue.extend((child, path + [child]) for child in children.get(node, []))
    raise ValueError('unreachable goal')


def example_audit(seed, draws):
    edges = [('A', 'B'), ('B', 'D'), ('D', 'F'), ('F', 'H'),
             ('A', 'C'), ('C', 'E'), ('E', 'G'), ('G', 'J'),
             ('B', 'I'), ('E', 'K')]
    nodes = sorted({v for edge in edges for v in edge})
    rng = random.Random(seed)
    base_answer, base_trace, base_path = backward(edges, 'A', 'H')
    assert base_path == forward_bfs(edges, 'A', 'H')
    other_answer, _, _ = backward(edges, 'A', 'J')
    assert base_answer != other_answer and base_trace == ['F', 'D']
    for _ in range(draws):
        labels = nodes[:]
        rng.shuffle(labels)
        mapping = dict(zip(nodes, labels))
        cards = [(mapping[a], mapping[b]) for a, b in edges]
        rng.shuffle(cards)
        answer, trace, path = backward(cards, mapping['A'], mapping['H'])
        assert path == forward_bfs(cards, mapping['A'], mapping['H'])
        assert answer == mapping[base_answer]
        assert trace == [mapping[x] for x in base_trace]
        assert backward(cards, mapping['A'], mapping['J'])[0] != answer
    rewired = [('B', 'E') if e == ('B', 'D') else
               ('C', 'D') if e == ('C', 'E') else e for e in edges]
    new_answer, new_trace, new_path = backward(rewired, 'A', 'H')
    assert new_path == forward_bfs(rewired, 'A', 'H')
    assert new_answer == 'C' and new_trace == base_trace
    return {
        'edges': edges, 'root': 'A', 'goal': 'H', 'path': base_path,
        'answer': base_answer, 'backward_trace_depth3_then_depth2': base_trace,
        'paired_goal': 'J', 'paired_answer': other_answer,
        'three_condition_outputs': {
            'primary_target': 'full forward path excluding known root',
            'direct': ['B', 'D', 'F', 'H'],
            'state': ['F', 'D', 'B', 'D', 'F', 'H'],
            'filler': ['.', '.', 'B', 'D', 'F', 'H'],
            'state_trace_length': 2,
            'next_hop_metric': 'B',
            'confound': 'The trace omits the first hop but repeats later answer-path nodes, providing auxiliary supervision and a reconstruction cue.',
        },
        'shuffle_relabel_draws': draws,
        'rewire': {'replace_edge_slots': [[['B', 'D'], ['B', 'E']],
                                          [['C', 'E'], ['C', 'D']]],
                   'path': new_path, 'answer': new_answer, 'trace': new_trace},
    }


def main():
    start = time.perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='repository-relative JSON output')
    parser.add_argument('--seed', type=int, default=8014)
    args = parser.parse_args()
    output = Path(args.output)
    if output.is_absolute() or '..' in output.parts:
        parser.error('--output must be a repository-relative path without ..')
    root = Path(__file__).resolve().parents[2]
    if Path.cwd().resolve() != root:
        parser.error('run from the repository root')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
    if dirty:
        parser.error('tracked source is dirty; preserve a source snapshot before running')
    script = Path(__file__).resolve()
    script_hash = hashlib.sha256(script.read_bytes()).hexdigest()
    audits = {str(n): audit_shapes(n) for n in (11, 13, 16)}
    motif_shapes = {pair: motif_pair(*pair) for pair in ('AA', 'BB', 'AB', 'BA')}
    assert motif_shapes['AB'] == motif_shapes['BA']
    motif = {'train_AA_BB_shape_classes': len({motif_shapes['AA'], motif_shapes['BB']}),
             'test_AB_shape_classes': len({motif_shapes['AB'], motif_shapes['BA']}),
             'train_test_overlap': len({motif_shapes['AA'], motif_shapes['BB']} &
                                       {motif_shapes['AB'], motif_shapes['BA']}),
             'note': 'Random labels and edge-card orders do not add structural classes.'}
    example = example_audit(args.seed, 1000)
    result = {
        'run_type': 'data-design-audit', 'seed': args.seed,
        'command': [Path(sys.executable).name, script.relative_to(root).as_posix(), *sys.argv[1:]],
        'source_head': head, 'tracked_source_dirty': False,
        'script_sha256': script_hash, 'python_version': platform.python_version(),
        'runtime': {'device': 'CPU', 'platform': platform.system(),
                    'elapsed_seconds_before_output': time.perf_counter() - start},
        'scope': 'Root-degree-two shapes with depth-four leaves in both branches; '
                 'queries deduplicated by marked-tree isomorphism.',
        'split': 'Whole unlabelled trees; strict train excludes every tree with any 110 goal.',
        'candidate_status': 'rejected_as_clean_composition',
        'candidate_rejection_reasons': [
            'Selected training patterns 101 and 011 always have goal-parent degree 2; test pattern 110 has goal-parent degree 1.',
            'Depth-3 branching state 0 never occurs in selected training queries but occurs in every 110 test query.',
            'The candidate split therefore confounds composition with held-out local features.',
        ],
        'shape_audits': audits, 'minimal_motif_n11': motif,
        'generator_checks': example,
        'interpretation': 'Generator and data checks only; no model performance measured.',
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()


