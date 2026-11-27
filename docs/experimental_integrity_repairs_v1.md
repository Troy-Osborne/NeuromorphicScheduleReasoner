# Experimental integrity repairs — first pass

Addresses parts of #8, #9, #10, #11 and #18. Related #12 controls have corrected input generation but remain unmatched; #20 is on a separate branch. No historical results changed. No claims are promoted; leave issues open pending execution and review.

- Frequency probes use seconds directly (schema v2). G-action and tempo use independent deep-copied probe baselines. W and topology remain fixed, G and eligibility evolve inside each trial. Baseline G/eligibility are retained consistently and transient probe fields cleared. This is deterministic fast-loop isolation, not general RNG-aware checkpointing.
- New projection metric uses centred least-squares projection and residual energy. Legacy remains available for historical reproduction; core default unchanged for compatibility. G-action CLI defaults to projection/input. Threshold >3 is NOT calibrated for projection; do not infer useful growth or promote contracts from it yet.
- Tempo generator uses finite-window tone power for expected Gaussian noise variance. Realised SNR varies. The importing harnesses record new signal/protocol versions; old/new results must not be pooled. Majority class now selected from training labels. Linear matching and initialisation remain open.
- Ground subnetwork records with proper lists and valid IDs/versions; check actual internal endpoints and sorted-set overlap, reject duplicate component IDs and ungrounded links. Structural validation is not behavioural non-interference or assume-guarantee proof.
- Touched runners use exclusive-create output; choose fresh output paths.
- Run locally: python tests/test_experimental_integrity.py ; swipl -q -g run_tests -t halt test_subnetwork_contracts.pl ; python run_all_tests.py --require-prolog. Tests written, not yet executed by the author.
- Remaining: matched controls, gate instrumentation, calibrated thresholds, provenance/manifests, stochastic twins, functional-discovery PR #6, induction and behavioural composition.
