"""Maze environment for benchmark_maze.py (spec: docs/maze_benchmark_spec_v2.md).

Layouts are deterministic: a layout is generated from its integer seed by depth-first carving on an odd-sized grid,
so every layout is connected. Dev layouts are 7x7 and held-out layouts are 9x9; their wall grids are hashed with
SHA-256 and the hashes are checked for disjointness.

Observation (11 channels, no goal leakage beyond radius R):
    0-7   wall bits at the eight neighbours N, NE, E, SE, S, SW, W, NW (out of bounds counts as wall)
    8-9   goal-scent sign offsets dx, dy in {-1, 0, +1}, nonzero only when Chebyshev distance to goal <= R
    10    constant bias 1
The encoder receives the agent's local walls and the goal position, and returns the 11-vector. Goal coordinates
outside radius R never reach the output (tested in tests/test_maze_interface.py).

Actions: 0 N, 1 E, 2 S, 3 W. Cells are (row, col). N decreases row, E increases col, S increases row, W decreases col.
"""
from __future__ import annotations

import hashlib
import random
from collections import deque
from dataclasses import dataclass
from typing import Sequence

ACTIONS = ("N", "E", "S", "W")
DELTAS = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}
NEIGHBOUR_ORDER = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))  # N NE E SE S SW W NW
SCENT_RADIUS = 3
N_CHANNELS = 11
DEV_SIZE = 7
HELD_SIZE = 9
DEV_SEEDS = (100, 101, 102, 103)
HELD_SEEDS = (200, 201, 202, 203, 204, 205, 206, 207)
HELD2_COUNT = 12   # fresh split for protocol C claim run (seeds 500 upward, see held2_layouts)
MAX_DECISIONS = 40
SLOT_ACTIVE_MS = 4
SLOT_GUARD_MS = 5
SLOT_PERIOD_MS = SLOT_ACTIVE_MS + SLOT_GUARD_MS          # 9 ms per channel
DECISION_MS = 100


@dataclass(frozen=True)
class Layout:
    layout_id: str
    split: str                 # 'dev' or 'held'
    size: int
    walls: tuple[str, ...]     # rows of '#' (wall) and '.' (open); size x size
    sha256: str


def _carve(size: int, rng: random.Random) -> list[list[bool]]:
    """Depth-first carving on the odd-coordinate lattice. Returns open[r][c]."""
    open_ = [[False] * size for _ in range(size)]
    start = (1, 1)
    open_[1][1] = True
    stack = [start]
    while stack:
        r, c = stack[-1]
        options = []
        for dr, dc in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            nr, nc = r + dr, c + dc
            if 1 <= nr < size - 1 and 1 <= nc < size - 1 and not open_[nr][nc]:
                options.append((nr, nc, dr // 2, dc // 2))
        if not options:
            stack.pop()
            continue
        nr, nc, mr, mc = rng.choice(options)
        open_[r + mr][c + mc] = True
        open_[nr][nc] = True
        stack.append((nr, nc))
    return open_


def make_layout(seed: int, size: int, split: str) -> Layout:
    rng = random.Random(seed)
    open_ = _carve(size, rng)
    rows = tuple("".join("." if open_[r][c] else "#" for c in range(size)) for r in range(size))
    digest = hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()
    return Layout(layout_id=f"{split}_{seed}", split=split, size=size, walls=rows, sha256=digest)


def _unique_layouts(size: int, split: str, base_seeds: Sequence[int], count: int) -> list[Layout]:
    """Take layouts from the base seeds in order, skipping any seed whose wall grid already appears in this split.

    Small grids admit few distinct mazes, so two seeds can produce the same layout. Skipping duplicates keeps the
    split deterministic and makes every layout in it distinct. The seed actually used is in the layout_id.
    """
    chosen: list[Layout] = []
    seen: set[str] = set()
    seed = base_seeds[0]
    while len(chosen) < count:
        layout = make_layout(seed, size, split)
        if layout.sha256 not in seen:
            seen.add(layout.sha256)
            chosen.append(layout)
        seed += 1
    return chosen


def dev_layouts() -> list[Layout]:
    return _unique_layouts(DEV_SIZE, "dev", DEV_SEEDS, len(DEV_SEEDS))


def held_layouts() -> list[Layout]:
    return _unique_layouts(HELD_SIZE, "held", HELD_SEEDS, len(HELD_SEEDS))


def calibration_pool_hashes() -> set[str]:
    """Wall hashes of the 9x9 calibration pool (seeds 300-419). held2 must not reuse any of them."""
    return {make_layout(seed, HELD_SIZE, "calib").sha256 for seed in range(300, 420)}


def held2_layouts() -> list[Layout]:
    """Fresh held-out split for the protocol C claim run. Draws from seeds 500 upward, skipping any wall grid that
    appears in dev, held, or the calibration pool, until HELD2_COUNT distinct layouts are found."""
    excluded = calibration_pool_hashes() | {l.sha256 for l in dev_layouts()} | {l.sha256 for l in held_layouts()}
    out: list[Layout] = []
    seen: set[str] = set()
    for seed in range(500, 500 + 200):
        layout = make_layout(seed, HELD_SIZE, "held2")
        if layout.sha256 in excluded or layout.sha256 in seen:
            continue
        seen.add(layout.sha256)
        out.append(layout)
        if len(out) == HELD2_COUNT:
            break
    return out


def check_disjoint(dev: Sequence[Layout], held: Sequence[Layout]) -> None:
    dev_hashes = {l.sha256 for l in dev}
    held_hashes = {l.sha256 for l in held}
    if dev_hashes & held_hashes:
        raise AssertionError("dev and held-out wall grids overlap")
    if len(dev_hashes) != len(dev) or len(held_hashes) != len(held):
        raise AssertionError("duplicate layout within a split")


def is_open(layout: Layout, r: int, c: int) -> bool:
    return 0 <= r < layout.size and 0 <= c < layout.size and layout.walls[r][c] == "."


def episode_positions(layout: Layout, seed: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Deterministic start and goal from (layout, seed): distinct open cells, BFS distance >= size."""
    rng = random.Random(f"{layout.layout_id}:{seed}")
    open_cells = [(r, c) for r in range(layout.size) for c in range(layout.size) if is_open(layout, r, c)]
    for _ in range(10_000):
        start, goal = rng.sample(open_cells, 2)
        if bfs_distance(layout, start, goal) >= layout.size:
            return start, goal
    raise RuntimeError(f"no valid start/goal for {layout.layout_id}, seed {seed}")


def bfs_distance(layout: Layout, start: tuple[int, int], goal: tuple[int, int]) -> int:
    seen = {start: 0}
    q = deque([start])
    while q:
        cur = q.popleft()
        if cur == goal:
            return seen[cur]
        for dr, dc in DELTAS.values():
            nxt = (cur[0] + dr, cur[1] + dc)
            if is_open(layout, *nxt) and nxt not in seen:
                seen[nxt] = seen[cur] + 1
                q.append(nxt)
    return -1


def oracle_action(layout: Layout, pos: tuple[int, int], goal: tuple[int, int]) -> int | None:
    """First action of a shortest path; None if already at goal or unreachable."""
    if pos == goal:
        return None
    best = None
    best_d = None
    for i, name in enumerate(ACTIONS):
        dr, dc = DELTAS[name]
        nxt = (pos[0] + dr, pos[1] + dc)
        if not is_open(layout, *nxt):
            continue
        d = bfs_distance(layout, nxt, goal)
        if d >= 0 and (best_d is None or d < best_d):
            best, best_d = i, d
    return best


def encode_observation(layout: Layout, pos: tuple[int, int], goal: tuple[int, int],
                       scent_radius: int = SCENT_RADIUS) -> list[float]:
    """11-channel observation. The goal enters only through the clamped sign scent within SCENT_RADIUS."""
    r, c = pos
    walls = [0.0 if is_open(layout, r + dr, c + dc) else 1.0 for dr, dc in NEIGHBOUR_ORDER]
    gr, gc = goal
    if max(abs(gr - r), abs(gc - c)) <= scent_radius:
        dx = float((gc > c) - (gc < c))
        dy = float((gr > r) - (gr < r))
    else:
        dx = 0.0
        dy = 0.0
    return walls + [dx, dy, 1.0]


def time_multiplex(obs: Sequence[float], amplitude: float = 0.05) -> list[float]:
    """100-sample drive for one decision: channel k drives samples [9k, 9k+4) with obs[k]*amplitude,
    then 5 ms guard. The final sample is the 1 ms settle. 11 channels occupy 99 ms."""
    if len(obs) != N_CHANNELS:
        raise ValueError("observation must have 11 channels")
    drive = [0.0] * DECISION_MS
    for k, v in enumerate(obs):
        start = k * SLOT_PERIOD_MS
        for t in range(start, start + SLOT_ACTIVE_MS):
            drive[t] = amplitude * float(v)
    return drive


def step_position(layout: Layout, pos: tuple[int, int], action: int) -> tuple[tuple[int, int], bool]:
    """Returns (new position, collided)."""
    dr, dc = DELTAS[ACTIONS[action]]
    nxt = (pos[0] + dr, pos[1] + dc)
    if is_open(layout, *nxt):
        return nxt, False
    return pos, True
