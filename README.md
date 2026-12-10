# Neuromorphic Schedule Reasoner

For the clarified AI architecture and shared symbolic-module boundaries, see [dual-substrate reciprocal metacircularity and temporal polymorphism](docs/RECIPROCAL_METACIRCULARITY_AND_MODULES.md). This is a planning document, not an implemented capability.

**Founding vision: adaptive, temporally organised, self-assembling computational architecture.** NSR seeks to discover, describe, recursively compile and temporally coordinate functional neural composites when they are needed, inspired by the transient collective formations of fire ants. The long-term objective is to schedule the formation of the architecture itself, not merely computations on a permanently allocated network.

Read the [Founding Vision and Long-Term Architectural Direction](docs/FOUNDING_VISION.md) before selecting a research direction. It is the architectural compass for development, not a claim of current capabilities. The [temporal compilation research track](docs/temporal_compilation_research_track.md) proposes a parallel deterministic reference programme.

NSR is independent, curiosity-driven computational research, not a commercial AI product. Its emphasis is reproducibility, compositionality, resource economy and explicit uncertainty.

The present work investigates whether a machine can discover what a small computational circuit does, predict what will happen when it is connected to another circuit, and use an experiment to revise that prediction. A library of scoped component contracts, construction rules and counterexamples is an enabling milestone, not the final objective.

The repository pairs a Python/PyTorch resonate-and-fire simulator with a SWI-Prolog reasoner. An exact Boolean evaluator provides a reference for graph rewrites. A component that preserves a truth table in the reference model can still change a downstream circuit’s response in the simulator. That gap is one of the project’s main experimental questions.

## What exists today

The repository contains an executable neural simulator, scoped discovery and evidence verification, exact symbolic composition and temporal scheduling references, a Prolog supervisor with reference reciprocal communication, and a local Workbench. The optional Signal instrument renders neural traces through lattices, geometry, audio and bytes. The separate PrismPulse adapter has been tested offline but is not included in this checkout. None of these establishes general autonomous neural assembly or learned control.

Read the [current status and priorities](docs/RESEARCH_STATUS_2026-12-03.md) for the evidence, implemented boundaries and ordered next work. The [original development DAG](docs/NSR_Development_Plan.md) remains the long-term dependency model.

## Run a first experiment

From the repository root, run the bundled Boolean graph request with Python. Give each execution a fresh output filename.

```sh
python modal/graph_experiment.py modal/example_request.json modal_example_result.json
```

Open the resulting JSON and compare the intact graph with the XOR rewrite. Each variant is evaluated on all 16 input rows. The fuller Prolog demo also builds an unused fork, so you can compare a change that affects the output with one that preserves it. The bundled request exercises the Python consumer. To generate a request from Prolog and follow it through the independent evaluator, use the [modal worlds walkthrough](modal/README.md).

For the combined regression suite, install SWI-Prolog separately with `swipl` on your path, then run:

```sh
python -m pip install -r requirements.txt
python run_all_tests.py --require-prolog
```


## Run the offline black-box experiment overnight

Prepare a fresh Git checkout with LF line endings, install the Python requirements and SWI-Prolog
9.x, and confirm that `swipl --version` works before disconnecting. Use a checkout with Git history
because some existing regression suites inspect Git. On Windows, double-click
`Run_Black_Box_Overnight.cmd`. It uses the checkout's .venv if present, otherwise Python on PATH.
From a terminal the equivalent command is:

```sh
python -B -m research.box_ladder ../NSR-box-ladder-v1
```

The runner executes the combined suite with Prolog and golden checks, additional test families,
and the HTTP/lifecycle smoke tests, then measures one circuit at a time. It stops when the frozen
grid finishes. Runtime depends on the machine. Restart with the same command after a power loss.
Completed test groups and measured grids are checked on resume. Keep the checkout and dependencies
fixed. Return **NSR-box-ladder-v1/return.zip** from beside the checkout, including on failures.
The ZIP is refreshed after each context and on normal exit or a handled exception. After abrupt
power loss, resume before collecting it. For a short physical trial use a separate folder and
`--profile smoke` (one context, regression suite skipped).

To recheck a returned ZIP on another machine, use
`python -m research.box_ladder --verify path/to/return.zip`. This checks file hashes and
recomputes the recorded decisions from the observed counts with Python's standard library.

The experiment measures all four binary input rows of an isolated two-input spiking candidate,
including a matched one-wire cut. It freezes a response prediction for a three-input composite
using the isolated count table. A passing composite supplies the upstream table for a four-input
composite. Each link carries simulator spikes. Every active input combination is exercised under
each admitted topology, with fresh initial state, fixed frequency and phase, and one amplitude per
context. The overnight grid crosses three seeds, three amplitudes and two internal coupling modes.
The isolated component is identical across modes for a given seed/amplitude, so those repetitions
are controls. If seed zero produces a counterexample, the runner freezes a revised output-count
and recovery/clamping prediction for that row before running seeds one and two. Each later seed
reports a match, a counterexample, or that an earlier gate prevented the test. These revision
files test recurrence on this development grid and remain separate from component promotion.
Observed counts, recovery, clamp ticks and state receipts accompany each decoded bit.
A counterexample stops growth in that context and leaves the other contexts runnable. The
exploratory gate requires the expected binary output, quiet decoded recovery, zero clamp ticks,
an unchanged upstream count, and a final count within two spikes of the isolated prediction
(the last two apply to composites). These are finite, reset-state simulation claims. Review
`summary.json` for counterexamples and `test-status.json` for software failures.

## Operator mode: run, return, resume

For a no-decisions test run, first double-click **Run_Dumb_Smoke.cmd** and then
**Run_Dumb_Tests.cmd**. The latter runs the local regression and golden suites,
then a frozen balanced OR2 → OR4 → OR8 spiking hierarchy if the software checks
pass. Each stage measures all binary rows and matched left/right cuts; a
counterexample stops growth in that context, not the whole campaign. Checkpoints
and return.zip are saved throughout. Use a separate checkout from active runs.

See the [operator guide](docs/OPERATOR_RUN_V1.md) for multi-day operation and
return files, and the [shared adapter draft](docs/PROJECT_ADAPTER_DRAFT_V1.md)
for the first offline project/assistant exchange contract.

## Open the research workbench

Run `python -m workbench launch` and open `http://127.0.0.1:8080/`. Use **Guided mode**
to walk through a quick-check pack, a reduction pattern, or a Boolean composite.
The same local database is available through `python -m workbench --help`.

```sh
python -m workbench composite check full_adder_carry
python -m workbench issues list
python -m workbench issues run batches/rapid-issue-check-01
```

[Workbench guide and verification commands](workbench/README.md)

For the incremental maintenance sequence, see [refactor roadmap](docs/REFACTOR_AND_OPERATOR_ROADMAP.md).

## Current research goals

Distinguish the architectural scheduler (constructs and schedules computational structures) from the research scheduler (chooses experiments). The latter supports the former. The physical evidence track and the proposed temporal reference track can advance in parallel; physical promotion remains gated by evidence.

Start with the [current reconciliation](docs/RESEARCH_STATUS_2026-12-03.md) and Workbench **Research frontier**. The [November agenda](docs/research_agenda_2026-11-29.md) is the historical G0–G7 baseline. After local verification, inspect existing discovery, relay and OR records before repeating them. The immediate new discriminator is the [context-switch campaign](docs/CONTEXT_SWITCH_V1.md); preserve source pins and output folders. Execution success does not certify a scientific claim.

The [long-term research roadmap](docs/research_roadmap_v1.md) sequences 29 proposed experiments through evidence-based release gates. Its [design catalogue](docs/research_roadmap_v1.json) is planning data, not a runnable queue.

## Choose a research path

| Question | Where to start |
| --- | --- |
| What is possible or necessary after a graph rewrite? | [Modal worlds](modal/README.md) covers rigid identity, labelled accessibility relations, incomplete knowledge and finite graph experiments. |
| Which Boolean function explains a component’s observations? | [Conditional microcircuits](docs/conditional_microcircuits_v0.md) and [functional discovery](docs/functional_discovery_v0.md) describe finite hypothesis search and controlled substrate trials. |
| Can an existing circuit change function without rebuilding? | [Context-switch protocol](docs/CONTEXT_SWITCH_V1.md): continuous state, matched fresh controls, explicit counterexamples. |
| Can an organism consult the symbolic environment? | [Reciprocal exchange](docs/RECIPROCAL_EXCHANGE_V1.md): reference encoding, scoped authority, alternate interpretations and grammar proposals. |
| Can neural activity be observed in another environment? | [Signal instrument](workbench/INSTRUMENT_V1.md) and [PrismPulse interface status](docs/PRISMPULSE_INTERFACE_STATUS.md); optional, subordinate research tools. |
| Can a simulator result be reproduced? | The [batch runner](experiments/experiment_batch.py) expands [pinned plans](experiments/plans/) and checks receipts. Preview a plan with `python experiments/experiment_batch.py preview experiments/plans/smoke_v2.json`. |
| Do maze results cover every planned trial? | The [maze analyzer](experiments/analyze_maze.py) accepts `--manifest` with arms, layout IDs and seeds. An independently declared grid can reveal trials missing from every arm. |
| Can the onset detector be evaluated on sensor data? | [Termux capture and offline replay](mobile/README.md) describes Android capture, timing semantics and the synthetic replay checks. Device validation is a separate experiment. |
| Can I leave symbolic experiments running and inject a priority task? | The continuous worker, ordered or shuffled refill and exact numeric encodings are developed in [PR #44](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/44). The PR includes its own launch instructions. |

## Reading the evidence

The modal example establishes equivalence or disagreement on its declared finite domain. The simulator measures trajectories under a chosen encoding, timing window and intervention. In an early identity-relay trial, inserting a relay preserved only 10 of 16 decoded outputs. That counterexample motivates measuring signal margins and downstream behaviour before treating a primitive as composable. The next milestone is to predict an unbuilt composite, execute it from matched initial conditions and retain either a scoped contract or the counterexample. [Protocol](docs/conditional_microcircuits_v0.md) · [Historical research snapshot](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/blob/4754ec8a4771a8cd6fd88145e166f95662deeb8b/README.md)

Some historical frequency trials used the wrong timebase, and earlier spectral and SNR calculations affected interpretation. Check the protocol, source fingerprints, controls and superseding runs before pooling results. [Integrity repairs](docs/experimental_integrity_repairs_v1.md) · [Experiment registry](docs/experiment_registry.md) · [Open research issues](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues)

## Repository layout

| Location | Contents |
| --- | --- |
| [Simulator](symplectic_rf.py) and [maze entry point](benchmark_maze.py) | Oscillator dynamics and an executable navigation benchmark |
| [Inducer](meta_inducer.pl), [contracts](subnetwork_contracts.pl) and [discovery](functional_discovery.pl) | Symbolic hypotheses, component boundaries and experimental reasoning |
| [modal/](modal/) and [mobile/](mobile/) | Kripke models and graph execution; sensor capture and replay |
| [experiments/](experiments/) | Protocol implementations, plans, validators and versioned results |
| [tests/](tests/) and [combined runner](run_all_tests.py) | Regression suites alongside legacy root-level tests and component-local tests |
| [docs/](docs/) | Research decisions, protocols and findings |

## Partial knowledge and Debian VPS research (V1)

The additive [partial-knowledge reference and Debian mailbox guide](docs/PARTIAL_KNOWLEDGE_VPS_V1.md) describes finite incomplete Boolean contracts, targeted probes and an opt-in bounded research worker. Existing physical promotion and source-pin gates are unchanged. No public command endpoint or automatic source update is introduced.

## Persistent VPS research workers

The [VPS fleet runbook](docs/VPS_FLEET_V1.md) covers the local worker pool, verified partial-knowledge jobs, and authenticated native SWI-Prolog status access over SSH. It also covers opt-in idle composite practice and the separate observer and owner sign-in pages.

## Current consolidation

[10 December reassessment](docs/REASSESSMENT_2026-12-10.md) · [Native evidence follow-through](docs/NATIVE_FOLLOWTHROUGH_V1.md).
