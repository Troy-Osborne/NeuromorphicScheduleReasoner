# Exact shadow continuation V1 (issue #10)

The existing `independent_probe` is deliberately a cold fast-loop reset, not an
exact continuation. Keep old protocols pinned. `ShadowSnapshot` instead clones
the entire supported instance dictionary, including gains, eligibility, delay
rings, histories, counters, topology, configuration, and nested telemetry.
It captures Python random, NumPy legacy RNG, and Torch CPU default RNG, restores
those on branch entry, and restores the caller's RNG on exit even on exception.
No constructor is rerun. The actual initial, post-intervention and final state
and RNG fingerprints are returned with measurements. A stochastic intervention
can consume RNG; do not assume common random numbers after that intervention.

Scope: trusted synchronous single-thread CPU execution in one process and same
software environment. No global backend changes, external generators, GPU,
checkpoint serialization, attached functions, arbitrary classes or untrusted
code. Dense CPU tensor values, layout, storage extent and alias relationships
are recorded; bytes outside logical views are not included. NumPy arrays must
own contiguous storage. Unsupported objects fail closed. Hashes are identity
checks within this protocol, not cryptographic attestation of execution.

Run `python research/test_shadow_state.py`. Seven focused tests exercise actual
RF continuations, forced stochastic fork, delayed state and reordered arms,
mutation, caller RNG restoration, alias fingerprint and failure handling.
Locally passed on PyTorch 2.10.0+cpu. No root/experiments source changed. Existing
protocols still require deliberate versioned migration, and independent GPU or
multi-process execution is not claimed. #10 remains open until claim-grade
experiments adopt the checkpoint and demonstrate matched provenance.
