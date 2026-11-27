# Growth-gate measurement and instrumentation repair V2

Related issues: #9 and #14. Base main: 0bd204a2d6bcea09f0c21e725e0776f5295395fa.

## Changes
- Capture the actual pre-rewrite gate masks inside the substrate, rather than reconstructing them from post-fork state. The optional trace contains carrier, onset, energy, age, refractory state, candidate mask, rank order, actual children and killed slots. The per-node diagnostic exports gate decisions and offspring events; ranking and killed-slot lists are available in memory, not yet persisted as a separate lifecycle ledger.
- Count parent node-tick events separately from offspring in the carrier ladder. Schema V2 replaces the misleading old forked count with parent_events and offspring. A parent can create several offspring.
- Distinguish input-current projection from state projection. Both measure fitted carrier energy relative to residual, not physical stimulus SNR. Existing modes and historical default threshold 3.0 are preserved for reproducibility; new protocols can set growth_snr_threshold explicitly.
- New diagnostics default to phase-continuous drive, with abrupt retained as an explicit comparator. Exclusive output creation and versioned names protect historical data. No historical results changed.

## Verification performed locally
Python 3.13.5, PyTorch 2.10.0+cpu. Four new focused tests passed: exact pre-rewrite decisions and three offspring from one parent; instrumentation state/RNG parity with a forced fork; strict configurable threshold; input versus state projection. Three existing fork diagnostic tests also passed, including natural developmental state neutrality. A short CLI smoke with projection_input, 2 pre + 2 post ticks, ran with 84 node-tick observations and zero forks; it is not a growth performance experiment.

## Synthetic calibration screen (local, exploratory)
The 54 Hz carrier, dt 1 ms, 256 observations per condition per split, 100 and 333 ms windows. Development seed 17, evaluation seed 37. Threshold is the empirical 99th percentile of concatenated white and AR(1) colored noise (coefficient 0.9) development scores, separately per window. Adjacent carriers are +/-3 Hz, not training nulls. Random phases and reused noise across signal classes permit paired descriptions, not independent observations across classes.

| Held condition | 100 ms, threshold 0.287294 | 333 ms, threshold 0.056580 |
|---|---:|---:|
| White noise | 0/256 | 0/256 |
| Colored noise | 2/256 | 2/256 |
| Silence | 0/256 | 0/256 |
| Pure target | 256/256 | 256/256 |
| Adjacent -3 Hz | 256/256 | 0/256 |
| Adjacent +3 Hz | 256/256 | 0/256 |
| Target + noise, nominal 0 dB | 256/256 | 256/256 |
| Target + noise, nominal 10 dB | 256/256 | 256/256 |

At the historical numerical threshold 3.0, the 100 ms window accepted 88/256 of the lower adjacent carrier and 0/256 of the upper; it rejected every nominal 0 dB target at either window. This threshold is not transferable between metrics. The longer window result is conditional on stationary synthetic signals and the named noise distribution. It neither establishes general spectral resolution nor calibrates the actual developmental gate; the substrate currently uses 100 ms histories. No threshold or window length was changed globally.

Raw local artifact SHA-256: b6747b47c1b170b0634bec1147979cc96924cc58f6090413be7e396bbbaf34dd. Raw artifact is not committed by this PR. Reproduce with the command below.

## Execution
    python tests/test_growth_gate_v2.py
    python tests/test_fork_gate_diagnostics.py
    python experiments/spectral_calibration_v1.py --output experiments/results/spectral_calibration_v1.json
    python experiments/fork_gate_diagnostic.py --conditions broadcast_projection_input_fan --seeds 0 --pre-ticks 2 --post-ticks 2 --output experiments/results/fork_gate_v2_smoke.jsonl

For longer exploratory diagnostics choose fresh paths, explicitly declare threshold and phase policy, and use matched controls. Do not interpret a gate pass or number of forks as useful computational growth.

## Outstanding
Actual substrate-history calibration (including spectral changes at spike-driven synapses), independent exogenous phase references, slot lineage identities, persistence of full ranked/lifecycle traces, common manifest integration, broader regression and corrected historical growth reproductions. The current sensory PLV is internal, not an independent reference. Arnold locking validity and fixed-gain controls remain open. Neither #9 nor #14 is fully resolved. This branch modifies the core substrate at different lines from the telemetry-isolation change in PR #26; reconcile on merge and test the combined result.
