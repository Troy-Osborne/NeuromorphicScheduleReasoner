# Anchor-routed action-pool readout: diagnosis

Status: diagnostic only. No substrate change. Measured on the current `symplectic_rf.py`
(SHA-256 `3ccaa29b…62592`).

## 1. What was run

`experiments/g_action_feasibility.py --routing anchors --snr-modes input legacy
--strategies no_fork single_plus3 single_plus3_inherit fan_3_6_9 fan_3_6_9_inherit --seeds 0 1 2`

30 runs, 0 errors. Output: `experiments/results/g_action_anchor_sweep.jsonl` and
`.summary.json`.

## 2. Results

| SNR mode | Strategy | Forks (per seed) | Pools populated | Probe outcome |
|---|---|---:|---|---|
| input | all five | 0 | 0 of 4 | all `no_action` |
| legacy | no_fork | 0 | 0 of 4 | all `no_action` |
| legacy | single_plus3 (+ inherit) | 21 | 0 of 4 | all `no_action` |
| legacy | fan_3_6_9 (+ inherit) | 45 | 1 of 4 (N, 15 nodes) | all `no_action` |

Pass count: **0 of 30**. Every probe returned `pool_rms = 0.0`, including for the populated N pool.

## 3. Cross-check against the uploaded fork-gate summary

The uploaded `fork_gate_diagnostic.summary.json` (`experiments/results/fork_gate_diagnostic.summary.json`)
covers the anchor-routed legacy fan condition for seeds 0–2. It reports 45 forks per seed and
15 nodes in the N pool, matching the sweep above. Its `source_hashes` for `symplectic_rf.py` match
the current file. Its `fork_gate_diagnostic.py` hash differs from the current file because helper
functions were added after that run. Those additions do not change the instrumented behaviour, but
the hash in the summary refers to the earlier file.

## 4. Mechanism

Under anchor routing the external drive reaches only the three sensory anchors (nodes 0, 1, 2 at
42, 45, 48 Hz). Measured during a 54 Hz probe:

- Anchor membrane state is large (RMS ≈ 3.95) and the anchors cross threshold about 484 times.
  The anchors are driven.
- The 15 N-pool nodes (54 Hz) have **no direct W edge from any anchor**.
- Their only presynaptic sources are nodes 14, 16 and 18 (42, 42 and 48 Hz), shared by all 15
  pool nodes, with coupling gain G ≈ 0.231 and **negative** W (−0.057 to −0.080, inhibitory).
- Nodes 14, 16 and 18 emit **zero** spikes during the 54 Hz probe.

`_fork_node` copies the parent's W and G rows and columns to the child unchanged (`W[tgt,:]=W[src,:]`,
`W[:,tgt]=W[:,src]`) and shifts only the carrier. The child's inputs are therefore the parent's inputs, with no
selection for the child's own carrier. The parent of the 54 Hz pool nodes was not traced in this run; the claim
is limited to the copy rule and the measured upstream set.

So the pool's input is a set of inhibitory connections from upstream nodes that do not respond to the probe
carrier. Their output is exactly zero, which the decoder reports as `no_action`.

## 5. What this does and does not establish

- It establishes that, in this topology, the probe readout for the N pool is structurally silent
  under anchor routing. The pool node count of 15 is not evidence of a working action channel.
- It does not show that a 54 Hz action pool is infeasible in general. A different topology, or a
  probe that also drives the pool's presynaptic set, could respond.
- The readout gate treats a silent pool the same as a missing pool. The two should be reported
  separately: "pool absent" and "pool present but unreachable by the probe" have different causes.

## 6. Other observations from the uploaded summary

These are observations, not conclusions. Each needs a targeted check before it guides a design decision.

1. **Legacy SNR is saturated.** Mean SNR is 86–92 across conditions, against a cap of 100, so the
   SNR conjunct passes almost always and does not constrain forks.
2. **Input SNR never passes at onset.** In `broadcast_input_fan`, 2415 node-ticks fail at onset and
   630 pass onset but fail SNR. None pass both. Onset-confirmed nodes appear to have input SNR ≤ 3.
   If that holds, the two gates are in tension: onset favours error transients, while input SNR
   favours coherent tones. Verify with `experiments/fork_gate_diagnostic.py`.
3. **ONSET_OR_SHAPE dominates every condition.** It accounts for 75–90% of first failures
   (e.g. 11,818 of 13,397 node-ticks in `broadcast_legacy_fan` seed 0).
4. **Inherited-baseline runs are slot-limited.** In `*_inherit` conditions `NO_FREE_NODE_SLOT`
   reaches 3,361–6,805 per run, against 232 forks. Candidates pass the gates but cannot be placed
   because the 256-node cap is full. The binding constraint there is the node budget, not the gates.
5. **Anchor seeds are not independent.** Gate counts are identical across seeds 0–2 for anchor
   routing, although initial wiring differs (verified). The discrete outcome appears to be set by
   the deterministic drive, so three anchor seeds count as roughly one result.

## 7. Implications for the next step

The G-action gate in its current form cannot distinguish "the substrate cannot form an action
channel" from "this probe cannot reach the channel". Before any further maze work, one of the
following is needed:

- a probe that drives the pool's presynaptic set as well as the anchors, documented as a protocol
  change with a new version identifier;
- a fork rule that gives children inputs tuned to their own carrier (a substrate change, with its
  own gate); or
- acceptance that frequency-coded action pools are not viable under anchor routing, with the maze
  using the spatial decoder specified separately (ADR-0001, not in this upload).

Changing the probe after seeing these results is a protocol change and must be recorded as one.
