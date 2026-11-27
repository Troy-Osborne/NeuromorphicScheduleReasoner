# Matched tempo V3 — repaired substrate-selection protocol

Related issues: #11 (realised SNR), #12 (matched controls). Independent of the Phase 1 evidence-validation work in PR #26.

## What was wrong

The old control drove all 256 slots even though just 21 live CON nodes process the stimulus in the native reservoir. It included 235 inappropriate features per frequency and used a complex-exponential recurrence instead of the engine's split integration. The resulting performance ordering is not a valid controlled comparison. Trained tanh and linear specialists also started from different random tensors. The historical result files and old scripts remain unchanged.

## New fixed-reservoir experiment

Run all arms on the same signal tensor, split, carrier/damping parameters and active node set. All three reservoir arms use 21 live CON nodes (84 quadrature features) in the default reservoir, the same drive amplitude, and the same training-only ridge selection policy with an intercept. Native and uncoupled-spiking arms invoke the actual engine from fresh zero-transient copies of the same reservoir. No dopamine, metabolism, training of the reservoir, growth, or rewrites.

* linear: uncoupled, no spike resets, clamps or police action, exact split integration; verifies numerical agreement with the actual engine when those mechanisms are disabled. With w = omega (rad/sample), p = b*dt, a = 1+p, y' = y + (p*y + w*x + I), x' = x + (p*x - w*y'). Homogeneous matrix on (x,y) is [[a-w^2,-w*a],[w,a]]. Record discrete poles and reject unstable uncoupled recurrences.
* uncoupled_spiking: remove W/G/eligibility; retain native spike reset, clamp and policing.
* native: retain native coupling and dynamic eligibility gain, reset, clamp and policing.

Native versus uncoupled is a joint intervention on coupling and its downstream effects, including policing; linear versus uncoupled tests the combined nonlinear mechanisms, not an isolated spike-reset effect. These are controlled arms in one fixed task, not claims about all substrates. The native reservoir's original carrier assignments remain unchanged. Record spike counts and near-clamp node-ticks per trial.

The raw Fourier and finite-window least-squares projection classifiers are classical controls using the known candidate class frequencies, not the true trial label. Report both direct scores and fitted ridge readouts. Projection handles non-orthogonal sine/cosine basis vectors at finite windows. It is not guaranteed optimal for every signal/noise model.

## Trained comparison

Preserve the existing specialist architecture. Clone one set of initial tensors for both tanh and identity recurrent forcing, with separate optimizers and no cross-specialist gradients. Use the same training-only validation split and learning-rate grid, choose each model's best rate on validation only, refit from the same initial tensors, and evaluate on untouched test data. Non-finite losses, gradients or logits stop the run rather than silently dropping an arm. Record a one-step Jacobian spectral radius at zero state/input (which need not be an equilibrium); this is a diagnostic, not a nonlinear global stability certificate. Both trained models still have nonlinear log-power readouts, so "linear" here refers to recurrent forcing.

## Signal and evidence scope

Preserve V2 expected-power Gaussian generation and draw order. Record realised per-trial SNR plus aggregate train/test ratios, data and split hashes, labels and predictions, feature dimensions, configuration and source fingerprints. Do not compare with historical nominal SNR as if calibrated. Use actual source fingerprints as the authoritative code identity for ZIP or dirty checkouts; the optional Git revision is just contextual metadata. These local checks do not substitute for the shared prospective manifest/validated ingestion/resume machinery in #16 and #20. Keep both issues #11 and #12 open until full corrected reproduction and review; realised-SNR logging currently covers V3 only.

## Execution

From repository root:

    python tests/test_matched_tempo_v3.py

Cheap CLI smoke (execution only):

    python experiments/matched_tempo_v3.py --mode fixed --seeds 0 --snrs -10 --window-ms 333 --n-train 12 --n-test 6 --output experiments/results/matched_fixed_smoke_v3.json
    python experiments/matched_tempo_v3.py --mode trained --seeds 0 --snrs -10 --window-ms 333 --n-train 12 --n-test 6 --n-osc 4 --epochs 1 --lr-grid .003 --output experiments/results/matched_trained_smoke_v3.json

After review, predeclare the full historical-sized paired comparisons:

    python experiments/matched_tempo_v3.py --mode fixed --seeds 0 1 2 --snrs 0 -10 --window-ms 333 --n-train 200 --n-test 100 --drive-amplitude 0.05 --output experiments/results/matched_fixed_v3.json
    python experiments/matched_tempo_v3.py --mode trained --seeds 0 1 2 --snrs -10 --window-ms 333 --n-train 200 --n-test 100 --n-osc 64 --epochs 150 --lr-grid .003 .01 --output experiments/results/matched_trained_v3.json

Require complete seed/SNR coverage, matching data and split hashes where the protocols overlap, recalculated raw prediction accuracy and paired outcomes. Report all arms, all seeds and uncertainty; do not tune against test outcomes or pool dependent trials as independent replications. For the trained historical gate, compare tanh versus identity on every paired seed and in aggregate; a failure does not prove nonlinear models are universally inferior. Fresh validation seeds and a prespecified effect size would be needed for general superiority claims. Historical results are not superseded until corrected evidence exists.

## Local checks, 28 November 2026

Five focused regression tests passed in Python/PyTorch CPU environment (torch 2.10.0+cpu); dependencies' Git blob hashes matched main 0bd204a2. CLI smoke at 333 ms, seed 0, nominal -10 dB, 12 train / 6 test: matched linear engine max absolute error 0.0, maximum pole radius 0.9905752214, all fixed arms and raw controls 6/6. Paired trained smoke (4 oscillators, one epoch) both 2/6; raw projection 6/6. Both runs used the same data hash and realised train/test SNR -10.126925/-10.164172 dB. These are smoke checks, not a substrate-selection result. Full comparison and combined Prolog/Python suite not executed. No historical artifacts altered.
