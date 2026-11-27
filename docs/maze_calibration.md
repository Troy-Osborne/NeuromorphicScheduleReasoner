# Maze calibration (protocol v3 candidate): result and decision required

Status: calibration did not meet the approved margin. No setting is frozen. The held-out claim run has not been
started, and must not be started until the decision in section 4 is made.

## 1. Method

`experiments/maze_calibration.py`. Dev layouts only (4 layouts, 7x7). 50 seeds per layout, so 200 episodes per
arm. Settings swept: episode budget 40, 80, 160 and scent radius 3, 6, 18. Claim rule: the centroid control must
exceed random by at least 10 percentage points, with the 95% lower bound of that difference above zero, and the
oracle must succeed at least 90% of the time.

References reported, not used as claim controls:
- random: uniform over the four moves.
- linear_centroid: the unsupervised spatial-centroid policy (memoryless, no training).
- explorer: a memory explorer that uses only the observation and its own visit counts. It is not in the linear
  class, and is reported as evidence of solvability.

## 2. Results (dev, 200 episodes per arm)

| Budget | Radius | Random | Centroid | Explorer | Centroid minus random | Lower 95% | Clears |
|---:|---:|---:|---:|---:|---:|---:|:---:|
| 40 | 3 | 0.030 | 0.110 | 0.295 | +0.080 | +0.031 | no |
| 40 | 6 | 0.030 | 0.095 | 0.090 | +0.065 | +0.018 | no |
| 40 | 18 | 0.030 | 0.095 | 0.090 | +0.065 | +0.018 | no |
| 80 | 3 | 0.185 | 0.110 | 0.295 | −0.075 | −0.144 | no |
| 80 | 6 | 0.185 | 0.095 | 0.090 | −0.090 | −0.157 | no |
| 80 | 18 | 0.185 | 0.095 | 0.090 | −0.090 | −0.157 | no |
| 160 | 3 | 0.385 | 0.110 | 0.295 | −0.275 | −0.355 | no |
| 160 | 6 | 0.385 | 0.095 | 0.090 | −0.290 | −0.369 | no |
| 160 | 18 | 0.385 | 0.095 | 0.090 | −0.290 | −0.369 | no |

Oracle succeeds 100% of the time at every setting.

## 3. What the results show

- **No setting clears the approved margin.** Best case is budget 40, radius 3: +8.0 points, with a lower bound of
  +3.1. The interval excludes zero, but the point estimate is short of 10 points.
- **The maze is solvable.** The memory explorer reaches 29.5% at budget 40, radius 3, which is 26.5 points above
  random. Unsolvable mazes would not give that.
- **Memoryless policies are structurally limited under partial observability.** The observation shows only wall bits
  and a scent within radius 3. A policy that keeps no history can't leave a dead end it has already seen. The
  explorer works because it keeps visit counts, which the linear controls don't have.
- **Random catches up with budget.** At budget 160 random reaches 38.5%, while every memoryless control stays near
  10%. Longer episodes favour the random walk, so the budget is a confound.
- **A wider scent hurts the explorer.** It drops from 29.5% at radius 3 to 9.0% at radii 6 and 18. Following the scent
  greedily into walls loops it. This is an observed property of this simple explorer, not yet explained.

## 4. Decision required

The approved gate cannot be met by memoryless linear controls at any calibrated budget. Three options:

1. **Add a bounded observation history (protocol v3).** Give every arm the last k observations (for example k = 8) as
   extra channels. This keeps the goal hidden outside radius 3, and keeps the explorer's capability in the linear
   class. It would need a leakage test showing that history carries no goal information beyond the scent contract,
   then a fresh calibration on dev. My recommendation: this is the scientifically sound route, because it tests the
   question the maze is for (navigation under partial observability) rather than a policy class that can't answer it.
2. **Relax the margin.** A 5-point margin with a positive lower bound would be met at budget 40, radius 3. This needs
   your approval, and I'd flag it as lowering the bar rather than making the test better.
3. **Pause the maze gate.** Return to the readout route (alternative B in `alternative_paths.md`) and treat the maze
   as blocked until the observation contract changes.

Whatever is chosen, the held-out claim run stays frozen until the choice is recorded in `docs/gate_log.jsonl` (the
Phase 1 gatekeeper will need this record).
