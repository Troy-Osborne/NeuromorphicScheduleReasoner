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
from collections import Counter
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_validation import refuse_existing, write_new_text  # noqa: E402
from run_environment import write_run_sidecar  # noqa: E402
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

def expected_n(seeds, amplitudes):
    """Trials each (arm, input) cell must contain for a complete comparison."""
    return len(seeds) * len(amplitudes)


def input_status(records, arm, n_expected):
    """Per-input status for one arm: stable_0, stable_1, unstable or incomplete.

    'incomplete' means the cell has fewer or more trials than declared. It is never
    treated as stable: one trial is not evidence that an input is consistent.
    """
    status = {}
    for a, b in INPUTS:
        vals = [r["y"] for r in records if r["arm"] == arm and (r["a"], r["b"]) == (a, b)]
        if len(vals) != n_expected:
            state = "incomplete"
        elif len(set(vals)) == 1:
            state = f"stable_{vals[0]}"
        else:
            state = "unstable"
        status[f"{a}{b}"] = state
    return status


def _rows_with(status, want):
    rows = []
    for a, b in INPUTS:
        state = status[f"{a}{b}"]
        if want == "stable" and state.startswith("stable_"):
            rows.append(dict(a=a, b=b, y=int(state[-1])))
        if want == "unstable" and state == "unstable":
            rows.append(dict(a=a, b=b))
        if want == "incomplete" and state == "incomplete":
            rows.append(dict(a=a, b=b))
    return rows


def stable_rows(records, arm, n_expected):
    """Kept for the Prolog consumer: only inputs with complete, agreeing observations."""
    return _rows_with(input_status(records, arm, n_expected), "stable")


def summarize(cid, weights, records, seeds, amplitudes):
    n = expected_n(seeds, amplitudes)
    live = {(r["a"], r["b"], r["seed"], r["amplitude"]): r for r in records if r["arm"] == "live"}
    changes = {}
    for arm in ARMS[1:]:
        pairs, unpaired = [], 0
        for r in records:
            if r["arm"] != arm:
                continue
            base = live.get((r["a"], r["b"], r["seed"], r["amplitude"]))
            if base is None:
                unpaired += 1  # intervention without its matched live trial: reported, never paired
            else:
                pairs.append((base, r))
        changes[arm] = dict(
            n=len(pairs),
            unpaired=unpaired,
            changed_bits=sum(x["y"] != y["y"] for x, y in pairs),
            mean_abs_rate_delta=(sum(abs(x["output_rate"] - y["output_rate"]) for x, y in pairs) / len(pairs))
            if pairs else None,
        )
    status = {arm: input_status(records, arm, n) for arm in ARMS}
    return dict(
        id=cid,
        weights=list(weights),
        input_status=status,
        stable_rows=_rows_with(status["live"], "stable"),
        unstable_rows=_rows_with(status["live"], "unstable"),
        incomplete_rows=_rows_with(status["live"], "incomplete"),
        stable_rows_by_arm={arm: _rows_with(status[arm], "stable") for arm in ARMS},
        intervention_changes=changes,
        trials=records,
    )


def replay_plan(seeds, amplitudes):
    """One trial per (arm, input) at the first seed and amplitude, re-executed and compared."""
    seed, amp = seeds[0], amplitudes[0]
    return [(seed, amp, arm, a, b) for arm in ARMS for a, b in INPUTS]


def expected_trials(seeds, amplitudes):
    return {(seed, amp, arm, a, b) for seed in seeds for amp in amplitudes
            for arm in ARMS for a, b in INPUTS}


def verify_artifact(artifact):
    """Recompute every derived field from the raw trials; return a list of problems.

    An empty list means the stored summaries agree with the evidence they claim
    to summarise. Nothing here trusts a stored summary.
    """
    problems = []
    seeds, amplitudes = artifact["seeds"], artifact["amplitudes"]
    for cand in artifact["candidates"]:
        cid = cand["id"]
        trials = cand["trials"]
        keyed = Counter((t["seed"], t["amplitude"], t["arm"], t["a"], t["b"]) for t in trials)
        for key in sorted(expected_trials(seeds, amplitudes) - set(keyed)):
            problems.append(f"{cid}: missing trial {key[2]} input {key[3]}{key[4]} seed {key[0]} amplitude {key[1]}")
        for key, count in keyed.items():
            if count > 1:
                problems.append(f"{cid}: duplicate trial {key} appears {count} times")
        recomputed = summarize(cid, cand["weights"], trials, seeds, amplitudes)
        for arm in ARMS:
            for key_in, state in recomputed["input_status"][arm].items():
                stored = cand.get("input_status", {}).get(arm, {}).get(key_in)
                if stored != state:
                    problems.append(f"{cid}: input_status {arm} {key_in} stored {stored!r}, evidence gives {state!r}")
        for name in ("stable_rows", "unstable_rows", "incomplete_rows"):
            if cand.get(name) != recomputed[name]:
                problems.append(f"{cid}: {name} disagrees with the trials")
        for arm in ARMS[1:]:
            got, want = cand.get("intervention_changes", {}).get(arm), recomputed["intervention_changes"][arm]
            if got is None or got.get("unpaired") != want["unpaired"] or got["n"] != want["n"] \
                    or got["changed_bits"] != want["changed_bits"]:
                problems.append(f"{cid}: intervention_changes {arm} disagrees with the trials")
            elif want["mean_abs_rate_delta"] is not None and abs(got["mean_abs_rate_delta"] - want["mean_abs_rate_delta"]) > 1e-9:
                problems.append(f"{cid}: intervention_changes {arm} mean delta disagrees with the trials")
        checks = cand.get("replay_checks")
        if checks is None:
            problems.append(f"{cid}: no replay checks recorded")
        else:
            if len(checks) != len(replay_plan(seeds, amplitudes)):
                problems.append(f"{cid}: replay covers {len(checks)} of {len(replay_plan(seeds, amplitudes))} cells")
            if cand.get("replay_identical") != all(c["identical"] for c in checks):
                problems.append(f"{cid}: replay_identical disagrees with the replay checks")
    return problems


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
    p.add_argument("--output",type=Path,default=ROOT/"experiments/results/functional_discovery_v0.json")
    args = p.parse_args()
    refuse_existing(args.output)  # fail before the run; never overwrite a result
    if len(set(args.seeds)) != len(args.seeds) or len(set(args.amplitudes)) != len(args.amplitudes):
        p.error("seeds and amplitudes must be unique")
    if any(not math.isfinite(a) or a <= 0 for a in args.amplitudes):
        p.error("amplitudes must be positive and finite")
    if len(set(args.candidates)) != len(args.candidates):
        p.error("candidates must be unique")
    sources = {str(p.relative_to(ROOT)): digest(p) for p in
               (Path(__file__).resolve(), ROOT/"symplectic_rf.py", ROOT/"functional_discovery.pl")}
    write_run_sidecar(args.output, sys.argv, sources, extra={"artifact_version": 2})
    torch.set_num_threads(1)
    results=[]
    for cid in args.candidates:
        w=CANDIDATES[cid]
        records=[execute(w,seed,arm,a,b,amp)
                 for seed,amp,(a,b),arm in itertools.product(args.seeds,args.amplitudes,INPUTS,ARMS)]
        summary=summarize(cid,w,records,args.seeds,args.amplitudes)
        # Replay every (arm, input) cell once at the first seed and amplitude and
        # compare with the stored trial. Exact equality is a local determinism
        # check, not general reproducibility.
        checks=[]
        for seed, amp, arm, a, b in replay_plan(args.seeds, args.amplitudes):
            stored=next(r for r in records if (r["seed"],r["amplitude"],r["arm"],r["a"],r["b"])==(seed,amp,arm,a,b))
            again=execute(w,seed,arm,a,b,amp)
            checks.append(dict(arm=arm,a=a,b=b,seed=seed,amplitude=amp,identical=again==stored))
        summary["replay_checks"]=checks
        summary["replay_identical"]=all(c["identical"] for c in checks)
        results.append(summary)
        print(cid, "stable rows", summary["stable_rows"], "unstable", summary["unstable_rows"],
              "incomplete", summary["incomplete_rows"], "replay", summary["replay_identical"], flush=True)
    artifact=dict(schema="functional_discovery_v0",artifact_version=2,protocol="held_carrier_v0",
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
