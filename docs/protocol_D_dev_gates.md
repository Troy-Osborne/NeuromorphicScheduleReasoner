# Protocol D: dev gates (broadcast routing for maze substrate arms)

Status: dev gates run. Gate 1 passed. Gate 2 failed. Held3 NOT run. No claim.

## Decoder patch: none found

Under anchor routing the decision sees only three anchor amplitudes, all on one row of the colony layout. No fixed
rule maps eight wall bits and a scent to four moves from three numbers. A learned readout could, but it needs
supervision and is a different claim, so it is not a patch.

## Gate results (dev, 4 layouts x 5 seeds = 20 episodes, broadcast routing, growth arm with 4 forks per tick)

| Gate | Criterion | Result |
|---|---|---|
| 1. Observation-dependent | at least three of four moves used | PASS: E 530, W 219, N 48, S 3 |
| 2. Growth fires or untestable | forks > 0, or explicitly marked untestable | FAIL: 0 forks; mark growth untestable at drive 0.05 |
| Navigation (context, not a gate) | success on dev | 0 of 20; mean collisions 20.75 |

## Reading

- Broadcast routing removes the constant policy. The decision now varies with the observation.
- The decision still does not navigate. The unsupervised centroid decoder has no mechanism to turn observation into a
  useful move, so the substrate arm would be compared against controls it cannot match on purpose.
- Growth does not fire at the maze drive level, under any routing tested.

## Recommendation

Do not run held3 yet. Two things need to change first, and each needs its own dev gate:

1. The readout. Either a trained whole-colony linear readout (supervised, the linear node readout validated on the
   tempo task), or a patch to the centroid decoder that is shown on dev to navigate. The centroid decoder is the one
   with no evidence of navigation.
2. Growth. Either calibrate the maze drive so onset fires, or report growth arms as untestable for the maze.
