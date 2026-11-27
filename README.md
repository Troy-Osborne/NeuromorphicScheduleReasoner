# Neuromorphic Schedule Reasoner

**Research programme: autonomous discovery, synthesis and composition of computational subnetworks**

*V2.5 experimental substrate · Research direction updated 28 November 2026*

The Neuromorphic Schedule Reasoner (NSR) investigates how a machine can acquire explicit knowledge of computation itself: discover what unfamiliar subnetworks do, learn the conditions under which their behaviour is reliable, infer how they can be composed, and construct new computational systems to meet previously unseen requirements.

The long-term objective is **general adaptive reasoning through a recursively extensible library of understood computational structures and their construction grammars**. Rather than train a single monolithic model for every task, NSR aims to learn the functions of individual subnetworks, map larger patterned composites, and use that knowledge to design, execute, study and improve systems for new tasks.

The current implementation combines a developmental resonate-and-fire substrate in Python/PyTorch with a symbolic research and reasoning layer in SWI-Prolog. The oscillator implementation is an experimental computational material, not the entirety of the architecture. Its consistency is needed to make experiments and counterfactual twins meaningful; the long-term architectural objective is independent of the success of any single oscillator configuration.

**Status:** experimental research infrastructure, not a demonstrated general reasoner, autonomous scientist or universal adaptive framework.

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

## Current implementation and priorities

| Area | Current state | Next objective |
| --- | --- | --- |
| Dynamical substrate | Resonant states, spike propagation, local error, eligibility/gain updates, metabolism, forking and pruning implemented | Establish reproducible functional behaviour, state snapshots and calibrated measurement |
| Shadow twins | Symbolic promotion interface exists; twin accuracy is currently derived from a supplied margin | Independently execute matched interventions and record paired outcomes |
| Functional knowledge induction | Telemetry ingestion, path extraction and a small MDL model implemented | Identify unknown non-temporal functions from observations; canonicalise motifs independently of node IDs |
| Subnetwork contracts | Exploratory boundary and port checks implemented | Evidence-backed assumptions and guarantees; verify composition and non-interference |
| Expert machine | Prolog auditor, inducer, kernel and transpiler present | Close the experiment-planning, execution and induction loop |
| Compositional synthesis | qFHRR binding/unbinding primitives and predefined compilation templates | Infer and construct a novel composite from known components; compare prediction to actual behaviour |
| Rewrite grammars | Prescribed developmental operations implemented | Represent, evaluate and eventually induce reusable construction rules |
| General adaptive reasoning | Long-term objective | Accumulate functional and compositional knowledge across increasingly expressive tasks |

### Development sequence

- **Now:** repair experiment integrity and settle a consistent substrate interface; demonstrate complete reset/replay, independently measured twins, and autonomous induction of a small non-temporal function.
- **Next:** build a persistent observation ledger and typed functional contracts. Give Prolog control over experiment selection, candidate evaluation and inference. Predict an unbuilt composite, compile or grow it, verify it, and retain its construction as knowledge.
- **Then:** generate competing composites and learn parameterised construction and rewrite grammars; explore functional equivalence and substitutions that preserve contracts.
- **Later:** extend to time-dependent functions, recurrence, episodic memory, embodied tasks and larger systems. Optimise sparse/event-driven execution when the composition model and resource requirements are better understood.

Temporal learning and large-scale efficiency are deliberately not immediate prerequisites for non-temporal discovery. There should nevertheless be a credible path to scaling known composites; current dense matrices and colony-wide operations are acknowledged limitations.

An additive [Functional Discovery V0 draft (PR #6)](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/pull/6) proposes a three-node substrate pilot, measured edge-removal twins and a Prolog hypothesis planner over all 16 two-input Boolean truth tables. It is an exploratory branch awaiting local validation, not an established capability on main.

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

## Experimental integrity: corrections before new capability claims

A static audit of main (revision [7b0b8c2](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/commit/7b0b8c265b1cac81b63da38b5b1398e6dcef2563)) identified the following high-priority issues. They are **open on this baseline**; the README does not change the implementation or rewrite old evidence.

| Issue | Consequence / required action |
| --- | --- |
| [Frequency-shift probe](experiments/frequency_shift_task.py) uses `1000 / dt` although dt is in seconds | Stimuli labelled 45/54 Hz are actually 0.045/0.054 Hz. Invalidate classification from the affected implementation, not its correctly timed growth-stage drive. |
| [Legacy spectral metric](symplectic_rf.py) subtracts unnormalised Fourier power from time-domain energy | Legacy SNR saturates spuriously; replace with a calibrated projection/residual measure and retest growth gates. |
| [Probe reset](experiments/frequency_shift_task.py) does not restore eligibility/gain state | Independent probes and train/test reservoir trials may carry state forward. Restore full snapshots and test order independence. |
| [Tempo generator](experiments/tempo_reference_baselines.py) treats unit-amplitude sine as unit power | Nominal SNR is approximately 3.01 dB too optimistic. Correct scaling and report measured SNR; historical paired comparisons share the generator. |
| [Matched linear control](experiments/linear_matched_control.py) drives inactive slots and uses different integration | Use identical active-node selection and a matched discrete integrator; repeat before deciding which substrate is appropriate. |
| [Targeted v2 routing](experiments/g_action_feasibility.py) uses the true target to select driven nodes | Keep as an intervention diagnostic; use label-independent routing for functional classification. |
| [Carrier-ladder counts](experiments/carrier_ladder_diagnostic.py) count reproductive parents, not individual offspring | Separate event counts from child counts; recompute where raw events are available, otherwise rerun. |
| [Maze benchmark](benchmark_maze.py) changes metabolism with the growth flag, rewrites before decoding, and resumes without checking configuration compatibility | Match non-growth processes, decode against the measured topology, and reject mixed or incomplete manifests before inference. |

Also address phase-discontinuous frequency shifts, external versus internal phase-locking measurement, identical initialisation for trained controls, hard-coded macro guarantees, slot reuse/lineage, and shared policing before making claims about reliable composition.

These findings do not erase the historical data. Preserve the artifacts and the exact conditions under which they were generated. Corrected runs should have new protocol identifiers, explicit relationships to superseded evidence and fresh held-out splits where needed. The aim is to enable **epistemic rollback**: identify and revise derived contracts, hypotheses or grammars when an underlying measurement is invalidated.

## Quick start

Python with PyTorch and SWI-Prolog are required for the full regression suite. From the repository root:

```powershell
python -m pip install -r requirements.txt
python run_all_tests.py --require-prolog
```

Without `--require-prolog`, a missing SWI-Prolog executable is treated as a skip. Passing the suite establishes only the behaviour covered by the tests.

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
| [maze_env.py](maze_env.py), [benchmark_maze.py](benchmark_maze.py) | Partially observable embodiment benchmark |
| [experiments/](experiments/) | Baselines, diagnostics, experiments and stored outputs |
| [tests/](tests/), [run_all_tests.py](run_all_tests.py) | Regression and mechanism checks (including root-level test files) |
| [docs/](docs/) | Research decisions, protocols, diagnoses and results |

## Evidence and collaboration

An implemented mechanism, a synthetic demonstration, an exploratory result, a replicated measurement and a validated architectural capability are different levels of evidence. Record code revision, source and configuration hashes, initial state, seeds, protocol, interventions, environment and complete outcomes. Distinguish unavailable evidence from a negative result. Preserve raw data and counterexamples; do not silently revise measurements or mix protocols.

Current research priorities supersede the ordering of some earlier planning notes, which remain available as historical records. In particular, autonomous non-temporal functional induction and predictable composition take priority over proving oscillatory superiority on stationary tone classification.

The central research question is whether a machine can progressively acquire reliable knowledge of computational building materials, reason about new arrangements before constructing them, and use the results of its own experiments to extend that knowledge. The ultimate objective is not simply a larger neural network, but an increasingly capable, adaptive system for **discovering and constructing computation**.
