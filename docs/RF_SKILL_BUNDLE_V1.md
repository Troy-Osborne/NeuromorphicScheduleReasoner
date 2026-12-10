# Portable RF skills and compiled composition V1

## Why

The previous transfer retained a small recipe but reconstruction required the
original teacher and training directory. This left the storage-to-reuse path
incomplete. A portable, SHA-named JSON bundle now includes the original teacher,
full profile manifest, all eleven candidate receipts and confirmation. Offline
inspection checks all evidence, selection and eligibility using the existing
validators; no Torch dependency for inspection. Source pins are intentionally
strict, so historical artifacts need their original checkout. Do not rewrite
the pinned V1 transfer or compiler files merely to make the reader accept old
evidence. Environment metadata is provenance, not execution attestation.

## Use

After a successful full V1 transfer:

    python -m research.rf_skill_bundle pack nsr-assets/<teacher-sha>.json ../rf-fit-full bundles
    python -m research.rf_skill_bundle inspect bundles/<bundle-sha>.json
    python -m research.rf_skill_bundle reconstruct bundles/<bundle-sha>.json fresh.json

The bundle is sufficient without the original training directory or a teacher
file. Preserve it privately if the training examples are private. Reconstruction
repeats the V1 registered reconstruction panel, not an independent fresh seed
relative to a previous reconstruction. The bundle has no automatic execution
authority or reviewed capability registry admission.

## First acquired specialist in a compiled structure

    python -m compiler.goal_compile compile compiled-or --goal or4 --capacity 2
    python -m research.rf_skill_bundle compose bundles/<bundle-sha>.json compiled-or/<asset-id>.json composed.json
    python -m research.rf_skill_bundle verify-composite bundles/<bundle-sha>.json compiled-or/<asset-id>.json composed.json

This explicitly binds a single acquired specialist to every matching binary
leaf of a verified serial-capacity route. Nonmatching tables and incompatible
capacity fail closed. Each row runs the schedule's execution order twice:
resetting before each stage versus retaining the same three-node state across
stages. Intermediate bits are decoded from measured spike counts and
re-encoded as carrier inputs. No oracle-injected stage results. All sixteen
rows and two replay arms checked, fresh public seed 1950 at amplitude .6;
optional --context 1 runs seed 1951 at amplitude 1.0 in a separate receipt.
Actual RF timings differ from logical compiler ticks. No analog cascade,
measured timing or hardware energy claim. A failure is a counterexample, not
a reason to switch to exact symbolic execution.

This closes one acquired-teacher-to-compiled-composite path. It does not close
heterogeneous physical composition or general native conversion. The
independent receipt verifier checks data consistency and output decoding,
not independent simulation execution. The same three-node specialist is
reconstructed or reused within each row; the simulator is not changing its
own executable code or live research policy. One CPU Torch process; prefer
desktop or a larger VPS. No network or LLM used by the experiment.

## Verified prior baseline

PR 109 merged after all ten workflows passed. Owner-reported VPS replay:
64 generations, seed 0, final adaptive and fixed score 0.4101545344751866
versus initial 0.32589824879227053. No adaptive advantage. Preserve raw
receipts; this is a synthetic policy study, not general self-improvement.
PR 110 merged after nine workflows passed. Workflow 48632284156: OR teacher
endpoint table [0,1,1,1], selected weights [1.5,1.5]; all four arms 8/8
confirmation and 8/8 reconstruction. These are simulated 45 Hz held-carrier
observations under the registered contexts, not physical hardware results.

## Measured composition result — 11 December 2026

[PR #111](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/111) merged after all ten triggered workflows passed. [CI run 48667201732](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48667201732) ran seven unit tests, fit eleven RF candidates to an OR teacher, verified 32/32 confirmation/cut rows and reconstructed 32/32 rows after moving the original fit and teacher directories. The portable bundle SHA was `f59fb06865ad086167ba9d3b3b26486800b24d5abca6c279e94501c1bf3b99ab`. Compiled OR4 returned all sixteen rows correctly in each reset/persistent arm with zero decoded stage errors, seed 1950, amplitude 0.6. Independent receipt verification agreed and tamper tests passed. Only one registered composite context was measured in this CI run; no analog timing or hardware inference follows. The same reconstruction panel is a repeat of the V1 protocol, not additional fresh-to-V1 contexts.

See the [command-line cheatsheet](../CHEATSHEET.md#portable-rf-skills) for operational examples.
