# Dual-substrate reciprocal metacircularity and temporal polymorphism

Status: owner-directed architectural clarification; proposed migration plan, not implemented capabilities. Main AI research project only. Preserve founding vision and original development DAG. NeuroSR_A is an independent mathematical-physics application, not a second AI substrate.

## Central objective

NSR is a polymorphic neural substrate that models how it can transform from its present form into a required future form, and coordinate with other polymorphic systems to agree what to be and when. Learning, directed growth, pruning, parallel rewrites, black-box extraction, formal proofs, temporal compilation and research scheduling are enabling capabilities, not substitutes for this goal.

Dual-substrate reciprocal metacircularity (earlier name: reciprocal metacircularity by proxy) means each substrate maintains scoped models of itself and its counterpart. A model may represent its counterpart's interpretation of itself, with finite recursion, explicit provenance and revision identities. Test reciprocal model correction and actual mediated self-construction; reciprocal modelling alone does not prove metacircularity. Neural/symbolic pairing is a candidate, not a final constraint.

## Possible worlds

Use one typed modal hypergraph of configurations, evidence, labelled actions, preconditions and outcomes. A world records stable entity identity, form, internal state, contracts, resources, environment and model revisions. A transition can require multiple inputs jointly, and yield multiple outcomes. Distinguish physical possibility, knowledge, permission, and observed execution. Do not apply S4 closure to physical transformations indiscriminately.

Time-indexed occurrence view: (configuration, occurrence time or strict event order). Every advancing event moves to a greater rank; simultaneous events are represented as a joint transition or ordered by an explicit microstep rank. The strict transition view is a DAG; reflexive modal accessibility remains separate. This is a condition of the model, not a property of arbitrary Kripke frames. Forgetting time yields a projected configuration graph that can contain cycles and self-loops. Projection can hide resource/history constraints and introduce apparent paths; lift candidate routes back to time-indexed worlds before claiming executable reachability. Preserve provenance from each projected edge to occurrences.

Use SCCs for recurrence, condensation DAGs for inter-cycle dependencies, dominators and cut sets for forced passages, and enabled-action counts for choice-free segments under declared scope. Distinguish inevitable passage from an arbitrary single recorded path. Use explicit lower/upper reachability approximations: a verified witness supports reachability; an exhaustive finite closure or sound invariant/unsatisfiability certificate can establish impossibility in scope. Search exhaustion, unknown transitions and missing evidence do not establish impossibility. Retain may/must, controllable vs uncontrollable branches, resource/time costs and confidence calibration separately.

Synchronisation: jointly plan roles, ports, phase/window, readiness, dwell time, resource and service continuity constraints; compare schedules, record negotiated commitments and replan on counterexamples. Support fixed-form, reconfigured, recruited, learned and newly grown alternatives. Preserve authority and independent verification; no model assertion grants mutation rights.

## Shared symbolic package boundary

Use explicit SWI-Prolog modules and narrow export lists; import predicates explicitly, with compatibility re-exports at old paths. Start with pure, deterministic, parameterised relations and independently tested graph algorithms. Shared code must not import either application's workbench, mutable state, goals, authority policy, neural simulator or physics-specific assumptions. Keep facts, axioms, hypotheses, observations, proof certificates and project policies distinguishable. Use stable namespaced IDs, versioned schemas, explicit assumptions and evidence provenance. Prefer pinned vendored snapshots initially; consider a standalone SWI pack only after two independent consumers and licensing/ownership review. Neither checkout should need the other at runtime. Never sync mutable databases wholesale.

Candidate modules: graph and hypergraph algorithms; finite modal evaluation; typed terms and signatures; signed evidence and proof witnesses; constraints; exact arithmetic and algebra; geometry; probability and measure; coding and information theory; number theory; category-theoretic constructions. These are a capability roadmap, not a claim of implementation. Split domain-neutral engines from application adapters and domain-specific fact collections.

Migration order: inventory imports and foreign callers; freeze fixture outputs; extract one pure module without semantic changes; keep old module paths as compatibility facades; run SWI and Python regression suites and the affected Workbench paths in each project; pin the tested version; migrate the next module only after parity. Keep experimental model revisions and result directories independent. No automatic cross-repository merges.

## First milestones

1. Inventory existing modal/modal_logic.pl, modal/rigid_worlds.pl, modal/modal_planner.pl, supervisor/model.pl, compiler/collective and their tests. Separate generic algorithms from Boolean-specific and neural-domain semantics.
2. Preserve three-valued finite evaluator and bounded planner outcomes; build common graph primitives with explicit tests for cycles, unreachable vs unknown, and projected false paths.
3. Add one canonical hypergraph record format and two linked views; demonstrate a repeated form at distinct event times and a forced corridor with explicit exit assumptions.
4. Compare two models of a small organism using independent observations, revision and counterexample traces. Exercise disagreement, abstention and bounded recursion.
5. Schedule two forms to rendezvous using existing compiler/leases; test a missed deadline, unavailable port and replanning. Then bind actual measured neural channels.
6. Add learning/growth/pruning as bounded actions with before/after contracts; maintain an exploratory path alongside proof-guided construction.
7. Workbench: surface module catalogue, loaded revisions, dependencies, two world views, witness/unknown/impossibility distinctions, reciprocal model comparison and synchronisation timeline incrementally. Every code migration has corresponding UI verification.

No physical experiments, database migrations or changes to runtime behaviour are authorised by this planning document.
