# Alternative paths (kept for backtracking)

Each entry says what the path is, what evidence we have for it, and the condition under which we would take it.
Nothing here is a commitment.

## A. Growth-based oscillator substrate (current, paused for the trained-specialist gate)

- **What:** frequency-pool growth by forking, onset/SNR/PLV gates, metabolism.
- **Evidence:** structure forms (forks at 45 Hz); no carrier above 45 Hz in any configuration; pool readout silent under
  anchor routing; G-action not passed.
- **Return to it if:** a fork trigger that climbs above 45 Hz is found and passes the ladder diagnostic, or the maze
  growth arms (C3–C5) beat the static arms (C1–C2) with the linear controls beaten too.

## B. Fixed oscillator reservoir with a quadrature readout

- **What:** untrained damped oscillators, per-node quadrature power, ridge readout.
- **Evidence:** tempo task at 333 ms: 1.000 at 0 dB, 0.907 at −10 dB; 1000 ms, seed 0, −10 dB: 1.000. A linear
  matched control does as well or better (0.970 at −10 dB).
- **Return to it if:** a task needs only readout over fixed dynamics, and the linear control is beaten on a task where
  dynamics matter.

## C. Trained damped oscillatory specialist (gradient, within a fixed specialist)

- **What:** coRNN-style oscillators trained by gradient descent on their own task, then frozen; composition by binding.
- **Evidence:** first gate failed under fair tuning (0.867 against linear 0.920, per seed). Overfits at 200 trials.
- **Return to it if:** more training data or regularisation is available, or on a sequence task where interactions
  matter. Approved invariant reading (docs/invariant_decisions.md) stays in force for this path.

## D. Resonator networks / vector-symbolic binding

- **What:** composition by binding and factorisation of vector-symbolic codes (the repo already has qfhrr_bind and
  qfhrr_unbind).
- **Evidence:** binding code exists; no benchmark run yet.
- **Return to it if:** composition, not sequence processing, is the bottleneck, or the rendezvous experiments need it.

## E. Hypergraph (higher-order) oscillators

- **What:** group coupling terms for polychronous motifs, as a tandem component to B or C.
- **Evidence:** none in this project. Literature on higher-order Kuramoto models exists (from memory, to verify).
- **Return to it if:** a pairwise-coupled baseline plateaus on a task where group interactions are plausible. Test
  first: does a hyperedge term beat pairwise coupling at matched parameters?

## F. Linear or spatial readout with no oscillators (the simplest fallback)

- **What:** the maze's `linear_matched_centroid` and `linear_matched_bfs` arms, or a plain linear model.
- **Evidence:** matches or beats every oscillator variant measured on the tempo task.
- **Return to it if:** every oscillator path fails its gate. This is the honest default; any other path must beat it.

## G. Classical references

- **What:** Goertzel bank and resonator bank, used as the bar every substrate result is reported against.
- **Evidence:** Goertzel 0.951 at 100 ms, 0 dB; 1.000 at 333 ms.
- **Return to it if:** the application only needs a known-frequency detector. No substrate is needed.

## Backtrack rule

Before abandoning a path, record its gate result in `docs/`. Before reviving a path, check its last gate against the
linear control it was measured against, since the controls have moved as the benchmarks improved.

## A. Explicit history channels (parked; revisit if C hits a wall)

- **What:** feed the substrate a window of k past observations, as extra channels in a longer decision.
- **Evidence:** linear window policies on calibration layouts: k=1 3.5%, k=4 34.8%, k=8 37.4% (margin over random
  about 34 and 36 points). Matched exponential filter at the substrate's measured retention (0.40) gives 3.7%, so
  the substrate's natural memory is not enough.
- **Open question: choice of k.** Measured: 1, 4, 8. Not measured: 2, 3, 6, 16, 40. The gain from 4 to 8 is 2.6
  points with overlapping intervals, so the curve may flatten early. k=256 is not a real option: the episode allows
  40 decisions, so it is the full trajectory, with about 2,800 features and too little dev data per feature.
- **Cost:** 11k channel slots per decision. At the current 4 ms per channel, k=4 needs 176 ms and does not fit a 100 ms
  decision. Any k > 1 needs a timing change, so it is a versioned protocol change, not an in-place edit.
- **Proposed method when we return:** sweep k over {1, 2, 3, 4, 6, 8, 16, 40} on the calibration layouts with the same
  protocol; stop at the smallest k whose gain over the previous k is inside the layout-level interval; then check the
  timing budget for that k before any substrate run.
- **Return to it if:** C is the only working position and the substrate arm needs a fair test against the window
  policy, or if a navigation result is needed that memoryless and matched-filter controls cannot provide.
