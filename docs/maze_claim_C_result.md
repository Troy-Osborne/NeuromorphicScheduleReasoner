# Protocol C claim run on held2: result, and why the substrate arms are invalid

Status: run complete (2,400 episodes). Substrate arms INVALID as a test of the substrate. Verdict: undecided for every
substrate arm. The held2 split is now consumed. Any rerun needs a new split.

## 1. Results (held2, 12 layouts, seeds 0-19)

| Arm | Success | Collisions per episode | Notes |
|---|---:|---:|---|
| C1-C5 (substrate) | 0.000 each | 38.92 each | identical action sequences in all 240 episodes; always N |
| linear_matched_centroid | 0.033 | 0.00 | |
| linear_matched_bfs | 0.021 | 1.10 | |
| linear_matched_filter | 0.021 | 0.60 | |
| random | 0.004 | 20.40 | |
| oracle_bfs | 1.000 | 0.00 | |

Precondition (each linear control clears random by 10 points, layout-bootstrap interval above zero): NOT MET. Margins
are +2.9, +1.7 and +1.7 points. Verdict for all substrate arms: undecided(controls_below_margin).

## 2. Why the substrate arms are invalid

Two defects, both on the substrate side:

1. **The decision is constant under anchor routing.** Over 120 random observations, the decoder returned N every time.
   Under anchor routing the stimulus reaches only the three sensory anchors, which sit at (0,0), (1,0) and (2,0), all on
   one row. The centroid decoder projects activity onto N/E/S/W, and that projection points north whatever the input.
2. **Growth never triggers in the maze.** Every growth arm (C3-C5) records zero forks in every episode, so C3-C5 are
   behaviourally identical to the static arms. At the maze's drive level, the onset gate does not fire.

Under broadcast routing, the same substrate with the same decoder produced decisions that depend on the observation:
N 60, E 51, S 5, W 4 across the same 120 observations. Routing, not the oscillator dynamics, is the cause of the
constant policy.

## 3. What this does and does not establish

- Does not establish that the substrate cannot navigate. The arms never got to test it: anchor routing removes the
  observation from the decision, and growth is off.
- Does establish that the maze interface as frozen in protocol C (anchor routing, centroid decoder, drive 0.05) cannot
  produce a substrate result. Any protocol built on it inherits the constant policy.
- Does establish that the linear controls clear random by less than the approved margin on held2. This is the second
  reason the substrate verdicts are undecided, and it holds even if defect 1 were fixed.
- The earlier boundary review listed anchor-only routing as a self-imposed constraint (boundaries_and_alternatives.md,
  item 2). This run is evidence that it defeats the maze.

## 4. Options (none runs without your approval)

1. **Protocol D: broadcast routing for maze substrate arms.** The substrate then gets the observation as an input to all
   nodes. Calibrate on dev first: decisions must depend on the observation, and growth must fire at the maze drive
   level or be reported as untestable. Needs a new held-out split (held3).
2. **Keep anchor routing, change the decoder.** Three anchors cannot separate four directions by their own responses, so
   this needs a readout over the whole colony, which is the linear node readout (trained, supervised). Also needs held3.
3. **Pause the substrate maze arms.** Report the linear controls and the memory analysis as the maze result, and treat
   the substrate maze as blocked on routing.

Recommendation: option 1, calibrated on dev, because it keeps the unsupervised decoder and changes only the one
boundary the evidence points at. Its first gate is simple: on dev, the decision must vary across observations and use at
least three of the four moves, and growth must either fire or be explicitly marked untestable.
