# Maze protocol v3 candidate: bounded observation history

Status: candidate, calibration only. Held-out has not been read for this candidate. The claim run is not started.

## 1. What we can clear by (calibration, no held-out)

Train: all four dev layouts (7x7). Test: 16 calibration layouts (9x9) from seeds 300 to 419. Seeds are disjoint from
dev (100-103) and held-out (200-207), and each wall hash is checked against both. 50 episodes per layout. Random
runs on the same episodes. Interval: bootstrap over layouts.

| Policy (linear ridge, radius 3) | Success | Random | Margin | Layout-bootstrap 95% |
|---|---:|---:|---:|---:|
| Memoryless (k=1) | 0.035 | 0.010 | +0.025 | [+0.015, +0.036] |
| History k=4 | 0.348 | 0.010 | +0.338 | [+0.246, +0.432] |
| History k=8 | 0.374 | 0.010 | +0.364 | [+0.281, +0.444] |

Source: `experiments/results/maze_size_shift_calib16.jsonl`, `experiments/maze_size_shift_calibration.py`.

Reading:
- A memoryless linear policy cannot clear the approved 10-point margin on size-shifted layouts.
- A linear policy with four observations of history clears it by about 34 points, with the interval well above 10.
- The memoryless figure (3.5%) matches the held-out figure for the same policy class (3.7%), which suggests the
  calibration layouts represent the held-out distribution for that class.

## 2. What this does not establish

- Nothing about the substrate. These are linear policies. The substrate arms are the claim, and they must receive
  the same history input (or carry their own state across decisions) to be compared fairly.
- Held-out performance. The held-out layouts are untouched, so the k=4 result is a prediction, not a measurement.
- Generality beyond 9x9 generated mazes with radius 3.

## 3. Requirements before the held-out claim run

1. Freeze the v3 definition: history k = 4, radius 3, ridge lambda 1, trained on all four dev layouts. Record it in
   `docs/gate_log.jsonl` before running anything.
2. Give the substrate arms the same bounded history. Check whether the benchmark resets substrate state at each
   decision; if it does, history must enter as input channels, which needs a leakage test.
3. Run the held-out split once for all arms with the frozen definition, using the 8 held-out layouts and seeds.
4. Claim rule: the substrate must beat the linear history control, on paired episodes, with layout-level bootstrap
   intervals above zero. The linear history control must clear random by 10 points with its interval above zero.

## 4. Caution on the explorer

The memory explorer (`docs/maze_calibration.md`) reached 29.5% on dev at budget 40 with radius 3 and no fitting. Its
rule uses visit counts, which the linear history policy does not have. A future control of that kind would sit outside
the linear class and must be reported separately.
