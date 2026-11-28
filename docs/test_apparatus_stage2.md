# Test apparatus for stage 2

Status: implemented for tiers 0 and 1 and the environment attribution layer;
designed but not built for the Functional Discovery and discovery-loop tests.

## Purpose

Stage 1 (D0) made the stored evidence checkable. Stage 2 moves the project
forward: Functional Discovery V0 hardening (#20), the cascaded physical
identity experiment (D2), and the first bounded discovery loop (D5). Each of
these produces results that others will build on. The apparatus has one job
in this stage: make it possible to tell, quickly and reliably, whether a change
has altered behaviour, whether a result is attributable to the code and
environment that produced it, and whether a new claim is backed by evidence.

The reproduction check showed why this matters. Forking-regime results
differed between two environments that shared identical source fingerprints.
Per-file checks could not see it. A divergence that is not classified is either
mistaken for a regression or ignored. The apparatus therefore separates the two.

## Principles

1. **Attribute before computing.** Every run writes a sidecar recording its
   arguments, source fingerprints and environment before any computation begins.
   An interrupted run leaves a trace.
2. **Classify differences by cause.** A difference under the same environment is
   a regression and fails. A difference under a different environment is
   reported as environment-sensitive and does not fail. Neither is silently
   accepted.
3. **Check across files, not only within them.** Consistency between collections
   is a test in its own right.
4. **Pinned fixtures.** Golden records and historical artifacts are fingerprinted.
   A change to either fails a test, so any update is deliberate and visible.
5. **Prove the tests can fail.** Each new test was checked against a deliberately
   broken implementation. A test that passes on broken code is treated as absent.
6. **Never retune a protocol to pass.** A failed acceptance criterion is an
   experimental result (as the README already states).

## Tiers

| Tier | Trigger | Content | Cost (measured) |
| --- | --- | --- | --- |
| 0 | every change | Python unit and adversarial tests; PLUnit suites; compiled-organism smoke; validator and apparatus tests | about 75 s |
| 1 | before merging anything that touches a substrate, writer or validator | golden gate: re-execute three canonical conditions and classify against the golden records | about 35 s |
| 2 | after a substrate or protocol change, or a new environment | full historical reproduction of the stored G-action sets, compared with `compare_rerun.py` | about 6 min |
| 3 | new physical or learning experiments | prospective manifests, sidecars, validated records, then a golden entry only once reproduced in the recorded environment | per experiment |

Run tier 0 with `python run_all_tests.py --require-prolog`. Add tier 1 with
`--golden`. Tier 2 writes new files under `experiments/results/reproductions_<date>/`
and never edits historical ones.

## What is built

| Component | Location | Tests |
| --- | --- | --- |
| Manifest, record and summary validator | `experiments/evidence_validation.py` | `tests/test_evidence_validation.py` (32 tests) |
| Retrospective manifest generator | `experiments/make_retrospective_manifest.py` | refusal on incomplete grids and mixed schema |
| Command-line validator | `experiments/validate_evidence.py` | exercised by the historical audit tests |
| Environment fingerprint and run sidecars | `experiments/run_environment.py`, wired into `g_action_feasibility.py` | `tests/test_apparatus.py` (12 tests) |
| Cross-file environment check | `check_environment_consistency` in `evidence_validation.py` | flags the known anchor/broadcast divergence |
| Golden gate | `experiments/golden_gate.py`, fixture `tests/golden/g_action_golden.jsonl` | classification, fixture pin, planted-regression tests |
| Rerun comparison | `experiments/compare_rerun.py` | used for the 27 Nov reproduction check |

Mutation results recorded during construction: disabling the config-hash,
pass-flag, duplicate, summary, non-finite, or environment checks each caused a
test to fail. Blinding the gate's classifier caused the regression tests to fail.

## Open problems and the apparatus response

**1. Forking results depend on the environment (blocking for legacy-SNR claims).**
Response: the environment check flags it on every run; the gate reports it as
environment-sensitive; the golden set holds the affected condition, labelled by
its recorded environment. Resolution needs a run in a second environment.
Acceptance: either the broadcast legacy fork conditions reproduce in a CPU-only
environment, or the claims that depend on them are scoped to the environment
that produced them. Until then, no claim should rest on those three conditions
alone.

**2. Functional Discovery V0 replays one input and trusts its summaries (#20).**
Status: implemented. Tests were written first and confirmed to fail on the
uploaded code (six behavioural failures, two passing guards); the runner was then
changed until they passed. The physics is unchanged: a small real run reproduced
every trial of the pre-change artifact exactly. Changes:
- every (arm, input) cell is replayed at the first seed and amplitude, not only live 00;
- each cell's status is `stable_0`, `stable_1`, `unstable` or `incomplete`
  (`incomplete` when a cell has fewer trials than declared, never stable);
- unstable inputs are listed explicitly in `unstable_rows`, and incomplete ones in `incomplete_rows`;
- `verify_artifact` recomputes every derived field from the raw trials, and
  the runner refuses to write an artifact that fails verification;
- a run sidecar is written before computation.
`stable_rows` is kept with its meaning and schema string, so the Prolog reader is unaffected.
Tests: `tests/test_functional_discovery_v0.py` (8 tests). Mutations caught: verifier
disabled; incomplete cells treated as stable; replay reduced to one cell.
Remaining: the Prolog reader still trusts `stable_rows` and does not check
`verify_artifact`; that is Phase 3 work.

Designed tests (now implemented):
- Replay coverage: every declared input under every arm is replayed for
  determinism, not only the live 00 case. Currently only `live` with input 00
  is replayed (`replay=execute(w,args.seeds[0],"live",0,0,args.amplitudes[0])`).
- Summary reconstruction: `stable_rows`, `replay_identical` and any per-candidate
  counts are recomputed from the raw trial records and compared, using the same
  approach as the G-action validator.
- Output guard: the runner refuses an existing output before computing
  (already implemented) and the artifact records its sidecar.
- Planted failures: a corrupted replay flag, a summary that disagrees with its
  records, and a missing input under one arm must each be detected.

**3. Prolog must not promote observations into contracts (#17, #18; D5).**
Designed tests: each epistemic state (proposed, unverified, validated
observation, provisionally identified, independently replicated, behaviourally
validated, superseded) has transition tests. Importing a validated artifact
leaves its contents as observations, not contracts. A context-restricted result
cannot be used to derive an unconditional contract. Every derived claim cites
the trial identifiers that support it. These tests run against the Prolog layer
and are the first Prolog-level tests in the apparatus.

**4. The discovery loop needs bounded, testable behaviour (D5).**
Designed tests, using a finite hypothesis grammar with known answers:
- The loop identifies a known Boolean function within its budget.
- A contradictory observation yields a context-restricted hypothesis or an
  explicit uncertainty, never a forced classification.
- Budget exhaustion stops the loop and reports what remains unresolved.
- A request for a discriminating experiment is executed through the validated
  executor, not a parallel path.
- Replay: the same seed and the same evidence produce the same hypothesis set.

**5. Physical composition needs prospective, declared experiments (D2).**
Each cascade experiment is declared as a prospective manifest before execution:
dimensions, fixed configuration, source fingerprints and software environment,
with the environment as a declared field. Its records are validated against that
manifest. A cascade result enters the golden set only after it reproduces in its
recorded environment.

## Next work, in order

1. Write the Functional Discovery tests from section 2 and confirm they fail on
   the current code. Then fix the code until they pass.
2. Add `environment` as a declared field of the manifest schema (version 2 of
   `nsr.experiment_manifest`), so prospective manifests can require it.
3. Run tier 2 once in a second environment, if one can be obtained, to resolve
   open problem 1.
4. Write the Prolog evidence-state tests (section 3) before any Prolog ingestion
   code.
5. Declare the first prospective manifest for the D2 cascade experiment, before
   running it.

## Rules for growing the golden set

A condition is added to `tests/golden/` only when all of the following hold:
its record passes the validator; it reproduces in the environment recorded in
the record, on at least two independent runs; and its claim is stated in the
README. The fixture is then pinned by hash, and changing it requires a deliberate
update with a note here.

## Limits

The apparatus can show that stored evidence is complete, internally consistent,
attributable to declared code and environment, and reproducible where stated.
It cannot show that a substrate computes what a claim says, that a measurement
is physically meaningful, or that a result holds beyond the conditions tested.
Those questions need experiments, and the apparatus exists to make their answers
trustworthy when they arrive.
