"""Carrier-ladder diagnostic: where does fork growth stop as the drive climbs through the action pools?

Run from the repository root:
    python experiments/carrier_ladder_diagnostic.py --routing anchors --snr-mode legacy \
        --strategy fan_3_6_9 --seeds 0 1 2 --output experiments/results/carrier_ladder.jsonl

Protocol (diagnostic, not a pass/fail gate): hold 45 Hz for PRE_TICKS developmental ticks, then step the drive
through 54, 57, 60 and 63 Hz for STAGE_TICKS ticks each. The fork-gate instrument records, for every node and
tick, the carrier, the first failed gate and whether the node forked. This script aggregates those rows by
stage and carrier band, so the output shows which gate blocks growth at each carrier, and where forks land.

This is a mechanism probe. It does not change the substrate and is not a G-action gate.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
from experiments.fork_gate_diagnostic import instrument_fork_gate

STRATEGIES = {
    "single_plus3": (3.0,),
    "fan_3_6_9": (3.0, 6.0, 9.0),
}
STAGES_HZ = (45.0, 54.0, 57.0, 60.0, 63.0)
PRE_TICKS = 35
STAGE_TICKS = 60
DRIVE_AMPLITUDE = 0.85
REWARD_REBATE = 0.5
BAND_HZ = 1.5  # carrier bands are 3 Hz apart; this groups nodes to the nearest 3 Hz step


def _band(hz: float) -> float:
    return round(hz / 3.0) * 3.0


GROWTH_ROUTINGS = ("standard", "carrier_matched")
MATCH_HALF_WIDTH_HZ = 1.49


def _growth_drive_mask(substrate: MorphogeneticSubstrate, frequency: float, growth_routing: str):
    """Growth-phase drive mask for one tick, or None for standard routing.

    standard       None: the substrate's own input_routing decides (the original protocol, v1g).
    carrier_matched  anchors plus every live CON node whose carrier is within MATCH_HALF_WIDTH_HZ of the
                     drive frequency (protocol v2g). Recomputed every tick, because carriers change as nodes fork.
    """
    if growth_routing == "standard":
        return None
    if growth_routing != "carrier_matched":
        raise ValueError(f"unknown growth routing {growth_routing!r}")
    con = (substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)
    hz = substrate.omega * 1000.0 / (2.0 * math.pi)
    matched = con & ((hz - float(frequency)).abs() <= MATCH_HALF_WIDTH_HZ)
    mask = substrate.sensory_mask.float().clone()
    mask = torch.maximum(mask, matched.float())
    return mask


def run(routing: str, snr_mode: str, strategy: str, seed: int, max_forks_per_tick: int,
        inherit_baseline: bool = False, growth_routing: str = "standard") -> dict[str, Any]:
    torch.manual_seed(seed)
    config = dict(
        T.CFG,
        onset_mode="zgate",
        input_routing=routing,
        snr_mode=snr_mode,
        fork_offsets_hz=STRATEGIES[strategy],
        max_forks_per_tick=max_forks_per_tick,
        onset_inherit_baseline=bool(inherit_baseline),
    )
    substrate = MorphogeneticSubstrate(config)
    with contextlib.redirect_stdout(None):
        substrate.instantiate_macro_clones(3, 8)
    instrument_fork_gate(substrate)

    stage_rows: dict[float, list[dict[str, Any]]] = {hz: [] for hz in STAGES_HZ}
    tick = 0
    for stage_index, frequency in enumerate(STAGES_HZ):
        n_ticks = PRE_TICKS if stage_index == 0 else STAGE_TICKS
        for _ in range(n_ticks):
            mask = _growth_drive_mask(substrate, frequency, growth_routing)
            for sample in range(substrate.steps_per_dev_tick):
                time_s = (tick * substrate.steps_per_dev_tick + sample) * substrate.dt
                substrate.step_oscillators(DRIVE_AMPLITUDE * math.sin(2.0 * math.pi * frequency * time_s),
                                           drive_mask=mask)
            local_error = substrate._err_accum / max(1, substrate._err_count)
            with contextlib.redirect_stdout(None):
                substrate.step_metabolism_and_rewrites(local_error, reward_rebate=REWARD_REBATE)
            substrate._err_accum.zero_()
            substrate._err_count = 0
            stage_rows[frequency].extend(substrate.fork_gate_rows)
            tick += 1

    stages = []
    for frequency in STAGES_HZ:
        rows = stage_rows[frequency]
        by_band: dict[float, dict[str, Any]] = {}
        for row in rows:
            band = _band(float(row["carrier_hz"]))
            entry = by_band.setdefault(band, {"node_ticks": 0, "forked": 0, "first_failed": collections.Counter()})
            entry["node_ticks"] += 1
            if row.get("outcome") == "FORKED":
                entry["forked"] += 1
            entry["first_failed"][row.get("first_failed_gate") or "ALL_GATES_PASSED"] += 1
        stages.append({
            "drive_hz": frequency,
            "forks_in_stage": sum(v["forked"] for v in by_band.values()),
            "bands": {
                f"{band:.1f}": {
                    "node_ticks": entry["node_ticks"],
                    "forked": entry["forked"],
                    "first_failed": dict(entry["first_failed"].most_common()),
                }
                for band, entry in sorted(by_band.items())
            },
        })

    return {
        "schema_version": 1,
        "record_type": "carrier_ladder_diagnostic",
        "routing": routing,
        "snr_mode": snr_mode,
        "strategy": strategy,
        "inherit_baseline": bool(inherit_baseline),
        "growth_routing": growth_routing,
        "seed": int(seed),
        "config": {
            "pre_ticks": PRE_TICKS, "stage_ticks": STAGE_TICKS, "stages_hz": list(STAGES_HZ),
            "drive_amplitude": DRIVE_AMPLITUDE, "reward_rebate": REWARD_REBATE,
            "max_forks_per_tick": max_forks_per_tick, "torch_version": torch.__version__,
        },
        "total_forks": int(sum(s["forks_in_stage"] for s in stages)),
        "stages": stages,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--routing", choices=["broadcast", "anchors"], default="anchors")
    p.add_argument("--snr-mode", choices=["input", "legacy"], default="legacy")
    p.add_argument("--strategy", choices=sorted(STRATEGIES), default="fan_3_6_9")
    p.add_argument("--seeds", type=int, nargs="+", default=[0])
    p.add_argument("--max-forks-per-tick", type=int, default=4)
    p.add_argument("--inherit-baseline", action="store_true", help="children inherit the parent onset baseline")
    p.add_argument("--growth-routing", choices=GROWTH_ROUTINGS, default="standard",
                   help="standard = v1g (substrate input_routing); carrier_matched = v2g (anchors plus nodes at the drive carrier)")
    p.add_argument("--output", type=Path, default=Path("experiments/results/carrier_ladder.jsonl"))
    args = p.parse_args(argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for seed in args.seeds:
            rec = run(args.routing, args.snr_mode, args.strategy, seed, args.max_forks_per_tick,
                      inherit_baseline=args.inherit_baseline, growth_routing=args.growth_routing)
            out.write(json.dumps(rec, sort_keys=True) + "\n")
            out.flush()
            print(f"seed={seed} total_forks={rec['total_forks']}")
            for st in rec["stages"]:
                bands = ", ".join(f"{b}Hz nt={v['node_ticks']} f={v['forked']}" for b, v in st["bands"].items())
                print(f"  drive {st['drive_hz']:.0f}Hz forks={st['forks_in_stage']:3d} | {bands}")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
