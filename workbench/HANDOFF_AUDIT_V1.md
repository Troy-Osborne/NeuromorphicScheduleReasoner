# Numeric campaign handoff audit V1

Refs #16 and #17. Read-only standard-library verifier for historical
nsr.campaign_handoff/1 numeric exports from the evaluator at Git blob
a73275907d01540bb38096b7caffd4eb93ffa2b3, SHA-256
18caa1dcadbae20bbcfe1b82fb272dc9130501161b7fcbc2325b5bf9bb2d1292.
Verified that the main-branch evaluator at 684de25 has this exact SHA-256.
No dependency on or modification to that evaluator.

    python -m unittest workbench.test_handoff_verify -v
    python -m workbench.handoff_verify path/to/handoff.json --output audit.json

Use a fresh output file. Recompute each case's input vectors, arithmetic using
signed basis products, exact rational inverse formula, two-world frame and
partial modal verdict. Check plan digest, shuffle order, budget, completion,
selector membership, unique result IDs, monotonically increasing selector
case IDs and aggregate counts. Retain pending cases and count duplicate
(kind,case) IDs across different selectors within a file separately.
Only numeric selectors and the stated source pin are supported.
No validation of text/bit/graph handoffs, native batches or physical claims.
Python shuffle compatibility is required. A case number is not an execution
attestation, nor is the declared source pin proof of execution on the device.
Different histories can assign different cases to the same plan digest.
The inverse formula denotes conjugate divided by squared norm, not a claim
of cancellation or associative division in sedenions. For unary operations
swapping the two inputs changes the selected operand, not commutativity.

## Owner-supplied partial snapshots, independently recalculated locally

Raw exports remain with the owner; no raw local database or user files are
committed. Artifact SHA-256:
- mixed: d9deeda7d9e0f1a01032d747facb9a513c3345652f73ba36bf0ae9948f6cab7c
- multiplication: 1945a4bc6f0634fe4c7827496303d294f8f5c6ef41556b9d65f0d24de0474b23

Mixed campaign: 17/380 completed, 9 true, 8 false, 363 pending; 16 distinct
(task,case) IDs. Sedenion add case 0 occurs via both a broad and narrow selector.
Multiplication campaign: 519/1000 complete, 392 true, 127 false, 481 pending.
All 519 IDs distinct within the campaign, 121 cases have a zero operand.

| Algebra | Unchanged | Changed | Zero operand |
|---|---:|---:|---:|
| real | 104 | 0 | 26 |
| complex | 103 | 0 | 26 |
| quaternion | 66 | 38 | 17 |
| octonion | 59 | 45 | 26 |
| sedenion | 60 | 44 | 26 |

All 536 completed records passed independent exact recalculation; the two
campaigns jointly contain 535 distinct (task,case) IDs. All observed diamonds
are true because the defined reference world is reflexively equal to itself.
Neither unchanged counts nor a true box over two worlds prove a universal
law. Counterexamples refute the corresponding universal swap-invariance claim
for multiplication. No statistical independence, physical execution or
new scientific claims about the substrate. Five new regression tests pass,
including ten adversarial corruption cases. Full combined suite not rerun.

Next: freeze explicit case assignments at campaign submission; distinguish
commutativity from unary operand dependence, and add three-input associativity,
distributivity and zero-divisor investigations. Represent finite support,
counterexamples and theorem-backed claims separately. Keep #16/#17 open.
