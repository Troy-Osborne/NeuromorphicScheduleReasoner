# Neuromorphic Schedule Reasoner

**V2.5 research prototype — engineering status: 27 November 2026**

This project explores a two-tier architecture:

- a PyTorch resonate-and-fire substrate (`symplectic_rf.py`) whose oscillator nodes can develop, fork and be pruned; and
- a SWI-Prolog layer (`auditor.pl`, `meta_inducer.pl`, `morpho_kernel.pl`, `transpiler.pl`) that ingests telemetry, audits candidate structure and can mint symbolic contracts.

The repository is an experimental research system, not yet a general adaptive reasoner. Passing unit tests establishes only the behavior covered by those tests. It does not establish robust task learning, causal grounding, specialist composition, autonomous discovery or safe self-modification.

## 1. Quick start

Requirements:

- Python 3.9 or newer
- PyTorch 2.x (`pip install -r requirements.txt`)
- SWI-Prolog 9.x on `PATH` for the Prolog-backed tests

From the repository root:

```powershell
python -m pip install -r requirements.txt
python run_all_tests.py
python run_all_tests.py --require-prolog
```

`--require-prolog` makes a missing `swipl` executable a test-suite failure rather than silently skipping the Prolog suite.

The test runner is intentionally separate from long-running research experiments. Do not add the full G-action or maze experiment matrix to `run_all_tests.py`; run those explicitly and retain their JSONL outputs.

## 2. Current engineering status

The following status reflects the Windows test output supplied on 27 November 2026, plus the frequency-shift and G-action records supplied in this conversation. It is a snapshot, not a claim that every configuration or seed has been tested.

| Area | Current evidence | Status |
|---|---|---|
| Substrate regression tests | All listed substrate tests passed, including routing, damping, onset, bounded energy, forks and anchor survival | Passed in supplied run |
| Filter characterization | All three characterization tests passed | Passed in supplied run; see diagnostic note below |
| Onset detector tests | Stationary-noise, sustained-step, blip and CUSUM-baseline tests passed | Passed in supplied run |
| Frequency-task readout tests | Measured-response, dead-node and nearest-class tests passed | Passed in supplied run |
| Axonal-delay tests | Delay semantics, coincidence, controls, inheritance, clearing and telemetry-emission tests passed; Prolog telemetry round-trip failed on a Windows path string | **One integration failure**; path-quoting patch included here, still needs re-run on Windows/SWI-Prolog |
| Compiled organism smoke | Bounded-state, spike and qFHRR smoke checks passed | Passed in supplied run |
| Prolog unit tests | 12/12 PL-Unit tests passed; warnings were emitted for singleton variables and successful tests leaving choicepoints | Passed in supplied run |
| G-action frequency pools | Two seed-0, broadcast, input-SNR records (`no_fork` and `single_plus3`) both had zero forks, no action pools and eight no-action probes | **Not passed** |
| Frequency-shift task | The attached JSONL contains one seed-0 `no_fork_shift` record: zero forks; 45 Hz probes correct and 54 Hz probes incorrect; balanced accuracy 0.5 | Baseline/control evidence only; not evidence of adaptation |

### 2.1 The Windows Prolog telemetry failure

The supplied failure was:

```text
Syntax error: Illegal \u or \U sequence
Prolog ingested 0 delays, expected 24
```

The test constructed a Prolog quoted atom containing a native Windows path such as `C:\Users\...`. In a Prolog quoted atom, backslashes introduce escapes, so `\U` was interpreted as an invalid Unicode escape before the telemetry file could be opened. The delay-ring and synthetic-coincidence tests had passed; this failure was at the Python-to-Prolog file-path boundary.

`test_axonal_delay.py` now normalizes path separators to forward slashes and doubles embedded single quotes when constructing the Prolog atom. A platform-independent regression test covers Windows separators and apostrophes. **The fix has been source-checked and Python-tested, but must still be confirmed by rerunning the round-trip test on the user's Windows/SWI-Prolog installation.**

### 2.2 What the current G-action results mean

The two supplied G-action records use `snr_mode="input"` and `routing="broadcast"`:

- `no_fork`: cap 0, zero forks;
- `single_plus3`: configured cap 4, but still zero forks and zero gate-pass node-ticks;
- both runs retain only 42/45/48 Hz carriers;
- none of the 54/57/60/63 Hz action pools has a node;
- every probe has zero pool RMS and returns `no_action`.

Because the `single_plus3` run also created zero forks, the configured per-tick fork cap is not the immediate explanation. The failure occurs earlier in the fork-candidate path. These records do **not** tell us which particular conjunct is failing: onset confirmation, SNR, sensory PLV, previous activity, confidence trend, node warm-up, energy, refractory state, carrier/frequency constraints, or candidate selection. That needs per-stage gate instrumentation or a controlled one-conjunct-at-a-time diagnostic.

The attached frequency-shift JSONL is a separate single-record result. A no-fork system that always predicts its existing 45 Hz representation gets 0.5 balanced accuracy on a balanced 45/54 Hz probe set. That is a useful negative control, not a multi-seed estimate and not evidence about fork-enabled adaptation.

### 2.3 Filter diagnostic alignment fix

The supplied Windows run reported that `test_step2_filter.py` passed, while the standalone `step2.py` diagnostic printed a sustained-step example with negative acceleration (`accel=-0.0977`). The tests were evaluating a window with three pre-shift samples, but the example sliced those samples away and began the assessment window at the instant of the step. That made the printed example a different test from the passing `k=3` case.

The updated project keeps the three pre-shift samples inside the assessment window and adds a regression test tying the reference diagnostic to the passing mid-window case. In the updated copy, the example reports `R2=0.963`, `accel=+0.0296` and passes; the one-tick pulse control remains rejected. This changes only diagnostic alignment, not the filter equations or substrate gate. The shift-position sensitivity remains real: very early and late step positions do not all pass.

## 3. Experiments

### 3.1 Controlled frequency shift

```powershell
python experiments/frequency_shift_task.py --output results/frequency_shift.jsonl
```

This task compares the no-fork baseline, single `+3 Hz` forks, a `(3, 6, 9) Hz` fan and a stationary negative control. Its score is based on measured probe responses, not on node creation or onset telemetry. Preserve the output JSONL, source revision, configuration and seeds together. Do not treat the single no-fork record described above as a full experiment matrix.

### 3.2 G-action feasibility

The diagnostic has been added at `experiments/g_action_feasibility.py`; its placement and protocol are described in [`docs/g_action_feasibility_integration.md`](docs/g_action_feasibility_integration.md).

Example focused run:

```powershell
python experiments/g_action_feasibility.py `
  --routing anchors `
  --snr-modes input legacy `
  --strategies no_fork single_plus3 single_plus3_inherit fan_3_6_9 fan_3_6_9_inherit `
  --seeds 0 1 2 `
  --output results/g_action_anchor_sweep.jsonl
```

The default full protocol compares broadcast/anchor routing, input/legacy SNR and five fork strategies. It is a research run, not a unit test. A G-action pass requires all four pools (54, 57, 60, 63 Hz), all eight phase probes decoded correctly, no ties/no-actions, and respected node/fork budgets. Carrier reachability alone is insufficient.

The CLI now parses `--help` before importing the project/PyTorch modules, so its help page can be queried from outside the repository root:

```powershell
python experiments/g_action_feasibility.py --help
```

### 3.3 Maze benchmark

The proposed maze protocol is in [`docs/maze_benchmark_spec.md`](docs/maze_benchmark_spec.md). It separates development layouts from held-out layouts, prevents goal leakage, fixes budgets, and records per-episode JSONL. The current archive does not yet contain a runnable `benchmark_maze.py`. Freeze the environment, observation encoding, action decoder and evaluation manifest before treating any navigation result as a benchmark result.

## 4. Long-term architecture

The intended horizon is broader than one maze navigator. Five capabilities are planned, in dependency order:

1. **Composition — phase-locked rendezvous.** Two independently operating specialists must contribute jointly to a task that neither solves alone.
2. **Promotion — hierarchical budding.** A validated joint computation becomes a reusable specialist with a compact operational signature and an auditable Prolog contract.
3. **Grounding — shadow-twin forensics.** Candidate structures must outperform appropriate surrogate controls and held-out interventions before they are trusted or promoted.
4. **Discovery — wake-sleep mining.** The system mines its accumulated telemetry for recurring, useful motifs and proposes candidates for validation.
5. **Governed self-improvement.** Proposed rewrite/transpiler changes pass property tests, formal checks, regression tests, shadow evaluation where relevant, and mandatory human review.

These are **research goals, not implemented capabilities**. A more detailed dependency and decision record is in [`docs/long_horizon_architecture.md`](docs/long_horizon_architecture.md).

### Important mathematical guardrails

- The identity for sum/difference frequency generation contains a product of signals. Additive linear coupling alone does not create those new frequencies. A physical or numerical nonlinear mixing operation must be specified and tested.
- Same-band overlap does not itself prove a joint computation. A rendezvous test must show that both specialists are necessary and that the pair's output is useful on held-out cases.
- Delayed coincidence can implement an AND-like joint detector without exact frequency commensurability over a finite window. Its tolerance must be measured from timestep, spike width, jitter and integration window.
- A promoted specialist is not automatically a compressed or useful specialist. It needs a compact contract, held-out utility, and a comparison against each parent alone and against a null/shadow condition.
- Surrogate-data rejection is evidence against a specified statistical null, not proof of causality or exogeneity.
- MI, compression gain and pattern recurrence need null calibration and multiple-candidate correction. A positive raw score is not a promotion criterion.
- SMT can prove encoded properties, not properties omitted from the encoding. Termination, transpiler equivalence and temporal behavior require separate proof or validation strategies.

## 5. Recommended order of work

1. **Finish the running G-action experiment.** Save the JSONL and summary without editing thresholds or configuration mid-run.
2. **Rerun the patched telemetry round-trip test on Windows.** Confirm that SWI-Prolog ingests all 24 expected delay facts.
3. **Instrument the fork gate.** Count eligible live CON nodes after each conjunct: onset, SNR, sensory PLV, previous activity, confidence trend, warm-up, energy, refractory, frequency constraints and final candidate selection. Preserve per-node or aggregate counts by developmental tick. This localizes the current zero-fork result before changing parameters.
4. **Compare input and legacy SNR under anchor-only routing.** Do not merge the modes in analysis; keep each condition separate and repeat across seeds.
5. **Freeze Maze v1.0 with a spatial action decoder if that is the chosen v1 route.** This decouples getting a reproducible navigation benchmark from solving frequency-pool action coding. Keep the frequency readout as a separate research track rather than weakening its gate.
6. **Prototype rendezvous on a small controlled task.** Use two isolated specialists, their individual-only controls, matched/unmatched delays and shuffled timing. Demonstrate a genuinely joint output before budding.
7. **Add promotion only after grounding.** Shadow/surrogate and held-out checks should gate the contract commit, not merely decorate an already promoted specialist.
8. **Add discovery and formal governance incrementally.** First build a candidate miner with false-discovery controls; later require SMT/property checks and human review for mutations to rewrite laws.

## 6. Reproducibility rules

For every research run, retain:

- the JSONL output and its aggregate summary;
- code revision or source-file SHA-256 hashes;
- configuration, seed list and environment/layout manifest;
- Python, PyTorch and SWI-Prolog versions;
- any exclusions, warnings, failed runs and deviations from the frozen protocol.

Do not tune a gate against held-out results and then report those same results as confirmation. Make threshold or decoder changes explicit protocol revisions.

## 7. Repository map

```text
symplectic_rf.py                   # oscillator substrate and structural dynamics
onset_detectors.py                 # sustained-change detection
step2.py                           # filter/shape-gate diagnostics
test_substrate_fixes.py            # substrate regression tests
experiments/
  frequency_shift_task.py          # controlled frequency adaptation task
  climb_eval.py                    # growth/reachability diagnostic
  g_action_feasibility.py          # action-pool reachability + readout diagnostic
  onset_eval.py                    # onset detector evaluation
docs/
  maze_benchmark_spec.md           # proposed maze protocol
  g_action_feasibility_integration.md
  long_horizon_architecture.md     # composition → budding → grounding → discovery → governance
meta_inducer.pl                    # telemetry ingestion and motif/promotion logic
auditor.pl                         # Prolog audit predicates
morpho_kernel.pl                   # rewrite/interactions
transpiler.pl                      # Prolog-to-runtime generation
run_all_tests.py                   # regression suite entry point
```

## 8. Known limitations

- G-action is not yet established; the supplied seed-0 input-SNR runs produce no forks or action pools.
- The attached frequency-shift record is only one no-fork seed and cannot establish adaptation.
- The Windows Prolog telemetry path fix needs a full round-trip rerun on the target Windows/SWI-Prolog setup.
- The Prolog `compute_mdl_gain/2` is a placeholder arithmetic score, not an empirical minimum-description-length estimator. The current wake/sleep promotion values are stubs until real task telemetry is wired through.
- Shadow-twin validation is not yet an empirical benchmark.
- `can_rendezvous/3` is a compatibility/precondition check, not a demonstrated rendezvous scheduler or joint-computation mechanism.
- The maze benchmark runner and spatial decoder are not included as runnable implementations in this archive.
- Passing a synthetic coincidence test does not establish multi-specialist computation or navigation.

The governing rule for this project is: **no capability claim without a test that distinguishes it from its simpler alternatives and controls.**
