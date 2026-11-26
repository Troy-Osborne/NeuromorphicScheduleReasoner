# Neuromorphic schedule reasoner (V2.5 prototype)

Prototype of a two-tier system: a PyTorch resonate-and-fire substrate (`symplectic_rf.py`) that grows, forks and
prunes oscillator nodes, and SWI-Prolog modules that audit its telemetry and mint leased "blackbox" contracts
(`auditor.pl`, `meta_inducer.pl`, `morpho_kernel.pl`, `transpiler.pl`).

**Status: early prototype.** A first controlled, task-level frequency-shift experiment is now available, but this
is not yet evidence for general adaptation or promotion. Contracts are still asserted rather than empirically
characterized, the Prolog live/shadow-twin promotion values remain stubs, and `can_rendezvous/3` is a compatibility
check rather than a scheduler.

## Setup
    pip install -r requirements.txt
    # SWI-Prolog 9.x: https://www.swi-prolog.org/download/stable  (Windows: add the install `bin` folder to PATH)

## Test (one command, nonzero exit on any failure)
    python run_all_tests.py                 # skips Prolog tests if swipl is missing
    python run_all_tests.py --require-prolog

Individual: `python test_substrate_fixes.py`, `python test_step2_filter.py`, `python test_onset_detectors.py`,
`python test_frequency_shift_task.py`, `python compiled_organism.py` (smoke test; rewrites `telemetry_facts.pl`),
`swipl -q -g run_tests -t halt test_inducer.pl` (reads the frozen `telemetry_fixture.pl`, never the live file).

## Substrate configuration (all optional; defaults shown first)
| key | values | meaning |
|---|---|---|
| `damping_mode` | `bandwidth` / `brf` / `legacy` | resonator damping; `bandwidth` uses `resonance_bw_hz` (3 Hz: tau 106 ms) |
| `input_routing` | `broadcast` / `anchors` | external drive to all CON nodes, or only sensory anchors |
| `anchor_layout` | `first_n` / `per_clone` | anchors at nodes 0..2 (42/45/48 Hz) or one per clone at `anchor_slot` |
| `snr_mode` | `legacy` / `x_analytic` / `input` | only `input` can tell coherent drive from noise; `legacy` saturates |
| `onset_mode` | `ols` / `zgate` / `cusum` | shape conjunct of the 4D gate: windowed trend, or a per-node change detector |
| `fork_offsets_hz` | `(3.0,)` | one child per offset per fork event; `(3, 6, 9)` is a fan |
| `onset_inherit_baseline` | `False` | experimental: children inherit the parent's frozen baseline |

## Controlled frequency-shift task

Run from the repository root:

    python experiments/frequency_shift_task.py --output results/frequency_shift.jsonl

The harness compares four paired-by-seed conditions: a no-fork 45→54 Hz baseline, the default single +3 Hz fork,
a `(3, 6, 9)` Hz fork fan, and a no-fork 45→45 Hz stationary negative control. Each run uses the same 35
pre-shift developmental ticks, 110 post-shift ticks, and balanced post-adaptation probes at 45 and 54 Hz. The
small task readout assigns each live oscillator's measured RMS state response to the nearest target-frequency pool
and predicts the higher-response class. `task_reward` is the observed balanced probe accuracy (not an onset flag,
node count, or fabricated shadow-twin score); it is emitted alongside per-probe predictions, pool responses,
configuration, seed, and fork count as one JSONL record per condition/seed. The script defaults to seeds 0–9;
use `--seeds` and the duration flags to reproduce smaller or larger runs.

This experiment makes task-level comparison and strategy ranking possible for this particular oscillator-bank
classifier and stimulus protocol. It does **not** establish statistical significance, robust frequency tracking
under noise or phase variation beyond the two fixed probe phases, task-driven pruning, online reward learning,
external sensory grounding, empirical black-box contracts, or a real phase-scrambled shadow-twin comparison.
The measured accuracy is an evaluation/selection criterion only: it is not fed back into metabolism or used to
label candidates verified. The Prolog promotion stubs remain unvalidated and must not consume this score as if it
were shadow-twin evidence.

## Known behaviour worth knowing
- Onset detection works in current regression scenarios (45→54 Hz: confirmed several developmental ticks after the shift, only at nodes tuned to 45 Hz).
- With the default single +3 Hz fork the new frequency is not reached (children can accumulate at 48 Hz); the `(3, 6, 9)` fan can create 54 Hz nodes. Fork creation is not itself task success; use the experiment's measured probe outcome.
- A calibrated `input` SNR measured at a node's own frequency cannot pass for a node whose band the signal just left.
- The next blocker after this task-level baseline is validating that the readout predicts the intended task on held-out/noisy stimuli and then adding a genuine outcome-driven learning/pruning mechanism. Do not treat the current accuracy as evidence for specialist rendezvous, scheduling, or promotion.
