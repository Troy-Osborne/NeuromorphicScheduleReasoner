"""Short, deterministic physical diagnostics for the issue triage sweep."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import itertools
import json
import math
from pathlib import Path

import torch

from experiments.run_environment import environment_fingerprint, file_sha256
from research.shadow_state import ShadowSnapshot
from symplectic_rf import CASTE_CON, MorphogeneticSubstrate

ROOT = Path(__file__).resolve().parents[1]


def make_substrate(seed=0):
    torch.manual_seed(seed)
    s = MorphogeneticSubstrate({
        "max_nodes": 12, "seed_nodes": 3, "phasor_dim": 32,
        "onset_mode": "zgate", "input_routing": "anchors",
        "resonant_band_hz": (45, 63), "snr_mode": "projection_input",
        "max_forks_per_tick": 0, "telemetry_mode": "lazy_provenance",
    }, device="cpu")
    for i, frequency in enumerate((45., 54., 57.)):
        s._init_con_node(i, frequency)
    s.sensory_mask[0] = True
    s.W[1, 0] = s.W[2, 1] = 2.
    s.G[s.W != 0] = .5
    return s


def spectral():
    """Calibrate a named 100 ms input-current gate on actual substrate histories."""
    rows = []
    names = ("silence", "white_noise", "target", "adjacent", "off_band")
    for seed, stimulus in itertools.product((0, 1, 2, 3), names):
        s = make_substrate(seed)
        gene = torch.Generator().manual_seed(seed + 41)
        time = torch.arange(100, dtype=torch.float64) * s.dt
        phase = float(torch.rand((), generator=gene)) * math.tau
        if stimulus == "silence":
            signal = torch.zeros_like(time)
        elif stimulus == "white_noise":
            signal = .12 * torch.randn(len(time), generator=gene)
        else:
            frequency = {"target": 45., "adjacent": 48., "off_band": 80.}[stimulus]
            signal = .12 * torch.sin(math.tau * frequency * time + phase)
        phases = []
        for i, sample in enumerate(signal.tolist()):
            s.step_oscillators(sample)
            if i >= 20 and stimulus in ("target", "adjacent", "off_band"):
                for node in (0, 1, 2):
                    x, y = float(s.x[node]), float(s.y[node])
                    if math.hypot(x, y) > .01:
                        phases.append((node, math.atan2(y, x) - (math.tau * frequency * float(time[i]) + phase)))
        input_projection = s._snr()[:3].tolist()
        s.snr_mode = "projection"
        state_projection = s._snr()[:3].tolist()
        s.snr_mode = "legacy"
        legacy = s._snr()[:3].tolist()
        plv = []
        for node in range(3):
            reference = [phase for eligible, phase in phases if eligible == node]
            mean = sum(complex(math.cos(v), math.sin(v)) for v in reference) / len(reference) if len(reference) >= 2 else None
            plv.append({"samples": len(reference), "plv": abs(mean) if mean is not None else None})
        rows.append({"seed": seed, "split": "development" if seed < 2 else "evaluation",
                     "stimulus": stimulus, "input_projection": input_projection,
                     "state_projection": state_projection, "legacy_state_metric": legacy,
                     "independent_stimulus_plv_by_node": plv})
    threshold = max(r["input_projection"][0] for r in rows
                    if r["split"] == "development" and r["stimulus"] in ("white_noise", "silence"))
    for row in rows:
        row["passes_development_threshold_by_node"] = [value > threshold for value in row["input_projection"]]
    return {"threshold": threshold, "threshold_scope": "anchor, named development noise, 100 ms",
            "carrier_hz_by_node": [45, 54, 57], "rows": rows}




ROUTING_POLICIES = ("anchors", "fixed_union", "broadcast", "oracle_target")
ROUTING_AMPLITUDES = (.05, .85)
ROUTING_PHASES = (0., math.pi / 2)


def verify_routing(rows):
    """Check the full planned grid and shared inputs before comparing policies."""
    expected = set(itertools.product(range(4), ROUTING_AMPLITUDES, ROUTING_PHASES, ROUTING_POLICIES))
    found = set()
    fixed, waveforms, states = {}, {}, set()
    for row in rows:
        key = (row["label"], row["amplitude"], row["phase"], row["policy"])
        if key not in expected or key in found:
            raise ValueError("Duplicate or unexpected routing condition")
        found.add(key)
        if waveforms.setdefault(key[:3], row["waveform_sha256"]) != row["waveform_sha256"]:
            raise ValueError("Waveform differs across policies")
        states.add((row["state"]["initial_state"], row["state"]["initial_rng"]))
        policy = row["policy"]
        if policy != "oracle_target" and fixed.setdefault(policy, row["route"]) != row["route"]:
            raise ValueError("Blind route varied with the evaluation label")
        if row["correct"] is not (row["prediction"] == row["label"]):
            raise ValueError("Routing outcome disagrees with the prediction")
    if found != expected or len(states) != 1:
        raise ValueError("Incomplete routing grid or unmatched initial states")


def routing():
    """Develop with broadcast routing, then freeze routes before evaluating labels."""
    from research.blind_routing_v1 import FREQS, blind_route, inventory, oracle_route, probe

    torch.manual_seed(7)
    config = {"max_nodes": 64, "seed_nodes": 24, "phasor_dim": 32,
              "initial_energy_budget": 19., "resonant_band_hz": (42, 48),
              "onset_mode": "zgate", "input_routing": "broadcast", "snr_mode": "legacy",
              "fork_offsets_hz": (3., 6., 9.), "max_forks_per_tick": 4,
              "telemetry_mode": "lazy_provenance"}
    s = MorphogeneticSubstrate(config, device="cpu")
    with contextlib.redirect_stdout(None):
        s.instantiate_macro_clones(3, 8)
    stimulus_phase = 0.
    forks = 0
    for tick in range(75):
        frequency = 45. if tick < 35 else 54.
        for _ in range(s.steps_per_dev_tick):
            s.step_oscillators(.85 * math.sin(stimulus_phase))
            stimulus_phase = (stimulus_phase + math.tau * frequency * s.dt) % math.tau
        error = s._err_accum / s._err_count
        with contextlib.redirect_stdout(None):
            _, _, offspring = s.step_metabolism_and_rewrites(error, .5)
        forks += offspring
        s._err_accum.zero_()
        s._err_count = 0
    snapshot = ShadowSnapshot(s)
    masks = {policy: blind_route(s, policy) for policy in ROUTING_POLICIES if policy != "oracle_target"}
    rows = []
    for label, amplitude, phase, policy in itertools.product(range(4), ROUTING_AMPLITUDES, ROUTING_PHASES, ROUTING_POLICIES):
        time = torch.arange(100, dtype=torch.float64) * s.dt
        signal = amplitude * torch.sin(math.tau * FREQS[label] * time + phase)
        route = oracle_route(s, label) if policy == "oracle_target" else masks[policy]
        observations, state = snapshot.execute(lambda _trial: None, lambda trial: probe(trial, signal, route))
        rows.append({"label": label, "amplitude": amplitude, "phase": phase, "policy": policy,
                     "scope": "label_conditioned_diagnostic" if policy == "oracle_target" else "fixed_without_labels",
                     "waveform_sha256": hashlib.sha256(signal.numpy().tobytes()).hexdigest(),
                     "route": route.tolist(), "pool_inventory": inventory(s, route), "state": state,
                     "correct": observations["prediction"] == label, **observations})
    verify_routing(rows)
    return {"development_ticks": s.dev_tick_count, "offspring": forks, "rows": rows,
            "development_routing": config["input_routing"], "development_config": config,
            "scope": "one developed legacy-metric topology; no task claim"}



def isolation():
    """Measure a disconnected frozen branch and record development semantics separately."""
    s = make_substrate()
    s.W.zero_()
    s.G.zero_()
    s.W[1, 0] = s.W[4, 3] = 2.
    s.G[s.W != 0] = .5
    for idx in (3, 4):
        s._init_con_node(idx, 45.)
    s.sensory_mask[3] = True
    snapshot = ShadowSnapshot(s)

    def replay(trial, other_drive):
        observations = []
        for i in range(250):
            carrier = .8 * math.sin(math.tau * 45 * i * trial.dt)
            drive = torch.zeros(trial.N)
            drive[0], drive[3] = carrier, other_drive * carrier
            spikes = trial.step_oscillators(drive)
            observations.append(torch.cat((trial.x[:2], trial.y[:2], spikes[:2].float())))
        return torch.stack(observations)

    def remove_branch(trial):
        for idx in (3, 4):
            trial._kill_node(idx)

    separated, _ = snapshot.execute(remove_branch, lambda trial: replay(trial, 0))
    composed, _ = snapshot.execute(lambda _trial: None, lambda trial: replay(trial, 1))
    delta = float((separated - composed).abs().max())
    if delta != 0:
        raise ValueError("Disconnected frozen branch changed its neighbour")
    # Six synchronously firing CON nodes and one global guard cross the
    # guardrail, even though the second branch has no synaptic route to slot 0.
    shared = make_substrate()
    for slot in range(6):
        shared._init_con_node(slot, 45.)
    shared._init_police_node(6)
    shared.W.zero_()
    shared.G.zero_()
    shared.y[0] = 1.1
    guard_snapshot = ShadowSnapshot(shared)

    def guard_trial(trial):
        trial.step_oscillators(0.)
        return float(trial.I_history[0, -1])

    quiet, _ = guard_snapshot.execute(lambda _trial: None, guard_trial)
    fired, _ = guard_snapshot.execute(lambda trial: trial.y[1:6].fill_(1.1), guard_trial)
    if quiet != 0. or fired != -1.5:
        raise ValueError("Global guard control did not activate as planned")
    return {"samples": len(separated), "max_abs_observation_difference": delta,
            "scope": "disconnected frozen branches, explicit local input; rewrites disabled",
            "global_guard_counterexample": {"quiet_other_branch_current": quiet,
                                            "synchronous_other_branch_current": fired}}


def dynamics():
    """Probe the dense simulator's damping and retrograde credit conventions."""
    s = make_substrate()
    con = (s.caste == CASTE_CON) & (s.alpha > .1)
    poles = []
    for omega, damp in zip(s.omega[con].tolist(), s.b_damp[con].tolist()):
        decay = 1 + damp * s.dt
        transition = torch.tensor([[decay - omega ** 2, -omega * decay],
                                   [omega, decay]], dtype=torch.float64)
        poles.append(float(torch.linalg.eigvals(transition).abs().max()))
    s.elig[1, 0] = 1.
    s.G[1, 0] = 1.
    before = s.energy.clone()
    # Same reward, different directed credit. Source debit is absent in this rule.
    snap = ShadowSnapshot(s)

    def update(trial):
        trial.step_metabolism_and_rewrites(0., .5)
        return (trial.energy - before)[:3].tolist()

    credit, _ = snap.execute(lambda _trial: None, update)
    no_credit, _ = snap.execute(lambda trial: trial.elig.zero_(), update)
    if not all(pole < 1. for pole in poles) or not credit[0] > no_credit[0] or credit[1] != no_credit[1]:
        raise ValueError("Unexpected damping or retrograde credit behavior")
    # Matching sustained local activity exposes the unbounded reward update.
    for _ in range(20):
        s.y[:3] = 10.
        s.step_oscillators(0., dopamine=1.)
    return {"linear_pole_radii": poles, "energy_delta_with_credit": credit,
            "energy_delta_without_credit": no_credit,
            "rewarded_weight": float(s.W[1, 0]), "initial_weight": 2.,
            "task_accuracy": None, "scope": "damping and resource bookkeeping only"}


def run(mode):
    torch.set_num_threads(1)
    calculate = {"spectral": spectral, "routing": routing, "isolation": isolation, "dynamics": dynamics}[mode]
    return {"schema": "nsr.rapid_substrate/1", "mode": mode, "environment": environment_fingerprint(),
            "source_sha256": {p.relative_to(ROOT).as_posix(): file_sha256(p) for p in (
                Path(__file__).resolve(), ROOT / "symplectic_rf.py", ROOT / "research/shadow_state.py",
                ROOT / "research/blind_routing_v1.py")},
            **calculate()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("spectral", "routing", "isolation", "dynamics"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh output path")
    result = run(args.mode)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
