"""Measure repeated NAND motif instances and derive a scoped evidence decision."""
from __future__ import annotations

import argparse
import itertools
import math
from pathlib import Path
import re

import torch

from experiments.boolean_physical_screen import (
    MEASURE, RATE_THRESHOLD, SETTLE, build, compile_candidate, measure,
)
from experiments.experiment_batch import digest, read, write
from experiments.run_environment import environment_fingerprint, file_sha256
from research.shadow_state import ShadowSnapshot

ROOT = Path(__file__).resolve().parents[1]
CONTEXTS = ((.70, math.pi / 6), (.92, 2 * math.pi / 3))
ARMS = ("live", "output_cut")
BITS = tuple(itertools.product((0, 1), repeat=2))
SCHEMA = "nsr.repeated_motif_trials/1"
RECEIPT_FIELDS = {"initial_state", "initial_rng", "intervention_state", "intervention_rng", "final_state", "final_rng"}
SOURCE_NAMES = (
    "experiments/repeated_motif_trials_v1.py", "experiments/boolean_physical_screen.py",
    "modal/boolean_composites.py", "research/shadow_state.py", "symplectic_rf.py",
)


def sources():
    return {name: file_sha256(ROOT / name) for name in SOURCE_NAMES}


def context():
    return {"type": "nand_resonator", "carrier_hz": 45,
            "contexts": [list(context) for context in CONTEXTS],
            "measurement_ticks": MEASURE, "settle_ticks": SETTLE, "spike_rate_threshold": RATE_THRESHOLD,
            "graph": compile_candidate("nand", 2), "environment": environment_fingerprint(),
            "source_sha256": sources()}


def expected_keys(seeds):
    return set(itertools.product(seeds, BITS, CONTEXTS, ARMS))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def measure_instances(seeds):
    torch.set_num_threads(1)
    scope = context()
    graph = scope["graph"]
    rows = []
    for seed in seeds:
        substrate = build(graph)
        generator = torch.Generator().manual_seed(seed)
        substrate.x.copy_(1e-3 * torch.randn(substrate.N, generator=generator))
        substrate.y.copy_(1e-3 * torch.randn(substrate.N, generator=generator))
        snapshot = ShadowSnapshot(substrate)

        def output_cut(trial):
            trial.W[graph["output_slot"]].zero_()
            trial.G[graph["output_slot"]].zero_()

        for bits, (amplitude, phase), arm in itertools.product(BITS, CONTEXTS, ARMS):
            intervene = output_cut if arm == "output_cut" else lambda _trial: None
            measurements, receipt = snapshot.execute(intervene, lambda trial: measure(trial, graph, bits, amplitude, phase))
            rows.append({"seed": seed, "bits": list(bits), "context": [amplitude, phase],
                         "arm": arm, "state": receipt, **measurements})
    result = {"schema": SCHEMA, "scope": scope, "seeds": seeds, "rows": rows}
    verify(result)
    return result


def verify(artifact):
    """Reconstruct trial identity, measured bits and paired-cut evidence."""
    require(artifact["schema"] == SCHEMA, "Unsupported repeated motif artifact")
    scope = artifact["scope"]
    current = context()
    require(all(scope.get(name) == value for name, value in current.items() if name != "environment"),
            "Motif artifact source or declared context mismatch")
    require(isinstance(scope["environment"], dict) and bool(scope["environment"]), "Missing environment")
    seeds = artifact["seeds"]
    require(type(seeds) is list and len(seeds) >= 2 and all(type(seed) is int for seed in seeds)
            and len(set(seeds)) == len(seeds), "At least two distinct measured instances are required")
    seen, per_seed, paired = set(), {}, {}
    mismatches = []
    for row in artifact["rows"]:
        key = (row["seed"], tuple(row["bits"]), tuple(row["context"]), row["arm"])
        require(type(row["seed"]) is int and all(type(bit) is int for bit in row["bits"]) and key not in seen,
                "Invalid or duplicate trial identity")
        seen.add(key)
        counts = row["spike_counts"]
        require(type(counts) is list and len(counts) == scope["graph"]["nodes"]
                and all(type(v) is int and 0 <= v <= MEASURE for v in counts), "Invalid raw spike counts")
        rate = counts[scope["graph"]["output_slot"]] / MEASURE
        outcome = int(rate >= RATE_THRESHOLD)
        require(type(row["output"]) is int and row["output"] == outcome and row["output_rate"] == rate,
                "Stored output disagrees with raw spike counts")
        require(type(row["near_clamp_node_ticks"]) is int and 0 <= row["near_clamp_node_ticks"] <= MEASURE * len(counts),
                "Invalid clamp count")
        receipt = row["state"]
        require(set(receipt) == RECEIPT_FIELDS and all(
            isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) for value in receipt.values()
        ), "Missing state fingerprint")
        initial = (receipt["initial_state"], receipt["initial_rng"])
        require(per_seed.setdefault(row["seed"], initial) == initial, "Instance trials do not share a snapshot")
        live = row["arm"] == "live"
        require(live == (receipt["initial_state"] == receipt["intervention_state"]), "Invalid intervention fingerprint")
        paired.setdefault(key[:3], {})[row["arm"]] = outcome
        if live and outcome != 1 - math.prod(row["bits"]):
            mismatches.append(key[:3])
    require(seen == expected_keys(seeds), "Incomplete or unexpected matched-trial grid")
    require(len({identity[0] for identity in per_seed.values()}) == len(seeds), "Repeated snapshot counted as distinct instances")
    changed = sum(pair["live"] != pair["output_cut"] for pair in paired.values())
    positive_pairs = len(seeds) * len(CONTEXTS) * 3
    cut_decisions = sum(pair["output_cut"] for pair in paired.values())
    return {"scope_sha256": digest(scope), "seeds": seeds, "verified_instances": len(seeds),
            "matched_pairs": len(paired), "different_under_output_cut": changed,
            "live_mismatches": mismatches,
            "dormant": not mismatches and (cut_decisions != 0 or changed != positive_pairs)}


def review(paths):
    """Replay the sequence of artifact decisions and withdraw a contradicted scoped motif."""
    history = []
    seen_seeds = set()
    scope = None
    for path in paths:
        evidence = verify(read(path))
        scope = scope or evidence["scope_sha256"]
        require(evidence["scope_sha256"] == scope, "Incompatible evidence scope")
        require(not seen_seeds.intersection(evidence["seeds"]), "Evaluation instances were reused")
        seen_seeds.update(evidence["seeds"])
        status = ("invalid" if evidence["live_mismatches"] else "dormant" if evidence["dormant"]
                  else "supported_in_declared_simulation")
        if history and history[-1]["status"] == "invalid":
            status = "invalid"
        history.append({"artifact_sha256": file_sha256(path), "status": status, **evidence})
    return {"schema": "nsr.scoped_motif_review/1", "motif": "nand_resonator",
            "scope_sha256": scope, "status": history[-1]["status"] if history else "dormant",
            "history": history}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("run")
    collect.add_argument("output", type=Path)
    collect.add_argument("--seeds", type=int, nargs="+", default=[103, 131])
    audit = commands.add_parser("review")
    audit.add_argument("output", type=Path)
    audit.add_argument("evidence", type=Path, nargs="+")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh output path")
    try:
        result = measure_instances(args.seeds) if args.command == "run" else review(args.evidence)
        write(args.output, result)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
