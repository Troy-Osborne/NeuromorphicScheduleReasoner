# Maze memory interface: cost of history, and what the substrate can supply

Status: interface tests pass. Calibration only; held-out not read. No claim run.

## 1. What the substrate already carries

The benchmark builds the substrate once per episode, and oscillator state persists across decisions. The substrate
arms are therefore not memoryless. The earlier "memoryless" statement applied to the linear controls only.

Measured (`tests/test_maze_memory_interface.py`): the influence of a distinct observation on the state, after N
further decisions, relative to after one decision:

| Decisions later | Relative influence |
|---:|---:|
| 1 | 1.000 |
| 2 | 0.276 |
| 3 | 0.165 |
| 4 | 0.073 |
| 6 | 0.010 |

Average per-decision retention ≈ 0.40. The formula estimate (0.63 from the damping rate) was wrong and is not used.

## 2. What the linear policies need from memory

Linear ridge policies, trained on the four dev layouts, tested on 16 calibration layouts (9x9, held-out not read):

| Input | Memory per decision | Success | Random | Margin |
|---|---|---:|---:|---:|
| Memoryless | none | 0.035 | 0.010 | +0.025 |
| Exponential filter, α = 0.40 (matches substrate) | 0.40 | 0.037 | 0.010 | +0.027 |
| Exponential filter, α = 0.70 | 0.70 | 0.076 | 0.010 | +0.066 |
| Exponential filter, α = 0.90 | 0.90 | 0.221 | 0.010 | +0.211 |
| Window of 4 observations | exact, 4 decisions | 0.348 | 0.010 | +0.338 |
| Window of 8 observations | exact, 8 decisions | 0.374 | 0.010 | +0.364 |

Reading: the window policies work because they keep the distinct recent observations separate. An exponential filter
blends them, and a linear readout cannot recover them. The substrate's natural retention (0.40) is the same as the
matched filter control, and it gives no gain over memoryless.

## 3. Cost of giving the substrate the four-observation window

- **Time budget.** Eleven channels per observation already take about 50 ms of each 100 ms decision. Four observations
  of 11 channels each need 44 channel slots. At the current 4 ms per channel that does not fit in the window, and at
  1 ms per channel it leaves no guard time. Time-multiplexing cannot carry the window at the current rate.
- **Memory horizon.** The substrate's retention is 0.40 per decision. The filter results show that a horizon of about
  ten decisions (retention 0.90) is needed to approach the window policy. Reaching it by lowering the damping makes
  oscillator state interfere with the next decision, which would hurt the selectivity schema.
- **Linear readout.** Cheap in input size (44 or 88 features), so the cost is the substrate's time and interference,
  not the readout.

## 4. Options

A. **Explicit history channels with a longer window.** Lengthen the decision to fit 44 channel slots, or reduce the
   channel count per observation. Costs decision speed and changes the protocol. Testable quickly.

B. **Tune substrate damping for longer retention (about 0.9).** Costs selectivity and interference; needs its own
   gate on the selectivity schema and the linear controls.

C. **Keep the substrate memoryless in effect and report it as such.** Compare it against the memoryless linear control
   only, and state that the window policy is a separate, unmet arm. Simplest, and honest about the gap.

D. **Nonlinear readout over the substrate's state.** Could exploit the oscillator state without more channels, but it
   leaves the linear class and needs its own controls.

## 5. Recommendation

Option C now, with option A tested as a separate, versioned change. The substrate arm should be compared to the
memoryless linear control and to the matched filter control, which share its memory. Claiming that the substrate beats
the window policy would require option A or B first, and that is a substrate change with its own gate.

## 6. Limits

- Calibration uses dev-trained linear policies on 9x9 generated layouts (16 layouts, 50 episodes each).
- The filter result is for linear readouts only. A nonlinear readout over the substrate state (option D) is untested.
- Retention was measured on one decision schedule and one substrate configuration.
