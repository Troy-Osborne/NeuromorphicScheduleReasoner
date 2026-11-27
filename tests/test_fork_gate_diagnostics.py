#!/usr/bin/env python3
"""Tests for the fork-gate diagnostic instrument.

These tests verify that the instrumentation:
- reports independent conjunct pass/denominator counts;
- emits a first-failure funnel;
- does not change the seed, output, fork count, or topology of the substrate.
"""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate


def build(seed: int = 0, snr_mode: str = "legacy"):
    torch.manual_seed(seed)
    s = MorphogeneticSubstrate(dict(T.CFG, snr_mode=snr_mode, onset_mode="zgate"))
    s.instantiate_macro_clones(3, 8)
    return s


def run_baseline(seed: int = 0, snr_mode: str = "legacy"):
    s = build(seed, snr_mode)
    forks = 0
    for tick in range(145):
        frequency = 45.0 if tick < 35 else 54.0
        for k in range(100):
            s.step_oscillators(0.85 * math.sin(2 * math.pi * frequency * (tick * 100 + k) * s.dt))
        _, _, nf = s.step_metabolism_and_rewrites(
            s._err_accum / max(1, s._err_count), reward_rebate=0.5)
        s._err_accum.zero_()
        s._err_count = 0
        forks += nf
    return forks, s.caste.clone(), s.alpha.clone(), s.omega.clone(), s.W.clone(), s.G.clone()


def test_diagnostic_wrapper_is_state_neutral():
    """Instrumenting the gate must not change seeded substrate outcomes."""
    forks_plain, caste_plain, alpha_plain, omega_plain, W_plain, G_plain = run_baseline(7, "legacy")

    s = build(7, "legacy")
    from experiments.fork_gate_diagnostic import instrument_fork_gate
    instrument_fork_gate(s)
    forks_wrapped = 0
    for tick in range(145):
        frequency = 45.0 if tick < 35 else 54.0
        for k in range(100):
            s.step_oscillators(0.85 * math.sin(2 * math.pi * frequency * (tick * 100 + k) * s.dt))
        _, _, nf = s.step_metabolism_and_rewrites(
            s._err_accum / max(1, s._err_count), reward_rebate=0.5)
        s._err_accum.zero_()
        s._err_count = 0
        forks_wrapped += nf

    assert forks_wrapped == forks_plain
    assert torch.equal(s.caste, caste_plain)
    assert torch.equal(s.alpha, alpha_plain)
    assert torch.equal(s.omega, omega_plain)
    assert torch.equal(s.W, W_plain)
    assert torch.equal(s.G, G_plain)


def test_independent_conjunct_stats_and_denominators():
    """Summary logic must calculate pass counts with explicit denominators."""
    from experiments.fork_gate_diagnostic import conjunct_stats
    rows = [
        {"alive": True, "shape_ok": True, "snr_pass": False, "sensory_plv_pass": True,
         "previous_activity_pass": True, "confidence_trend_pass": True, "age_pass": True,
         "energy_pass": True, "refractory_ok": True, "frequency_cap_pass": True,
         "fork_candidate": False},
        {"alive": True, "shape_ok": False, "snr_pass": True, "sensory_plv_pass": False,
         "previous_activity_pass": False, "confidence_trend_pass": True, "age_pass": True,
         "energy_pass": True, "refractory_ok": True, "frequency_cap_pass": True,
         "fork_candidate": False},
    ]
    stats = conjunct_stats(rows)
    for name in ("alive", "shape_ok", "snr_pass", "sensory_plv_pass",
                 "previous_activity_pass", "confidence_trend_pass", "age_pass",
                 "energy_pass", "refractory_ok", "frequency_cap_pass"):
        assert stats[name]["denominator"] == 2
    assert stats["alive"] == {"passes": 2, "failures": 0, "denominator": 2, "pass_fraction": 1.0}
    assert stats["snr_pass"]["passes"] == 1
    assert stats["fork_candidate"]["passes"] == 0


def test_first_failure_is_earliest_ordered_gate():
    """The funnel should report the first ordered rejection, not a later failure."""
    from experiments.fork_gate_diagnostic import first_failure_name
    row = {"alive": True, "refractory_ok": False, "frequency_cap_pass": True,
           "shape_ok": False, "snr_pass": False, "sensory_plv_pass": False,
           "previous_activity_pass": False, "confidence_trend_pass": False,
           "age_pass": False, "energy_pass": False}
    assert first_failure_name(row) == "REFRACTORY"
    row["refractory_ok"] = True
    row["frequency_cap_pass"] = False  # the cap is now the earliest failing gate
    assert first_failure_name(row) == "FORK_FREQUENCY_CAP"
    row["frequency_cap_pass"] = True   # with both earlier gates passing, shape is the earliest failure
    assert first_failure_name(row) == "ONSET_OR_SHAPE"


if __name__ == "__main__":
    import sys, testkit
    sys.exit(testkit.run(testkit.discover(globals())))
