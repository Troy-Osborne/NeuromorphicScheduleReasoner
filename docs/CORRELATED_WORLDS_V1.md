# Correlated possible worlds V1

## Why now

The passive fleet already studies partial Boolean composites, but the existing
row-wise bound loses shared correlations above four unknown entries in its
adaptive campaign. Even exact marginal bounds do not answer whether **one**
completion can meet every target simultaneously. Example: one unknown shared
bit x, output x XOR a, goal zero on a=0 and a=1. Both goals are individually
possible; their conjunction is impossible. Another example: x XOR x is always
zero even if the entire 16-row table producing x is unknown.

This experiment adds a reduced ordered binary decision diagram (ROBDD) over
shared specialist revision/table-row variables. It is a static finite model of
possible worlds, not an implementation of temporal Kripke accessibility.

- Guaranteed: every completion meets the joint target.
- Impossible: no completion meets it.
- Contingent: both satisfying and violating completions exist; both are replayed.
- Unknown: resource limits prevent a definite answer; relaxed fallback is sound.

Witnesses fill all unknown entries and are replayed through the existing exact
interpreter. Only exact support variables are ranked for the next probe; no
probability or expected gain is claimed. Ranking prefers observations that
could decide the joint goal. Zero decisive branches may still require multiple
probes. Limits: 32 existing graph instances, 128 active unknown entries, 12,000
BDD nodes, 120,000 operations, 32 ranked probes. Unused branches are eliminated.
Worst-case exponential growth remains; resource exhaustion is not impossibility.
The static contract's four external inputs and physical obligations are unchanged.

## Run from the repository root

    python -m unittest modal.test_correlated_worlds -v
    python -m research.correlated_worlds_campaign ../worlds-smoke --smoke
    python -m research.correlated_worlds_campaign ../worlds-01
    python -m modal.correlated_worlds partial-request.json worlds-result.json --rows 0 8

Fresh folders retain manifests, individual cases and summaries. The 36-case
development comparison uses identical fixtures for existing row bounds and
correlated evaluation; report decisiveness, fallback rates and CPU cost. The
oracle is consulted after selection/evaluation for a soundness check, not for
ranking. The exhaustive tests check small graphs against independently enumerated
completions. Witnesses demonstrate possibilities in the declared model; they
are not measured neural evidence. The campaign does not modify the existing
fleet policy, historic verifier or evidence promotion rules. No automatic
deployment or new dependencies. Next, use measured contextual contracts and
independently replayed receipts to qualify bounded real probes, then compare
multi-step probe policies before fleet adoption.
