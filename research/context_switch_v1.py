"""Frozen development screen: persistent circuit A -> B -> A with fresh controls."""
from __future__ import annotations
import argparse
import itertools
import math
import os
import uuid
import zipfile
from pathlib import Path

from experiments.experiment_batch import ROOT, read, write, sha, digest, lock, environment, require
from research import context_switch_evidence as V

BASE = {
    'experiments/functional_discovery_v0.py': '182c457b552d81995dfb4b4eaf9976218d5dd4a58d4e46a0056a4b36a32bd669',
    'experiments/functional_discovery_evidence.py': '2288379f0593295af3a5184dc6a992daed86b74741d187ab2a264f05f164c007',
    'symplectic_rf.py': '898a17f3c9a542d9f62e815d9621f02ce96ede335f1a669adb95f9d0f41953b1',
    'research/shadow_state.py': '460a33095b7dd6dfb54cbcfd3477d8e55b6a16c117f32bc792ccc361dd5b8b2c',
    'functional_discovery.pl': 'ab7d94caed70f62072260f5899fc01254fb1a1406fc566374571a264a0aca4fa',
    'experiments/experiment_batch.py': '8d88326dfe4924eac003302db711e289dd92fc8616c5d7a44d9dd55aaea678bf',
    'experiments/evidence_validation.py': 'be4a06723e9116ae349436f7fa30261dc686dbab90ff507994bf0f8536b4dbb6',
    'experiments/run_environment.py': '3ace380f4b09fe24a0f2cfa1e82fd739e456a344635865d5d2e5cb36bfdc375f',
}


def pins():
    found = {p: sha(ROOT/p) for p in BASE}
    require(found == BASE, 'original discovery sources changed; use pinned checkout')
    for p in ('research/context_switch_v1.py', 'research/context_switch_evidence.py'):
        found[p] = sha(ROOT/p)
    return found


def epoch(s, a, b, amp):
    import torch
    from research.shadow_state import state_hash, fingerprint, rng_state
    require(s.dt == 0.001, 'unexpected timebase')
    # 800 ticks at 45 Hz = exactly 36 carrier cycles. Reusing the sampled
    # carrier is phase-continuous at epoch boundaries, without floating drift.
    initial, rng = state_hash(s), fingerprint(rng_state())
    weights = s.W.clone()
    bins = [0]*8
    with torch.no_grad():
        for t in range(800):
            carrier = amp * math.sin(2*math.pi*45*t*s.dt)
            spike = s.step_oscillators(torch.tensor([a*carrier,b*carrier,0.0]))
            bins[t//100] += int(spike[2])
    require(torch.equal(s.W, weights), 'frozen topology changed')
    return dict(start=initial, end=state_hash(s), rng_start=rng,
                rng_end=fingerprint(rng_state()), bins=bins)


def execute(snapshot, source, target, pair, fresh):
    with snapshot.branch() as s:
        continuous = [epoch(s, *pair, amp) for amp in (source,target,source)]
    return dict(source=source,target=target,input=list(pair),continuous=continuous,reset=fresh)


def produce(candidate, seed, manifest_digest):
    import torch
    from experiments.functional_discovery_v0 import build_snapshot, CANDIDATES
    torch.set_num_threads(1)
    snapshot = build_snapshot(CANDIDATES[candidate], seed)
    fresh = {}
    for amp, pair in itertools.product(V.AMPS, V.INPUTS):
        with snapshot.branch() as s:
            fresh[amp,pair] = epoch(s,*pair,amp)
    rows = [execute(snapshot,s,t,p,fresh[t,p]) for s,t,p in V.keys()]
    s,t,p = V.keys()[0]
    with snapshot.branch() as substrate:
        control = epoch(substrate,*p,t)
    replay = execute(snapshot,s,t,p,control)
    return dict(schema='nsr.context_switch/1',candidate=candidate,seed=seed,
                manifest_sha256=manifest_digest,rows=rows,replay=replay)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['run','status','pack'])
    p.add_argument('folder',type=Path)
    p.add_argument('--split',choices=['smoke','dev'],default='dev')
    p.add_argument('--zip',type=Path)
    a = p.parse_args()
    folder = a.folder.resolve()
    jobs = [('c03',9)] if a.split == 'smoke' else list(itertools.product(V.TABLES,(9,10,11)))
    if a.action == 'run':
        folder.mkdir(parents=True,exist_ok=True)
    with lock(folder):
        manifest = dict(schema='nsr.context_switch_campaign/1',split=a.split,
                        jobs=[list(j) for j in jobs],sources=pins(),
                        environment=environment(),endpoint_evidence=V.EVIDENCE,
                        amps=list(V.AMPS),epoch_ticks=800,bin_ticks=100,
                        threshold_count=8,carrier_hz=45,dt=0.001,
                        scope='exploratory_development_not_holdout')
        mp = folder/'manifest.json'
        if mp.exists():
            require(read(mp)==manifest,'manifest or environment mismatch')
        else:
            require(a.action=='run','missing manifest')
            write(mp,manifest)
        summaries = []
        for candidate,seed in jobs:
            final = folder/f'{candidate}-{seed}.json'
            if not final.exists() and a.action=='run':
                print('RUN',candidate,seed,flush=True)
                result = produce(candidate,seed,digest(manifest))
                V.verify(result,candidate,seed,digest(manifest))
                require(pins()==manifest['sources'],'source drift')
                temp = folder/f'attempt-{uuid.uuid4().hex}.json'
                write(temp,result)
                os.replace(temp,final)
            if final.exists():
                summary = V.verify(read(final),candidate,seed,digest(manifest))
                summaries.append(dict(candidate=candidate,seed=seed,sha256=sha(final),verification=summary))
                print('VERIFIED',candidate,seed,summary['endpoint_matches'],'/36 endpoint matches',flush=True)
        require(pins()==manifest['sources'],'source drift')
        print(f'{len(summaries)}/{len(jobs)} verified shards; scientific mismatches retained',flush=True)
        if a.action=='pack':
            require(len(summaries)==len(jobs) and a.zip is not None
                    and folder not in a.zip.resolve().parents,'complete run and external zip required')
            import json
            with zipfile.ZipFile(a.zip,'x',compression=zipfile.ZIP_DEFLATED) as z:
                z.write(mp,'manifest.json')
                for rec in summaries:
                    n=f"{rec['candidate']}-{rec['seed']}.json"
                    z.write(folder/n,n)
                z.writestr('verified_summary.json',json.dumps(summaries,allow_nan=False,indent=2))
        return 0 if len(summaries)==len(jobs) else 1


if __name__=='__main__':
    raise SystemExit(main())
