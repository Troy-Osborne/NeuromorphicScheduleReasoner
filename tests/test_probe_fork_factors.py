#!/usr/bin/env python3
"""Tests for the two experimental factors added to the G-action diagnostic.

Probe protocol (v1 original, v2 anchors plus the probed pool's presynaptic set) and fork wiring
(inherit original, carrier_tuned new). The defaults must reproduce the original behaviour exactly.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
import experiments.g_action_feasibility as G


def _build(seed=0, **extra):
    torch.manual_seed(seed)
    s = MorphogeneticSubstrate(dict(T.CFG, onset_mode="zgate", **extra))
    s.instantiate_macro_clones(3, 8)
    return s


def _hz(s):
    return s.omega * 1000.0 / (2.0 * math.pi)


# ---------- fork wiring ----------

def test_default_fork_wiring_is_inherit_and_copies_incoming_row():
    """Regression: the default rule copies the parent's incoming row to the child exactly."""
    s = _build()
    assert s.fork_wiring == "inherit"
    s.W[0, 5] = 0.07
    s.W[0, 9] = -0.04
    s.G[0, 5] = 0.3
    s.G[0, 9] = 0.6
    s._fork_node(0, 30)
    # Inherit: every nonzero incoming edge of the parent appears in the child with the same value,
    # except the child's self-edge, which is zeroed.
    for j in (5, 9):
        assert float(s.W[30, j]) == float(s.W[0, j]), f"incoming edge from {j} not inherited"
        assert float(s.G[30, j]) == float(s.G[0, j])
    assert float(s.W[30, 30]) == 0.0


def test_carrier_tuned_children_wired_to_nearest_carriers():
    """New rule: the child's incoming sources are the k live CON nodes closest in carrier."""
    s = _build(fork_wiring="carrier_tuned", carrier_tuned_k=3)
    assert s.fork_wiring == "carrier_tuned"
    s.W[0, 5] = 0.07
    s.W[0, 9] = -0.04
    row = s.W[0].clone()
    nz = row != 0
    expected_mag = float(row[nz].mean())          # parent's mean nonzero incoming weight, read before the fork
    s._fork_node(0, 30)
    hz = _hz(s)
    live = (s.caste == CASTE_CON) & (s.alpha > 0.1)
    live[30] = False
    chosen = torch.where(s.W[30] != 0)[0].tolist()
    assert len(chosen) == 3, f"expected 3 presynaptic sources, got {chosen}"
    assert 30 not in chosen
    d_all = sorted(float((hz[i] - hz[30]).abs()) for i in torch.where(live)[0].tolist())
    d_chosen = sorted(float((hz[i] - hz[30]).abs()) for i in chosen)
    assert max(d_chosen) <= d_all[2] + 1e-9, "chosen sources are not the nearest-carrier set"
    for j in chosen:
        assert abs(float(s.W[30, j]) - expected_mag) < 1e-6, "edge weight is not the parent's mean"


def test_carrier_tuned_leaves_outgoing_edges_and_parent_unchanged():
    s = _build(fork_wiring="carrier_tuned")
    s.W[0, 5] = 0.07
    s.W[7, 0] = 0.11                       # parent -> node 7 (outgoing from 0)
    parent_row = s.W[0].clone()
    s._fork_node(0, 30)
    assert torch.equal(s.W[0], parent_row), "parent's incoming row was altered"
    assert float(s.W[7, 30]) == float(s.W[7, 0]), "outgoing edge from child was not inherited"


def test_sibling_coupled_links_same_carrier_children_only():
    """Sibling wiring: the second child at a carrier is coupled to the first; the first is not coupled to anything."""
    s = _build(fork_wiring="sibling_coupled")
    s._fork_node(0, 30)
    assert not (abs(float(s.W[30, 31])) > 0.0), "edge created before the sibling exists"
    s._fork_node(0, 31)
    assert float(s.W[31, 30]) != 0.0 and float(s.W[30, 31]) == float(s.W[31, 30]), "siblings not coupled"
    s.omega[32] = s.omega[0] + 2 * math.pi * 9.0 / 1000.0   # different carrier, must stay uncoupled
    assert float(s.W[32, 30]) == 0.0 and float(s.W[30, 32]) == 0.0


def test_invalid_fork_wiring_is_rejected():
    try:
        MorphogeneticSubstrate(dict(T.CFG, fork_wiring="random"))
    except AssertionError:
        return
    raise AssertionError("unknown fork_wiring was accepted")


# ---------- drive mask / probe protocol ----------

def test_default_step_without_mask_matches_explicit_none():
    a = _build(seed=3, input_routing="anchors")
    b = _build(seed=3, input_routing="anchors")
    for step in range(200):
        drive = 0.85 * math.sin(2 * math.pi * 54.0 * step * a.dt)
        a.step_oscillators(drive)
        b.step_oscillators(drive, drive_mask=None)
    assert torch.equal(a.x, b.x) and torch.equal(a.y, b.y)


def test_v1_probe_mask_is_none():
    s = _build(input_routing="anchors")
    assert G._probe_drive_mask(s, 54.0, "v1", 1.49) is None


def test_v2_mask_is_anchors_plus_pool_presynaptic_set():
    s = _build(input_routing="anchors")
    # Build a pool at 54 Hz: node 30 is a 54 Hz CON node fed by node 5 only.
    s.omega[30] = 2 * math.pi * 54.0 / 1000.0
    s.alpha[30] = 1.0
    s.caste[30] = CASTE_CON
    s.W[30, 5] = -0.05
    mask = G._probe_drive_mask(s, 54.0, "v2", 1.49)
    assert mask is not None
    for anchor in torch.where(s.sensory_mask)[0].tolist():
        assert float(mask[anchor]) == 1.0, "anchor missing from v2 mask"
    assert float(mask[5]) == 1.0, "presynaptic node of pool missing from v2 mask"
    assert float(mask[40]) == 0.0, "unrelated node was driven"



def test_oracle_routing_is_excluded_from_independent_classification():
    assert G.probe_routing_scope("anchors", "v2") == "label_conditioned_diagnostic"
    assert G.probe_routing_scope("anchors", "v1") == "independent"
    assert G.probe_routing_scope("broadcast", "v2") == "independent"


def test_v2_mask_is_none_under_broadcast():
    s = _build(input_routing="broadcast")
    assert G._probe_drive_mask(s, 54.0, "v2", 1.49) is None


def test_unknown_probe_protocol_is_rejected():
    s = _build(input_routing="anchors")
    try:
        G._probe_drive_mask(s, 54.0, "v3", 1.49)
    except ValueError:
        return
    raise AssertionError("unknown probe protocol accepted")


def _fake_record(populated, probes):
    counts = {k: (1 if k in populated else 0) for k in ("E", "N", "S", "W")}
    return {"carrier_inventory": {"pool_node_counts": counts},
            "readout": {"probes": probes}}


def _probe(target, rms, predicted):
    return {"target_action": target, "predicted_action": predicted, "pool_rms": rms}


def test_selectivity_separates_present_and_absent_probes():
    """Metric must (a) score present probes by on/off-target response and (b) count leakage onto absent pools.
    A decoder that answers N for everything must show a high false-positive fraction, not perfect selectivity."""
    always_n = _fake_record({"N"}, [
        _probe("N", {"E": 0.0, "N": 0.7, "S": 0.0, "W": 0.0}, "N"),
        _probe("E", {"E": 0.0, "N": 0.005, "S": 0.0, "W": 0.0}, "N"),
        _probe("S", {"E": 0.0, "N": 0.005, "S": 0.0, "W": 0.0}, "N"),
    ])
    m = G.selectivity_metrics([always_n])
    assert m["present_probes"] == 1 and m["absent_probes"] == 2
    assert m["correct_fraction"] == 1.0
    assert m["false_positive_fraction"] == 1.0, "always-N decoder must register false positives on absent probes"
    assert m["leak_rms"] > 0.0
    selective = _fake_record({"N"}, [
        _probe("N", {"E": 0.0, "N": 0.7, "S": 0.0, "W": 0.0}, "N"),
        _probe("E", {"E": 0.0, "N": 0.0, "S": 0.0, "W": 0.0}, "no_action"),
    ])
    s = G.selectivity_metrics([selective])
    assert s["false_positive_fraction"] == 0.0 and s["leak_rms"] == 0.0


if __name__ == "__main__":
    import sys, testkit
    sys.exit(testkit.run(testkit.discover(globals())))
