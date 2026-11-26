# Neuromorphic schedule reasoner (V2.5 prototype)

Prototype of a two-tier system: a PyTorch resonate-and-fire substrate (`symplectic_rf.py`) that grows, forks and
prunes oscillator nodes, and SWI-Prolog modules that audit its telemetry and mint leased "blackbox" contracts
(`auditor.pl`, `meta_inducer.pl`, `morpho_kernel.pl`, `transpiler.pl`).

**Status: early prototype.** A first controlled, task-level frequency-shift experiment is available, but it does not
establish general adaptation or justify promotion. Promotion still uses explicit live/shadow-twin stubs until a
real external task and phase-scrambled control are measured; contracts are not yet empirically characterized, and
`can_rendezvous/3` is a compatibility check rather than a scheduler.

## Setup
    pip install -r requirements.txt
    # SWI-Prolog 9.x: https://www.swi-prolog.org/download/stable

## Tests
    python run_all_tests.py                 # skips Prolog tests if swipl is missing
    python run_all_tests.py --require-prolog
    swipl -q -g run_tests -t halt test_inducer.pl

## Controlled frequency-shift task

Run `python experiments/frequency_shift_task.py --output results/frequency_shift.jsonl`. The paired-by-seed
comparison records measured task accuracy for the no-fork baseline, +3 Hz fork, `(3, 6, 9)` Hz fan, and stationary
negative control. The oscillator-bank classifier's measured probe outcome is not an onset score or node-count
proxy. It is not fed back into reward, pruning, or promotion and does not constitute a shadow-twin comparison.

## Gate A status

Scoped lease renewal, onset telemetry ingestion/gating, and generated V2.5 runtime defaults have regression coverage.
Emergent motifs renew only from their own target's trajectory. Built-in contracts renew only with an explicit
`active_band_report/4` inside their declared band; the current PyTorch exporter does not yet emit that fact, so
built-ins safely decay instead of receiving global renewal from unrelated nodes.

**Axonal-delay gate (synthetic motifs): passed.** Each source has a delay (`node_delay`, in ms) applied through a per-source spike ring buffer (`max_axonal_delay_ms`, default 0 = instantaneous, bit-identical to before). Forks inherit the parent's delay with bounded mutation (`delay_mutation_ms`); fork and kill clear in-flight spikes. `test_axonal_delay.py` checks exact delivery latency, that a motif whose delays compensate its lag coincides at the target on every repetition while uncompensated and random fixed-delay controls do not, and that zero delays leave dynamics unchanged. Limits: STDP/eligibility still uses undelayed coincidence; delays are exported as `axonal_delay/2` telemetry only when enabled and ingested by Prolog, but no auditor rule uses them yet; and no maze task exists yet, so `benchmark_maze.py` is not started.

Other unproven areas include robust held-out/noisy task generalization, task-driven selection/pruning, empirical
black-box contracts, and real phase-scrambled shadow-twin evidence.
