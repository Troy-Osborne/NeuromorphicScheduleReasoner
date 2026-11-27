# Neuromorphic Schedule Reasoner

**Research programme: autonomous discovery, synthesis and composition of computational subnetworks**

*V2.5 experimental substrate · Conditional Microcircuits V0 · Research status: 28 November 2026*

The Neuromorphic Schedule Reasoner (NSR) investigates how a machine can acquire explicit knowledge of computation itself: discover what unfamiliar subnetworks do, learn the conditions under which their behaviour is reliable, infer how they can be composed, and construct new computational systems to meet previously unseen requirements.

The long-term objective is **general adaptive reasoning through a recursively extensible library of understood computational structures and their construction grammars**. Rather than train a single monolithic model for every task, NSR aims to learn the functions of individual subnetworks, map larger patterned composites, and use that knowledge to design, execute, study and improve systems for new tasks.

The current implementation combines a developmental resonate-and-fire substrate in Python/PyTorch with a symbolic research and reasoning layer in SWI-Prolog. The oscillator implementation is an experimental computational material, not the entirety of the architecture. Its consistency is needed to make experiments and counterfactual twins meaningful; the long-term architectural objective is independent of the success of any single oscillator configuration.

**Status:** experimental research infrastructure with owner-tested logical rewrites, initial physical Boolean primitives and measured edge interventions. Reliable physical composition, functional learning, autonomous developmental synthesis and general adaptive reasoning are not yet demonstrated.

**Current research frontier:** learn and retain functional contracts for small subnetworks, make their interfaces composable, and use Prolog to decide when computation should contract, expand, fork, specialise or be pruned. The immediate objective is a closed discovery–prediction–construction–measurement loop, not a larger monolithic network.

## The research vision

A conventional trained network embodies much of its computational knowledge implicitly in its parameters. NSR aims to also represent knowledge *about* the network explicitly, including:

- **Function:** what a subnetwork computes, and which inputs, outputs and contexts define that function.
- **Structure:** which internal patterns and dependencies contribute to its behaviour, as established through interventions.
- **Equivalence:** which structurally different subnetworks perform the same function, and under what conditions.
- **Composition:** which connections, representations and schedules preserve the behaviour of known components and produce a predictable higher-order function.
- **Construction:** reusable grammars that compile, assemble, grow or rewrite families of computational structures.
- **Evidence:** observations, competing hypotheses, counterexamples, limitations and provenance that justify or invalidate each item of knowledge.

The intended expert machine should use this knowledge to reason about **composites that have not yet been constructed**. It should infer a suitable subnetwork from a task specification, predict its behaviour, construct candidates, compare predicted and measured outcomes, and learn from the discrepancy.

A simple early example is discovering a two-input Boolean function from experiments, then using it as a known component of a previously unbuilt circuit. A later system might reason about parameterised families of circuits, temporal and recurrent functions, adaptive memory, or embodied perception and action. Functional completeness in a small logic domain would be a useful milestone, not proof of general intelligence.

## Intended architecture

```mermaid
flowchart TD
    A["Task specification / unexplained behaviour"] --> B["Prolog expert machine and REPL"]
    B --> C["Hypothesis formation and experiment planning"]
    C --> D["Candidate generation: compile, compose, grow, rewrite"]
    D --> E["Substrate executor: live candidates and matched twins"]
    E --> F["Observation and intervention ledger"]
    F --> G["Functional / structural knowledge induction"]
    G --> H["Versioned subnetwork contracts and composition knowledge"]
    H --> I["Construction and rewrite grammars"]
    I --> B
    H --> B
    G --> C
```

*Target architecture. The complete autonomous loop is not yet implemented.*

### Subnetwork boundaries and patterned composites

Subnetworks are intended to have explicit identities, internal boundaries, typed interfaces and behavioural contracts. A composite is itself a subnetwork, so knowledge can be built recursively without having to rediscover the internals of every component.

Before compiling or growing a composite, Prolog should be able to infer its expected behaviour, check compatibility, and select a suitable construction or schedule. After execution, observations may confirm the prediction, expose an interaction, or suggest a better candidate. The boundary is a unit of abstraction and evidence, not merely a software module.

The approved zero-interference invariant permits local training within a specialist, followed by freezing; gradients must not flow between specialists, and composition is intended to occur through binding at rendezvous rather than merging weights ([invariant decisions](docs/invariant_decisions.md)). Boundary preservation alone is not proof of non-interference: shared state, global policing, resource contention, feedback, representation compatibility and timing all need explicit checks.

### Autonomous knowledge induction and experimentation

The aim is to move from human- and LLM-authored experiments towards an expert machine that can:

1. Maintain competing functional and structural hypotheses.
2. Select discriminating experiments and construct candidates from known components and rewrite grammars.
3. Execute independently measured shadow twins with explicit interventions and matched initial conditions.
4. Induce new functions, conditions, dependencies and construction rules from observations.
5. Compare candidates using task-relevant performance, generalisation, prediction error, compression, robustness and resource use where appropriate.
6. Preserve validated knowledge and retain counterexamples; revise dependent knowledge when supporting evidence changes.

An LLM is currently a development aid, not the intended permanent source of inference or scientific authority. The direction is towards a Prolog expert machine and REPL through which researchers and the machine can formulate experiments, query knowledge, infer constructions and refine grammars. Human review remains the gate for changes to the research code and governing rules.

Scientific discipline is an enabling mechanism for useful discoveries, not a substitute for them. A passing test is evidence for a specific claim; the desired result is knowledge that improves the machine's ability to discover, predict, compose and adapt.

## Current state

Snapshot: [main at 38f8e1d](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/commit/38f8e1d4b2c08868ef6954e570e5278bc9bdf933), following merges #21 (integrity), #7 (vision), #22 (conditional microcircuits), and #6 (functional discovery). A tree comparison with the repaired baseline be91b12 found all 135 pre-existing file blobs unchanged by #22 and #6, including 64 result-related files. These latest merges added 11 files. The new prototypes are exploratory despite being merged.

| Area | Evidence and status |
| --- | --- |
| Experimental foundation | Owner reports 12/12 existing test groups passed; 4/4 experimental integrity checks, 13/13 subnetwork contract tests, 17/17 inducer tests. Corrected timebase, expected noise variance, deterministic probe isolation and structural validation implemented; corrected spectral ratio needs developmental calibration. |
| Exact functional discovery | 7/7 Python reference tests and 8/8 Prolog microcircuit tests passed locally. Finite predefined grammar search identifies Boolean functions and context-dependent insertion; equivalence over the declared finite domain is checked exactly. |
| Physical functional primitives | Provisional identity A, OR and AND with fixed carrier encoding, one seed and limited amplitude/phase conditions. No evidence yet of a learned physical Boolean function. |
| Independent interventions | Edge ablations executed separately from matched tensor initial states; OR becomes A or B as predicted. General RNG-aware checkpointing and validated raw-evidence import remain open. |
| Composition and rewrites | Exact reference contraction, fork and pruning preserve truth tables; physical relay insertion fails in some contexts. Structural validity does not guarantee behavioural compatibility. |
| Learning and development | Positive reinforcement damaged an already-correct AND; signed-error arm received no error signal. Forced fork/kill and targeted metabolic pruning implemented, but no autonomous function-directed growth demonstrated. |
| Prolog expert machine | Auditor, inducer, kernel, transpiler, structural contracts and finite truth-table planners exist. Planning is not yet connected to a validated executor; existing macro promotion still uses inferred twin accuracy and nominal guarantees. |
| Cellular patterning | Synchronous grid reference with neighbour-triggered conditional operations; not a physical cellular microcircuit array. |
| Long-term architecture | Recursive compositional knowledge, induced rewrite grammars, adaptive reasoning and efficient large-scale execution remain research objectives. |

## Latest results: Conditional Microcircuits V0

Source: [protocol and commands](docs/conditional_microcircuits_v0.md), [PR #22 experimental review](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/22#issuecomment-7228557306), owner-supplied raw JSON smoke artifacts. Results below describe executions of these specific simulations, not hardware experiments or biological demonstrations.

### Exact reference: function discovery, conditional expansion and contraction

The initial one-gate AND model correctly explains 12/12 normal-context observations, but fails 2/4 exceptional rows. With 14 observations, the selected three-gate OR insertion fits all training rows but fails one of two withheld rows. On all 16 observations, a three-gate XOR insertion matches the full truth table:

```
event = north AND east
extended = a XOR event
output = extended AND b
```

The extension preserves ordinary AND when the trigger is inactive, modifying only the exceptional contexts that need extra computation. Retaining competing hypotheses and selecting a discriminating experiment is more informative than promoting a minimum-cost fit prematurely. The final 16/16 fit is exhaustive verification, **not** held-out generalisation. The candidate grammar was supplied in advance, not autonomously induced.

- Single threshold unit: 0/12 errors in normal contexts, 4/16 errors over the full domain. The full target is not linearly separable (fix b=e=1 to obtain XOR).
- Exact fork/prune/simplify: gate counts 3 → 4 → 2 → 1, all 16 rows unchanged. De Morgan contraction reduces a four-gate expression to a single AND.
- Synchronous 8×8 grid: neighbour-sensitive model differs from context-blind AND in 8, 4, 2, 1, then 0 cells in the first five generations in the defined initial pattern. This illustrates transient local effects, not persistent emergent complexity.

### Physical primitives and causal dependencies

The screening artifact contains 288 distinct trials: 3 candidates × 4 inputs × 2 amplitudes × 2 phases × 6 intervention arms, seed 0. The output is decoded as 1 at six or more spikes in a 300 ms measurement window following 200 ms settling. Input carrier 45 Hz; amplitudes 0.4/0.85; phases 0/π/2. The bias channel is a continuously driven carrier, not a DC bias. AND was tested separately in the learning experiment with four held phase/amplitude combinations.

| Observed function (row order 00,01,10,11) | Weights from A,B,bias | Measured result |
| --- | --- | --- |
| Constant zero 0000 | 0,0,0 | 16/16 live contexts silent; all intervention arms silent |
| Identity A 0011 | 2,0,0 | 16/16 live contexts; A removal changes 8/16 bits and yields 0000; B removal is a no-op |
| OR 0111 | 2,2,0 | 16/16 live contexts; A removal yields B (0101); B removal yields A (0011), each 4/16 changes |
| AND 0001 | 1,1,−0.5 | 16/16 held contexts in no-reward arm; negative rows 1–5 spikes, positive rows 7–14 spikes |

These are **provisional physical function observations**, not certified composable contracts. Inputs shared carrier phase/amplitude within each trial; independent phases, mismatched amplitudes, histories, noise and more seeds remain untested. The AND bias has not yet been ablated. The margin around its six-spike decision threshold is narrow.

### Counterexamples that should guide architecture

| Experiment | Observation | Research implication |
| --- | --- | --- |
| Insert relay into A pathway | Identity falls to 10/16 correct, OR to 13/16. For identity with A active, downstream spikes fall from 10/9/17/24 to 2/2/5/8 across the four contexts. | Boolean decoding does not imply signal-level compatibility. Study regenerative interfaces and measured downstream drive, not just logical equivalence. |
| Same-carrier fork of output, then kill child | Original identity and OR output unchanged in all 16 contexts per arm. | Useful non-interference observation, but no downstream consumer is rerouted; not evidence of substitution or function-preserving intermediate forking. |
| Signed-error reward on AND | 16/16 test correct, all 32 training dopamine signals zero, weights unchanged. | Already-correct initial configuration; no evidence of error correction. |
| Positive-correct reward on AND | 8 nonzero rewards; 14/32 training errors; test falls to 10/16 (62.5%); weights change from (1,1,−0.5) to approximately (1.3666,1.3666,−0.1334). | Reinforcing successful activity can destroy selectivity and weaken inhibitory functionality. Test error-driven, sign-aware and contract-preserving adaptation from imperfect initial circuits. |
| Growth enabled vs disabled | Zero qualifying gates and zero forks in all 45 ticks under both input and projection metrics. | No evidence of autonomous useful growth under this protocol; do not infer impossibility of growth. |
| Targeted low-energy pruning | Output viability decays below 0.1 at tick 3, enters ERA and loses three edges at tick 4; normal-energy control survives, under both metrics. | Controlled metabolic removal works; no demonstrated recognition of computational redundancy. |

Training counts the initial 300 ms whereas evaluation settles for 200 ms before counting 300 ms. This is a V0 protocol limitation to correct in a successor, not a reason to overwrite these measurements.

**Provenance:** owner-reported Windows local executions, Python 3.12.4, PyTorch 2.15.0+cpu. Both smoke JSON artifacts have seed 0 and null Git revision (ZIP checkout) with source SHA-256 fingerprints. The reviewer inspected uploaded records and recomputed screening/learning summaries, not a new execution. Raw smoke files are not in the repository as of this update; archive them unchanged before treating the observations as durable machine-ingestible evidence.

| Uploaded artifact | SHA-256 |
| --- | --- |
| microcircuit_substrate_smoke_v0.json | `685885a771b09cfe75441dcdca2e881d6ee6f476d2caf907ac911b1a2eb81ae9` |
| microcircuit_learning_growth_smoke_v0.json | `f3c01427f92479babe97617af3a48a95f03de61280a95b3654558d21557f44c8` |

## Immediate deliverables

The next milestone is **one evidence-backed compositional discovery loop**. Prioritise small executable results; temporal learning, maze benchmarks and large-scale optimisation need not block it.

| Order | Deliverable | Acceptance evidence |
| --- | --- | --- |
| D0 | Reproducible experimental execution | Add the three new test suites to the runner; eliminate accidental overwrites; validate complete unique trial manifests and source/config/initial-state provenance; reject malformed summaries. Archive V0 raw data with protocol and fingerprints. |
| D1 | Versioned primitive library | Independently reproduce identity, OR and AND on fresh seeds, independently varied port phases/amplitudes and input histories; record continuous spike/RMS margins, bias and connection ablations, failure domains, and typed interfaces. Screen NOT/NAND/NOR/XOR after basic interfaces are established. |
| D2 | Regenerative physical interfaces | Compare direct and cascaded identity with fixed, predeclared relay alternatives and controls; freeze chosen parameters before holdout; demonstrate stable full tables for at least a two-stage physical composite without external per-gate Boolean decoding, or retain a scoped counterexample. Measure signal delivery, latency and resource cost. |
| D3 | Functional structural plasticity | Fork an intermediate with an actual downstream consumer, reroute it, compare matched live/twin outcomes; test pruning redundancy and insertion/guarded extension while preserving established default functionality. |
| D4 | Actual functional learning | Use imperfect starts and identical train/evaluation windows, compare no-reward and adaptive arms with paired initial states; require improved held-context performance and no regression of previously retained functions. Keep failure outcomes. |
| D5 | Prolog-controlled discovery and construction | Import independently verified raw evidence, retain competing hypotheses and context limits; have Prolog request a discriminating trial, infer a function, predict an unbuilt composite, execute it, verify/falsify prediction and retain the contract or counterexample. |
| D6 | Conditional developmental grammar and cellular patterns | Compare learning, forking, insertion, pruning and contraction as competing responses to functional failure/complexity. Establish neighbour-triggered exceptions in the exact reference and then physical microcircuits using verified interfaces. |

D0–D2 are the immediate critical path. D3–D5 may proceed in parallel once their prerequisites are available. The exact reference is an independent oracle for the logical behaviour, not a substitute for physical evidence. A failure to meet an acceptance criterion is an experimental result, not permission to silently retune the protocol.

### Longer-term direction

Once the discovery loop works, infer reusable structural and functional rewrite grammars, test equivalence and substitutions within larger patterned composites, add time-dependent functions and recurrence, and extend to embodied cognition and larger systems. Keep a path to sparse/event-driven execution without compromising boundaries or knowledge. The long-term research objective remains general adaptive reasoning, not Boolean gate optimisation alone.

## Cumulative research findings worth retaining

The following is a compact synthesis of recorded results and source-level findings. These are historical measurements or scoped mechanism observations, **not independently reproduced results**. Links lead to the relevant protocols and artifacts so researchers can assess the configurations, limits and provenance.

| Research question | Meaningful finding | Interpretation and boundary |
| --- | --- | --- |
| Can spikes arrive at controlled relative times? | Delay regression tests cover exact delivery latency, zero-delay equivalence, matched versus unmatched coincidence, inheritance and cleanup on slot reuse. | Useful mechanism-level evidence; not a demonstration of autonomously learned temporal logic. [Tests](test_axonal_delay.py) |
| Does credit assignment respect transmission delay? | The delivered-spike eligibility option credits a delayed connection when its spike arrives; zero-delay behaviour is reported identical to the instantaneous rule. | Use delivered eligibility for delay-dependent experiments; the old default is instantaneous. [Findings](docs/elig_presynaptic_fix.md) |
| Does a populated frequency pool imply a functional channel? | Anchor-routed sweep: **0/30** G-action passes. The documented 54 Hz pool had 15 nodes, but its upstream inhibitory sources emitted no spikes during the relevant probe. | A populated pool can be functionally unreachable; test connectivity, drive and actual output separately. [Diagnosis](docs/anchor_pool_readout_diagnosis.md) · [Results](experiments/results/g_action_anchor_sweep.summary.json) |
| Can routing alone fix developmental recruitment? | In one carrier-ladder seed, carrier-matched stimulation restored activity in tuned children, but neither it nor inherited onset baselines produced reproduction from higher-carrier descendants. | Routing starvation and onset-trigger limitations are distinct. This is a scoped diagnostic under the historical legacy-SNR gate; fork-stage counts conflate parent events and offspring. [Findings](docs/starvation_fix_findings.md) |
| Can local wiring improve the response of an existing pool? | In the targeted v2 probe, sibling coupling gave on-target RMS ≈2.90 versus ≈0.16 for inherited wiring and no observed false positives; all 36 expanded factorial runs failed the complete G-action gate. | Worth investigating as a targeted stimulation response. The v2 route depends on the target class, so it does **not** establish independent selectivity. [Findings](docs/growth_selectivity_application_status.md) · [Results](experiments/results/g_action_factorial3.summary.json) |
| What information survives the reservoir readout? | Fixed reservoir, 333 ms, nominal −10 dB: node RMS readout ≈32.0%, node quadrature readout ≈90.7%, raw-input Fourier readout ≈97.7%. At high drive, seeded carrier responses became nearly indistinguishable. | Readout choice and input amplitude matter; oscillation alone is not evidence of useful computation. Absolute SNR and reset independence require correction. [Readout findings](docs/tempo_readout_only_findings.md) · [333 ms summary](experiments/results/tempo_readout_fixed_drive0p05_win333_quad.summary.json) |
| Does added nonlinear complexity help stationary tone classification? | Historical fixed linear control ≈97.0% versus substrate ≈90.7%; validation-selected trained nonlinear ≈86.7% versus trained linear ≈92.0% (333 ms, nominal −10 dB, 3 seeds). | Simpler signal-processing references are strong. The matched control incorrectly activates inactive slots, uses different integration, and trained model initialisations differ. Do not regard substrate selection as settled by these comparisons. [Control](docs/substrate_decision.md) · [Specialist gate](docs/first_gate_result.md) |
| Can the spatial maze decoder turn observations into useful actions? | Held2 Protocol C: 2,400 episodes; all five substrate arms selected north and had zero success; the linear controls failed the required margin over random. Broadcast Protocol D restored observation-dependent moves, but had 0/20 successes and no forks. | Decoder and routing failure, not a valid general conclusion about navigation capability or growth. [Protocol C](docs/maze_claim_C_result.md) · [Protocol D](docs/protocol_D_dev_gates.md) |
| Is decaying dynamical state enough for this maze task? | Measured state influence fell to 1% after six decisions in the documented configuration. On 9×9 calibration layouts, the memoryless linear policy achieved 3.5%, a 0.9-retention filter 22.1%, and explicit 4/8-observation windows 34.8%/37.4%. | Distinct recent observations are valuable in this particular partially observable task. This supports exploring explicit episodic memory alongside dynamical state, not a universal claim about neural memory. [Memory study](docs/maze_memory_interface.md) |
| Can symbolic knowledge be retained selectively? | Current inducer refuses promotion without measured live accuracy; the MDL formula penalises single occurrences and rewards sufficiently repeated motifs in its abstract model. Lease renewal is scoped to relevant evidence. | Useful safeguards, but exact node-ID path matching prevents ordinary cross-target repetition; measured twin evidence and functional guarantees are still missing. [Migration history](docs/prolog_migration_plan.md) · [Implementation](meta_inducer.pl) · [Tests](test_inducer.pl) |

Additional negative results are valuable when kept in context: the initial trained-specialist pass was superseded after validation selection, G-action has no demonstrated successful complete gate, and the Arnold-locking script remains a screening mechanism rather than convincing evidence of general rendezvous or phase-locking capability. The committed baseline G-action artifact contains ten broadcast records; anchor experiments are separate. Do not pool overlapping experiments as independent replications.

## Open issues and experimental integrity

All 13 tracked research issues #8–#20 remain open as of this review. Five have tested partial implementations from [PR #21](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/21); the other eight retain substantive outstanding work. No full issue meets every original acceptance criterion yet. #8 and #11 are closest to closure; their narrow timing/noise implementation tasks are done, but corrected reruns and remaining requirements have not been completed. Do not close broad research issues merely because unit tests passed.

| Issue | Status / remaining acceptance work |
| --- | --- |
| [#8](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/8) Probe timebase | Corrected and regression tested; versioned frequency rerun, ambiguous pools/ties and phase provenance remain. |
| [#9](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/9) Spectral energy | Corrected projection/residual ratio added and tested; legacy invalid metric remains for historical reproduction. Calibrate gate thresholds and rerun before claiming useful growth. |
| [#10](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/10) Independent trials | Deterministic probe isolation and matched tensor-state interventions demonstrated; general snapshots with scalar/config/RNG coverage and intervention provenance remain. |
| [#11](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/11) Tempo noise | Expected noise power and train-only majority corrected; realised SNR recording and versioned benchmark reruns remain. |
| [#12](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/12) Matched controls | Open: active-node masks, matched integration, initialisation and feature regularisation, calibrated stimulus and fresh trials. The historical substrate decision is reopened, not reversed. |
| [#13](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/13) Routing | Open: separate target-conditioned diagnostic stimulation from blind classification. |
| [#14](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/14) Developmental diagnostics | Open: actual child counts, pre-rewrite gate snapshots, phase-continuous vs abrupt transitions and independent locking reference. |
| [#15](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/15) Maze | Open: matched metabolism/growth controls, observation-dependent decoder and fresh held-out evaluation. Deferred behind non-temporal composition. |
| [#16](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/16) Manifest integrity | Open: reject duplicates, incomplete or incompatible records and mixed configurations; safe resume and artifact aggregation. Immediate D0 dependency. |
| [#17](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/17) Symbolic induction | Partial pilot progress, but canonical motifs, independently measured promotion, evidence-backed guarantees and epistemic rollback remain. |
| [#18](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/18) Contracts | Structural boundary validation repaired and 13 tests passed; signal compatibility, behavioural isolation, persistent lineage and substitution outstanding. Physical relay failures provide direct motivation. |
| [#19](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/19) Dynamics/resources | Open: weight bounds and inhibition semantics, numerical stability, global policing, resource accounting and scaling. |
| [#20](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/20) Functional Discovery V0 | Open: PR #6 is merged but not fully validated; driven replay, raw trial import validation, context-dependent outputs, matched initial states and planner/executor integration. |

Historical audit baseline: [7b0b8c2](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/commit/7b0b8c265b1cac81b63da38b5b1398e6dcef2563). The legacy frequency probe used 1000/dt rather than 1/dt, producing 0.045/0.054 Hz instead of 45/54 Hz; old classifications are invalid for the intended stimulus. The old spectral ratio subtracted unnormalised Fourier power from time-domain energy; old tempo SNR was approximately 3 dB too optimistic; old probes inherited gain/eligibility state. These bugs are not grounds for deleting raw history. [Repair details](docs/experimental_integrity_repairs_v1.md).

Known newly merged limitations: the main runner omits the three new test suites, Functional Discovery V0 replays only 00 and trusts summary rows, its output path can overwrite results, and the physical learning window is mismatched. These are D0/D4 work, not validated capabilities. Prolog singleton/choicepoint warnings remain after the passing regression run.

Preserve original artifacts and supersession relationships. **Epistemic rollback** means that if a measurement is invalidated, every dependent functional contract, composition rule or grammar can be reconsidered.

## Quick start

Python with PyTorch and SWI-Prolog are required for the full regression suite. From the repository root:

```powershell
python -m pip install -r requirements.txt
python run_all_tests.py --require-prolog
```

Without `--require-prolog`, a missing SWI-Prolog executable is treated as a skip. Passing the suite establishes only the behaviour covered by the tests. Until D0 integrates the new suites, run them explicitly:

```powershell
python tests/test_conditional_microcircuits.py
swipl -q -g run_tests -t halt test_microcircuit_reasoner.pl
swipl -q -g run_tests -t halt test_functional_discovery.pl
```

Current exploratory smoke experiments (choose new paths; do not reuse V0 outputs):

```powershell
python experiments/conditional_microcircuits.py --output experiments/results/local_reference_v0.json
python experiments/microcircuit_substrate_screen.py --seeds 0 --candidates null a sum_high --output experiments/results/local_physical_v0.json
python experiments/microcircuit_learning_growth.py --seeds 0 --tasks and --output experiments/results/local_learning_v0.json
```

See [Conditional Microcircuits V0](docs/conditional_microcircuits_v0.md) for the full protocol. The separate [Functional Discovery V0](docs/functional_discovery_v0.md) runner (PR #6) needs #20 hardening; never overwrite a previous result.

Historical diagnostic entry points (not corrected claim protocols; use new output paths):

```powershell
python experiments/fork_gate_diagnostic.py --seeds 0 --output experiments/results/local_fork_diagnostic.jsonl
python experiments/arnold_locking.py --output experiments/results/local_arnold_locking.json
python benchmark_maze.py --arms random oracle_bfs --split dev --seeds 0 --output experiments/results/local_maze_smoke.jsonl
```

Do not overwrite tracked historical outputs or use the consumed held-out layouts to tune corrected methods. See the [experiment registry](docs/experiment_registry.md) (a partial historical index), [review notes](docs/REVIEW_NOTES.md) and [results directory](experiments/results/) for the accumulated research artifacts.

## Repository map

| Location | Responsibility |
| --- | --- |
| [symplectic_rf.py](symplectic_rf.py) | Oscillator execution, local state, plasticity, delays, development and telemetry |
| [morpho_kernel.pl](morpho_kernel.pl) | Morphogenetic rules, black-box contracts and leases |
| [meta_inducer.pl](meta_inducer.pl) | Telemetry ingestion, motif extraction and promotion |
| [auditor.pl](auditor.pl) | Epistemic and economic gates |
| [transpiler.pl](transpiler.pl) | Symbolic configuration to Python compilation |
| [subnetwork_contracts.pl](subnetwork_contracts.pl) | Exploratory subnetwork boundaries and compatibility |
| [functional_discovery.pl](functional_discovery.pl), [microcircuit_reasoner.pl](microcircuit_reasoner.pl) | Finite hypothesis enumeration, discriminating experiments and exact guarded rewrite checks |
| [experiments/conditional_microcircuits.py](experiments/conditional_microcircuits.py) | Exact reference search, contraction, fork/prune, conditional insertion and cellular grid |
| [experiments/microcircuit_substrate_screen.py](experiments/microcircuit_substrate_screen.py), [experiments/microcircuit_learning_growth.py](experiments/microcircuit_learning_growth.py) | Physical primitive screening, interventions, reward and development pilots |
| [experiments/trial_state.py](experiments/trial_state.py) | Independent deterministic probe copies |
| [maze_env.py](maze_env.py), [benchmark_maze.py](benchmark_maze.py) | Partially observable embodiment benchmark |
| [experiments/](experiments/) | Baselines, diagnostics, experiments and stored outputs |
| [tests/](tests/), [run_all_tests.py](run_all_tests.py) | Regression and mechanism checks (including root-level test files) |
| [docs/](docs/) | Research decisions, protocols, diagnoses and results |

## Evidence and collaboration

An implemented mechanism, a synthetic demonstration, an exploratory result, a replicated measurement and a validated architectural capability are different levels of evidence. Record code revision, source and configuration hashes, initial state, seeds, protocol, interventions, environment and complete outcomes. Distinguish unavailable evidence from a negative result. Preserve raw data and counterexamples; do not silently revise measurements or mix protocols.

Current research priorities supersede the ordering of some earlier planning notes, which remain available as historical records. In particular, autonomous non-temporal functional induction and predictable composition take priority over proving oscillatory superiority on stationary tone classification.

The central research question is whether a machine can progressively acquire reliable knowledge of computational building materials, reason about new arrangements before constructing them, and use the results of its own experiments to extend that knowledge. The ultimate objective is not simply a larger neural network, but an increasingly capable, adaptive system for **discovering and constructing computation**.
