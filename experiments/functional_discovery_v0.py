"""Non-temporal functional discovery pilot; no growth, no reward, no learned readout.

Bits are held across a fixed carrier window. Each live/twin arm restores the
same pre-intervention substrate and RNG snapshot. A twin removes edges before
executing.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_validation import refuse_existing, write_new_text  # noqa: E402
from functional_discovery_evidence import (
    A, ARMS, B, CANDIDATES, CONFIG, INPUTS, MEASURE, OUT, SETTLE, THRESHOLD,
    ARTIFACT_VERSION, REMOVED_PORTS, expected_n, expected_trials, input_status,
    replay_plan, stable_rows, summarize,
    verify_artifact,
)
from run_environment import write_run_sidecar  # noqa: E402
sys.path.insert(0, str(ROOT))
from symplectic_rf import MorphogeneticSubstrate
from research.shadow_state import ShadowSnapshot, restore_rng, rng_state

def build_snapshot(weights, seed):
    caller = rng_state()
    try:
        random.seed(seed)
        np.random.seed(seed % 2**32)
        torch.default_generator.manual_seed(seed)
        s = MorphogeneticSubstrate(CONFIG)
        for i in range(3):
            s._init_con_node(i, 45.0)
        s.sensory_mask[:2] = True
        s.W[OUT, A], s.W[OUT, B] = weights
        s.G[s.W != 0] = 0.5
        s.x.copy_(0.001 * torch.randn(3))
        s.y.copy_(0.001 * torch.randn(3))
        return ShadowSnapshot(s)
    finally:
        restore_rng(caller)


def intervene(substrate, arm):
    ports = REMOVED_PORTS[arm]
    if ports:
        substrate.W[OUT, ports] = 0
        substrate.G[OUT, ports] = 0
        substrate.elig[OUT, ports] = 0

@torch.no_grad()
def measure(s, a, b, amplitude):
    weights = s.W.clone()
    counts = torch.zeros(3, dtype=torch.int64)
    ss = 0.0
    for t in range(SETTLE + MEASURE):
        carrier = amplitude * math.sin(2*math.pi*45*t*s.dt)
        drive = torch.tensor([a*carrier,b*carrier,0.0])
        spikes = s.step_oscillators(drive)
        if t >= SETTLE:
            counts += spikes.long()
            ss += float(s.x[OUT])**2
    rate = int(counts[OUT]) / MEASURE
    if not torch.equal(s.W, weights):
        raise RuntimeError("weights changed during a frozen readout")
    return dict(spike_counts=counts.tolist(),output_rate=rate,
                output_x_rms=math.sqrt(ss/MEASURE),
                y=int(rate >= THRESHOLD))


def execute(snapshot, seed, arm, a, b, amplitude):
    measurements, receipt = snapshot.execute(
        lambda trial: intervene(trial, arm),
        lambda trial: measure(trial, a, b, amplitude),
    )
    return dict(a=a, b=b, seed=seed, arm=arm, amplitude=amplitude,
                state=receipt, **measurements)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def revision():
    try:
        return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        return None

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seeds",nargs="+",type=int,default=[0,1,2])
    p.add_argument("--amplitudes",nargs="+",type=float,default=[0.4,0.85])
    p.add_argument("--candidates",nargs="+",choices=list(CANDIDATES),default=list(CANDIDATES))
    p.add_argument("--output",type=Path,default=ROOT/"experiments/results/functional_discovery_v0_shadow_v3.json")
    args = p.parse_args()
    refuse_existing(args.output)  # fail before the run; never overwrite a result
    if len(set(args.seeds)) != len(args.seeds) or len(set(args.amplitudes)) != len(args.amplitudes):
        p.error("seeds and amplitudes must be unique")
    if any(not math.isfinite(a) or a <= 0 for a in args.amplitudes):
        p.error("amplitudes must be positive and finite")
    if len(set(args.candidates)) != len(args.candidates):
        p.error("candidates must be unique")
    sources = {str(p.relative_to(ROOT)): digest(p) for p in
               (Path(__file__).resolve(), ROOT/"symplectic_rf.py", ROOT/"functional_discovery.pl",
                ROOT/"experiments/functional_discovery_evidence.py", ROOT/"research/shadow_state.py")}
    write_run_sidecar(args.output, sys.argv, sources, extra={"artifact_version": ARTIFACT_VERSION})
    torch.set_num_threads(1)
    results=[]
    for cid in args.candidates:
        w=CANDIDATES[cid]
        snapshots = {seed: build_snapshot(w, seed) for seed in args.seeds}
        records=[execute(snapshots[seed],seed,arm,a,b,amp)
                 for seed,amp,(a,b),arm in itertools.product(args.seeds,args.amplitudes,INPUTS,ARMS)]
        summary=summarize(cid,w,records,args.seeds,args.amplitudes)
        # Replay every (arm, input) cell once at the first seed and amplitude and
        # compare with the stored trial. Exact equality is a local determinism
        # check, not general reproducibility.
        checks=[]
        for seed, amp, arm, a, b in reversed(replay_plan(args.seeds, args.amplitudes)):
            stored=next(r for r in records if (r["seed"],r["amplitude"],r["arm"],r["a"],r["b"])==(seed,amp,arm,a,b))
            again=execute(snapshots[seed],seed,arm,a,b,amp)
            checks.append(dict(arm=arm,a=a,b=b,seed=seed,amplitude=amp,identical=again==stored,trial=again))
        summary["replay_checks"]=checks
        summary["replay_identical"]=all(c["identical"] for c in checks)
        results.append(summary)
        print(cid, "stable rows", summary["stable_rows"], "unstable", summary["unstable_rows"],
              "incomplete", summary["incomplete_rows"], "replay", summary["replay_identical"], flush=True)
    artifact=dict(schema="functional_discovery_v0",artifact_version=ARTIFACT_VERSION,protocol="held_carrier_v0",
                  revision=revision(),source_sha256=sources,
                  config=CONFIG,seeds=args.seeds,amplitudes=args.amplitudes,
                  settle_ticks=SETTLE,measure_ticks=MEASURE,threshold=THRESHOLD,
                  python=platform.python_version(),torch=str(torch.__version__),
                  platform=platform.platform(),candidates=results)
    problems=verify_artifact(artifact)
    if problems:
        # Never write an artifact that disagrees with its own evidence.
        for line in problems: print("VERIFY", line, file=sys.stderr)
        raise SystemExit(f"{len(problems)} verification problem(s); nothing written")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    write_new_text(args.output, json.dumps(artifact,indent=2,allow_nan=False))
    print("Wrote",args.output)

if __name__=="__main__":
    main()
