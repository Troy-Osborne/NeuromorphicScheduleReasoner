# Neuromorphic Schedule Reasoner

## Start here — 11 December 2026

**[Command-line cheatsheet](CHEATSHEET.md)** · [Workbench guide](workbench/README.md) · [Founding vision](docs/FOUNDING_VISION.md) · [Current research priorities](#current-research-goals)

NSR investigates how a computational system can acquire functional components, retain the knowledge needed to reconstruct them, and assemble or reuse them on demand. It combines exact symbolic reasoning in SWI-Prolog with Python/PyTorch resonate-and-fire (RF) neural simulation. The two operate under separate evidence and authority boundaries.

Choose a starting point:

| I want to… | Start with | Requirements |
| --- | --- | --- |
| Explore the interactive research desk | `python -m workbench launch`, then open [localhost:8080](http://127.0.0.1:8080/) | Python, SWI-Prolog; simulator dependencies for native tasks |
| Teach and save a network | Open [Userbench](http://127.0.0.1:8080/userbench) after launch | Browser, local Workbench |
| Compile a computational objective | `python -m compiler.goal_compile compile goal-or --goal or4 --capacity 2` | Python, SWI-Prolog |
| Run autonomous research on a small VPS | `python -B -m research.generational_research run ../generations-demo --generations 4` | Python, SWI-Prolog; no LLM/Torch |
| Reconstruct a learned specialist | [Teacher transfer](docs/RF_TEACHER_TRANSFER_V1.md) → [portable skill bundle](docs/RF_SKILL_BUNDLE_V1.md) | CPU Torch, NumPy for simulation |
| Check experiments and retain evidence | [Cheatsheet: verification and evidence](CHEATSHEET.md#verification-and-evidence) | Depends on protocol |

Use fresh output paths for new experiments. Resume a campaign only with its original source pins, configuration and compatible environment. The Workbench is local-only and is not an authenticated public service.

## Run a staged VPS update

The [staged VPS sync and parallel session guide](docs/VPS_PARALLEL_V1.md)
provides a safe fresh-worktree update, bounded parallel lightweight research,
separate logs and verification. Start with a smoke profile on constrained
machines; no Torch, service restart or existing-checkout overwrite.

~~~sh
git fetch origin main
git show FETCH_HEAD:scripts/nsr-vps-sync.sh > /tmp/nsr-vps-sync.sh
NSR_PROFILE=smoke NSR_WORKERS=2 bash /tmp/nsr-vps-sync.sh
~~~

## Private device participation

[Private device workers V1](docs/DEVICE_WORKERS_V1.md) enables owner-controlled Windows/Linux/Android Python clients to pull bounded, verified partial-knowledge jobs through a private SSH tunnel. Each device can choose one to four slots, opt out, and download a minimal source package; no arbitrary executable dispatch, sensors, payments or public service. This advances issue #90 without changing the original fleet or prioritising constitutional modal reasoning.

## Browser volunteer research

[Browser observatory guide](workbench/browser_observatory/README.md) · [Issue #90](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/90). A dedicated opt-in research window provides bounded three-stage Boolean composition sessions: 512 shards, 8192 contexts, approximate duty-cycle target and explicit time/work limits. Optional local motion-preference feedback stays in memory unless explicitly exported. This is source code pending deployment; no personal data, ads, private queue access or autonomous promotion. The public reference campaign supports existing composition research (#18); native physical composition remains separate.

[CI evidence](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48862357184): 512/512 exact shards, 8192 contexts, independently replayed; independent downstream controls masked 2368/4096, shared control masked 3136/4096. CI enumeration is complete; a separate volunteer ledger may independently reproduce these results, not discover unknown truth tables. No deployment or physical-equivalence claim.

## Research completion and follow-up

Staged VPS sessions now check prior locally verified campaign evidence in the same session parent before dispatch. Completed negative results count as completed; partial/conflicting evidence requires review. Choose a new seed range for a justified variant, or record an explicit replication reason. See [VPS parallel guide](docs/VPS_PARALLEL_V1.md). This does not yet deduplicate standalone/remote runs or overlapping profiles.

## Finite legacy milestone acceptance

[Issue #9 onset/action screen and closure criteria](docs/ISSUE_9_ONSET_ACTION.md) · [Issue #17 induction evidence grades](docs/INDUCTION_EVIDENCE_GRADES.md). Preserve negative evidence and separate numerical correction, developmental feasibility and task success. Induction grades I0–I8 describe scoped evidence; original #17 targets one real repeated-motif I3–I5 path, not open-ended cognition.

## Latest measured results

Status checked against main at `e1a8ef475be3376386fa788c98e4535901b08a71` (11 December 2026, Australia). These are finite development experiments, not general intelligence or hardware results.

| Research track | Result and limit |
| --- | --- |
| Generational research ([PR #109](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/109)) | Owner-reported VPS replay: 64/64 generations, seed 0; final synthetic objective 0.4101545345 vs initial 0.3258982488 (+25.85%). Adaptive and fixed-generator lineages tied, so no advantage from adaptive method selection was demonstrated. |
| Learned RF transfer ([PR #110](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/110)) | Pretrained OR teacher reproduced by a three-node RF simulator with weights [1.5, 1.5]. 32/32 confirmation and matched intervention trials, then 32/32 fresh reconstruction trials. |
| Portable RF composition ([PR #111](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/111)) | Self-contained evidence bundle inspected and reconstructed without the original teacher/training directory paths. Compiled OR4 route: 16/16 output rows in reset mode and 16/16 in persistent-state mode; zero decoded stage errors in either arm, in one registered development context. |
| Temporal compiler ([PR #107](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/107)) | Exact finite schedules and a bounded 288-case symbolic study; separate measured sequential RF reuse. Logical schedule ticks are not measured simulator latency. |

CI evidence: [generational replay](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48632045430), [teacher transfer](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48632284156), [portable composition](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48667201732). All ten triggered workflows passed for PR #111 before merging. The owner-reported VPS result is separate from CI evidence; the full owner campaign receipts are not included here.

The learned-skill pathway is now implemented for one narrow finite case:

```text
Teach ANN → signed-rate endpoint teacher → measured RF candidate search
          → confirmation and cut controls → portable evidence-backed recipe
          → reconstruct → bind to compatible Prolog-compiled route
          → execute measured stages → verify recorded output and state chain
```

The composite uses measured, decoded bits re-encoded as carrier inputs. It is not continuous analog propagation, general ANN-to-SNN conversion, or autonomous architectural self-improvement. No recipe grants execution authority or automatic registry admission.

For the clarified AI architecture and shared symbolic-module boundaries, see [dual-substrate reciprocal metacircularity and temporal polymorphism](docs/RECIPROCAL_METACIRCULARITY_AND_MODULES.md). This is a planning document, not an implemented capability.

**Founding vision: adaptive, temporally organised, self-assembling computational architecture.** NSR seeks to discover, describe, recursively compile and temporally coordinate functional neural composites when they are needed, inspired by the transient collective formations of fire ants. The long-term objective is to schedule the formation of the architecture itself, not merely computations on a permanently allocated network.

Read the [Founding Vision and Long-Term Architectural Direction](docs/FOUNDING_VISION.md) before selecting a research direction. It is the architectural compass for development, not a claim of current capabilities. The [temporal compilation research track](docs/temporal_compilation_research_track.md) proposes a parallel deterministic reference programme.

NSR is independent, curiosity-driven computational research, not a commercial AI product. Its emphasis is reproducibility, compositionality, resource economy and explicit uncertainty.

The present work investigates whether a machine can discover what a small computational circuit does, predict what will happen when it is connected to another circuit, and use an experiment to revise that prediction. A library of scoped component contracts, construction rules and counterexamples is an enabling milestone, not the final objective.

The repository pairs a Python/PyTorch resonate-and-fire simulator with a SWI-Prolog reasoner. An exact Boolean evaluator provides a reference for graph rewrites. A component that preserves a truth table in the reference model can still change a downstream circuit’s response in the simulator. That gap is one of the project’s main experimental questions.

## What exists today

The repository contains an executable RF neural simulator, scoped discovery and evidence verification, exact symbolic composition and temporal scheduling references, a Prolog supervisor with reference reciprocal communication, and a local Workbench. The new Userbench can train, export and reload small ANN networks and compare their signed-rate spike-code approximations. The measured RF transfer and portable skill bundle workflows connect a frozen teacher to a compatible compiled composite. A separate bounded generational research experiment improves research policies without an LLM, but has not demonstrated an adaptive-method advantage over its fixed-method control. The optional Signal instrument renders neural traces through lattices, geometry, audio and bytes. The separate PrismPulse adapter has been tested offline but is not included in this checkout. General autonomous assembly, heterogeneous analog composition and open-ended self-improvement remain research goals.

Read the [10 December reassessment](docs/REASSESSMENT_2026-12-10.md) and the [3 December historical evidence review](docs/RESEARCH_STATUS_2026-12-03.md) for the preceding evidence, implemented boundaries and ordered next work. The [original development DAG](docs/NSR_Development_Plan.md) remains the long-term dependency model.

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

## Full spectral follow-up

[Role-specific gate follow-up](docs/ROLE_GATE_FOLLOWUP_V1.md). [CI evidence](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48862862644): 960 anchor and 800 synaptic cases completed; the full anchor evaluation passed 480/480 and the 100 ms local contrast passed 200/200 (raw projection failed to separate development classes); both synaptic metrics passed at 333 ms. Four matched developmental runs (seeds 7,11) produced zero offspring and zero gate-pass node-ticks in both arms. Each had 1540 onset/shape first failures and 35 SNR first failures over 1575 recorded node-ticks. Calibration improved discrimination, not demonstrated growth. No threshold installed; issue #9 remains open for onset/shape and maze/task-quality diagnosis.

## Open issue status — 11 December 2026

[Issue sweep guide](docs/ISSUE_SWEEP_2026-12-11.md) · [Open issues](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues)

| Issue | Implemented boundary / remaining gate |
| --- | --- |
| [#9](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/9) Spectral gates | Independent numerical audit and measured synaptic calibration panel; developmental fork/maze calibration still required. |
| [#17](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/17) Knowledge induction | Native follow-through and evidence-backed learned recipes exist; repeated measured causal motif induction and reviewed rollback remain. |
| [#18](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/18) Composition | Compartment regressions and measured decoded-bit reuse; heterogeneous native propagation and broader isolation remain. |
| [#89](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/89) Public observation | Opt-in, allowlisted static local export; no public deployment, live projection or sensor collection. |
| [#90](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/90) Distributed research | Same-host fleet and LLM-free generational research; remote worker lease/dropout acceptance and deployment remain. |
| [#87](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/87) Mailbox | Existing transport; recent response and actual service status unconfirmed. |

CI run [48703010091](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48703010091): all 108 synthetic cases and 160 measured synaptic cases completed and passed independent numerical replay. Maximum synthetic discrepancy 3.55e-15. The raw target-projection metric did not separate the 100 ms development classes. Local contrast separated both windows and classified 40/40 evaluation rows at each window; raw projection also classified 40/40 at 333 ms. These finite controlled-spike findings do not certify developmental gates. Five new unit tests and three existing partition regressions passed. All six triggered workflows succeeded; PR #113 merged.

## Current research goals

Distinguish the architectural scheduler (constructs and schedules computational structures) from the research scheduler (chooses experiments). The latter supports the former. The physical evidence track and the proposed temporal reference track can advance in parallel; physical promotion remains gated by evidence.

Prioritize measured heterogeneous composition, scoped specialist selection, and reconstruction/release/reuse with matched controls. Expand teacher transfer beyond OR and retain failures; test conditional research procedures on partial-knowledge discovery rather than simply repeating the tiny three-weight optimization benchmark. Strengthen the durable question lifecycle and review spectral calibration and hidden cross-boundary interference (issues #9, #17, #18). Keep the [context-switch campaign](docs/CONTEXT_SWITCH_V1.md) and historical G0–G7 gates ([November agenda](docs/research_agenda_2026-11-29.md)) intact. Confirm fleet deployment separately (issues #89, #90); the successful owner-run VPS experiment does not prove a continuous service is online. Preserve source pins and output folders. Execution success does not certify a scientific claim.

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
| [compiler/](compiler/) | Goal-directed synthesis, temporal scheduling, independent verification and reuse studies |
| [research/](research/) | Bounded campaigns, pretrained skills, measured transfer, portable bundles and fleet operation |
| [supervisor/](supervisor/) | Scoped symbolic evidence, obligations and reciprocal exchange |
| [workbench/](workbench/) | Local research UI, userbench, query console and launcher |
| [experiments/](experiments/) | Protocol implementations, plans, validators and versioned results |
| [tests/](tests/) and [combined runner](run_all_tests.py) | Regression suites alongside legacy root-level tests and component-local tests |
| [docs/](docs/) | Research decisions, protocols and findings |

## Partial knowledge and Debian VPS research (V1)

The additive [partial-knowledge reference and Debian mailbox guide](docs/PARTIAL_KNOWLEDGE_VPS_V1.md) describes finite incomplete Boolean contracts, targeted probes and an opt-in bounded research worker. Existing physical promotion and source-pin gates are unchanged. No public command endpoint or automatic source update is introduced.

## Persistent VPS research workers

The [VPS fleet runbook](docs/VPS_FLEET_V1.md) covers the local worker pool, verified partial-knowledge jobs, and authenticated native SWI-Prolog status access over SSH. It also covers opt-in idle composite practice and the separate observer and owner sign-in pages.

## Current consolidation

[Command-line cheatsheet](CHEATSHEET.md) · [Portable RF skills](docs/RF_SKILL_BUNDLE_V1.md) · [Generational research](docs/GENERATIONAL_RESEARCH_V1.md) · [10 December reassessment](docs/REASSESSMENT_2026-12-10.md) · [Native evidence follow-through](docs/NATIVE_FOLLOWTHROUGH_V1.md).

## Prolog vicarious learning workbench

[Learning workbench](docs/VICARIOUS_LEARNING.md) compares direct experiments with borrowed NSR circuit observations, retains conflicting witnesses, and proposes the next discriminating input. Offline exact two-input reference demo and scoped evidence-ledger adapter; no physical claims or automatic controller admission.
