# Rapid issue experiments

Run from the repository root with the project dependencies and SWI-Prolog on
`PATH`. Use a fresh output directory. Every issue gets a log, raw output and
checksummed receipt. The run manifest records commands and source hashes before
execution. The sweep fails if its source files change during the run.

```sh
python -m workbench issues list
python -m workbench issues run batches/rapid-check-01
python -m workbench issues run batches/rapid-check-02 --issues 14 18 20
```

| Issue | What the rapid experiment measures |
| --- | --- |
| #9 | Carrier/residual projection on real input-current and state histories, off-band tones, silence, noise and independent stimulus phase. |
| #12 | Matched active nodes, features, weights, splits and classical controls in a small fixed/trained tempo run. |
| #13 | Blind and oracle routing on a frozen developed topology. Pool inventory distinguishes absent and structurally unreachable targets. |
| #14 | Pre-rewrite gate decisions, parent and offspring counts, slot reuse, phase transitions, and fixed/adaptive/zero-coupling phase screens. |
| #15 | Dev-trained observation decoder, identical metabolic processes with different fork budgets, and memoryless, filtered and history controls on the same layouts. |
| #16 | Prospective maze trial identity and coverage, rejection of duplicate and incompatible rows, and tempo aggregation checks. |
| #17 | Repeated typed structural motifs, refusal of unpaired accuracy, and independently verified Boolean components and substitutions. |
| #18 | Structural boundary validation, exact substitution, disconnected replay and the global policing counterexample. |
| #19 | Discrete damping stability, sustained reward updates and resource credit. [Dynamics audit](substrate_dynamics_audit_v1.md) |
| #20 | Raw trial verification, matched state and RNG receipts, reverse-order replay, and execution of a Prolog-selected follow-up with a new seed. |

A successful check says its declared experiment ran and its invariants held.
Some checks deliberately measure counterexamples. Read the observations in each
receipt before drawing a research conclusion.

## Boolean library and physical candidates

```sh
python -m workbench composite list
python -m workbench composite check parity4
python -m modal.boolean_composites boolean-reference-v1.json
swipl -q -s modal/check_boolean_composites.pl -g "verify_library('boolean-reference-v1.json')" -t halt
python -m experiments.boolean_physical_screen boolean-physical-v1.json
```

The 15 Boolean entries include the five primitives, alternate XOR and equality
wirings, the two outputs of a half adder and a full adder, a multiplexer,
four-bit parity, two-bit equality and a multiplexed parity output. The exact
reference checks all 16 four-port rows for each entry. Substituting the
four-NAND XOR implementation in parity preserves all rows. Replacing it with
EQUAL changes all 16 rows, providing a positive control for mismatch detection.

The physical screen explores proposed resonator implementations using fixed
gain, frozen weights and two predeclared amplitude and phase contexts. Each
input has matched live and output-cut trials. A high-scoring candidate still
needs independent contexts, valid interventions and interface evidence before
its behavior can be used as a physical contract.

## Maze repeatability

```sh
python benchmark_maze.py --split dev --arms random linear_matched_history C1_static_zero C3_growth_zero --output maze-dev-v3.jsonl
python experiments/analyze_maze.py maze-dev-v3.jsonl --output maze-dev-analysis-v3.json
```

The runner writes `<output>.manifest.json` before collecting episodes. Resume
requires identical factors, environment, source and configuration. Recorded
error episodes remain in the file and prevent a complete analysis. To run a
replacement, choose a fresh output and point `--supersedes` at the earlier
result. The analyzer records its manifest hash.

Fresh evaluation layouts use an explicit size and predeclared generator
seeds. A run at size 7 separates a new layout from a change in size. Run
size 9 as a separate experiment. The runner rejects duplicates against
the known development, historical test, and calibration pools. Freeze seeds
before inspecting any fresh outcomes.
