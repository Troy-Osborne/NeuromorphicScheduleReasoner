"""Scoped specialist observations from verified Functional Discovery artifacts."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REVIEWED_PLANS = {
    version: ROOT / f'experiments/plans/discovery_dev_v{version}.json' for version in (2, 3)
}
PRODUCER_SOURCES = {
    'experiments/functional_discovery_v0.py', 'symplectic_rf.py',
    'functional_discovery.pl', 'experiments/functional_discovery_evidence.py',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON key')
    return result


def decode(raw):
    data = json.loads(raw, object_pairs_hook=unique)
    json.dumps(data, allow_nan=False)
    return data


def check_sources(artifact, pins):
    declared = artifact['source_sha256']
    normalized = {k.replace('\\', '/'): v for k, v in declared.items()}
    require(len(normalized) == len(declared), 'duplicate normalized source')
    required = PRODUCER_SOURCES
    if artifact.get('artifact_version', 2) == 3:
        required = required | {'research/shadow_state.py'}
    require(set(normalized) == required, 'unexpected or missing producer sources')
    require(all(normalized[k] == pins[k] for k in required),
            'artifact does not match reviewed producer pins')
    return normalized


def project(artifact, observations, digest, sources):
    """Only call with observations returned by the raw-trial verifier."""
    registry, reports = [], []
    context = {k: artifact[k] for k in ('protocol', 'config', 'seeds', 'amplitudes',
                                       'settle_ticks', 'measure_ticks', 'threshold',
                                       'python', 'torch', 'platform')}
    context['stimulus'] = 'shared_phase_45_hz_held_carrier'
    context['revision'] = artifact.get('revision')
    context['artifact_version'] = artifact.get('artifact_version', 2)
    for obs in observations:
        rows = obs['stable_rows']
        observed = {2*r['a'] + r['b']: r['y'] for r in rows}
        hypotheses = [list(t) for t in itertools.product((0, 1), repeat=4)
                      if all(t[i] == v for i, v in observed.items())]
        key = 'fd:' + digest + ':' + obs['id']
        status = 'unresolved'
        if len(observed) == 4 and len(hypotheses) == 1:
            status = 'provisional_observation'
            registry.append(dict(key=key, arity=2, table=hypotheses[0]))
        reports.append(dict(key=key, candidate=obs['id'], status=status,
                            stable_rows=rows, consistent_tables=hypotheses,
                            intervention_changes=obs['intervention_changes'],
                            physical_status='unknown'))
    return dict(schema='nsr.discovery_registry/1', artifact_sha256=digest,
                sources=sources, context=context, registry=registry,
                observations=reports, physical_status='unknown',
                provenance='declared_pins_and_internal_consistency_not_execution_attestation')


def import_artifact(path, *, include_trials=False):
    from experiments import functional_discovery_evidence as verifier
    raw = path.read_bytes()
    artifact = decode(raw)
    current_pins = decode(REVIEWED_PLANS[verifier.ARTIFACT_VERSION].read_bytes())['required_sources']
    actual = hashlib.sha256(Path(verifier.__file__).read_bytes()).hexdigest()
    require(actual == current_pins['experiments/functional_discovery_evidence.py'],
            'local verifier differs from reviewed pin')
    pins = decode(REVIEWED_PLANS[artifact['artifact_version']].read_bytes())['required_sources']
    sources = check_sources(artifact, pins)
    observations = verifier.validated_observations(artifact, require_replay=True)
    digest = hashlib.sha256(raw).hexdigest()
    report = project(artifact, observations, digest, sources)
    if include_trials:
        # Keep the original registry payload small for existing callers.
        report['schema'] = 'nsr.discovery_trials/1'
        report['decoder'] = dict(output_index=verifier.OUT, comparison='greater_or_equal',
                                 threshold=artifact['threshold'], measure_ticks=artifact['measure_ticks'])
        report['trials'] = [dict(candidate=c['id'], weights=c['weights'], trial=t)
                            for c in artifact['candidates'] for t in c['trials']]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trials', action='store_true', help='include verified per-trial witnesses')
    parser.add_argument('artifact', type=Path)
    args = parser.parse_args()
    try:
        report = import_artifact(args.artifact, include_trials=args.trials)
        json.dump(report, sys.stdout, allow_nan=False)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
        print(f'Discovery registry rejected: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
