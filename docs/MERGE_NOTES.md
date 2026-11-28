# Merge notes: evidence validation, test apparatus, Functional Discovery hardening

## Base

The change set is a patch against the uploaded snapshot
`NeuromorphicScheduleReasoner-main__2_.zip`. Its README says the snapshot is
`main` at `38f8e1d`; the archive comment names `d5a1910`. Confirm which commit
you are rebasing from before applying. The patch touches four existing files,
so conflicts are most likely there if `main` has moved.

## Files changed in existing paths (review these first)

| File | Change | Behavioural effect |
| --- | --- | --- |
| `symplectic_rf.py` | `run_smoke_test` step 5 writes telemetry to a scratch directory instead of the working directory | The smoke test no longer overwrites the tracked `telemetry_facts.pl`. The file's SHA-256 changes, so **new runs will record a different substrate fingerprint from the historical records.** |
| `experiments/g_action_feasibility.py` | Refuses existing outputs before computing; writes `<output>.run.json` sidecar; summary written exclusively | No change to measurements. Runs that would overwrite now fail immediately. |
| `experiments/functional_discovery_v0.py` | Replays every (arm, input) cell instead of one; per-input status (`stable_0`, `stable_1`, `unstable`, `incomplete`); explicit `unstable_rows` and `incomplete_rows`; `verify_artifact` run before writing; sidecar; `artifact_version: 2` | Trials and `stable_rows` are unchanged (checked against a pre-change run: 16 of 16 trials identical). Adds about 15 executions per candidate. |
| `run_all_tests.py` | Adds five test groups; adds `--golden` for the golden gate | Tier 0 covers 19 groups. |

## New files

- **Validation.** `experiments/evidence_validation.py` (validator, summary recomputation, overwrite guard, cross-file environment check), `experiments/validate_evidence.py` (CLI), `experiments/make_retrospective_manifest.py`, and `experiments/manifests/*.retrospective.v1.json` for the four G-action result files.
- **Apparatus.** `experiments/run_environment.py` (environment fingerprint and sidecars), `experiments/golden_gate.py`, `experiments/compare_rerun.py`, `tests/golden/g_action_golden.jsonl` (pinned by hash).
- **Tests.** `tests/test_evidence_validation.py` (32 tests), `tests/test_apparatus.py` (12 tests), `tests/test_functional_discovery_v0.py` (8 tests), and fixtures under `tests/fixtures/`.
- **Documentation.** `docs/experiment_manifest_schema_v1.md`, `docs/reproduction_check_2026-11-27.md`, `docs/test_apparatus_stage2.md`, and this file.
- **Reproduction reruns.** `experiments/results/reproductions_2026-11-27/`. New files in a new directory; no historical artifact was modified.

No historical artifact was changed. `tests/fixtures/historical_artifact_hashes.json` fingerprints 62 existing result files, and a test fails if any of them changes.

## Known caveats the merge should carry forward

1. **The golden gate can only fail for same-environment differences.** The golden records were produced under Python 3.12.3 and torch 2.15.0+cu132. On any other environment, a difference is reported as `environment_divergent` and does not fail the gate. The gate therefore has no failing power off that environment, and this should be stated wherever the gate is cited.
2. **Forking-regime results depend on the environment.** Three legacy-SNR broadcast conditions (`single_plus3_inherit`, `fan_3_6_9`, `fan_3_6_9_inherit`, seed 0) reproduce in one environment and not in another, despite identical recorded source fingerprints. Thread count and run-to-run noise are ruled out. The environment explanation is not yet tested, because no CPU-only torch build was available. Claims resting on those conditions should be scoped to their environment.
3. **The Prolog reader is unchanged.** `functional_discovery.pl` still reads only `stable_rows` and the schema string, and does not call `verify_artifact`. That is Phase 3 work, and it should refuse artifacts that fail verification.
4. **The cross-file environment check warns; it does not fail.** Two runs with the same source fingerprints in different environments produce a warning, which is the intended behaviour, but nothing blocks a merge on it yet.
5. **Manifests do not yet declare the environment.** It is recorded in sidecars and records, but a prospective manifest cannot yet require a particular environment.
6. **The full Functional Discovery sweep has not been run.** It is 7 candidates × 3 seeds × 2 amplitudes. Single small runs took between 8 and 53 seconds on the test machine, so the full sweep takes tens of minutes to an hour. It should run as a recorded campaign.
7. **The README's issue table for #20 is out of date** with respect to this work.
8. **One run is missing a summary.** `g_action_feasibility.jsonl` (10 records) has no `.summary.json`; the validator reports this as an error rather than inventing one.

## Verification performed

- Tier 0 (`python run_all_tests.py --require-prolog`): all 19 groups pass, in about 75 seconds.
- Tier 1 (`--golden`): two conditions reproduce and one is reported as environment-sensitive, in about 35 seconds; the gate passes.
- Mutation checks: each validator, gate and Functional Discovery check was broken on purpose and caught by a test. Two early test weaknesses were found this way and fixed.
- The patch was re-applied to a fresh extraction of the snapshot and matched the working tree exactly.

Environment used: Python 3.12.3, torch 2.15.0+cu132 (CPU execution), SWI-Prolog 9.0.4.

## Merge checklist

- [ ] Confirm the base commit (see Base above).
- [ ] Apply the patch from the parent directory of the repository: `patch -p1 < NeuromorphicScheduleReasoner_through_fd_v0.patch`.
- [ ] Run `python run_all_tests.py --require-prolog`; expect 19 groups OK.
- [ ] Run `python run_all_tests.py --require-prolog --golden` in the recorded environment; expect the golden gate to pass.
- [ ] Review the `symplectic_rf.py` change. Confirm that the new fingerprint is expected.
- [ ] Confirm that no file under `experiments/results/` (other than `reproductions_2026-11-27/`) has changed.
- [ ] Decide whether the Prolog reader should refuse unverified artifacts before this is merged, or in the next stage.
