"""Non-temporal functional discovery pilot; no growth, no reward, no learned readout.

Bits are held across a fixed carrier window. This is an interface experiment,
not a claim about learned gates. Every live/twin arm starts from a fresh
identically seeded substrate. A twin removes an edge before executing.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import subprocess
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from symplectic_rf import MorphogeneticSubstrate

CONFIG = dict(max_nodes=3, phasor_dim=32, seed_nodes=3,
              resonant_band_hz=(45,45), n_anchors=2,
              input_routing="anchors", damping_mode="bandwidth",
              resonance_bw_hz=3.0, telemetry_mode="lazy_provenance")
A, B, OUT = 0, 1, 2
# All values are design choices, not tuned or proven gates.
CANDIDATES = {
    "c00": (0.0, 0.0),
    "c01": (1.0, 0.0),
    "c02": (0.0, 1.0),
    "c03": (1.0, 1.0),
    "c04": (1.0, -1.0),
    "c05": (0.25, 0.25),
    "c06": (2.0, 2.0),
}
INPUTS = list(itertools.product((0,1), repeat=2))
ARMS = ("live", "remove_a", "remove_b", "disconnect")
THRESHOLD = 0.02  # fraction of measurement ticks with an output spike
SETTLE = 400
MEASURE = 400

def build(weights, seed, arm):
    torch.manual_seed(seed)
    s = MorphogeneticSubstrate(CONFIG)
    for i in range(3):
        s._init_con_node(i,45.0)
    s.sensory_mask[:2] = True
    s.W[OUT,A] = weights[0] if arm not in ("remove_a","disconnect") else 0
    s.W[OUT,B] = weights[1] if arm not in ("remove_b","disconnect") else 0
    s.G[s.W != 0] = 0.5
    # Matched initial conditions independent of the intervention.
    s.x.copy_(0.001 * torch.randn(3))
    s.y.copy_(0.001 * torch.randn(3))
    return s

@torch.no_grad()
def execute(weights, seed, arm, a, b, amplitude):
    s = build(weights, seed, arm)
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
    return dict(a=a,b=b,seed=seed,arm=arm,amplitude=amplitude,
                spike_counts=counts.tolist(),output_rate=rate,
                output_x_rms=math.sqrt(ss/MEASURE),
                y=int(rate >= THRESHOLD))

def stable_rows(records, arm):
    rows = []
    for a,b in INPUTS:
        vals = {r["y"] for r in records if r["arm"] == arm and
                (r["a"],r["b"]) == (a,b)}
        if len(vals) == 1:
            rows.append(dict(a=a,b=b,y=vals.pop()))
    return rows

def summarize(cid, weights, records):
    live = {(r["a"],r["b"],r["seed"],r["amplitude"]):r
            for r in records if r["arm"] == "live"}
    changes = {}
    for arm in ARMS[1:]:
        comparisons = [(live[(r["a"],r["b"],r["seed"],r["amplitude"])],r)
                       for r in records if r["arm"] == arm]
        changes[arm] = dict(n=len(comparisons),
                            changed_bits=sum(x["y"] != y["y"] for x,y in comparisons),
                            mean_abs_rate_delta=sum(abs(x["output_rate"]-y["output_rate"])
                                                    for x,y in comparisons)/len(comparisons))
    return dict(id=cid,weights=list(weights),stable_rows=stable_rows(records,"live"),
                stable_rows_by_arm={arm:stable_rows(records,arm) for arm in ARMS},
                intervention_changes=changes, trials=records)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def revision():
    try:
        return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):
        return None

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seeds",nargs="+",type=int,default=[0,1,2])
    p.add_argument("--amplitudes",nargs="+",type=float,default=[0.4,0.85])
    p.add_argument("--candidates",nargs="+",choices=list(CANDIDATES),default=list(CANDIDATES))
    p.add_argument("--output",type=Path,default=ROOT/"experiments/results/functional_discovery_v0.json")
    args = p.parse_args()
    if args.output.exists():
        p.error("output already exists; choose a new path")
    if len(set(args.seeds)) != len(args.seeds) or len(set(args.amplitudes)) != len(args.amplitudes):
        p.error("seeds and amplitudes must be unique")
    if any(not math.isfinite(a) or a <= 0 for a in args.amplitudes):
        p.error("amplitudes must be positive and finite")
    if len(set(args.candidates)) != len(args.candidates):
        p.error("candidates must be unique")
    torch.set_num_threads(1)
    results=[]
    for cid in args.candidates:
        w=CANDIDATES[cid]
        records=[execute(w,seed,arm,a,b,amp)
                 for seed,amp,(a,b),arm in itertools.product(args.seeds,args.amplitudes,INPUTS,ARMS)]
        summary=summarize(cid,w,records)
        # Independent repeat of an identical live trial: exact equality is a
        # local deterministic replay check, not general reproducibility.
        # Recheck all four input rows, including driven rows, in reverse order.
        replays = []
        for a,b in reversed(INPUTS):
            original=next(r for r in records if r["arm"]=="live" and
                          r["seed"]==args.seeds[0] and r["amplitude"]==args.amplitudes[0]
                          and (r["a"],r["b"])==(a,b))
            repeat=execute(w,args.seeds[0],"live",a,b,args.amplitudes[0])
            replays.append(dict(a=a,b=b,identical=repeat==original))
        summary["replay_rows"]=replays
        summary["replay_identical"]=all(r["identical"] for r in replays)
        if not summary["replay_identical"]:
            raise RuntimeError("replay mismatch for "+cid)
        results.append(summary)
        print(cid, "stable rows", summary["stable_rows"], "replay",summary["replay_identical"],flush=True)
    artifact=dict(schema="functional_discovery_v0",protocol="held_carrier_v0",
                  revision=revision(),source_sha256={str(p.relative_to(ROOT)):digest(p) for p in
                      (Path(__file__).resolve(),ROOT/"symplectic_rf.py",ROOT/"functional_discovery.pl")},
                  config=CONFIG,seeds=args.seeds,amplitudes=args.amplitudes,
                  settle_ticks=SETTLE,measure_ticks=MEASURE,threshold=THRESHOLD,
                  python=platform.python_version(),torch=str(torch.__version__),
                  platform=platform.platform(),candidates=results)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(artifact,out,indent=2,allow_nan=False)
    print("Wrote",args.output)

if __name__=="__main__":
    main()
