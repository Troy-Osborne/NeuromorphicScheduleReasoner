# Temporal compilation research track — founding vision alignment

Status: proposed research, not runnable experiments or established results.
This track operationalises the [Founding Vision](FOUNDING_VISION.md), adopted
as a proposed charter on 1 December 2026. It complements rather than replaces
the historical [29-experiment roadmap](research_roadmap_v1.md) and
[G0–G7 agenda](research_agenda_2026-11-29.md). Neither those plans nor their
existing evidence is modified. Review the active overnight campaign at its
frozen revision before interpreting its results or changing any experiment.

## Two distinct scheduling problems

The Workbench's overnight policies schedule **experiments**: they decide what
investigation to perform next. The architectural scheduler schedules
**computation**: the construction, allocation, communication, operation and
release of the structures that implement a requested capability. Better
experiment selection is an enabling tool, not evidence of dynamic assembly.

The first reference implementation should represent knowledge and active
instances separately. An abstract requirement can be satisfied by several
candidate decompositions; human-proposed alternatives stay distinct in the
possible-worlds workspace. Dependency resolution must terminate or explicitly
reject unresolved cycles; recurrent computations require an explicit delay,
state contract and bounded execution horizon rather than accidental recursion.

## Parallel programme

Start T01 and T02 on deterministic exact reference models while G1–G6
continue to investigate physical primitives and composition. Do not wait for
a particular oscillatory or synchronisation mechanism to succeed. A reference
pass establishes only the declared model's semantics, not a physical result.

| ID | Research question | Discriminating experiment and evidence gate |
| --- | --- | --- |
| T01 · Lifetimes | Can dependent structures be absent at different times? | Compare static and staged exact Boolean graphs over every declared row. Explicit construction, output retention and release; reject use-before-ready, expired state, premature release, resource overlap and missing communication. |
| T02 · Recursive compilation | Can an abstract request resolve to executable timed instances? | Nested composites with alternative decompositions, shared prerequisites, unsatisfiable capacity and ungrounded recursion. Freeze expanded dependency manifest; verify exact outputs and all timing/resource constraints independently. |
| T03 · Resource reuse | Can disjoint lifetimes reuse finite capacity without interference? | Compare permanent allocation, activation-only scheduling and construction/release on equal tasks. Count peak allocated units, time-integrated occupancy, communication and completion time; preserve infeasible cases. |
| T04 · State preservation | Can suspension and reconstruction preserve required state? | Stateful reference with snapshot/restore, recomputation and retained-state controls. Explicit state storage, lifetime and restoration cost; compare uninterrupted and resumed traces; test stale-state rejection. |
| T05 · Resource economics | When is construction preferable to retention? | Preregister repeated versus sparse demands and construction/storage/communication cost models. Compare static, retain, suspend and reconstruct policies at equal correctness; report cost vectors and Pareto alternatives. No measured energy claims from abstract cost proxies. |
| T06 · Schedule equivalence | Can different schedules realise the same computation? | Freeze input/state domains, deadlines, allowed observations and timing tolerances; compare two schedules and a static oracle. Counterexamples restrict equivalence scope. |
| T07 · Dynamic demand | Can new demands be accommodated without breaking in-flight obligations? | Replay identical demand sequences under fixed and adaptive schedulers; include overload, cancellation and dependency conflicts. Require explicit rejection/deferral when constraints cannot be met. |
| T08 · Physical realisation | Can validated temporal semantics transfer to an actual substrate? | Only after relevant T01–T07 contracts and scoped primitive/interface evidence: matched physical static and time-varying configurations with actual communication, state lifetimes, cuts, replay and resource measurements. No decoded-bit shortcut or universal claim. |

T01/T02 are first designs, T03–T07 are dependent designs, T08 is gated
physical work. These are not added to the live queue or approved for automatic
execution.

## First proposed manifest

A compiled schedule should be a serialisable, independently checked object,
not merely a list of calls. Start with a finite discrete-time reference model
and declared units. A manifest includes:

- abstract capability, input/output contracts and alternative-world identity;
- grounded dependency expansion, instance identifiers and implementation pins;
- construction, activation, output availability, transfer, suspension and
  release events; explicit data dependencies and state storage;
- finite capacity, allocation intervals, cost model and deadline assumptions;
- static reference and expected observations, independent checker version;
- counterexamples, evidence scope and unresolved obligations.

A later Prolog constraint compiler may search for feasible or Pareto-efficient
schedules, while a separate exact executor/checker validates them. Learned
priorities can propose candidates but must not override correctness or resource
invariants. The choice of local, decentralised assembly versus coordinated
construction remains an experimental variable.

## Research traceability

Before substantial work, name the relevant founding-vision section and classify
the work as **architectural objective**, **enabling mechanism**, **experimental
domain**, or **research infrastructure**. Record the specific testable gap,
decision evidence, limitations, and what will change direction if results are
negative. Not every maintenance change needs a new experiment; explain its
indirect dependency when appropriate.

For the current G1 campaign: a stable live table may inform the repertoire of
candidate primitives; cuts help scope causal dependencies; unresolved rows
remain unresolved. None establishes a temporal lifetime, reusable physical
interface or transitive schedule. A negative result should motivate targeted
diagnosis or alternative mechanisms, not automatically block the independent
reference track.

Future Workbench integration should surface architectural objective and
evidence obligations alongside research actions. This document proposes that
integration; no UI or policy implementation is claimed here.

See the [PR review template](../.github/pull_request_template.md) for a
lightweight ongoing alignment check.
