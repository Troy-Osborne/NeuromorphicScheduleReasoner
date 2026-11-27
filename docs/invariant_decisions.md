# Invariant decisions

## Invariant 2 (Zero-Interference Compositionality): approved reading, 27 Nov 2026

Original wording constrained cross-network backpropagation. Approved reading:

> No gradient flows between specialists. Each specialist may be trained locally on its own task, then frozen.
> Composition happens by binding at a rendezvous, never by merging weights.

Approved by the project owner together with the first gate in `docs/substrate_decision.md`, section 3.

## First gate (trained specialist)

On the tempo-class task at -10 dB (100 ms and 333 ms windows reported), a trained damped oscillatory specialist must
beat a trained linear model of identical architecture on paired seeds. Pass criterion: specialist accuracy is at least
the linear model's on every seed, and higher on average. Reported also against the untrained ridge bar (0.970 at
333 ms, from `experiments/linear_matched_control.py`).
