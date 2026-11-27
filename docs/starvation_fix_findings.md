# Growth starvation: fix attempt and findings

Status: negative for growth. One mechanism confirmed and fixed; a second, separate cause identified. Gate not passed.

## 1. Protocol under test

v2g, growth-phase carrier-matched routing (`experiments/carrier_ladder_diagnostic.py --growth-routing carrier_matched`):
during each dev tick the drive goes to the sensory anchors plus every live CON node whose carrier is within
1.49 Hz of the current drive frequency. v1g is the standard routing. Both are recorded in each output.

## 2. Results (anchor routing, legacy SNR, fan strategy, seed 0, drive 45 → 54 → 57 → 60 → 63 Hz)

| Variant | Forks per stage (54/57/60/63) | Forks from non-45 Hz nodes |
|---|---|---:|
| v1g, baseline off (original) | 8, 9, 10, 7 | 0 |
| v1g, inherited baseline | 8, 9, 10, 7 | 0 |
| v2g, baseline off | 8, 9, 10, 7 | 0 |
| v2g, inherited baseline | 8, 9, 10, 7 | 0 |

No variant produces a fork above 45 Hz. The four outputs are not identical in their inputs (the flags are
recorded and differ), but the fork outcomes match.

## 3. What was confirmed

**Cause 1 (starvation) is fixed by v2g.** During the 54 Hz stage, the eight nodes at 54 Hz are matched and driven,
with |x| ≈ 4.7. Before, non-anchor nodes sat at 0.02–0.05. So amplitude is no longer the blocker for matched nodes.

**Cause 2 is not fixed by inherited baselines.** The driven 54 Hz children have onset_n = 75, mu ≈ 0.0042,
var ≈ 1e-7 and z between −0.18 and −0.43. The onset gate (z_on = 3, k = 6) fires only on a rise above baseline.

## 4. Why growth does not climb

The onset rule detects a **rise** in error relative to a baseline. The protocol holds each drive frequency constant.
A node that is correctly tuned to a steady drive has steady error, so it never rises and never passes onset.
The only nodes that rise are those whose error changes at a drive transition, which in this protocol is
the 45 Hz family at each step. So the 45 Hz family is the only lineage that can fork, whatever the routing.

Under v2g there is a second problem. At the 57 Hz stage no node sits at 57 Hz, so the 54 Hz children receive
no drive. Their error falls rather than rises, which the onset gate cannot use.

In short: onset is a mistuning detector. It cannot recruit a node that is already tuned, and it cannot see the
drive move above a population that does not yet exist.

## 5. What this rules out, and what it does not

- Rules out, for this protocol: carrier-matched routing alone, and inherited baselines alone, or both together,
  as a way to climb above 45 Hz.
- Does not rule out: a different fork trigger. Candidates, none tested:
  1. **Population-level surprise.** Trigger a fork when a node's error exceeds the population's error at the
     same carrier band, not its own baseline.
  2. **Top-anchor climb.** Let the highest-carrier sensory anchor (48 Hz) fork upward when the drive sits above
     its carrier. This uses an existing source of error, but changes which nodes may fork.
  3. **Continuous drive sweep.** Make the drive move gradually in frequency so that every carrier sees a
     transition. Tests the idea directly, but it changes the task.

## 6. Recommended next step

Choose one trigger candidate from section 5 and test it as a versioned substrate change, with the ladder
diagnostic as the gate: forks must reach 57 Hz in the standard protocol. Candidate 2 is the cheapest to test,
because it touches only the fork trigger and leaves the routing and the readout unchanged.

## 7. Scope of this result

One seed, one strategy, one routing mode, one drive sequence. The claim is about this protocol and this gate
rule, not about the substrate in general.
