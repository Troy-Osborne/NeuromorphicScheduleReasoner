# Review of the copilot diagnostic upload (27 Nov 2026)

## Verified status

- Full suite (`run_all_tests.py --require-prolog`): all eight suites pass after the fixes below.
- Substrate, meta_inducer.pl and auditor.pl are byte-identical to the previous working copy.
- G-action (`experiments/results/g_action_feasibility.jsonl`): 10 records, all `g_action_pass=false`.
  This matches the README. The gate did not pass in any condition.

## Problems found and fixed

1. **Runner path bug.** `run_all_tests.py` called `test_fork_gate_diagnostics.py` from the repo root,
   but the file is in `tests/`. Fixed the path.
2. **Missing helpers.** `tests/test_fork_gate_diagnostics.py` imports `conjunct_stats` and
   `first_failure_name` from `experiments/fork_gate_diagnostic.py`, and neither existed. Implemented both.
3. **Contradictory test expectation.** The second assertion in `test_first_failure_is_earliest_ordered_gate`
   set `refractory_ok=True` but left `frequency_cap_pass=True`, then expected `FORK_FREQUENCY_CAP`.
   With both earlier gates passing, the earliest failure is `ONSET_OR_SHAPE`. I set
   `frequency_cap_pass=False` for the cap assertion and added an explicit `ONSET_OR_SHAPE` check.
   This changes the test's inputs, not the funnel order.
4. **Stray test artifact.** Running the suite overwrites `telemetry_facts.pl`. Restored the upload's copy.

## Gaps the README overstates

- **Anchor routing has no recorded data.** The README reports a 20-run matrix. The saved JSONL has 10
  records, all `input_routing=broadcast`. The integration guide names anchor routing as the critical
  condition, so the claim that anchor routing produced fewer or no action pools cannot be checked from
  this upload.
- **Referenced documents are missing:** `docs/experimental_status.md`, `docs/capability_ledger.md`,
  `docs/experiment_registry.md`, `docs/long_horizon_architecture.md`, both ADRs, and `results/manifests`
  and `results/summaries`. The README directs readers to the first two for claim classification.
- **Results location.** The README names `results/`, but the output is in `experiments/results/`.
- **Arnold-locking.** The script exists but no output is in the upload, so the README's
  "screening does not provide convincing evidence" has no artifact behind it.
- **`experiments/frequency_shift_results.jsonl`** holds 5 rows, all `no_fork_shift`. It is a partial run.
  The complete 10-seed run I produced earlier gives mean 0.5 in every condition, with 45 Hz probes
  correct 100% of the time and 54 Hz probes 0%.

## Interpretation

- The G-action failure is a substrate result under the one-shift protocol (45 Hz prelude, one 54 Hz
  drive). It does not establish that the frequency interface is infeasible in general.
- Input-SNR produced zero forks under that protocol. My earlier sequential-ramp diagnostic produced forks
  with input SNR. The two protocols differ, so the difference is protocol-dependent and not yet explained.
- Fork gating is a conjunction of onset/shape, SNR, PLV, previous activity, confidence trend, age and energy.
  My earlier partial diagnostic did not finish and its SNR readings are not trustworthy, so I draw no
  conclusion about which conjunct blocks the 48 Hz nodes. Run `experiments/fork_gate_diagnostic.py` to answer that.

## Not done

- No new experiments were run. The 20-run G-action matrix and the Arnold-locking sweep are unverified.
- The anchor-routed G-action condition should be run before any further maze work.
