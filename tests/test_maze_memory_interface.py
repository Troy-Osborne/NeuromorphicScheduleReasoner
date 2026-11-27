#!/usr/bin/env python3
"""Memory interface for the maze substrate arms (docs/maze_memory_interface.md).

Contract checked here:
  1. A substrate decision is a function of the substrate state and the observation only. No layout or goal enters.
  2. The substrate state persists across decisions within an episode (it is not reset between decisions).
  3. The memory of an earlier observation fades with the damping: its influence after more decisions is smaller.
"""
from __future__ import annotations

import inspect
import math
import random
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import benchmark_maze as B

ARM = {"kind": "substrate", "snr_mode": "legacy", "max_forks_per_tick": 0,
       "axonal_delay_init": "zero", "delay_mutation_ms": 0}
SEED = 0


def obs_sequence(n: int, rng_seed: int) -> list[list[float]]:
    """Synthetic 11-channel observations: 8 wall bits, clamped scent (-1, 0, 1), bias 1."""
    rng = random.Random(rng_seed)
    out = []
    for _ in range(n):
        walls = [float(rng.random() < 0.3) for _ in range(8)]
        scent = [float(rng.choice((-1, 0, 1))), float(rng.choice((-1, 0, 1)))]
        out.append(walls + scent + [1.0])
    return out


def run_sequence(seq: list[list[float]]) -> tuple[torch.Tensor, torch.Tensor, list[int | None]]:
    s = B.build_substrate(ARM, SEED)
    decisions = []
    for obs in seq:
        decisions.append(B.substrate_decision(s, obs, growth=False))
    return s.x.clone(), s.y.clone(), decisions


def test_decision_depends_only_on_observation_sequence():
    seq = obs_sequence(4, rng_seed=1)
    x1, y1, d1 = run_sequence(seq)
    x2, y2, d2 = run_sequence(seq)
    assert torch.equal(x1, x2) and torch.equal(y1, y2), "identical observations gave different states"
    assert d1 == d2, "identical observations gave different decisions"


def test_decision_signature_has_no_layout_or_goal():
    params = list(inspect.signature(B.substrate_decision).parameters)
    assert params == ["s", "obs", "growth"], f"unexpected inputs to substrate_decision: {params}"


def test_state_persists_across_decisions():
    """Two sequences that differ only in the first observation must leave different states after the second
    decision: the first observation is remembered. If the state were reset each decision, they would match."""
    base = obs_sequence(2, rng_seed=7)
    alt = [[1.0 - v if i < 8 else v for i, v in enumerate(base[0])], base[1]]
    xa, _, _ = run_sequence(base)
    xb, _, _ = run_sequence(alt)
    assert not torch.equal(xa, xb), "state after two decisions does not depend on the first observation (reset?)"


def test_memory_fades_with_damping():
    """The influence of a distinct first observation fades as later decisions accumulate. With the substrate's
    damping, amplitude retention per 100 ms decision is about 0.63, so the influence after four decisions should be
    well below the influence after one."""
    shared = obs_sequence(4, rng_seed=11)
    alt_first = [[1.0 - v if i < 8 else v for i, v in enumerate(shared[0])]] + shared[1:]

    def influence(n_decisions: int) -> float:
        xa, _, _ = run_sequence(shared[:n_decisions])
        xb, _, _ = run_sequence(alt_first[:n_decisions])
        return float((xa - xb).norm())

    one = influence(1)
    four = influence(4)
    assert one > 0.0
    assert four < 0.5 * one, f"memory did not fade: influence after 1 decision {one:.4g}, after 4 {four:.4g}"


if __name__ == "__main__":
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
