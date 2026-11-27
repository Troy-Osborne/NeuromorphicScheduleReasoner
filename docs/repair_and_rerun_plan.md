# Repair and reproduction queue — 28 November 2026

Baseline: main d5a1910fb4e3f01bf8c51e5e72503a3f3624f227. PR #21 corrected timing, independent deterministic probes, expected Gaussian noise power and structural boundary checks; the owner reported 12/12 original suite groups passing. PRs #6 and #22 added experimental prototypes; the owner reported 7/7 exact reference and 8/8 symbolic tests, plus the two physical smoke artifacts. No new run is asserted here. Current plan and proposed repairs must pass review before claim-grade experiments.

## 0. Repair gate before spending compute

This branch adds all four omitted test suites (maze observation interface, conditional reference, functional discovery Prolog, microcircuit reasoner). Frequency-shift V3 excludes equidistant carrier pools, abstains on tied/silent scores (counted wrong), records per-probe phase, uses phase-continuous growth drive and source hashes. V3 intentionally differs from V2; no historical file changed. Functional Discovery now replays all four rows in reverse order for its first seed/amplitude and uses exclusive-create output; raw-trial evidence validation still open (#20). Run focused tests and full suite before accepting these changes.

    python test_frequency_shift_task.py
    python tests/test_experimental_integrity.py
    python run_all_tests.py --require-prolog

Next repair order (separate PRs; don't close broad issues prematurely):

| Work | Issue | Acceptance |
| --- | --- | --- |
| Complete experimental manifest and evidence validator | #16 #20 #10 | Unique full Cartesian manifest; reject missing/duplicate/mixed results; actual source/config/state/RNG identity; recompute raw trial outcomes; exclusive-create outputs and validated resume. |
| Correct spectral thresholds and instrument growth | #9 #14 | Pre-rewrite decision snapshots; actual parent vs child counts; calibrated metric on tone/noise/silence and phase/shift controls; no oracle routing. |
| Repair matched linear and trained control | #12 #11 | Same live nodes, discrete integrator/input, data splits, feature regularisation and initialisation; expected and realised SNR; corrected benchmark with classical reference. |
| Separate blind and oracle routing | #13 | Same route for identical observation regardless of label; explicit diagnostic arms; missing pool/abstention recorded. |
| Evidence-backed symbolic import and promotion | #17 #18 #20 | Actual measured twins, typed motif canonicalisation, no hard-coded behavioural guarantee, scoped counterexamples; never promote on summary alone. |
| Fix maze experiment design | #15 #16 | Match metabolism, decode before rewrite, dev-only decoder and manifest validation; fresh untouched held-out layouts. Defer until small composite loop is working. |

## 1. Historical results: what to redo, and when

| Priority | Historical artifact / protocol | Disposition | Prerequisites and reproduction |
| --- | --- | --- | --- |
| R1 | experiments/frequency_shift_results.jsonl (5 partial records) | Invalid classification stimulus; preserve correctly timed growth observations only with caveats | V3 focused tests, manifest validation, freeze settings. Full 10 seeds × 4 conditions × 4 probes = 40 records / 160 probes. A phase-discontinuous comparator may be added separately to isolate changes, not pooled. |
| R2 | experiments/results/tempo_baselines.jsonl (96 records), tempo_readout_only and tempo_readout_fixed/seeded variants | Nominal SNR wrong; reservoir probes not independent; majority baseline used test labels | Correct realised SNR logging, source/config manifests, rerun cheap reference first then matched 333 ms reservoir comparison; don't duplicate every historical window before checking primary contrast. |
| R3 | linear_matched_win333.jsonl; specialist_gate_win333_snr-10(_valselect).jsonl | Not a valid matched comparison; first trained result superseded | #12; matched active masks, update, seeds/tensors and validation-only selection. Reopen substrate choice; do not assume sign of result reverses. |
| R4 | g_action_feasibility.jsonl (10 broadcast), g_action_anchor_sweep.jsonl (30), g_action_2x2.jsonl (48), g_action_factorial3.jsonl (36) | Legacy SNR gate invalid; reset leakage; v2 target-aware route only a mechanism diagnostic | #9 #10 #13 #14 #16. Run small fixed-route/input metric screen; independently calibrate projection before using it for growth. Preserve target-aware result explicitly as oracle. Do not pool overlapping experiments as replications. |
| R5 | carrier_ladder_* and fork_gate_diagnostic summaries | Parent counts conflated with offspring; reconstructed gate state can be post-rewrite | #14 #9. Recount from actual saved events where available before rerun; otherwise rerun matched small subset. Keep phase continuous vs abrupt separate. |
| R6 | Arnold locking diagnostics | Inconclusive; empty valid-phase sets scored zero, adaptive gain confounds fixed-coupling claims | #10 #14 #19. Fixed effective coupling and independent reference, valid sample counts and uncoupled control. Defer unless needed for cascade interface. |
| R7 | maze_claim_C_held2.jsonl, maze_v2_held.jsonl, timing and calibration results | Historical interface failure observed; factorial comparison confounded, incomplete manifests; no general navigation conclusion | #15 #16. No reused held-out layouts for tuning. New dev calibration then fresh held-out. Retain explicit memory observations as scoped results; no wholesale rerun now. |

Keep axonal-delay, onset and wiring mechanism regressions; they passed locally. Do not redo all older experiments merely because they are old. The exact Boolean V0 reference and physical V0 smoke results are valid within their recorded restricted contexts; relay and reinforcement failures are valuable counterexamples, not corrupt measurements.

## 2. Staged run commands (from repository root, new output directory)

The following frequency V3 smoke checks execution only, not the historical protocol (shortened windows); wait for the complete manifest validator before claim-grade use. All other commands below are staged until the prerequisites above are met. Output paths must be fresh.

    python experiments/frequency_shift_task.py --seeds 0 --pre-ticks 2 --post-ticks 2 --probe-ms 100 --output experiments/results/r1_frequency_smoke_v3.jsonl

After R1 gates: full pre/post defaults 35/110 ticks and 1000 ms probe:

    python experiments/frequency_shift_task.py --seeds 0 1 2 3 4 5 6 7 8 9 --output experiments/results/r1_frequency_full_v3.jsonl

After R2/R3 repairs and protocol review, primary comparison settings (CLI checked at baseline; update version/output name if the protocol changes):

    python experiments/tempo_reference_baselines.py --seeds 0 1 2 --trials 400 --output experiments/results/r2_reference_corrected.jsonl
    python experiments/tempo_readout_only.py --seeds 0 1 2 --window-ms 333 --snrs 0 -10 --n-train 200 --n-test 100 --drive-amplitude 0.05 --output experiments/results/r2_reservoir_corrected.jsonl
    python experiments/linear_matched_control.py --seeds 0 1 2 --window-ms 333 --snrs 0 -10 --n-train 200 --n-test 100 --drive-amplitude 0.05 --output experiments/results/r3_linear_corrected.jsonl
    python experiments/trained_specialist_gate.py --seeds 0 1 2 --window-ms 333 --snr -10 --n-train 200 --n-test 100 --output experiments/results/r3_specialist_corrected.jsonl

A corrected filename alone does not certify a corrected experiment. Match data generation/split hashes between arms and verify counts before interpreting. Do not run the current linear or trained harness for a corrected comparison until #12 is repaired.

## 3. Preplan new microcircuit work separately

- D0: archive original uploaded V0 smoke files with matching SHA-256; integrate tests and establish evidence ledger with scoped observations, counterexamples, and supersession. Raw uploads not committed in this PR.
- D1: replicate existing identity/OR/AND with independent phase/amplitude per port, bias ablation, unseen histories and predeclared held-out seeds. Keep 6-spike threshold and report continuous margins; avoid tuning against held-out outcomes.
- D2: cascade 1/2/4/8 stages; no software decode/re-encode inside the physical path. Compare direct, passive relay, bounded gain/recurrent candidates and nulls; report output rate, latency and per-stage energy. Select on dev only, then frozen holdout. Success at two stages is first useful result; a failure is retained.
- D3/D4: fork intermediate node with actual rerouted consumer; prune redundant vs essential nodes. Learning starts from imperfect weights, matched settle/measure windows, signed error vs no reward, sign-aware bounds and frozen tests.
- D5: Prolog requests discriminating trials, validates raw evidence, predicts unbuilt composite, constructs and independently tests it; retain prediction errors and provisional contracts. No promotion from the V0 summary alone.
- D6: guarded insertion/conditional exception growth and local cellular patterns once physical interfaces support composition.

Use separate development and validation budgets; no cross-specialist gradients. Do not require maze, temporal learning or large-scale optimisation before the first closed functional discovery loop.
