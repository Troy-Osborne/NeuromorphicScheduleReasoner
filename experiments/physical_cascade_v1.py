"""Exploratory physical cascade V1; independent of the shared evidence pipeline.

Drive only the first oscillator. Intermediate nodes communicate via native
spike delivery; no decoded-bit feedback or per-stage external drive.
The fixed-gain arm is an explicit intervention, not autonomous homeostasis.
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
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON

DEPTHS = (1, 2, 4, 8)
N = max(DEPTHS) + 1
SOURCE, OUT = 0, N - 1
CONFIG = dict(max_nodes=N, seed_nodes=N, phasor_dim=32,
              resonant_band_hz=(45, 45), input_routing="anchors", n_anchors=1,
              damping_mode="bandwidth", resonance_bw_hz=3.,
              telemetry_mode="lazy_provenance", max_axonal_delay_ms=0)
# First edge always W=2 with native eligibility gain. Only subsequent edges
# change, so gain candidates have an identical depth-one positive control.
CANDIDATES = {"native2": (2., None), "native4": (4., None),
              "native8": (8., None), "fixed4": (4., .5),
              "fixed8": (8., .5)}
CONTEXTS = {
    "smoke": ((0,), (.4, .85), (0.,)),
    "dev": ((0, 1), (.4, .85), (0., math.pi/2)),
    "holdout": ((3, 4), (.3, .6, 1.), (math.pi/4, 3*math.pi/4)),
}
SETTLE, MEASURE = 200, 300
MIN_SPIKES = 6
ARMS = ("live", "cut")


def path_nodes(depth):
    if depth not in DEPTHS:
        raise ValueError("unsupported depth")
    return (SOURCE, *range(1, depth), OUT)


def edges(depth, arm):
    path = path_nodes(depth)
    links = list(zip(path[:-1], path[1:]))
    if arm == "cut":
        del links[len(links)//2]
    elif arm != "live":
        raise ValueError(arm)
    return links


def build(seed, depth, candidate, arm):
    # Fresh instance for each deterministic fast-loop trial. All slots are
    # live CON even if disconnected, keeping allocation/anchor set constant.
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        s = MorphogeneticSubstrate(CONFIG, device="cpu")
    for i in range(N):
        s._init_con_node(i, 45.)
    s.sensory_mask.zero_()
    s.sensory_mask[SOURCE] = True
    s.W.zero_()
    s.G.zero_()
    s.elig.zero_()
    weight, fixed_gain = CANDIDATES[candidate]
    fixed_edges = []
    for pre, post in edges(depth, arm):
        s.W[post, pre] = 2. if pre == SOURCE else weight
        s.G[post, pre] = .5
        if pre != SOURCE and fixed_gain is not None:
            fixed_edges.append((post, pre))
    assert (s.caste == CASTE_CON).all()
    return s, fixed_edges, fixed_gain


def stimulus(t, dt, amp, phase):
    # Off 300 ticks, on 500, off 500; continuous carrier clock during on.
    on = MEASURE <= t < MEASURE + SETTLE + MEASURE
    return amp * math.sin(2*math.pi*45*(t-MEASURE)*dt + phase) if on else 0.


def window(t):
    if 0 <= t < MEASURE:
        return "quiet"
    if MEASURE + SETTLE <= t < MEASURE + SETTLE + MEASURE:
        return "on"
    if MEASURE + SETTLE + MEASURE + SETTLE <= t < 3*MEASURE + 2*SETTLE:
        return "recovery"
    return None


def classify(counts, arm):
    """Cut arm must stay below threshold; live must go 0 -> 1 -> 0."""
    table = [int(counts[k] >= MIN_SPIKES) for k in ("quiet", "on", "recovery")]
    expected = [0, 1, 0] if arm == "live" else [0, 0, 0]
    return table, table == expected


@torch.no_grad()
def execute(seed, depth, candidate, arm, amp, phase):
    s, fixed_edges, gain = build(seed, depth, candidate, arm)
    path = path_nodes(depth)
    links = edges(depth, arm)
    fixed_w = s.W.clone()
    counts = {k: torch.zeros(N, dtype=torch.int64) for k in ("quiet", "on", "recovery")}
    squares = {k: torch.zeros(N, dtype=torch.float64) for k in counts}
    charge = {k: torch.zeros(N, dtype=torch.float64) for k in counts}
    clamp_ticks = torch.zeros(N, dtype=torch.int64)
    latency = [None] * N
    drive = torch.zeros(N)
    for t in range(3*MEASURE + 2*SETTLE):
        drive[SOURCE] = stimulus(t, s.dt, amp, phase)
        for post, pre in fixed_edges:
            # Engine will update G after its step; override only immediately
            # before delivery, so measured G is the one actually used.
            s.G[post, pre] = gain
        effective_w = s.W * s.G
        spikes = s.step_oscillators(drive)
        if MEASURE <= t < 2*MEASURE + SETTLE:
            for node in path:
                if latency[node] is None and bool(spikes[node]):
                    latency[node] = (t-MEASURE)*s.dt*1000.
        clamp_ticks += ((s.x.abs() >= .9*s.state_clamp) |
                        (s.y.abs() >= .9*s.state_clamp)).long()
        k = window(t)
        if k is not None:
            counts[k] += spikes.long()
            squares[k] += (s.x.double().square() + s.y.double().square())
            charge[k] += (effective_w @ s.delivered_spikes).abs().double()
    if not torch.equal(s.W, fixed_w):
        raise AssertionError("unexpected weight change during fixed topology trial")
    output_counts = {k:int(v[OUT]) for k,v in counts.items()}
    table, passed = classify(output_counts, arm)
    return dict(seed=seed, depth=depth, candidate=candidate, arm=arm,
                amplitude=amp, phase=phase, path=list(path),
                edges=[list(e) for e in links],
                counts={k:v.tolist() for k,v in counts.items()},
                rms={k:(v/MEASURE).sqrt().tolist() for k,v in squares.items()},
                mean_abs_synaptic_current={k:(v/MEASURE).tolist() for k,v in charge.items()},
                first_spike_after_on_ms=latency, clamp_ticks=clamp_ticks.tolist(),
                output_counts=output_counts, table=table, passed=passed)


def summarize(rows):
    out = {}
    for depth, candidate in sorted({(r["depth"], r["candidate"]) for r in rows}):
        batch = [r for r in rows if r["depth"] == depth and r["candidate"] == candidate]
        keyed = {(r["seed"],r["amplitude"],r["phase"],r["arm"]):r for r in batch}
        if len(keyed) != len(batch):
            raise ValueError("duplicate cascade row")
        live = [r for r in batch if r["arm"] == "live"]
        cut = [r for r in batch if r["arm"] == "cut"]
        if not live or {(r["seed"],r["amplitude"],r["phase"]) for r in live} != {
                (r["seed"],r["amplitude"],r["phase"]) for r in cut}:
            raise ValueError("missing matched cascade arm")
        out[f"{depth}:{candidate}"] = dict(
            live_n=len(live), live_pass=sum(r["passed"] for r in live),
            cut_n=len(cut), cut_pass=sum(r["passed"] for r in cut),
            on_spike_min=min(r["output_counts"]["on"] for r in live),
            on_spike_max=max(r["output_counts"]["on"] for r in live),
            off_spike_max=max(max(r["output_counts"][k] for k in ("quiet","recovery")) for r in live),
            cut_spike_max=max(max(r["output_counts"].values()) for r in cut),
            max_clamp_ticks=max(max(r["clamp_ticks"]) for r in batch))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", choices=tuple(CONTEXTS), default="smoke")
    p.add_argument("--depths", type=int, nargs="+", choices=DEPTHS, default=[1,2])
    p.add_argument("--candidates", nargs="+", choices=tuple(CANDIDATES), required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if len(set(a.depths)) != len(a.depths) or len(set(a.candidates)) != len(a.candidates):
        p.error("duplicate factors")
    if a.split == "holdout" and len(a.candidates) != 1:
        p.error("freeze one candidate using dev results before holdout")
    if a.output.exists():
        p.error("choose a new output path")
    torch.set_num_threads(1)
    seeds, amps, phases = CONTEXTS[a.split]
    rows = []
    for depth, candidate in itertools.product(a.depths, a.candidates):
        batch = [execute(seed,depth,candidate,arm,amp,phase)
                 for seed,amp,phase,arm in itertools.product(seeds,amps,phases,ARMS)]
        # Repeat a driven live trial, not just the silent control.
        first = batch[0]
        if execute(first["seed"],depth,candidate,"live",first["amplitude"],first["phase"]) != first:
            raise RuntimeError("driven replay mismatch")
        rows.extend(batch)
        print(summarize(batch), flush=True)
    expected = len(a.depths)*len(a.candidates)*len(seeds)*len(amps)*len(phases)*len(ARMS)
    if len(rows) != expected:
        raise RuntimeError("incomplete cascade batch")
    try:
        revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):
        revision = None
    artifact = dict(schema="physical_cascade_v1", revision=revision,
                    source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                                   for f in (Path(__file__).resolve(),ROOT/"symplectic_rf.py")},
                    config=CONFIG, split=a.split, seeds=seeds, amplitudes=amps, phases=phases,
                    depths=a.depths, candidates={k:CANDIDATES[k] for k in a.candidates},
                    settle=SETTLE, measure=MEASURE, min_spikes=MIN_SPIKES,
                    torch=str(torch.__version__), python=platform.python_version(),
                    summary=summarize(rows), trials=rows)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(artifact,f,indent=2,allow_nan=False)


if __name__ == "__main__":
    main()
