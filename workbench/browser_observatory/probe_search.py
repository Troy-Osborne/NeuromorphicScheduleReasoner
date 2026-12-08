"""Replay the NSR gate-pair export and find exact minimum rewrite-detection probes."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path


def gate(code, x, y):
    return (code >> (2 * x + y)) & 1


@lru_cache(maxsize=32)
def catalogue(source, shared):
    """Each input row is abnz. In shared mode both downstream gates use n."""
    tables = []
    for g in range(16):
        for h in range(16):
            value = 0
            for row in range(16):
                a, b, n, z = ((row >> bit) & 1 for bit in (3, 2, 1, 0))
                signal = gate(g, gate(source, a, b), n)
                value |= gate(h, signal, n if shared else z) << row
            tables.append(value)
    return tuple(tables)


def verify(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    expected = {'campaign': 'nsr-or-xor-gate-pairs-v1', 'scope': 'exact Boolean reference',
                'rowOrder': 'abnz binary ascending, row zero at least significant bit'}
    if not isinstance(data, dict) or any(data.get(k) != v for k, v in expected.items()):
        raise ValueError('Unrecognised export metadata')
    results = data.get('results')
    if not isinstance(results, list) or len(results) > 256:
        raise ValueError('Expected up to 256 circuit records')
    seen = set()
    for record in results:
        if not isinstance(record, dict):
            raise ValueError('Invalid record')
        i, tables = record.get('id'), record.get('tables')
        if type(i) is not int or not 0 <= i < 256 or i in seen:
            raise ValueError(f'Invalid or repeated circuit ID {i!r}')
        if (not isinstance(tables, list) or any(type(t) is not int for t in tables)
                or tables != [catalogue(code, False)[i] for code in (14, 6)]):
            raise ValueError(f'Truth-table mismatch for circuit {i}')
        seen.add(i)
    return {'verified_records': len(seen), 'missing_records': 256-len(seen)}


def minimum(masks):
    """An optimum must hit the smallest still-unhit difference mask somewhere."""
    @lru_cache(None)
    def solve(remaining):
        if not remaining:
            return ()
        witness = remaining[0]
        choices = []
        for row in range(16):
            bit = 1 << row
            if witness & bit:
                rest = tuple(m for m in remaining if not m & bit)
                choices.append(tuple(sorted((row,) + solve(rest))))
        return min(choices, key=lambda rows: (len(rows), rows))
    constraints = tuple(sorted(set(masks) - {0}, key=lambda m: (bin(m).count('1'), m)))
    return solve(constraints)


def experiment(before, after, shared):
    differences = [a ^ b for a, b in zip(catalogue(before, shared), catalogue(after, shared))]
    rows = minimum(differences)
    probes = sum(1 << r for r in rows)
    witnesses = {}
    for r in rows:
        i = next(i for i, diff in enumerate(differences) if diff & probes == 1 << r)
        witnesses[f'{r:04b}'] = {'pair_id': i, 'all_changed_rows': [
            f'{j:04b}' for j in range(16) if differences[i] & (1 << j)]}
    return {'masked': differences.count(0), 'distinguishable': 256-differences.count(0),
            'minimum_probes': [f'{r:04b}' for r in rows], 'drop_one_witnesses': witnesses}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', nargs='?', type=Path, help='optional browser campaign JSON')
    parser.add_argument('--all-rewrites', action='store_true', help='also compare all 120 unordered source gate pairs')
    args = parser.parse_args()
    report = {'scope': 'Exact four-input Boolean circuits, all 256 downstream gate pairs',
              'source_codes': {'before_OR': 14, 'after_XOR': 6}}
    if args.export:
        try:
            report['browser_export'] = verify(args.export)
        except (OSError, ValueError) as exc:
            parser.exit(2, f'Export verification failed: {exc}\n')
    for shared, label in [(False, 'independent_controls'), (True, 'shared_control')]:
        report[label] = experiment(14, 6, shared)
        if args.all_rewrites:
            counts = Counter()
            for before, after in combinations(range(16), 2):
                result = experiment(before, after, shared)
                counts[len(result['minimum_probes'])] += 1
            report[label]['minimum_size_histogram_all_120_rewrites'] = dict(sorted(counts.items()))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
