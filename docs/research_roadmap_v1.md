# NSR long-term research roadmap V1

Planning snapshot: 29 November 2026, main `25d839c1d6eb7d70703268057ee866c84d7d4b74` (merged G0–G7 agenda). This document proposes future experiments; no new execution or scientific promotion is implied. The [immediate agenda](research_agenda_2026-11-29.md) remains authoritative for current run commands. [Machine-readable design catalogue](research_roadmap_v1.json) is advisory, not a queue pack.

## Objective and milestones

**Alignment note, 1 December 2026:** This V1 snapshot remains a record of the proposed evidence sequence. The overarching objective is set by the [Founding Vision](FOUNDING_VISION.md); the milestones below are enabling steps. The [temporal compilation research track](temporal_compilation_research_track.md) restores architecture formation and resource reuse as a parallel reference-model programme. It does not change the V1 experiment catalogue, release gates, or running campaigns.

Build a system that can discover, measure, compose and revise computational structures. The first decisive demonstration is an unseen heterogeneous physical graph predicted before construction. Subsequent milestones are temporal computation with measurable advantage, useful local adaptation, experiment selection with a finite budget, recursive verified networks, and closed-loop transfer. Phases are evidence gates, not deadlines. Parallel work is allowed where prerequisites do not overlap. Existing scoped NAND/OR/calibration evidence is a starting point, not a universal contract.

## Evidence and experiment governance

- Before executing: freeze question, competing hypotheses, protocol version, code/environment/config hashes, independent sampling unit, factors, seed/layout/context split, baselines, outcome, tolerance/meaningful effect, budget and stopping rule. Keep development and held-out manifests distinct.
- Pilot on development only to estimate variance, operating range, sample size and compute; preregister fresh evaluation before seeing its outcomes. Example initial factorial grids below are proposals, not statistically powered final sample sizes. Report all arms and failed trials. A deterministic repeat is not independent evidence.
- Finite truth-table verification is exhaustive only over its declared input/context grid. For empirical comparisons report paired effect and uncertainty over independent seeds/tasks/layouts as appropriate (not individual ticks or repeated rows as independent). Report abstentions, nonfinite failures, missing records and coverage; no silent removal. For exact guarantees require proof or exhaustive declared finite domain; for stochastic claims use preregistered uncertainty and minimum effect. A failure may narrow scope or invalidate a contract.
- Keep provenance and statuses separate: proposed, ready for execution, running, executed, structurally validated, reviewed scoped support, unresolved, refuted, superseded. A successful process or validated receipt is not a scientific claim. Preserve historical wrong-timebase, SNR, unmatched-control and environment-dependent records separately; no pooling with repaired protocols.
- Store raw trajectories, state/RNG receipts, manifests, predictions registered before execution, analysis version, calibration records, claim and counterexample links. Distinguish simulated energy/resource heuristics from measured device energy. Freeze the original branch and environment for replay.
- Prefer smallest discriminatory experiment. Stop on integrity errors, nonfinite numerical states, gate failure that makes a downstream claim untestable, or declared budget exhaustion; record the reason. Do not tune on failed holdout or call viewed data fresh.

## Proposed experiment register (29 experiments)

Ready = existing entry points/pack documented in G0–G3, still conditional on local verification. Diagnostic = existing diagnostic apparatus, needs an explicit prospective grid. Design = requires protocol implementation and review; not available to queue yet.

### Phase I — Scientific foundations

#### E01 · Local integrity (ready)

Prerequisites: none.

- Hypothesis: Native/symbolic apparatus preserves complete evidence on owner machine.
- Experiment and controls: G0 quick-check and combined tests; interrupted run/resume, export and tampered receipt fixtures.
- Gate: No missing or duplicate trial keys; hash/receipt verification and local tests pass.
- Decision: Repair before any science; preserve failed logs.

#### E02 · Physical function inventory (ready)

Prerequisites: E01.

- Hypothesis: Nonconstant Boolean functions can be inferred independently of intended wiring.
- Experiment and controls: G1 discovery pack; seven candidates, three seeds, two amplitudes, four live/cut arms; reversed replay.
- Gate: All declared keys, null zero and input separation; stable nonconstant table plus raw cut effects.
- Decision: Retain unresolved/constant candidates; freeze useful ones for E04.

#### E03 · Regenerative relay (ready)

Prerequisites: E01.

- Hypothesis: Frozen fixed8 transmits at depth two without saturation or persistence.
- Experiment and controls: G2 cascade pack, depth 1/2/4/8; matched middle-edge cut, raw current and spike margin.
- Gate: Depth two all live 0/1/0 and cut 0/0/0; no near clamp; report deeper limits separately.
- Decision: If fails, diagnose current/phase/gain, do not scale.

#### E04 · Fresh primitive contract (design)

Prerequisites: E02.

- Hypothesis: Frozen useful functions survive new contexts beyond the discovery grid.
- Experiment and controls: Cross amplitude, phase and seed independently; history, quiet, rate-matched noise; live and cut; replicate NAND protocol.
- Gate: Full finite grid agreement within stated domain, repeatability, frozen margin and recovery; unknown outside domain.
- Decision: Narrow contract or reject; never retune against holdout.

#### E05 · OR composition replication (ready)

Prerequisites: E01.

- Hypothesis: Fixed8 reproduces prior OR development observations.
- Experiment and controls: G3 physical_or_v1 dev and raw verifier; native2 reference, matched cuts; separately preregister fresh contexts.
- Gate: Complete replay, predicted live/cut tables, recovery and margin; dev repeat not held-out.
- Decision: Fresh validation before OR used as general interface.

### Phase II — Compositional intelligence

#### E06 · Port compatibility (design)

Prerequisites: E03, E04, E05.

- Hypothesis: Measured sender guarantees satisfy receiver assumptions.
- Experiment and controls: Cross pulse amplitude/rate/phase, lag, fan-in and fan-out; disconnected twins; vary one interface factor at a time.
- Gate: Declare passing ranges, uncertainty and boundary failures; same behavior on matched new contexts.
- Decision: Introduce explicit adapter or restrict allowed links.

#### E07 · Unseen heterogeneous graph (design)

Prerequisites: E06.

- Hypothesis: Contracts predict a previously unbuilt NAND/OR/relay graph.
- Experiment and controls: Freeze two- and three-module topology, prediction and cut predictions before execution; complete truth table; raw spike delivery only.
- Gate: All in-scope predictions pass including cut/recovery and no prohibited interference.
- Decision: Retain disagreement, localize boundary; don't silently patch prediction.

#### E08 · Substitution and non-interference (design)

Prerequisites: E07.

- Hypothesis: Different internal realization preserves downstream behavior within contract.
- Experiment and controls: Actual consumer reroute; isolated and partitioned twins; dense shared-policing positive counterexample; matched resource scope.
- Gate: Matching output traces within frozen tolerance, unaffected observer and bounded delay; check shared resources.
- Decision: Restrict scope or use partitioned resources; record counterexample.

#### E09 · Contract-guided synthesis and reduction (design)

Prerequisites: E08.

- Hypothesis: Known rules build or simplify new functions without altering obligations.
- Experiment and controls: Synthesize mux, half adder, parity; compare hand-built, symbolic-only and contract-constrained search; check exact table then physical trace.
- Gate: All reference rows and physical obligations pass; report search trials and cost, failures too.
- Decision: Keep symbolic and physical libraries distinct.

### Phase III — Temporal computation

#### E10 · Signal representation and conversion (design)

Prerequisites: E06.

- Hypothesis: Explicit converters preserve relevant meaning and quantify information loss.
- Experiment and controls: Bit, rate, spike timing, phase and population codes; identity/no-op control; jitter/noise, channel capacity, latency; reverse conversion where defined.
- Gate: Frozen semantic equivalence or measured distortion; abstain outside supported domain.
- Decision: Choose cheapest adequate encoding per task.

#### E11 · Delay and coincidence (design)

Prerequisites: E01.

- Hypothesis: Spikes encode order and coincidence, not just count.
- Experiment and controls: Same-count inputs with permuted timing; delay lines, coincidence gate, inhibition; rate and fixed delay baselines.
- Gate: Separate order/coincidence with held-out jitter and timing margins; no future-input leakage.
- Decision: Reject timing claims if count-only control explains performance.

#### E12 · Memory and temporal logic (design)

Prerequisites: E11.

- Hypothesis: Small recurrent networks retain task-relevant history.
- Experiment and controls: Delayed XOR, latch, reset, sequence order; compare history window, leaky filter, fixed reservoir; sweep delay and distractors on dev.
- Gate: Held-out sequence-family accuracy vs matched controls; retention curve, reset and latency.
- Decision: Use explicit history if recurrence offers no advantage.

#### E13 · Fair tempo and phase benchmark (design)

Prerequisites: E01.

- Hypothesis: Native dynamics add value for nonstationary temporal tasks.
- Experiment and controls: Short stable V4 pilot, then chirp, onset, phase shift and mixed-carrier dev tests; matched linear, Goertzel/projection, uncoupled and native arms.
- Gate: Finite gradients, matched split/hash/budget; predeclared practically meaningful paired effect and CI on fresh test.
- Decision: Keep classical baseline when no advantage; no V3 long sweep before stability.

#### E14 · Polychronous and rhythmic computation (design)

Prerequisites: E11, E13.

- Hypothesis: Distinct delays and rhythms enable useful coincidence motifs.
- Experiment and controls: Compare periodic, prime-period and random matched rate/duty cycle; phase scrambling and topology ablations; hold observation budget constant.
- Gate: Advantage on order/prediction with jitter transfer, matched rate/spectral baseline and cost.
- Decision: Retain only mechanisms with demonstrated benefit; primes not assumed special.

### Phase IV — Learning and morphogenesis

#### E15 · Local learning rule (design)

Prerequisites: E04.

- Hypothesis: A candidate adapts from nonfunctional initialization.
- Experiment and controls: No learning, reward-shuffled, current eligibility, bounded signed three-factor variant, simple trained readout; same initial tensors and samples.
- Gate: Held-out improvement over no learning/shuffle, finite weights and rates; log both effective W*G and cost.
- Decision: If no learning, diagnose credit and timing before growth.

#### E16 · Unsupervised temporal specialization (design)

Prerequisites: E11, E15.

- Hypothesis: Local rules discover useful recurring motifs without task labels.
- Experiment and controls: Repeat latent temporal patterns with nuisance variation; frozen/random/shuffled-time and simple clustering baseline; labels only for evaluation.
- Gate: Held-out motif retrieval/prediction and anomaly precision-recall vs baselines; avoid collapsed representation.
- Decision: Use local homeostasis/competition only if ablation supports it.

#### E17 · Growth gate diagnosis (diagnostic)

Prerequisites: E01.

- Hypothesis: Onset or shape thresholds are preventing useful forks.
- Experiment and controls: Instrument gate sequence and independent input/downstream calibration; matched drive, fork budget zero vs positive; inspect actual lineage.
- Gate: Gate engagement with valid causal trigger; not merely number of forks.
- Decision: If none, isolate blocking condition; no large growth sweep.

#### E18 · Useful structural growth (design)

Prerequisites: E15, E17.

- Hypothesis: Adaptive topology improves performance or resource efficiency.
- Experiment and controls: Static, weight-only, random budget-matched rewrites and guided fork arms; same reward/metabolism and compute accounting.
- Gate: Fresh-context improvement or equal performance at lower declared cost; actual lineage and gate evidence.
- Decision: Reject gratuitous growth; restrict policy to measured conditions.

#### E19 · Pruning and repair (design)

Prerequisites: E08, E18.

- Hypothesis: Local pruning removes redundancy while preserving contracts.
- Experiment and controls: Redundant vs necessary cuts, random pruning, no pruning, contract-aware pruning; damage and recovery after freeze.
- Gate: Preserve known contracts or detect invalidation; cost reduction and recovery trajectory.
- Decision: Restore snapshot or mark affected contracts invalid.

### Phase V — Autonomous scientific reasoning

#### E20 · Active experiment selection (design)

Prerequisites: E02.

- Hypothesis: Hypothesis disagreement identifies functions in fewer physical queries.
- Experiment and controls: Known finite Boolean truth tables and noisy variants; random, exhaustive, disagreement and cost-aware selection; independent verifier.
- Gate: Equal or better held-out identification/calibration at fewer queries or lower compute; compare over independent task instances.
- Decision: Keep unknown/abstention when candidate grammar insufficient.

#### E21 · Inductive motif knowledge (design)

Prerequisites: E07, E20.

- Hypothesis: Measured repeated instances support transfer to unseen instances.
- Experiment and controls: Canonical typed graphs, ID-renamed and isomorphic variants, matched random graph control, independently measured held-out motifs.
- Gate: New-instance prediction and provenance binding; detect counterexamples and invalidate affected claims.
- Decision: No structural recurrence alone as evidence of function.

#### E22 · Counterexample-guided revision (design)

Prerequisites: E21.

- Hypothesis: A reasoner can revise an overly broad contract without destroying valid narrower knowledge.
- Experiment and controls: Inject known violations, incompatible context and corrupted evidence; compare append-only revision vs naive overwrite.
- Gate: Correct support/refutation/unknown distinctions, downstream invalidation and reproducible proof/evidence trace.
- Decision: Quarantine contradictions until new discriminating trials.

#### E23 · Autonomous campaign planner (design)

Prerequisites: E20, E22.

- Hypothesis: Planning selects useful experiments under a finite budget.
- Experiment and controls: Fixed schedule, random legal selection and goal/disagreement policy; simulated oracle first, then real executor; freeze benchmark and budget.
- Gate: More resolved obligations or fewer false promotions per unit compute; all requests allowlisted, no test leakage.
- Decision: Require explicit review for costly runs, new protocols or claim promotion.

### Phase VI — Recursive architectures

#### E24 · Recursive network patterning (design)

Prerequisites: E09, E21.

- Hypothesis: Compositional contracts remain predictive as heterogeneous graphs grow.
- Experiment and controls: Chain, bank, tree and DAG at 2/4/8/16 modules; fan-out and cut controls; monolithic and hand-designed reference.
- Gate: Report prediction coverage, failures, latency, memory and compute; scale only on preceding pass.
- Decision: Find largest verified domain, not nominal neuron count.

#### E25 · Sparse execution equivalence (design)

Prerequisites: E08.

- Hypothesis: Event-local implementation preserves dense reference semantics.
- Experiment and controls: Fixed graph, matching seed/event trace, delay and W/G/elig evolution; quiet intervals, slot reuse and developmental operations in stages.
- Gate: Discrete outputs exact, continuous state within preregistered tolerance; report break-even, memory and throughput.
- Decision: Keep dense oracle; no speed claim before equivalence.

#### E26 · Continual learning and specialist recruitment (design)

Prerequisites: E16, E19, E24.

- Hypothesis: Modular adaptation reduces interference across tasks.
- Experiment and controls: Sequential task families with held-out contexts; monolithic, frozen, replay-budget matched, modular recruitment and no-recruit arms.
- Gate: Per-task retention, backward/forward transfer, new-task performance, resource cost and contract invalidation.
- Decision: Retain fixed modular policy if recruitment does not help.

### Phase VII — Embodied intelligence

#### E27 · Closed-loop memory task (design)

Prerequisites: E12, E13.

- Hypothesis: Temporal specialists improve simple partially observed action selection.
- Experiment and controls: Cue-delay-response and corridor decision; memoryless, explicit-history, matched filter and substrate; paired seeds/layouts.
- Gate: Dev passes baseline margin; freeze fresh test layouts, report success/collisions/latency.
- Decision: No held-out maze before navigation and growth gates relevant to claim pass.

#### E28 · Embodied specialization (design)

Prerequisites: E26, E27.

- Hypothesis: Learned modules transfer to sensorimotor tasks without catastrophic interference.
- Experiment and controls: Small simulation then Fly-Brained integration as separate optional target; randomized dynamics, matched hand-coded controller and observation histories.
- Gate: Stable closed-loop behavior, adaptation/retention, costs and interface evidence; no biological fidelity claim.
- Decision: Use simulation failures to refine sensor/actuator contracts.

#### E29 · End-to-end research demonstration (design)

Prerequisites: E23, E24, E27.

- Hypothesis: NSR autonomously proposes and validates a previously unseen useful architecture.
- Experiment and controls: Freeze held-out task families, budget, candidate grammar and independent evaluator; compare hand-built and random search, retain every proposal.
- Gate: Predict before build, independently execute, revise on failure, achieve predeclared functional target and resource bound.
- Decision: Report negative outcomes and scope; no general intelligence claim.

## Concrete next protocol designs

### Port contracts (E04/E06)

Freeze instance identity and topology, encoding and carrier, accepted input pulse/current range and timing/jitter, output spike count/rate and margin, latency quantiles or bounded finite-grid latency, quiet/recovery windows, effective gain and resource scope. Distinguish mathematical function, physically observed behavior, and causal intervention. A port link is admissible only if the sender's measured output scope meets the receiver's assumptions; overlapping ranges are not sufficient for guarantee. Explicitly test fan-out and aggregate current. Start with a small development cross of three amplitudes, four phases, three seeds and two histories, with separate negative controls; expand only where failures or uncertainty justify cost. Freeze a disjoint validation design based on dev, not exact numerical cutoffs chosen after evaluation.

### First unseen heterogeneous composite (E07)

Candidate symbolic graph: x = NAND(a,b); y = OR(x,c); out = relay(y). Truth table and edge-cut predictions generated from exact evaluator *before* physical execution; use the actual measured encoding adapter if required, and declare adapter as a module. This is an example topology to reserve, not a measured result. For each fresh context run all eight external input rows and paired cuts on each internal edge, disconnected control, and matched intact replay. A cut clamps the corresponding abstract input only as a hypothesis to test; raw signals determine result. Capture per-module pulse train, delivered current, output bit, margin, timing, state and clamp counts. Include known-bad relay or incompatible port as a positive failure control. If measured NAND and OR interfaces cannot be linked, do not force a composite by decoded-bit reinjection; characterize missing adapter first.

### Local learning and growth (E15–E19)

Disentangle weight updates, intrinsic dynamics, resource credit and graph changes. Begin with fixed topology and bounded weights, then enable one rewrite mechanism at a time. Include no reward, shuffled reward, no plasticity, no fork, and budget-matched random rewrite as appropriate; keep training samples, initial states and development tick schedule comparable. Log gate pass/fail in order, lineage (not recycled slot ID), W/G/eligibility, resource input/output and costs. Do not conflate forced fork or pruning with learned developmental policy.

### Reasoner and experiment scheduler (E20–E23)

Extend the current finite hypothesis selector to maintain candidate sets, scoped empirical contracts and evidence-linked counterexamples. Begin with uniform prior over a finite known candidate set; rank eligible queries by expected entropy reduction per predicted compute cost (use observed execution durations separately; uncertain estimates must be labeled). Gate by prerequisites and remaining budget, account for novelty and replication value only after a simple disagreement baseline is established. If hypotheses all agree, either stop with scoped prediction or explicitly expand grammar; do not manufacture certainty. Compare random legal, fixed/exhaustive, disagreement and cost-aware policies on identical independent benchmark instances. No oracle access in real experiment selection. Planner outputs data-only requests; executor validates allowlisted protocol, immutable manifest, source pins and budget. A review gate authorizes costly/novel campaigns and claim promotion.

## Workbench engineering sequence

1. Add a separate roadmap view/importer that reads the design catalogue, validates stable IDs and acyclic dependencies, and does not mark prerequisites complete based on process status.
2. Define claim records and an append-only evidence ledger: artifact hash, experiment ID/version, scope, support/refute/unknown, reviewer, timestamp, dependency links, and supersession. Separate execution state and claim state. Index rather than copy raw files.
3. Add prospective manifest builder with frozen independent units, controls, split, cost limit and acceptance predicates; no automatic protocol mutations. Connect existing queue packs first.
4. Add contract laboratory: reference/physical table, timing and margin, assumed input and guaranteed output intervals, counterexamples, compatibility checker and graph wiring preview.
5. Add candidate experiment planner and transparent ranking with reason, prerequisites, alternatives, budget and expected information. Draft queue, require explicit import; stop/resume/export remain existing controls.
6. Add insight derivation graph and invalidation propagation. Recompute derived conclusions only from valid scoped evidence. Add dashboard of resolved obligations, cost, coverage and failed experiments rather than total case count.
7. Add tests: schema and cycle rejection, no unauthorized execution, snapshot and seed isolation, duplicated/partial data, stale source pin, failed review, invalidation and Windows cleanup. Re-run actual SWI-Prolog HTTP smoke on the owner environment.

## Milestone release gates

| Release target | Required evidence | Explicit nonclaim |
| --- | --- | --- |
| R1 Verified lab | E01–E05 reviewed within scope | No general composability |
| R2 Predictive composition | E06–E09, at least one unseen heterogeneous graph | No autonomous growth |
| R3 Temporal library | E10–E14; report whether native has advantage | No general temporal superiority |
| R4 Adaptive components | E15–E19: beneficial learning and measured growth/pruning, or documented negative decision | No biological fidelity |
| R5 Research agent | E20–E23: fewer experiments or cheaper resolved obligations at controlled false-promotion rate | No unrestricted autonomy |
| R6 Recursive systems | E24–E26: scaling and continual-learning comparisons, sparse equivalence separately | No arbitrary scale guarantee |
| R7 Embodied demonstration | E27–E29: frozen task and independent evaluation | No general intelligence |

A milestone can be revised when a hypothesis fails. A documented negative outcome is a valid research result but not a pass of the original capability gate.

## Research foundations to investigate

These references motivate methods, not evidence that NSR works. [Assume-guarantee component contracts](https://doi.org/10.1016/j.scico.2013.09.013), [active learning for data streams](https://link.springer.com/article/10.1007/s10994-023-06454-2), [network motifs](https://pubmed.ncbi.nlm.nih.gov/12399590/), [synaptic plasticity forms and functions](https://doi.org/10.1146/annurev-neuro-090919-022842), [physical reservoir computing tutorial](https://doi.org/10.1007/s11047-024-09997-y). Future extensions worth testing rather than assuming: HTM-style sequence learning, predictive coding, vector-symbolic binding, hierarchical cortical-like specialist ensembles, graph rewriting and minimum-description-length selection. Compare each against simple matched baselines before integrating.

## Current action

After G0, review any local completed work before queuing duplicates, then E02/E03/E05. Draft E04/E06 and E20 in parallel. Do not import the old long issue sweep blindly; avoid long V3 trained tempo and maze holdout until their corresponding dev gates are satisfied. This update does not alter any simulator, experiment source, queue or historical artifact.
