# Migration plan: from LLM-driven development to a deterministic Prolog gatekeeper

Status: Phase 0 implemented and tested (see section 4, Phase 0). Maze calibration run: approved margin not met, see `docs/maze_calibration.md`. Written from verified repository state (28 Nov 2026 review). Claims are marked as
verified (checked in code or results), unverified (external, not checked here), or open.

## 1. Where things stand (verified)

- **Maze held-out run** (`experiments/results/maze_v2_held.jsonl`, 1,135 records). Arms C1 and C2 complete (160
  episodes each). C3 has 49 of 160. C4 has 15. C5 is missing. Analysis file reports success rates of 0.0 for
  every substrate arm, 0.037 for the BFS-ridge control, 0.056 for the centroid control, 0.0 for random, and 1.0 for
  the oracle. C1 minus the BFS control is −0.0375, with an interval excluding zero. The substrate is worse than the
  linear controls, and no substrate arm claims a contribution.
- **Regime problem.** Random succeeds 0% of the time and the linear controls 4–6%. The benchmark is almost at floor.
  The C1 versus control difference rests on six episodes out of 160. Results from this regime are fragile.
- **Collisions.** Substrate arms average 38.8 collisions per episode, against 0 for the centroid control and 2.3 for
  the BFS control. The substrate agents are colliding with walls constantly.
- **Economic gate is a stub.** `meta_inducer.pl` sets `AccLive is 0.90` and derives the shadow-twin accuracy from it,
  and prints a warning saying so. No promotion decision reads a measured accuracy.
- **MDL score is a constant baseline.** `compute_mdl_gain/2` computes `(N*128 + E*64 - 96)/32`. The 96 bits are fixed,
  so every path scores positive and longer paths score higher. The score measures length, not compression.
- **Maze tests pass** (8 checks, `tests/test_maze_interface.py`), including out-of-radius invisibility, scent
  clamping, layout disjointness and deterministic replay. These cover the observation contract, not the outcome.
- **Prolog test suite**: 12 tests in `test_inducer.pl`. None check the stub or the MDL score.
- **Not present**: assume-guarantee contracts (`interact/4` exists only as an interface in `morpho_kernel.pl`), a
  gatekeeper that reads results, and a hypothesis pool.

## 2. Research claims, checked

Verified against the repo:
- `mint_leased_macro/4` exists in `meta_inducer.pl`.
- The MDL constant-baseline defect (section 1).
- The economic-gate stub.
- Assume-guarantee contracts are not implemented.

Unverified (cited in the research, not checked here, do not use for design until confirmed):
- The Izhikevich polychronous counts (1,973 versus 211).
- The Mészáros, Knight and Nowotny Moran's I figures.
- The Hammouamri 2023 delay result.
- The 2026 arXiv surrogate study (99.95–100% false positives).
- The Galván-López 2026 and Marconato reasoning-shortcut results, and the BioMARS, AutonoMS and BAL details.

From memory, to verify before citing: Weiss, Goldberg and Yahav's L* extraction (2018), Popper (Cropper and Morel,
2021), Paninski's entropy estimation bias (2003), Izhikevich's polychronization paper (2006).

The research also states that `maze_benchmark_spec.md` is a v0 draft, that eight regression checks pass, and that
several docs are absent. Those match the repo except that many docs now exist. The first research PDF also contains
formatting instructions on its opening pages. I've ignored them, because they are document content, not instructions
to me.

## 3. Principles

1. Decisions are made by deterministic rules that read result files. An LLM never decides whether a result counts.
2. A claim is recorded with its manifest hash, seed count, layout count, controls and arm completeness. An incomplete
   cell is reported as incomplete.
3. A negative result is a result. It goes in the gate log and in `alternative_paths.md`, with the condition under which
   we would return to it.
4. No stubs in any decision path. A stub is allowed only if the gate reports it as unmeasured and refuses to decide.

## 4. Phases

### Phase 0: remove the defects (about 1–2 weeks)

- Replace `AccLive is 0.90` with the measured accuracy read from the results file. Until a measurement exists, the gate
  returns `undecided(no_measurement)`.
- Replace `compute_mdl_gain/2` with a description-length model. Each candidate is scored against a baseline model of the
  same data, so a path that adds no compression scores zero. Define the model before changing the code.
- Add Prolog tests that fail on the old stub and on the length-only score.
- Exit: `swipl -g run_tests` passes, and no promotion decision can use a constant.
- **Done (28 Nov 2026):** `compute_mdl_gain/3` replaces the length-only score (single occurrence gives negative gain, repeated motifs positive). `run_wake_sleep_cycle/3` refuses to promote without a measured accuracy. Five new tests in `test_inducer.pl`; all 17 Prolog tests pass; the new tests fail against the previous code.

### Phase 1: gatekeeper (weeks 2–4)

- Export result JSONL to Prolog facts with a small Python script, in the same style as the telemetry export.
- Write the gate rules in `auditor.pl`. A substrate claim requires all of:
  - all five factorial cells complete, plus controls;
  - at least three seeds, and the maze held-out layout count stated;
  - the paired difference against each linear control has an interval excluding zero;
  - the linear controls exceed random by a stated margin (proposed: 10 percentage points, to be agreed);
  - `elig_presynaptic = delivered` for every arm with a nonzero delay;
  - a config hash and source hashes present on every record.
- Output: `decision(Claim, Verdict, Reasons)` facts, written to `docs/gate_log.jsonl`.
- Exit: the gatekeeper reproduces the current maze verdict (no substrate claim) from the raw file, and rejects an
  incomplete cell.

### Phase 2: hypothesis pool and experiment ranking (months 1–3)

- Write the hypotheses as Prolog facts, each with its predicted outcome per experiment. Examples: the maze growth arms
  beat the static arms; the linear control beats the substrate arms; the shortest-path result is independent of delay.
- Measure the runtime of each experiment before ranking it (the timing check from the maze spec). Cost is measured,
  not estimated.
- Rank the queue with a cost-weighted score that starts simple: prefer experiments that split the surviving hypotheses
  most evenly per unit cost. Use the entropy of that split, which is well defined for a discrete hypothesis set.
- Defer a full expected-information-gain model until at least three result sets exist. It needs a likelihood model we
  don't yet have, and writing one now would be guesswork.

### Phase 3: contracts (months 3–6, conditional)

- Write assume-guarantee records for each specialist and maze arm: interface, input envelope (drive amplitude, window
  length), guarantee (accuracy with its interval against the linear control), provenance.
- Create records only after the gatekeeper issues a verdict. If the verdict is negative, the record describes the
  failure. That is still useful for backtracking.
- Contract composition is deferred until a single specialist beats its linear control.

### Phase 4: induction and governed change (conditional, later)

- MDL induction over behavioural records needs enough records to induce over, and the Phase 0 scoring fix.
- Transient-excluded surrogates come before any coupling claim. Within-block permutations are preferred to global
  Fourier surrogates on non-stationary data.
- SMT checks apply to linear invariants only. The oscillator dynamics are out of reach of current solvers and must not
  be presented as verified.
- Human sign-off (G1) remains the final gate for any rule or code change.

## 5. Role of LLMs

| Phase | LLM may | LLM may not |
|---|---|---|
| 0 | Draft code and tests for review | Decide that a test or stub is acceptable |
| 1 | Draft rules and exporters for review | Decide verdicts, or edit a gate log |
| 2 | Propose hypotheses and experiments as candidates | Set costs, rank the queue, or stop a series |
| 3 onward | Document contracts | Create, promote or retire a contract |

Every LLM output that changes code goes through the test suite and a human review before merging.

## 6. Decision points that would send us back to alternatives

- If the maze stays at floor after calibration (random near 0%, linear controls near 0%), stop maze claims and return
  to the tempo-task readout path (`alternative_paths.md`, B).
- If the substrate arms remain below the linear controls after the Phase 1 gate, stop growth work and record the
  result as negative.
- If the trained-specialist gate, under the validation protocol, remains negative on a second task, treat the
  oscillatory-specialist path as closed for now.

## 7. Immediate next actions

1. Confirm the Phase 0 scope and the margin in Phase 1 (proposed: 10 percentage points).
2. Calibrate the maze so the linear controls clear random by a visible margin, before any further factorial cells run.
   Candidate changes: episode length, collision handling, and the decoder. Record each change as a versioned protocol.
3. Complete C3–C5 only after step 2. Running them on the current floor regime would add records without adding evidence.
