# Neuromorphic Schedule Reasoner

**V2.5 research prototype — engineering status: 27 November 2026**

This project explores a two-tier architecture:

- a PyTorch resonate-and-fire substrate (`symplectic_rf.py`) that can develop, fork and prune oscillator nodes; and
- a SWI-Prolog layer (`auditor.pl`, `meta_inducer.pl`, `morpho_kernel.pl`, `transpiler.pl`) that ingests telemetry, audits candidates and can mint symbolic contracts.

The repository is an experimental research system, not yet a general adaptive reasoner. Passing unit tests establishes only the behavior covered by those tests. It does not establish robust task learning, causal grounding, specialist composition, autonomous discovery or safe self-modification.

## Status in brief

- Substrate, onset, frequency-task, delay and axonal-delay unit tests are present and part of the regular runner.
- Axonal-delay coincidence tests include exact latency, matched/unmatched controls and fork/kill cleanup checks.
- A 20-run, seed-0 G-action matrix completed without execution errors. **G-action did not pass.**
- Input-SNR conditions produced no forks in that seed-0 matrix.
- Legacy-SNR broadcast/fan conditions reached one or all four action pools, but the strict eight-probe readout did not pass.
- Seed 0 anchor routing produced fewer or no action pools; this is seed-specific screening evidence, not a multi-seed claim.
- Arnold-locking screening currently does not provide convincing evidence for phase locking under the tested pair and coupling configuration.
- The spatial-Maze v1 track remains separate from frequency-pool and composition claims.

See [`docs/experimental_status.md`](docs/experimental_status.md) and [`docs/capability_ledger.md`](docs/capability_ledger.md) for claim classification and evidence references.

## Quick start

```powershell
python -m pip install -r requirements.txt
python run_all_tests.py
python run_all_tests.py --require-prolog
```

`--require-prolog` makes missing SWI-Prolog a suite failure rather than an optional skip.

Long-running experiments are separate:

```powershell
python experiments/fork_gate_diagnostic.py --seeds 0 1 2 --output results/fork_gate_diagnostic.jsonl
python experiments/g_action_feasibility.py --seeds 0 1 2 --output results/g_action_feasibility.jsonl
python experiments/arnold_locking.py --output results/arnold_locking.json
```

## Scientific evidence rules

A capability is not promoted merely because a unit test, synthetic motif or one seed succeeds. For each claim, preserve:

- code revision and source hashes;
- config hash and complete CLI/configuration;
- random seed and initial state;
- protocol and measurement definition;
- paired controls and held-out data;
- output JSONL/Summary and environment versions.

The project distinguishes:

1. implemented mechanism;
2. synthetic demonstration;
3. single-seed exploratory result;
4. replicated experiment;
5. held-out task-level result;
6. validated architectural capability.

## Repository map

```text
symplectic_rf.py
morpho_kernel.pl
meta_inducer.pl
auditor.pl
transpiler.pl

experiments/
  fork_gate_diagnostic.py
  g_action_feasibility.py
  arnold_locking.py
  frequency_shift_task.py
  rendezvous_coincidence.py        # planned

maze/                              # planned; no runnable implementation yet

tests/
  test_fork_gate_diagnostics.py
  test_phase_locking_metrics.py
  test_rendezvous_coincidence.py
  test_substrate_fixes.py
  test_axonal_delay.py

docs/
  experimental_status.md
  experiment_registry.md
  capability_ledger.md
  maze_benchmark_spec.md
  long_horizon_architecture.md
  decisions/
    ADR-0001-maze-v1-action-decoder.md
    ADR-0002-frequency-action-pools.md

results/
  manifests/
  summaries/
```

The governing rule remains: **no capability claim without a test or experiment that distinguishes it from simpler alternatives and controls.**
