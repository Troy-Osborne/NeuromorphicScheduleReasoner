# Neuromorphic schedule reasoner (V2.5 prototype)

Prototype of a two-tier system: a PyTorch resonate-and-fire substrate (`symplectic_rf.py`) that grows, forks and
prunes oscillator nodes, and SWI-Prolog modules that audit its telemetry and mint leased "blackbox" contracts
(`auditor.pl`, `meta_inducer.pl`, `morpho_kernel.pl`, `transpiler.pl`).

**Status: early prototype.** The substrate and its tests are solid; the benchmark is not built. Known gaps:
promotion still uses stub live/shadow-twin accuracies (`meta_inducer.pl` warns), contracts are asserted not measured,
there is no task/readout/reward signal yet, and `can_rendezvous/3` is a compatibility check, not a scheduler.

## Setup
    pip install -r requirements.txt
    # SWI-Prolog 9.x: https://www.swi-prolog.org/download/stable  (Windows: add the install `bin` folder to PATH)

## Test (one command, nonzero exit on any failure)
    python run_all_tests.py                 # skips Prolog tests if swipl is missing
    python run_all_tests.py --require-prolog

Individual: `python test_substrate_fixes.py`, `python test_step2_filter.py`, `python test_onset_detectors.py`,
`python compiled_organism.py` (smoke test; rewrites `telemetry_facts.pl`),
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

## Known behaviour worth knowing
- Detecting a frequency shift works (45 -> 54 Hz: confirmed 4-6 dev ticks later, only at nodes tuned to 45 Hz).
- With the default single +3 Hz fork the new frequency is never reached (children pile up at 48 Hz); a `(3, 6, 9)` fan
  reaches 54 Hz in ~7 ticks. Neither prunes unmatched nodes: that needs a real reward signal (readout), not built yet.
- A calibrated `input` SNR measured at a node's own frequency cannot pass for a node whose band the signal just left.
