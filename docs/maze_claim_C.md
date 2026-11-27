# Protocol C claim run: frozen specification (not yet run)

Status: frozen for review. The run is one-shot and has not been started. Approval needed before it runs.

## 1. Split

- `held2`: 12 layouts, 9x9, drawn from seeds 500 upward. Excluded by construction: every wall grid that appears in
  dev, held-out (the earlier, consumed split), or the 9x9 calibration pool (seeds 300-419). Disjointness is enforced in
  code and tested.
- Seeds 0-19 per layout: 240 paired episodes per arm.
- The earlier held-out split (`held`) is consumed and is not reused for any claim.

## 2. Arms (configuration checked against code)

- Substrate arms (anchor routing, drive 0.05, decision 100 ms, read last 50 ms, elig_presynaptic = delivered):
  - C1: static, zero delays.
  - C2: static, uniform fixed-random delays.
  - C3: growth (4 forks per tick, legacy SNR), zero delays.
  - C4: growth, fixed-random delays.
  - C5: growth, inherited-and-mutated delays (mutation 2 ms).
- Controls (dev-trained where supervised):
  - linear_matched_bfs: ridge over the current observation, BFS labels.
  - linear_matched_centroid: unsupervised spatial-centroid policy.
  - linear_matched_filter: ridge over the observation filtered with alpha 0.40, matched to measured substrate retention.
  - random, oracle_bfs.

Budget 40 decisions. Scent radius 3. Protocol: the same as the v2 maze protocol except the split and the filter control.

## 3. Claim rule

1. Precondition: each linear control must clear random by at least 10 percentage points, with a layout-level bootstrap
   interval above zero. If not, the verdict for every substrate claim is `undecided(controls_below_margin)`.
2. If the precondition holds: a substrate arm claims a contribution only if its paired difference against
   linear_matched_filter (matched memory) has a layout-level interval above zero, and it also beats the memoryless
   controls on the same terms.
3. A negative difference with an interval above zero is reported as a negative result, not as a failure of the run.

## 4. Pre-registered expectation

Based on the earlier held-out run (memoryless controls: 3.7% and 5.6%, random 0%) and the size-shift calibration
(memoryless 3.5%, filter alpha 0.40: 3.7%): the precondition is expected to FAIL, so the verdict is expected to be
`undecided(controls_below_margin)`. The run is still worth doing, because it gives the substrate's success rates with
intervals on a fresh split, which we do not yet have for C3-C5.

## 5. Cost

About 2.7 s per substrate episode on a dev layout (one CPU). 240 episodes per substrate arm times five arms: roughly
one hour, plus controls (negligible).

## 6. Command (when approved)

    python benchmark_maze.py --split held2 --seeds $(seq 0 19) --arms C1_static_zero C2_static_fixedrandom C3_growth_zero C4_growth_fixedrandom C5_growth_inherit_mutated linear_matched_bfs linear_matched_centroid linear_matched_filter random oracle_bfs --output experiments/results/maze_claim_C_held2.jsonl
