#!/usr/bin/env python3
"""Maze interface tests (spec v2, Step 3): leakage, scent accuracy, split disjointness and replay."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M


def _layout():
    return M.make_layout(seed=100, size=9, split="test")


def test_out_of_radius_goal_is_invisible():
    """Agent fixed; every goal at Chebyshev distance > R must give a bit-identical observation."""
    lay = _layout()
    pos = None
    for r in range(lay.size):
        for c in range(lay.size):
            if M.is_open(lay, r, c):
                pos = (r, c)
                break
        if pos:
            break
    r0, c0 = pos
    obs = []
    goals = []
    for gr in range(lay.size):
        for gc in range(lay.size):
            if M.is_open(lay, gr, gc) and max(abs(gr - r0), abs(gc - c0)) > M.SCENT_RADIUS:
                goals.append((gr, gc))
    assert len(goals) >= 2, "test layout must offer several out-of-radius goals"
    for g in goals:
        obs.append(tuple(M.encode_observation(lay, pos, g)))
    assert len(set(obs)) == 1, "observation depends on goal position outside the scent radius"
    assert obs[0][8] == 0.0 and obs[0][9] == 0.0, "scent channels nonzero outside radius"


def test_in_radius_scent_is_clamped_sign_and_zero_at_four():
    """Every open goal inside radius R gives the exact clamped sign offset; outside R the scent is zero."""
    lay = M.make_layout(seed=101, size=9, split="test")
    pos = (4, 4)
    checked_in = 0
    for gr in range(lay.size):
        for gc in range(lay.size):
            if not M.is_open(lay, gr, gc) or (gr, gc) == pos:
                continue
            cheb = max(abs(gr - pos[0]), abs(gc - pos[1]))
            obs = M.encode_observation(lay, pos, (gr, gc))
            if cheb <= M.SCENT_RADIUS:
                expected_dx = float((gc > pos[1]) - (gc < pos[1]))
                expected_dy = float((gr > pos[0]) - (gr < pos[0]))
                assert (obs[8], obs[9]) == (expected_dx, expected_dy), f"wrong scent for goal {(gr, gc)}"
                checked_in += 1
            else:
                assert (obs[8], obs[9]) == (0.0, 0.0), f"scent leaked at Chebyshev {cheb} for goal {(gr, gc)}"
    assert checked_in >= 5, "too few in-radius goals were checked"


def test_observation_shape_and_bias():
    lay = _layout()
    obs = M.encode_observation(lay, (1, 1), (1, 2))
    assert len(obs) == M.N_CHANNELS == 11
    assert obs[10] == 1.0
    assert all(v in (0.0, 1.0) for v in obs[:8])


def test_time_multiplex_layout_is_nonoverlapping():
    obs = [1.0] * 11
    drive = M.time_multiplex(obs, amplitude=0.05)
    assert len(drive) == M.DECISION_MS == 100
    assert drive[-1] == 0.0, "settle sample must be silent"
    for k in range(11):
        start = k * M.SLOT_PERIOD_MS
        assert all(drive[t] == 0.05 for t in range(start, start + M.SLOT_ACTIVE_MS))
        assert all(drive[t] == 0.0 for t in range(start + M.SLOT_ACTIVE_MS, start + M.SLOT_PERIOD_MS))


def test_dev_and_held_layouts_are_disjoint():
    dev = M.dev_layouts()
    held = M.held_layouts()
    M.check_disjoint(dev, held)
    assert all(l.size == M.DEV_SIZE for l in dev)
    assert all(l.size == M.HELD_SIZE for l in held)
    assert len(dev) == 4 and len(held) == 8


def test_layout_replay_is_deterministic():
    a = M.make_layout(seed=200, size=9, split="held")
    b = M.make_layout(seed=200, size=9, split="held")
    assert a.sha256 == b.sha256 and a.walls == b.walls
    assert M.episode_positions(a, 7) == M.episode_positions(b, 7)


def test_layouts_are_connected():
    for l in M.dev_layouts() + M.held_layouts():
        open_cells = [(r, c) for r in range(l.size) for c in range(l.size) if M.is_open(l, r, c)]
        assert M.bfs_distance(l, open_cells[0], open_cells[-1]) >= 0, f"{l.layout_id} is disconnected"


def test_oracle_reaches_goal_on_every_episode():
    for l in M.held_layouts()[:2]:
        for seed in range(3):
            pos, goal = M.episode_positions(l, seed)
            steps = 0
            while pos != goal and steps < M.MAX_DECISIONS:
                a = M.oracle_action(l, pos, goal)
                assert a is not None
                pos, collided = M.step_position(l, pos, a)
                assert not collided, "oracle walked into a wall"
                steps += 1
            assert pos == goal, f"oracle failed on {l.layout_id} seed {seed}"


if __name__ == "__main__":
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
