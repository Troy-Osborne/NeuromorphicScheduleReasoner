"""Data-only checks of context-switch trajectories; no simulator import."""
import itertools
import re

AMPS = (0.3, 0.6, 1.0)
INPUTS = tuple(itertools.product((0, 1), repeat=2))
TABLES = {'c03': ('0001', '0111', '0111'),
          'c04': ('0000', '0010', '0110'),
          'c06': ('0111', '0111', '0111')}
# Endpoint predictions from exploratory repertoire archive, not certified gates.
EVIDENCE = 'fc85000da162623f5251fb447ae819c467f96a2261bff8e932a563db7b342351'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def keys():
    return list(itertools.product(AMPS, AMPS, INPUTS))


def bit(epoch):
    return int(sum(epoch['bins'][4:]) >= 8)


def validate_epoch(e):
    require(set(e) == {'start', 'end', 'rng_start', 'rng_end', 'bins'}, 'epoch fields')
    require(all(isinstance(e[k], str) and re.fullmatch('[0-9a-f]{64}', e[k])
                for k in ('start', 'end', 'rng_start', 'rng_end')), 'state digest')
    require(e['rng_start'] == e['rng_end'], 'unexpected RNG change')
    require(isinstance(e['bins'], list) and len(e['bins']) == 8
            and all(type(x) is int and 0 <= x <= 100 for x in e['bins']), 'spike bins')


def verify(data, candidate, seed, manifest_digest):
    require(data['schema'] == 'nsr.context_switch/1' and data['candidate'] == candidate
            and data['seed'] == seed and data['manifest_sha256'] == manifest_digest,
            'shard identity')
    rows = data['rows']
    grid = [(r['source'], r['target'], tuple(r['input'])) for r in rows]
    require(grid == keys(), 'missing, duplicate or reordered trial')
    initial = set()
    reset = {}
    prefixes = {}
    summary = []
    for r in rows:
        a, b = r['input']
        source, target = r['source'], r['target']
        epochs = r['continuous']
        require(len(epochs) == 3, 'expected source-target-source')
        for e in epochs + [r['reset']]:
            validate_epoch(e)
        first, second, third = epochs
        fresh = r['reset']
        initial.add((first['start'], first['rng_start']))
        initial.add((fresh['start'], fresh['rng_start']))
        require(first['end'] == second['start'] and second['end'] == third['start']
                and first['rng_end'] == second['rng_start']
                and second['rng_end'] == third['rng_start'], 'continuity broken')
        k = (source, a, b)
        require(prefixes.setdefault(k, first) == first, 'unmatched source prefix')
        k = (target, a, b)
        require(reset.setdefault(k, fresh) == fresh, 'unmatched fresh control')
        expected = [int(TABLES[candidate][AMPS.index(amp)][2*a+b])
                    for amp in (source, target, source)]
        observed = [bit(e) for e in epochs]
        summary.append(dict(source=source, target=target, input=[a,b],
                            expected=expected, observed=observed, reset=bit(fresh),
                            endpoint_match=observed == expected,
                            target_matches_reset=observed[1] == bit(fresh),
                            return_matches_initial=observed[2] == observed[0]))
    require(len(initial) == 1, 'unmatched initial snapshots')
    require(all(prefixes[k] == reset[k] for k in prefixes), 'fresh/prefix mismatch')
    require(data['replay'] == rows[0], 'replay mismatch')
    return dict(scope='exploratory_simulation', physical_status='unknown',
                review_status='unreviewed', rows=summary,
                endpoint_matches=sum(r['endpoint_match'] for r in summary),
                reset_matches=sum(r['target_matches_reset'] for r in summary),
                return_matches=sum(r['return_matches_initial'] for r in summary),
                obligations=['unseen_confirmation', 'phase_and_noise_margin',
                             'input_history', 'compiler_transition_cost',
                             'composite_handover'])
