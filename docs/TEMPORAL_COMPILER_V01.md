# Temporal compiler V0.1 — integration plan and first reference slice

Founding vision §§3–5, 7–10. Work type: architectural objective and enabling
verification. The immediate target is T01/T02, not another research-job
scheduler. The prototype is an exact Boolean reference experiment only.

## Integration review before implementation

| Existing boundary | Risk | Decision |
| --- | --- | --- |
| modal/composite_contract.py | Competing truth-table schemas or circular oracle | Embed the existing validated request, use its independent exact evaluator as static oracle; reject target mismatch. |
| modal/boolean_composites.py | Treat nested tables as atomic and falsely count reuse | Recursively expand known library definitions only at exact matching registry entries; record distinct instance lineage. Unknown entries are opaque reference primitives, not learned physical gates. |
| Workbench design worlds | Silently replace human alternatives, duplicate DB | Use existing route request and explicit world label. No DB migration or auto-selection. Later require verified world receipt on browser adapter. |
| subnetwork_contracts.pl / compiled_organism.py | Confuse logical slots and physical neuron members, historical transpiler claims | Separate namespace and scope, no changes to native sources, no execution or promotion. Review old transpiler when implementing physical adapter. |
| Discovery / measured components | Conflate amplitude-conditioned observations with reusable physical contracts | Preserve exact context and original artifact provenance; investigate mode changes separately before scheduling them. |
| Overnight scheduler | Experiment scheduling vs architecture scheduling | No queue integration, no modification to completed campaign, no source-pin changes. |
| Timing | Free storage, transfer or impossible simultaneous resource use | Count explicit construction/execute/transfer and half-open allocation intervals; retain each result in finite storage until its final read. |

## V0.1 model

The request embeds a normal nsr.composite_contract/1 and a named world. The
world label is descriptive, not a trusted Workbench receipt. A deterministic
serial policy allocates a leaf, constructs, executes, transfers its bit,
releases compute slots and retains intermediate bits until last use. Time is
integer logical ticks, not milliseconds. Computation consumes fixed abstract
slots; transfer takes explicit time and occupies the producing slots plus one
in-flight storage bit. Reads occur at execution start; one bit is retained
through that tick. All four external input bits reside in a separate immutable
environment; storage capacity limits internal and final bits. External input
and result delivery beyond the declared model, physical signal routing and
energy are not measured. No stateful suspension/reconstruction, recurrence,
inter-task dynamic arrivals, bandwidth contention or context transitions yet.

The manifest freezes the request, recursive expansion, timing intervals and
implementation hashes. The independent verifier checks interval capacity,
dependency readiness, storage lifetime and expiry, deadline, exact outputs for
all 16 rows against the static oracle. It does not call the serial planner.
It does share the deterministic library expansion; correctness of outputs is
checked against the unexpanded request. Negative controls re-seal corrupt
manifests, so digest checks alone cannot pass the suite. Hashes establish
consistency, not authenticity.

A static counterfactual retains all leaf slots for the same horizon; it is
not an optimised static baseline, a hardware resource measurement or proof
of speed/energy advantage. Report peak slots, slot-ticks, storage bits and
bit-ticks, makespan and transfers separately. Serial planner rejection means
this policy failed, not global infeasibility.

## Try it

From the repository root, with Python 3.12 and a fresh output filename:

    python -B -m unittest compiler.test_temporal -v
    python -B -m compiler compile compiler/example_temporal_request.json ../temporal-manifest.json
    python -B -m compiler verify ../temporal-manifest.json

The example recursively expands the existing parity4 component to six
primitive instances. Declared abstract compute slots per leaf = 2, capacity
2, storage capacity 4, construct/execute/transfer each 1 logical tick. The
same expanded graph permanently allocated would require 12 compute slots.
Exhaustive output correctness and accounting are the acceptance gates, not
an improvement on neural hardware.

## Next increments, in order

1. Integrate a read-only Workbench adapter for verified human route receipts
   and multiple worlds; compare costs, expose schedule timeline and rejected
   constraints, never enqueue physical jobs.
2. SWI-Prolog CLP(FD) constraint backend for bounded parallel schedules,
   explicit allocation/storage/transfer capacities and alternatives;
   retain Python checker as the independent gate. Compare serial, parallel,
   permanent and reuse policies under matched declared budgets.
3. Context-qualified evidence view and explicit reference mode contracts;
   separately test real c03 AND/OR transitions with history/reset and
   phase/amplitude controls, c04 XOR robustness and c06 fresh-context
   replication. Observed endpoint functions cannot imply transitions.
4. Stateful lifetime, retention and reconstruction models, explicit
   communication channels, recurrent delayed dependencies, new demand and
   fault controls. Only after validated semantics and physical interface
   evidence implement reviewed substrate adapter.

All stages must preserve evidence scope and human review. This plan does not
claim the existing physical discovery archive is a reusable circuit library.
