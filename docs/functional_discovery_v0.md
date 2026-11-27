# Functional Discovery V0 — experimental design

The long-term aim is autonomous knowledge of computational subnetworks and their compositional behaviour, not a particular oscillator classifier. Temporal semantics, structural growth and sparse execution are deferred, not rejected. The first gate is a small reproducible interface through which the expert machine can learn what a network computes.

## Scope

This branch is additive. Existing substrate dynamics, tests, maze and G-action protocols are unchanged. The pilot uses the actual MorphogeneticSubstrate with three isolated nodes, two held binary inputs encoded on a 45 Hz carrier and one observed output. It varies edge weights, seed and drive amplitude. It deliberately disables development and reward updates (the intrinsic eligibility/gain updates still execute). No known function is assigned to a circuit by construction.

Readout is fixed before running: output spike fraction >= 0.02 during the last 400 of 800 ticks. Record continuous output rate, RMS and input/output spike counts as well as the bit. Threshold, input representation, carrier and settling time are part of the contract. Do not retune them using these results and present that as held-out evidence. A new protocol is required for changed settings.

The four interventions are live, remove input A edge, remove input B edge, and disconnect both. Each executes separately from a fresh matched initial state. These measure intervention effects, not a fabricated accuracy margin. A disconnected control should not produce persistent output; if it does, investigate the interface. A positive bit change is not required for every circuit: some are deliberately null or redundant. No circuit is promoted automatically.

## Run locally (repository root)

    python -m pip install -r requirements.txt
    python run_all_tests.py --require-prolog
    swipl -q -g run_tests -t halt test_functional_discovery.pl
    python experiments/functional_discovery_v0.py --candidates c00 c01 c03 --seeds 0 1 --amplitudes 0.4 0.85 --output experiments/results/functional_discovery_v0_smoke.json
    swipl -q -s functional_discovery.pl -g "report_pilot('experiments/results/functional_discovery_v0_smoke.json')" -t halt

Then run the full pilot:

    python experiments/functional_discovery_v0.py --output experiments/results/functional_discovery_v0.json
    swipl -q -s functional_discovery.pl -g "report_pilot('experiments/results/functional_discovery_v0.json')" -t halt

The full pilot is 672 independent trials plus seven replay checks. Return both JSON artifacts and Prolog stdout; record any failures without editing the protocol.

## Interpretation gates

- Engine check: replay_identical should be true for every candidate. This is same-process deterministic replay, not independent cross-machine reproducibility.
- Input encoding check: inspect spike counts for driven and undriven inputs. If these do not separate, do not claim a useful output function.
- Null check: disconnected arm should produce zero output bits; investigate any nonzero case.
- Functional check: a stable row requires agreement over every tested seed and amplitude for that input. Prolog reports identified only with all four consistent rows, unresolved otherwise. A constant is a valid identified Boolean function, but not evidence of useful input-dependent processing.
- Intervention check: compare paired raw rates and output bits. A nonzero delta is evidence about that particular edge removal, not a general causal claim or task accuracy.
- Generalisation: not tested. Repeat with fresh seeds, amplitudes and histories in a new predeclared protocol before a validated contract is minted.

## Expert-machine interface

functional_discovery.pl enumerates all 16 deterministic Boolean truth tables, filters them from observations and selects a balanced discriminating input. It consumes the pilot's stable observations, not weights or candidate function names. The pilot runs the whole truth table for calibration; the planner is not yet wired to drive the runner interactively. The current finite hypothesis language is deliberately tiny. A noisy or context-dependent response remains unresolved rather than forcing a label.

Next: add a request/result protocol for the Prolog planner to call the executor, then a typed observation ledger with provenance and persistent identities. Distinguish empirical contract, inferred function and independently measured intervention. Compose two known functions using explicit ports, predict the composite table *before* compiling, then execute the composite and compare. Only then introduce candidate-generating graph rewrites and grammar induction. Preserve boundaries and do not mutate existing contracts in place.

This is an exploratory implementation; neither the pilot nor the new PLUnit tests were executed by the author before submission.
