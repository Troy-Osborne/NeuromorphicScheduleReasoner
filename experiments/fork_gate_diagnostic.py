#!/usr/bin/env python3
"""Per-node fork-gate funnel for diagnosing why growth candidates are rejected.

Run from the repository root. The default matrix is intentionally focused on
four comparisons from the G-action screening analysis, rather than a parameter
search. JSONL contains one row per CON node per developmental tick; a summary
JSON counts the first failing gate and reports candidates and actual forks.

This is instrumentation only: it wraps the existing developmental step and
fork method, does not alter thresholds or consume random numbers, and records
actual substrate measurements alongside each gate decision.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import platform
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from symplectic_rf import CASTE_CON, MorphogeneticSubstrate

CONDITIONS: dict[str, dict[str, Any]] = {
    "broadcast_legacy_fan": {
        "routing": "broadcast", "snr_mode": "legacy",
        "strategy": "fan_3_6_9", "inherit": False,
    },
    "broadcast_legacy_fan_inherit": {
        "routing": "broadcast", "snr_mode": "legacy",
        "strategy": "fan_3_6_9_inherit", "inherit": True,
    },
    "anchors_legacy_fan": {
        "routing": "anchors", "snr_mode": "legacy",
        "strategy": "fan_3_6_9", "inherit": False,
    },
    "broadcast_input_fan": {
        "routing": "broadcast", "snr_mode": "input",
        "strategy": "fan_3_6_9", "inherit": False,
    },
}
STRATEGIES = {
    "fan_3_6_9": (3.0, 6.0, 9.0),
    "fan_3_6_9_inherit": (3.0, 6.0, 9.0),
}


def _hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _scalar(tensor: torch.Tensor, index: int) -> float:
    return float(tensor[index].detach().cpu().item())


# Ordered first-failure funnel. Earlier entries take precedence. Keys are row fields.
GATE_FUNNEL = (
    ("alive", "NOT_ALIVE"),
    ("refractory_ok", "REFRACTORY"),
    ("frequency_cap_pass", "FORK_FREQUENCY_CAP"),
    ("shape_ok", "ONSET_OR_SHAPE"),
    ("snr_pass", "SNR"),
    ("sensory_plv_pass", "SENSORY_PLV"),
    ("previous_activity_pass", "PREVIOUS_ACTIVITY"),
    ("confidence_trend_pass", "CONFIDENCE_TREND"),
    ("age_pass", "AGE_WARMUP"),
    ("energy_pass", "ENERGY"),
)

CONJUNCT_FIELDS = tuple(key for key, _ in GATE_FUNNEL) + ("fork_candidate",)


def first_failure_name(row: dict[str, Any]) -> str | None:
    """Name of the earliest gate in GATE_FUNNEL that the row fails, or None if all pass."""
    for key, name in GATE_FUNNEL:
        if not bool(row[key]):
            return name
    return None


def conjunct_stats(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Independent pass counts per conjunct, with explicit denominators (rows that report the field)."""
    stats: dict[str, dict[str, Any]] = {}
    for name in CONJUNCT_FIELDS:
        values = [bool(r[name]) for r in rows if name in r]
        denominator = len(values)
        passes = sum(values)
        stats[name] = {
            "passes": passes,
            "failures": denominator - passes,
            "denominator": denominator,
            "pass_fraction": (passes / denominator) if denominator else None,
        }
    return stats


def instrument_fork_gate(substrate: MorphogeneticSubstrate) -> None:
    """Wrap one substrate instance to capture gate values and actual fork events."""
    substrate.fork_gate_rows = []
    substrate.fork_events_this_tick = []
    original_step = substrate.step_metabolism_and_rewrites
    original_fork = substrate._fork_node

    def tracked_fork(src: int, tgt: int, shift_hz: float = 3.0) -> None:
        original_fork(src, tgt, shift_hz)
        substrate.fork_events_this_tick.append({
            "source": int(src), "target": int(tgt), "shift_hz": float(shift_hz),
        })

    def diagnostic_step(local_error, reward_rebate, gamma_explore=0.2):
        # Save state used by the real gate before the implementation updates
        # energy, confidence, refractory counters, and possibly forks nodes.
        caste0 = substrate.caste.clone()
        alive0 = substrate.alpha > 0.1
        refractory0 = substrate.refract_ticks.clone()
        age0 = substrate.node_age.clone()
        energy0 = substrate.energy.clone()
        free_slots0 = int((substrate.alpha <= 0.05).sum().item())
        max_forks = int(substrate.max_forks_per_tick)
        offsets = tuple(substrate.fork_offsets_hz)
        freq_ok_by_offset = {
            float(offset): substrate._fork_freq_ok(float(offset)).clone()
            for offset in offsets
        }

        le = (local_error if torch.is_tensor(local_error)
              else torch.full_like(substrate.x, float(local_error)))
        direct_gain = float(reward_rebate) * (1.0 - torch.tanh(le)) * alive0.float()
        retro_flow = 0.4 * ((substrate.elig * substrate.G).T @ direct_gain)
        drain = substrate.energy_drain_frac * energy0.clamp(min=0)
        energy_at_gate = torch.where(
            alive0,
            (energy0 - 0.02 - drain + direct_gain + retro_flow).clamp(max=substrate.energy_cap),
            energy0,
        )

        substrate.fork_events_this_tick = []
        substrate._fork_node = tracked_fork
        try:
            metrics, _, n_forks = original_step(local_error, reward_rebate, gamma_explore)
        finally:
            substrate._fork_node = original_fork

        if substrate.onset_mode == "ols":
            shape_ok = ((metrics["beta1"] > 0.01)
                        & (metrics["r2"] > 0.80)
                        & (metrics["accel"] > 0.0))
        else:
            shape_ok = substrate.onset_confirmed.clone()
        snr_ok = metrics["snr"] > 3.0
        plv_ok = metrics["sensory_plv"] > 0.65
        prev_ok = metrics["prev"] > 0.15
        conf_ok = metrics["conf_trend"] >= 0.0
        age_ok = age0 >= substrate.node_warmup_ticks
        energy_ok = energy_at_gate > 1.5
        refractory_ok = refractory0 == 0
        con0 = caste0 == CASTE_CON
        freq_ok = freq_ok_by_offset[min(offsets)] if offsets else torch.ones_like(con0)
        gate_pass = shape_ok & snr_ok & plv_ok & prev_ok & conf_ok & age_ok
        candidate = (alive0 & refractory_ok & energy_ok & gate_pass & con0 & freq_ok)

        events_by_source: dict[int, list[dict[str, Any]]] = {}
        for event in substrate.fork_events_this_tick:
            events_by_source.setdefault(event["source"], []).append(event)

        rows = []
        for idx in torch.where(con0)[0].tolist():
            tests = (
                (not bool(alive0[idx]), "NOT_ALIVE"),
                (not bool(refractory_ok[idx]), "REFRACTORY"),
                (not bool(freq_ok[idx]), "FORK_FREQUENCY_CAP"),
                (not bool(shape_ok[idx]), "ONSET_OR_SHAPE"),
                (not bool(snr_ok[idx]), "SNR"),
                (not bool(plv_ok[idx]), "SENSORY_PLV"),
                (not bool(prev_ok[idx]), "PREVIOUS_ACTIVITY"),
                (not bool(conf_ok[idx]), "CONFIDENCE_TREND"),
                (not bool(age_ok[idx]), "AGE_WARMUP"),
                (not bool(energy_ok[idx]), "ENERGY"),
            )
            first_failure = next((name for failed, name in tests if failed), None)
            events = events_by_source.get(idx, [])
            if events:
                outcome = "FORKED"
            elif bool(candidate[idx]):
                # Candidate ranking and per-tick/node budgets are applied after
                # these gates. Distinguish obvious exhausted budgets, and leave
                # ranking/offset interactions explicitly labelled rather than
                # attributing them to a gate that did not fail.
                valid_offsets = [
                    off for off, mask in freq_ok_by_offset.items() if bool(mask[idx])
                ]
                if free_slots0 == 0:
                    outcome = "NO_FREE_NODE_SLOT"
                elif max_forks == 0:
                    outcome = "FORKS_DISABLED"
                elif not valid_offsets:
                    outcome = "NO_VALID_FORK_OFFSET"
                elif int(n_forks) >= max_forks:
                    outcome = "PER_TICK_FORK_CAP_REACHED"
                else:
                    outcome = "CANDIDATE_NOT_SELECTED_OR_BUDGET_INTERACTION"
            else:
                outcome = first_failure or "GATE_REJECTED"

            rows.append({
                "developmental_tick": int(substrate.dev_tick_count),
                "node": int(idx),
                "carrier_hz": float(substrate.omega[idx].item() * 1000.0 / (2.0 * math.pi)),
                "alive": bool(alive0[idx]),
                "refractory_ticks": int(refractory0[idx]),
                "onset_mode": substrate.onset_mode,
                "onset_confirmed": bool(shape_ok[idx]),
                "onset_z": _scalar(metrics.get("onset_z", torch.zeros_like(substrate.x)), idx),
                "shape_ok": bool(shape_ok[idx]),
                "snr": _scalar(metrics["snr"], idx),
                "snr_threshold": 3.0,
                "snr_pass": bool(snr_ok[idx]),
                "sensory_plv": _scalar(metrics["sensory_plv"], idx),
                "sensory_plv_threshold": 0.65,
                "sensory_plv_pass": bool(plv_ok[idx]),
                "previous_activity": _scalar(metrics["prev"], idx),
                "previous_activity_threshold": 0.15,
                "previous_activity_pass": bool(prev_ok[idx]),
                "confidence_trend": _scalar(metrics["conf_trend"], idx),
                "confidence_trend_pass": bool(conf_ok[idx]),
                "age_ticks": int(age0[idx]),
                "age_threshold": int(substrate.node_warmup_ticks),
                "age_pass": bool(age_ok[idx]),
                "energy_at_gate": _scalar(energy_at_gate, idx),
                "energy_threshold": 1.5,
                "energy_pass": bool(energy_ok[idx]),
                "frequency_cap_pass": bool(freq_ok[idx]),
                "gate_pass": bool(gate_pass[idx]),
                "fork_candidate": bool(candidate[idx]),
                "first_failed_gate": first_failure,
                "outcome": outcome,
                "fork_events": events,
                "free_slots_at_tick_start": free_slots0,
                "max_forks_per_tick": max_forks,
                "forks_created_this_tick": int(n_forks),
            })
        substrate.fork_gate_rows = rows
        return metrics, int(gate_pass.sum().item()), n_forks

    substrate.step_metabolism_and_rewrites = diagnostic_step


def run_condition(name: str, seed: int, pre_ticks: int, post_ticks: int,
                  reward_rebate: float, torch_threads: int) -> tuple[dict, list[dict]]:
    condition = CONDITIONS[name]
    torch.manual_seed(seed)
    torch.set_num_threads(torch_threads)
    config = dict(
        T.CFG,
        onset_mode="zgate",
        input_routing=condition["routing"],
        snr_mode=condition["snr_mode"],
        fork_offsets_hz=STRATEGIES[condition["strategy"]],
        max_forks_per_tick=4,
        onset_inherit_baseline=condition["inherit"],
    )
    substrate = MorphogeneticSubstrate(config)
    with contextlib.redirect_stdout(None):
        substrate.instantiate_macro_clones(3, 8)
    instrument_fork_gate(substrate)

    all_rows: list[dict] = []
    total_forks = 0
    total_gate_pass = 0
    for tick in range(pre_ticks + post_ticks):
        frequency = 45.0 if tick < pre_ticks else 54.0
        for sample in range(substrate.steps_per_dev_tick):
            time_s = (tick * substrate.steps_per_dev_tick + sample) * substrate.dt
            drive = 0.85 * math.sin(2.0 * math.pi * frequency * time_s)
            substrate.step_oscillators(drive)
        local_error = substrate._err_accum / max(1, substrate._err_count)
        with contextlib.redirect_stdout(None):
            _, gate_pass, tick_forks = substrate.step_metabolism_and_rewrites(
                local_error, reward_rebate=reward_rebate)
        substrate._err_accum.zero_()
        substrate._err_count = 0
        total_forks += int(tick_forks)
        total_gate_pass += int(gate_pass)
        for row in substrate.fork_gate_rows:
            all_rows.append({
                "record_type": "fork_gate_node_tick",
                "condition": name,
                "seed": int(seed),
                "routing": condition["routing"],
                "snr_mode": condition["snr_mode"],
                "strategy": condition["strategy"],
                **row,
            })

    summary = {
        "record_type": "fork_gate_condition_summary",
        "condition": name,
        "seed": int(seed),
        "routing": condition["routing"],
        "snr_mode": condition["snr_mode"],
        "strategy": condition["strategy"],
        "onset_inherit_baseline": bool(condition["inherit"]),
        "pre_ticks": int(pre_ticks),
        "post_ticks": int(post_ticks),
        "total_forks_created": total_forks,
        "total_gate_pass_node_ticks": total_gate_pass,
        "node_tick_rows": len(all_rows),
        "first_failed_gate_counts": dict(Counter(
            row["first_failed_gate"] or "ALL_GATES_PASSED" for row in all_rows)),
        "outcome_counts": dict(Counter(row["outcome"] for row in all_rows)),
        "mean_gate_values": {
            key: (sum(float(row[key]) for row in all_rows) / len(all_rows)) if all_rows else None
            for key in ("onset_z", "snr", "sensory_plv", "previous_activity",
                        "confidence_trend", "energy_at_gate")
        },
        "software": {"python_version": platform.python_version(), "torch_version": str(torch.__version__)},
    }
    return summary, all_rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/fork_gate_diagnostic.jsonl"))
    parser.add_argument("--summary", type=Path, default=None)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0], help="Use e.g. 0 1 2 for a screening batch")
    parser.add_argument("--conditions", nargs="+", choices=tuple(CONDITIONS), default=list(CONDITIONS))
    parser.add_argument("--pre-ticks", type=int, default=35)
    parser.add_argument("--post-ticks", type=int, default=110)
    parser.add_argument("--reward-rebate", type=float, default=0.5)
    parser.add_argument("--torch-threads", type=int, default=1)
    args = parser.parse_args(argv)
    if not args.seeds or args.pre_ticks < 1 or args.post_ticks < 1:
        parser.error("at least one seed and positive pre/post tick counts are required")
    if args.torch_threads < 1:
        parser.error("torch-threads must be >= 1")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary_path = args.summary or args.output.with_name(args.output.stem + ".summary.json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summaries = []
    total = len(args.seeds) * len(args.conditions)
    print(f"Fork-gate diagnostic: {total} run(s); per-node JSONL={args.output}")
    with args.output.open("w", encoding="utf-8") as out:
        for name in args.conditions:
            for seed in args.seeds:
                summary, rows = run_condition(
                    name, seed, args.pre_ticks, args.post_ticks,
                    args.reward_rebate, args.torch_threads)
                summaries.append(summary)
                for row in rows:
                    out.write(json.dumps(row, sort_keys=True) + "\n")
                out.flush()
                print(f"{name:32s} seed={seed:3d} forks={summary['total_forks_created']:4d} "
                      f"gate_pass_node_ticks={summary['total_gate_pass_node_ticks']:5d} "
                      f"first_fail={summary['first_failed_gate_counts']}")

    result = {
        "schema_version": 1,
        "record_type": "fork_gate_diagnostic_summary",
        "runs_requested": total,
        "runs_completed": len(summaries),
        "source_hashes": {
            "symplectic_rf.py": _hash_file(ROOT / "symplectic_rf.py"),
            "fork_gate_diagnostic.py": _hash_file(Path(__file__)),
        },
        "conditions": summaries,
    }
    summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Detailed records: {args.output}")
    print(f"Summary:          {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
