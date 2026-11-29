#!/usr/bin/env python3
"""Measure whether the substrate can grow and distinguish maze action pools.

This is a diagnostic experiment, not a maze policy and not a substrate patch.
It compares the two routing modes used in the project (broadcast / anchors),
compares the task's explicit input-SNR gate with the substrate's legacy default,
and tests single-step versus fan growth with and without inherited onset baselines.

Run from the repository root:
    python experiments/g_action_feasibility.py

A deliberately small smoke run:
    python experiments/g_action_feasibility.py --routing anchors --snr-modes input \
        --strategies fan_3_6_9_inherit --pre-ticks 3 --post-ticks 8 \
        --output results/g_action_smoke.jsonl

The full default protocol is 35 developmental ticks at 45 Hz, then 110 ticks at
54 Hz. Each developmental tick contains the substrate's 100 x 1 ms oscillator
steps. The readout then makes eight 100 ms probes (four pool frequencies, two
opposing phases), scoring alpha-weighted RMS over the last 50 ms of each probe.

No project files are modified. During growth, the substrate's existing
metabolism/rewrite step is used exactly as in the existing experiments. During
readout, topology/plasticity is frozen: no metabolism/rewrite step is called.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import io
import json
import math
import platform
import sys
from collections import Counter
from pathlib import Path
from typing import Any

_EXPERIMENTS_DIR = Path(__file__).resolve().parent
if str(_EXPERIMENTS_DIR) not in sys.path:
    sys.path.insert(0, str(_EXPERIMENTS_DIR))
from evidence_validation import refuse_existing, write_new_text  # noqa: E402

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from experiments.trial_state import independent_probe
from symplectic_rf import CASTE_CON, MorphogeneticSubstrate

SCHEMA_VERSION = 2
PRE_HZ = 45.0
POST_HZ = 54.0
DRIVE_AMPLITUDE = 0.85
REWARD_REBATE = 0.5
POOL_ACTIONS = (
    {"action": "N", "carrier_hz": 54.0},
    {"action": "E", "carrier_hz": 57.0},
    {"action": "S", "carrier_hz": 60.0},
    {"action": "W", "carrier_hz": 63.0},
)
PROBE_PHASES_RAD = (0.0, math.pi / 2.0)
DEFAULT_PRE_TICKS = 35
DEFAULT_POST_TICKS = 110
DEFAULT_PROBE_MS = 100
DEFAULT_PROBE_WINDOW_MS = 50
DEFAULT_POOL_HALF_WIDTH_HZ = 1.49
DEFAULT_NO_ACTION_FLOOR = 1e-3

STRATEGIES: dict[str, dict[str, Any]] = {
    "no_fork": {
        "fork_offsets_hz": (3.0,),
        "max_forks_per_tick": 0,
        "onset_inherit_baseline": False,
    },
    "single_plus3": {
        "fork_offsets_hz": (3.0,),
        "max_forks_per_tick": 4,
        "onset_inherit_baseline": False,
    },
    "single_plus3_inherit": {
        "fork_offsets_hz": (3.0,),
        "max_forks_per_tick": 4,
        "onset_inherit_baseline": True,
    },
    "fan_3_6_9": {
        "fork_offsets_hz": (3.0, 6.0, 9.0),
        "max_forks_per_tick": 4,
        "onset_inherit_baseline": False,
    },
    "fan_3_6_9_inherit": {
        "fork_offsets_hz": (3.0, 6.0, 9.0),
        "max_forks_per_tick": 4,
        "onset_inherit_baseline": True,
    },
}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source_hashes() -> dict[str, str]:
    # Resolve actual imported module paths rather than assuming the caller's
    # current working directory.
    import symplectic_rf

    paths = {
        "symplectic_rf.py": Path(symplectic_rf.__file__),
        "test_substrate_fixes.py": Path(T.__file__),
        "g_action_feasibility.py": Path(__file__),
    }
    return {name: _sha256_file(path) for name, path in paths.items()}


def _active_con_mask(substrate: MorphogeneticSubstrate) -> torch.Tensor:
    return (substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)


def _carrier_hz(substrate: MorphogeneticSubstrate) -> torch.Tensor:
    return substrate.omega * 1000.0 / (2.0 * math.pi)


def _pool_masks(
    substrate: MorphogeneticSubstrate,
    half_width_hz: float,
) -> dict[str, torch.Tensor]:
    active = _active_con_mask(substrate)
    carriers = _carrier_hz(substrate)
    # Strict < half-width prevents adjacent 3 Hz pools sharing boundary nodes.
    return {
        item["action"]: active & ((carriers - item["carrier_hz"]).abs() < half_width_hz)
        for item in POOL_ACTIONS
    }


def _carrier_inventory(
    substrate: MorphogeneticSubstrate,
    half_width_hz: float,
) -> dict[str, Any]:
    active = _active_con_mask(substrate)
    carriers = _carrier_hz(substrate)
    masks = _pool_masks(substrate, half_width_hz)
    counts = {item["action"]: int(masks[item["action"]].sum().item()) for item in POOL_ACTIONS}
    histogram = Counter(round(float(v), 3) for v in carriers[active].detach().cpu().tolist())
    return {
        "pool_node_counts": counts,
        "all_four_pools_reached": all(counts[action] > 0 for action in counts),
        "live_con_nodes": int(active.sum().item()),
        "live_carrier_histogram_hz": {
            str(freq): count for freq, count in sorted(histogram.items())
        },
    }


def _decode_action(
    rms: torch.Tensor,
    substrate: MorphogeneticSubstrate,
    *,
    pool_half_width_hz: float,
    no_action_floor: float,
    tie_tolerance: float = 1e-9,
) -> dict[str, Any]:
    """Decode using alpha-weighted pool RMS and fixed N/E/S/W tie order."""
    carriers = _carrier_hz(substrate)
    masks = _pool_masks(substrate, pool_half_width_hz)
    scores: dict[str, float] = {}
    for item in POOL_ACTIONS:
        action = item["action"]
        mask = masks[action]
        if bool(mask.any()):
            weights = substrate.alpha[mask]
            score = (rms[mask] * weights).sum() / weights.sum().clamp(min=1e-12)
            scores[action] = float(score.item())
        else:
            scores[action] = 0.0

    best_score = max(scores.values()) if scores else 0.0
    if best_score < no_action_floor:
        return {
            "predicted_action": "no_action",
            "predicted_carrier_hz": None,
            "pool_scores": scores,
            "tie": False,
            "no_action": True,
        }

    tied_actions = [
        item["action"] for item in POOL_ACTIONS
        if abs(scores[item["action"]] - best_score) <= tie_tolerance
    ]
    # POOL_ACTIONS is deliberately ordered N, E, S, W; max() ties preserve
    # the first entry, matching the benchmark's fixed tie-break convention.
    prediction = tied_actions[0]
    carrier = next(item["carrier_hz"] for item in POOL_ACTIONS if item["action"] == prediction)
    return {
        "predicted_action": prediction,
        "predicted_carrier_hz": carrier,
        "pool_scores": scores,
        "tie": len(tied_actions) > 1,
        "no_action": False,
    }


PROBE_PROTOCOLS = ("v1", "v2")
FORK_WIRINGS = ("inherit", "carrier_tuned", "sibling_coupled")



def probe_routing_scope(routing, protocol):
    return "label_conditioned_diagnostic" if routing == "anchors" and protocol == "v2" else "independent"

def _probe_drive_mask(substrate, target_hz, probe_protocol, pool_half_width_hz):
    """Drive mask for one probe, or None for the substrate's default routing.

    v1 (original): None. The probe drives whatever input_routing selects (anchors under anchor routing).
    v2 (oracle diagnostic): anchors plus every node that projects to the probed pool (any nonzero W into a pool node).
              Defined only for anchor routing. Under broadcast routing every node is already driven, so v2
              reduces to v1 and returns None.
    The mask is computed from topology before the probe starts and held fixed during it.
    """
    if probe_protocol == "v1":
        return None
    if probe_protocol != "v2":
        raise ValueError(f"unknown probe protocol {probe_protocol!r}")
    if substrate.input_routing != "anchors":
        return None
    con = (substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)
    hz = substrate.omega * 1000.0 / (2.0 * math.pi)
    pool = con & ((hz - float(target_hz)).abs() <= float(pool_half_width_hz))
    mask = substrate.sensory_mask.float().clone()
    if bool(pool.any()):
        presyn = (substrate.W[pool] != 0).any(dim=0)
        mask = torch.maximum(mask, presyn.float())
    return mask


def _measure_action_probe(
    substrate: MorphogeneticSubstrate,
    target_hz: float,
    phase_offset_rad: float,
    *,
    probe_ms: int,
    probe_window_ms: int,
    drive_amplitude: float,
    pool_half_width_hz: float,
    no_action_floor: float,
    probe_protocol: str = "v1",
) -> dict[str, Any]:
    """Probe one frequency for 100 ms; score oscillator RMS over last 50 ms."""
    substrate = independent_probe(substrate)
    drive_mask = _probe_drive_mask(substrate, target_hz, probe_protocol, pool_half_width_hz)
    sum_sq = torch.zeros(substrate.N, dtype=torch.float32, device=substrate.device)
    kept = 0
    window_start = probe_ms - probe_window_ms

    for step in range(probe_ms):
        time_s = step * substrate.dt
        drive = drive_amplitude * math.sin(
            2.0 * math.pi * target_hz * time_s + phase_offset_rad
        )
        substrate.step_oscillators(drive, drive_mask=drive_mask)
        if step >= window_start:
            sum_sq += substrate.x.square() + substrate.y.square()
            kept += 1

    rms = torch.sqrt(sum_sq / max(kept, 1))
    decoded = _decode_action(
        rms,
        substrate,
        pool_half_width_hz=pool_half_width_hz,
        no_action_floor=no_action_floor,
    )
    target_action = next(
        item["action"] for item in POOL_ACTIONS
        if abs(item["carrier_hz"] - target_hz) < 1e-9
    )
    return {
        "target_action": target_action,
        "target_hz": float(target_hz),
        "phase_offset_rad": float(phase_offset_rad),
        "predicted_action": decoded["predicted_action"],
        "predicted_carrier_hz": decoded["predicted_carrier_hz"],
        "correct": decoded["predicted_action"] == target_action,
        "tie": decoded["tie"],
        "no_action": decoded["no_action"],
        "pool_rms": decoded["pool_scores"],
    }


def _run_growth(
    substrate: MorphogeneticSubstrate,
    *,
    pre_ticks: int,
    post_ticks: int,
    drive_amplitude: float,
    reward_rebate: float,
    pool_half_width_hz: float,
) -> dict[str, Any]:
    total_forks = 0
    total_gate_pass = 0
    max_forks_one_tick = 0
    peak_live_con_nodes = int(_active_con_mask(substrate).sum().item())
    fork_ticks: list[dict[str, int]] = []
    first_reached_post_shift_tick: dict[str, int | None] = {
        item["action"]: None for item in POOL_ACTIONS
    }

    with contextlib.redirect_stdout(io.StringIO()):
        for tick in range(pre_ticks + post_ticks):
            frequency = PRE_HZ if tick < pre_ticks else POST_HZ
            for sample_in_tick in range(substrate.steps_per_dev_tick):
                global_sample = tick * substrate.steps_per_dev_tick + sample_in_tick
                time_s = global_sample * substrate.dt
                drive = drive_amplitude * math.sin(2.0 * math.pi * frequency * time_s)
                substrate.step_oscillators(drive)

            local_error = substrate._err_accum / max(1, substrate._err_count)
            _, gate_pass, tick_forks = substrate.step_metabolism_and_rewrites(
                local_error,
                reward_rebate=reward_rebate,
            )
            substrate._err_accum.zero_()
            substrate._err_count = 0

            total_forks += int(tick_forks)
            total_gate_pass += int(gate_pass)
            max_forks_one_tick = max(max_forks_one_tick, int(tick_forks))
            if tick_forks:
                fork_ticks.append({
                    "developmental_tick": tick + 1,
                    "ticks_after_shift": max(0, tick - pre_ticks + 1),
                    "forks_created": int(tick_forks),
                    "gate_pass_nodes": int(gate_pass),
                })

            live_now = int(_active_con_mask(substrate).sum().item())
            peak_live_con_nodes = max(peak_live_con_nodes, live_now)
            if tick >= pre_ticks:
                inventory = _carrier_inventory(substrate, pool_half_width_hz)
                for item in POOL_ACTIONS:
                    action = item["action"]
                    if (
                        first_reached_post_shift_tick[action] is None
                        and inventory["pool_node_counts"][action] > 0
                    ):
                        first_reached_post_shift_tick[action] = tick - pre_ticks + 1

    return {
        "total_forks_created": total_forks,
        "total_gate_pass_node_ticks": total_gate_pass,
        "max_forks_in_one_tick": max_forks_one_tick,
        "peak_live_con_nodes": peak_live_con_nodes,
        "first_reached_post_shift_tick": first_reached_post_shift_tick,
        "fork_ticks": fork_ticks,
    }


def _run_probes(
    substrate: MorphogeneticSubstrate,
    *,
    probe_ms: int,
    probe_window_ms: int,
    drive_amplitude: float,
    pool_half_width_hz: float,
    no_action_floor: float,
    probe_protocol: str = "v1",
) -> dict[str, Any]:
    probes = []
    for item in POOL_ACTIONS:
        for phase in PROBE_PHASES_RAD:
            probes.append(_measure_action_probe(
                substrate,
                item["carrier_hz"],
                phase,
                probe_ms=probe_ms,
                probe_window_ms=probe_window_ms,
                drive_amplitude=drive_amplitude,
                pool_half_width_hz=pool_half_width_hz,
                no_action_floor=no_action_floor,
                probe_protocol=probe_protocol,
            ))

    correct = sum(int(probe["correct"]) for probe in probes)
    by_target: dict[str, float] = {}
    confusion: dict[str, dict[str, int]] = {}
    predicted_labels = [item["action"] for item in POOL_ACTIONS] + ["no_action"]
    for item in POOL_ACTIONS:
        action = item["action"]
        matching = [probe for probe in probes if probe["target_action"] == action]
        by_target[action] = sum(int(p["correct"]) for p in matching) / max(1, len(matching))
        confusion[action] = {
            label: sum(int(p["predicted_action"] == label) for p in matching)
            for label in predicted_labels
        }

    tie_count = sum(int(probe["tie"]) for probe in probes)
    no_action_count = sum(int(probe["no_action"]) for probe in probes)
    accuracy = correct / max(1, len(probes))
    all_phases_correct = all(probe["correct"] for probe in probes)
    phase_consistent = all(
        len({p["predicted_action"] for p in probes if p["target_action"] == item["action"]}) == 1
        for item in POOL_ACTIONS
    )
    return {
        "probe_count": len(probes),
        "correct_probes": correct,
        "balanced_accuracy": accuracy,
        "accuracy_by_target_action": by_target,
        "confusion_matrix": confusion,
        "tie_count": tie_count,
        "no_action_count": no_action_count,
        "all_phases_correct": all_phases_correct,
        "phase_consistent_by_target": phase_consistent,
        "probes": probes,
    }


def run_condition(
    *,
    seed: int,
    routing: str,
    snr_mode: str,
    strategy_name: str,
    pre_ticks: int,
    post_ticks: int,
    probe_ms: int,
    probe_window_ms: int,
    drive_amplitude: float,
    reward_rebate: float,
    pool_half_width_hz: float,
    no_action_floor: float,
    max_forks_per_tick: int,
    torch_threads: int,
    source_hashes: dict[str, str],
    probe_protocol: str = "v1",
    fork_wiring: str = "inherit",
) -> dict[str, Any]:
    if probe_protocol not in PROBE_PROTOCOLS or fork_wiring not in FORK_WIRINGS:
        raise ValueError("unknown probe protocol or fork wiring")
    strategy = STRATEGIES[strategy_name]
    torch.manual_seed(seed)
    torch.set_num_threads(torch_threads)

    substrate_config = dict(
        T.CFG,
        onset_mode="zgate",
        snr_mode=snr_mode,
        input_routing=routing,
        fork_offsets_hz=tuple(strategy["fork_offsets_hz"]),
        max_forks_per_tick=(
            0 if strategy_name == "no_fork" else max_forks_per_tick
        ),
        onset_inherit_baseline=bool(strategy["onset_inherit_baseline"]),
        fork_wiring=fork_wiring,
    )
    substrate = MorphogeneticSubstrate(substrate_config)
    with contextlib.redirect_stdout(io.StringIO()):
        substrate.instantiate_macro_clones(3, 8)

    protocol = {
        "pre_ticks": int(pre_ticks),
        "post_ticks": int(post_ticks),
        "pre_drive_hz": PRE_HZ,
        "post_drive_hz": POST_HZ,
        "dev_tick_steps": int(substrate.steps_per_dev_tick),
        "dt_seconds": float(substrate.dt),
        "drive_amplitude": float(drive_amplitude),
        "reward_rebate": float(reward_rebate),
        "probe_ms": int(probe_ms),
        "probe_window_ms": int(probe_window_ms),
        "probe_phases_rad": list(PROBE_PHASES_RAD),
        "action_pools": list(POOL_ACTIONS),
        "pool_half_width_hz": float(pool_half_width_hz),
        "no_action_floor": float(no_action_floor),
        "tie_break_order": [item["action"] for item in POOL_ACTIONS],
        "max_forks_per_tick_cli": int(max_forks_per_tick),
        "probe_protocol": probe_protocol,
        "probe_routing_scope": probe_routing_scope(routing, probe_protocol),
        "trial_state": "independent_probe_v2",
        "torch_threads": int(torch_threads),
    }
    software = {
        "python_version": platform.python_version(),
        "torch_version": str(torch.__version__),
    }
    hash_payload = {
        "seed": int(seed),
        "routing": routing,
        "snr_mode": snr_mode,
        "strategy": strategy_name,
        "substrate_config": {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in substrate_config.items()
        },
        "protocol": protocol,
        "software": software,
        "source_hashes": source_hashes,
    }
    config_hash = hashlib.sha256(
        json.dumps(hash_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    growth = _run_growth(
        substrate,
        pre_ticks=pre_ticks,
        post_ticks=post_ticks,
        drive_amplitude=drive_amplitude,
        reward_rebate=reward_rebate,
        pool_half_width_hz=pool_half_width_hz,
    )
    inventory = _carrier_inventory(substrate, pool_half_width_hz)

    # Each probe starts from an independent copy. W, delays and topology
    # are fixed; eligibility and G may evolve inside the probe.
    readout = _run_probes(
        substrate,
        probe_protocol=probe_protocol,
        probe_ms=probe_ms,
        probe_window_ms=probe_window_ms,
        drive_amplitude=drive_amplitude,
        pool_half_width_hz=pool_half_width_hz,
        no_action_floor=no_action_floor,
    )

    max_nodes = int(substrate.N)
    effective_fork_budget = int(substrate_config["max_forks_per_tick"])
    budget_respected = (
        growth["peak_live_con_nodes"] <= max_nodes
        and growth["max_forks_in_one_tick"] <= effective_fork_budget
    )
    passed = (
        inventory["all_four_pools_reached"]
        and readout["all_phases_correct"]
        and readout["phase_consistent_by_target"]
        and readout["tie_count"] == 0
        and readout["no_action_count"] == 0
        and budget_respected
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "record_type": "g_action_feasibility",
        "seed": int(seed),
        "routing": routing,
        "snr_mode": snr_mode,
        "strategy": strategy_name,
        "config_hash": config_hash,
        "config": hash_payload["substrate_config"],
        "protocol": protocol,
        "software": software,
        "source_hashes": source_hashes,
        "growth": growth,
        "carrier_inventory": inventory,
        "readout": readout,
        "budget": {
            "max_nodes": max_nodes,
            "max_forks_per_tick": effective_fork_budget,
            "peak_live_con_nodes": growth["peak_live_con_nodes"],
            "max_forks_in_one_tick": growth["max_forks_in_one_tick"],
            "respected": budget_respected,
        },
        "g_action_pass": bool(passed),
        "independent_g_action_pass": (bool(passed) if protocol["probe_routing_scope"] == "independent" else None),
        "gate_rule": (
            "all four pools populated; all 8 (4 frequencies x 2 phases) probes "
            "correct; no ties/no-action; node and per-tick fork caps respected"
        ),
    }


def selectivity_metrics(group: list[dict[str, Any]]) -> dict[str, Any]:
    """Selectivity for a group of records, split by whether the probed pool exists.

    Probes whose target pool is populated (present probes):
      on_target_rms      mean RMS of the target pool.
      off_target_rms     mean over probes of the largest RMS among the other pools.
      selectivity_ratio  on_target_rms / off_target_rms (None if off-target response is exactly 0).
      correct_fraction   fraction decoded to the target label.

    Probes whose target pool is absent (absent probes), where any response is a leak:
      leak_rms           mean RMS of the largest populated-pool response.
      false_positive_fraction  fraction decoded to any populated label.

    populated_pools    mean number of pools with at least one live node.
    """
    present_on, present_off, present_correct = [], [], []
    absent_leak, absent_fp = [], []
    for record in group:
        populated = {k for k, v in record["carrier_inventory"]["pool_node_counts"].items() if v > 0}
        for probe in record["readout"]["probes"]:
            rms = probe["pool_rms"]
            if isinstance(rms, str):
                rms = ast.literal_eval(rms)
            target = probe["target_action"]
            predicted = str(probe["predicted_action"])
            if target in populated:
                present_on.append(float(rms.get(target, 0.0)))
                others = [float(v) for k, v in rms.items() if k != target]
                present_off.append(max(others) if others else 0.0)
                present_correct.append(predicted == target)
            else:
                pop_rms = [float(rms.get(k, 0.0)) for k in populated]
                absent_leak.append(max(pop_rms) if pop_rms else 0.0)
                absent_fp.append(predicted in populated)

    def mean(xs: list[float]) -> float | None:
        return (sum(xs) / len(xs)) if xs else None

    on_mean, off_mean = mean(present_on), mean(present_off)
    return {
        "present_probes": len(present_on),
        "on_target_rms": on_mean,
        "off_target_rms": off_mean,
        "selectivity_ratio": (on_mean / off_mean) if (off_mean and off_mean > 0) else None,
        "correct_fraction": mean([float(x) for x in present_correct]),
        "absent_probes": len(absent_leak),
        "leak_rms": mean(absent_leak),
        "false_positive_fraction": mean([float(x) for x in absent_fp]),
        "populated_pools": sum(sum(v > 0 for v in r["carrier_inventory"]["pool_node_counts"].values())
                               for r in group) / max(1, len(group)),
    }


def _build_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[tuple[str, str, str, str, str], list[dict[str, Any]]] = {}
    for record in records:
        key = (record["routing"], record["snr_mode"], record["strategy"],
               record["protocol"]["probe_protocol"], record["config"]["fork_wiring"])
        grouped.setdefault(key, []).append(record)

    rows = []
    for (routing, snr_mode, strategy, probe_protocol, fork_wiring), group in sorted(grouped.items()):
        accuracies = [float(row["readout"]["balanced_accuracy"]) for row in group]
        passed = sum(int(row["g_action_pass"]) for row in group)
        pool_reached = sum(int(row["carrier_inventory"]["all_four_pools_reached"]) for row in group)
        rows.append({
            "routing": routing,
            "snr_mode": snr_mode,
            "strategy": strategy,
            "probe_protocol": probe_protocol,
            "fork_wiring": fork_wiring,
            "seeds": [int(row["seed"]) for row in group],
            "mean_balanced_accuracy": sum(accuracies) / len(accuracies),
            "all_four_pools_reached_runs": pool_reached,
            "g_action_pass_runs": passed,
            "probe_routing_scope": probe_routing_scope(routing, probe_protocol),
            "independent_pass_runs": (passed if probe_routing_scope(routing, probe_protocol) == "independent" else None),
            "run_count": len(group),
            "selectivity": selectivity_metrics(group),
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "record_type": "g_action_feasibility_summary",
        "run_count": len(records),
        "pass_count": sum(int(row["g_action_pass"]) for row in records),
        "independent_pass_count": sum(row["independent_g_action_pass"] is True for row in records),
        "groups": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("results/g_action_feasibility.jsonl"),
        help="JSONL output file (one record per seed/routing/SNR/strategy)",
    )
    parser.add_argument(
        "--summary", type=Path, default=None,
        help="summary JSON path (default: <output-stem>.summary.json)",
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[0],
                        help="random seeds to run (default: 0; use 0..9 for a seed batch)")
    parser.add_argument("--routing", nargs="+", choices=("broadcast", "anchors"),
                        default=["broadcast", "anchors"],
                        help="routing modes to compare (default: both)")
    parser.add_argument("--snr-modes", nargs="+", choices=("input", "legacy", "x_analytic", "projection"),
                        default=["input", "projection"],
                        help="SNR gates to compare (default: input and projection; legacy is historical)")
    parser.add_argument("--strategies", nargs="+", choices=tuple(STRATEGIES),
                        default=list(STRATEGIES),
                        help="growth strategies (default: all five controls/variants)")
    parser.add_argument("--pre-ticks", type=int, default=DEFAULT_PRE_TICKS,
                        help="45 Hz prelude duration in 100 ms developmental ticks")
    parser.add_argument("--post-ticks", type=int, default=DEFAULT_POST_TICKS,
                        help="54 Hz post-shift growth duration in 100 ms developmental ticks")
    parser.add_argument("--probe-ms", type=int, default=DEFAULT_PROBE_MS,
                        help="duration of each action-pool probe in milliseconds")
    parser.add_argument("--probe-window-ms", type=int, default=DEFAULT_PROBE_WINDOW_MS,
                        help="RMS readout window at the end of each probe")
    parser.add_argument("--drive-amplitude", type=float, default=DRIVE_AMPLITUDE)
    parser.add_argument("--reward-rebate", type=float, default=REWARD_REBATE)
    parser.add_argument("--max-forks-per-tick", type=int, default=4,
                        help="fork cap for growth strategies (no_fork remains zero)")
    parser.add_argument("--pool-half-width-hz", type=float, default=DEFAULT_POOL_HALF_WIDTH_HZ,
                        help="non-overlapping frequency half-width used to assign carrier pools")
    parser.add_argument("--no-action-floor", type=float, default=DEFAULT_NO_ACTION_FLOOR)
    parser.add_argument("--probe-protocol", nargs="+", choices=PROBE_PROTOCOLS, default=["v1"],
                        help="v1 = independent probe; v2 = target-conditioned diagnostic under anchor routing. "
                             "Several values run each combination.")
    parser.add_argument("--fork-wiring", nargs="+", choices=FORK_WIRINGS, default=["inherit"],
                        help="inherit = original fork rule; carrier_tuned = children wired to nearest-carrier nodes. "
                             "Several values run each combination.")
    parser.add_argument("--torch-threads", type=int, default=1,
                        help="PyTorch CPU thread count (default 1 for repeatable small-matrix runs)")
    args = parser.parse_args(argv)

    if not args.seeds:
        parser.error("at least one seed is required")
    if args.pre_ticks < 1 or args.post_ticks < 1:
        parser.error("pre/post developmental tick counts must be positive")
    if args.probe_ms < 1 or not (1 <= args.probe_window_ms <= args.probe_ms):
        parser.error("probe durations must be positive and probe-window-ms <= probe-ms")
    if args.drive_amplitude <= 0 or args.reward_rebate < 0:
        parser.error("drive amplitude must be positive and reward rebate must be non-negative")
    if args.max_forks_per_tick < 0 or args.torch_threads < 1:
        parser.error("max-forks-per-tick must be >= 0 and torch-threads must be >= 1")
    if not (0 < args.pool_half_width_hz < 1.5):
        parser.error("pool-half-width-hz must be > 0 and < 1.5 Hz to keep 3 Hz pools separate")
    if args.no_action_floor < 0:
        parser.error("no-action-floor must be >= 0")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary_path = args.summary or args.output.with_name(args.output.stem + ".summary.json")
    # Fail before any computation: historical artifacts are never overwritten.
    refuse_existing(args.output, summary_path)
    # Attribute the run before computing: environment, arguments, sources.
    from run_environment import write_run_sidecar
    write_run_sidecar(args.output, sys.argv, _source_hashes())
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    source_hashes = _source_hashes()

    records: list[dict[str, Any]] = []
    errors = 0
    total = (len(args.seeds) * len(args.routing) * len(args.snr_modes) * len(args.strategies)
             * len(args.probe_protocol) * len(args.fork_wiring))
    print(f"G-action feasibility: {total} run(s); output={args.output}")

    with args.output.open("x", encoding="utf-8") as out:
        for routing in args.routing:
            for snr_mode in args.snr_modes:
                for strategy_name in args.strategies:
                  for probe_protocol in args.probe_protocol:
                    for fork_wiring in args.fork_wiring:
                     for seed in args.seeds:
                        try:
                            record = run_condition(
                                seed=seed,
                                probe_protocol=probe_protocol,
                                fork_wiring=fork_wiring,
                                routing=routing,
                                snr_mode=snr_mode,
                                strategy_name=strategy_name,
                                pre_ticks=args.pre_ticks,
                                post_ticks=args.post_ticks,
                                probe_ms=args.probe_ms,
                                probe_window_ms=args.probe_window_ms,
                                drive_amplitude=args.drive_amplitude,
                                reward_rebate=args.reward_rebate,
                                pool_half_width_hz=args.pool_half_width_hz,
                                no_action_floor=args.no_action_floor,
                                max_forks_per_tick=args.max_forks_per_tick,
                                torch_threads=args.torch_threads,
                                source_hashes=source_hashes,
                            )
                            records.append(record)
                            out.write(json.dumps(record, sort_keys=True) + "\n")
                            out.flush()
                            counts = record["carrier_inventory"]["pool_node_counts"]
                            accuracy = record["readout"]["balanced_accuracy"]
                            print(
                                f"{routing:9s} snr={snr_mode:9s} {strategy_name:22s} "
                                f"probe={probe_protocol:2s} wiring={fork_wiring:13s} "
                                f"seed={seed:3d} pools={sum(v > 0 for v in counts.values())}/4 "
                                f"acc={accuracy:.3f} forks={record['growth']['total_forks_created']:4d} "
                                f"pass={record['g_action_pass']}"
                            )
                        except Exception as exc:  # write an auditable failure row and continue
                            errors += 1
                            error_record = {
                                "schema_version": SCHEMA_VERSION,
                                "record_type": "g_action_feasibility_error",
                                "seed": int(seed),
                                "routing": routing,
                                "snr_mode": snr_mode,
                                "strategy": strategy_name,
                                "error_type": type(exc).__name__,
                                "error": str(exc),
                            }
                            out.write(json.dumps(error_record, sort_keys=True) + "\n")
                            out.flush()
                            print(
                                f"ERROR {routing} snr={snr_mode} {strategy_name} seed={seed}: "
                                f"{type(exc).__name__}: {exc}",
                                file=sys.stderr,
                            )

    summary = _build_summary(records)
    summary["error_count"] = errors
    write_new_text(summary_path, json.dumps(summary, indent=2, sort_keys=True) + "\n")

    print(f"\nCompleted {len(records)}/{total} run(s); errors={errors}.")
    print(f"Detailed records: {args.output}")
    print(f"Summary:          {summary_path}")
    if records:
        print("\nAggregate summary:")
        for group in summary["groups"]:
            print(
                f"{group['routing']:9s} snr={group['snr_mode']:9s} "
                f"{group['strategy']:22s} "
                f"mean_acc={group['mean_balanced_accuracy']:.3f} "
                f"pools={group['all_four_pools_reached_runs']}/{group['run_count']} "
                f"passes={group['g_action_pass_runs']}/{group['run_count']}"
            )
    return 2 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
