"""Screen physical candidates for the Boolean library using matched live and output-cut trials."""
from __future__ import annotations

import argparse
from collections import defaultdict
import itertools
import math
from pathlib import Path

import torch

from experiments.experiment_batch import write
from experiments.run_environment import environment_fingerprint, file_sha256
from modal.boolean_composites import COMPOSITES, check_library
from modal.composite_contract import PORTS
from research.shadow_state import ShadowSnapshot
from symplectic_rf import MorphogeneticSubstrate

ROOT = Path(__file__).resolve().parents[1]
CONTEXTS = ((.6, 0.), (.85, math.pi / 2))
SETTLE = 180
MEASURE = 180
RATE_THRESHOLD = .02
CANDIDATE_CELLS = {
    "and": ((4., 4.), -4.),
    "not": ((-4.,), 4.),
    "nand": ((-4., -4.), 8.),
}


def compile_candidate(name, arity):
    """Expand exact wiring into proposed resonators with no Boolean runtime shortcuts."""
    edges, cells = [], []
    bias = arity

    def expand(key, arguments):
        if key in CANDIDATE_CELLS:
            weights, offset = CANDIDATE_CELLS[key]
            slot = arity + 1 + len(cells)
            cells.append({"slot": slot, "cell": key})
            totals = defaultdict(float)
            for source, weight in (*zip(arguments, weights), (bias, offset)):
                totals[source] += weight
            edges.extend({"source": source, "target": slot, "weight": weight}
                         for source, weight in sorted(totals.items()) if weight)
            return slot
        # These alternatives use measured oscillator connections for each logical stage.
        key = {"xor": "xor_from_nand", "equal": "equal_from_xor"}.get(key, key)
        spec = COMPOSITES[key]
        bindings = dict(zip(PORTS, arguments))
        for node, child, refs in spec.nodes:
            bindings[node] = expand(child, [bindings[ref] for ref in refs])
        return bindings[spec.output]

    output = expand(name, list(range(arity)))
    return {"input_slots": list(range(arity)), "bias_slot": bias, "cells": cells,
            "edges": edges, "output_slot": output, "nodes": arity + 1 + len(cells)}


def build(graph):
    torch.manual_seed(0)
    s = MorphogeneticSubstrate({"max_nodes": graph["nodes"], "seed_nodes": graph["nodes"],
        "phasor_dim": 32, "resonant_band_hz": (45, 45), "input_routing": "anchors",
        "n_anchors": graph["bias_slot"] + 1, "damping_mode": "bandwidth", "resonance_bw_hz": 3.},
        device="cpu")
    for slot in range(s.N):
        s._init_con_node(slot, 45.)
    s.sensory_mask[:graph["bias_slot"] + 1] = True
    for edge in graph["edges"]:
        s.W[edge["target"], edge["source"]] = edge["weight"]
    s.G.copy_((s.W != 0).float())
    return s


@torch.no_grad()
def measure(s, graph, bits, amplitude, phase):
    enabled = torch.zeros(s.N)
    enabled[:len(bits)] = torch.tensor(bits)
    enabled[graph["bias_slot"]] = 1.
    gain = (s.W != 0).float()
    counts = torch.zeros(s.N, dtype=torch.int64)
    clamp_ticks = 0
    before = s.W.clone()
    for tick in range(SETTLE + MEASURE):
        s.G.copy_(gain)
        carrier = amplitude * math.sin(math.tau * 45. * tick * s.dt + phase)
        spikes = s.step_oscillators(enabled * carrier)
        if tick >= SETTLE:
            counts += spikes.long()
            clamp_ticks += int(((s.x.abs() >= .9 * s.state_clamp) | (s.y.abs() >= .9 * s.state_clamp)).sum())
    output_rate = int(counts[graph["output_slot"]]) / MEASURE
    if not torch.equal(s.W, before):
        raise ValueError("Frozen weights changed during the trial")
    return {"spike_counts": counts.tolist(), "output_rate": output_rate,
            "output": int(output_rate >= RATE_THRESHOLD), "near_clamp_node_ticks": clamp_ticks}


def screen(entry):
    name, arity = entry["key"], entry["arity"]
    graph = compile_candidate(name, arity)
    snapshot = ShadowSnapshot(build(graph))

    def cut(trial):
        slot = graph["output_slot"]
        trial.W[slot].zero_()
        trial.G[slot].zero_()

    rows = []
    for bits, (amplitude, phase) in itertools.product(itertools.product((0, 1), repeat=arity), CONTEXTS):
        expected = entry["table"][int("".join(map(str, bits)), 2)]
        for arm, intervention in (("live", lambda _trial: None), ("output_cut", cut)):
            result, receipt = snapshot.execute(intervention, lambda trial: measure(
                trial, graph, bits, amplitude, phase))
            rows.append({"bits": bits, "amplitude": amplitude, "phase": phase, "arm": arm,
                         "expected_symbolic_output": expected, "state": receipt, **result})
    if len({(r["state"]["initial_state"], r["state"]["initial_rng"]) for r in rows}) != 1:
        raise ValueError("Unmatched physical trial baselines")
    live = rows[::2]
    cuts = rows[1::2]
    return {"component": name, "graph": graph, "rows": rows, "live_trials": len(live),
            "correct_live_outputs": sum(r["output"] == r["expected_symbolic_output"] for r in live),
            "changed_output_under_cut": sum(a["output"] != b["output"] for a, b in zip(live, cuts)),
            "scope": "candidate simulation screen", "physical_contract": "unverified"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    registry, _ = check_library()
    parser.add_argument("--components", nargs="+", choices=tuple(registry), default=[
        "and", "not", "xor", "nand", "equal", "full_adder_sum", "full_adder_carry", "mux2", "parity4", "equal2"])
    args = parser.parse_args()
    if args.output.exists() or len(set(args.components)) != len(args.components):
        parser.error("use a fresh output path and unique components")
    torch.set_num_threads(1)
    results = []
    for name in args.components:
        result = screen(registry[name])
        results.append(result)
        print(f"{name}: {result['correct_live_outputs']}/{result['live_trials']} live rows match", flush=True)
    paths = ("experiments/boolean_physical_screen.py", "modal/boolean_composites.py",
             "modal/composite_contract.py", "research/shadow_state.py", "symplectic_rf.py")
    write(args.output, {"schema": "nsr.boolean_physical_screen/1", "environment": environment_fingerprint(),
        "source_sha256": {name: file_sha256(ROOT / name) for name in paths}, "contexts": CONTEXTS,
        "settle_ticks": SETTLE, "measure_ticks": MEASURE, "rate_threshold": RATE_THRESHOLD,
        "fixed_gain": 1.0, "results": results})


if __name__ == "__main__":
    main()
