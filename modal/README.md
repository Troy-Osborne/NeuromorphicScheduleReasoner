# NSR Modal Worlds V0 — symbolic planning and exact experiment construction

This additive pilot implements M0/M1 and the first symbolic slice of ECL V2. It
is separate from ECL V1 (`experiments/experiment_batch.py`) so an in-progress
physical batch can continue against its pinned source files. The original
ECL V1 archive is the exact base. No prior root, experiments or test files were
modified. This pilot does not implement a physical graph compiler or claim
physical capabilities.

## Design

* `rigid_worlds.pl`: immutable, ground world terms, local labels, rigid entity
  identity `entity(Root, BirthActionPath)`, separate revision, lineage, retired
  IDs, explicit outputs, acyclic reference graphs. Roots are caller-assigned
  unique namespaces; identical birth events from the same world deliberately
  designate the same entity. A fork produces a new identity; rewriting retains
  the identity and increments its revision; pruning never recycles an ID.
  Local labels can be reused. Identity across radically different revisions is
  an engineering continuity convention, not a metaphysical theorem. World
  keys preserve history (two functionally equivalent worlds need not be equal).
  Only worlds constructed through `new_world/2` and `transition/3` are trusted;
  `world_valid/1` checks structural consistency, not cryptographic provenance
  or replay of arbitrary supplied history.
* `modal_logic.pl`: finite multimodal Kripke-style frame with a partial
  three-valued valuation. `atom(P)`, `top`, `bottom`, `not`, `and`, `or`,
  `diamond(Action,F)`, `box(Action,F)`, `executable_box(Action,F)`. Missing
  propositions are unknown, conflicting facts are rejected. Strong Kleene
  connectives, open-world edges unless explicitly marked closed for a specific
  source/relation. A known positive witness establishes possibility even in an
  open relation. A known counterexample refutes necessity. Classic empty
  closed-relation box is vacuously true; `executable_box` additionally requires
  a successor. No S5, symmetry, reflexivity, or transitivity imposed.
  This is a partial-information extension, not Kripke's original logic itself.
* `modal_planner.pl`: breadth-first bounded symbolic planning with a ground
  action catalogue. Goal `table(OutputName, SixteenBits)` uses exact Boolean
  semantics, not a learned guarantee. `found(Plan,World)` is a shortest action
  sequence within the supplied catalogue and limits; `not_found_within_bound`
  is not metaphysical or physical impossibility; `budget_exhausted` is explicit.
  `immediate_model/4` derives the one-step frame and facts from actual symbolic
  graph transitions. Only the listed exact actions at the starting world are
  closed. Successors remain open unless separately expanded. Supported
  propositions: `exists(EntityId)`, `table(OutputName,Table)`; an absent output
  is false for that named symbolic interface, not proof of no capability.
* `graph_experiment.py`: independent reference evaluation of a constrained
  JSON graph request using the existing `conditional_microcircuits.Circuit`.
  Runs all 16 input rows for each named variant, retains disagreements with
  the Prolog prediction, compares variant tables, and records request/source
  fingerprints. Invalid topology is rejected, no arbitrary code is executed.
  Artifacts use exclusive creation. Rigid IDs in JSON are opaque metadata; the
  Python checker does not authenticate lineage across worlds or producer identity.

## Actions and limits

`add(Label, Op, Args)`, `fork(Id,NewLabel)`, `rewrite(Id,Op,Args)`, `prune(Id)`,
`expose(OutputName,Ref)`, `hide(OutputName)`. Args are `input(a|b|n|e)`,
`const(0|1)`, `named(Label)` (resolved at transition time), or `ref(Id)`.
Operations: and/or/xor/not. No cycles, dangling edges, or pruning a live
consumer's source. Fork copies incoming bindings but does not redirect any
consumer; a separate rewrite is required. Topology can be reordered safely.
Bounds: 16 live gates, 32 actions per world, 64 catalogue entries, planner
max depth 8 and visited-world budget at most 10,000. Branching and nested
identity terms can still be expensive; use small catalogues initially.

## Example

From the repository root, with SWI-Prolog:

```prolog
?- [modal/rigid_worlds, modal/modal_logic, modal/modal_planner].
?- new_world(example_001,W0),
   transition(W0,add(g,or,[input(a),input(b)]),W1),
   transition(W1,expose(y,named(g)),W2),
   entity_id(W2,g,Id),
   truth_table(W2,y,T),
   Action=rewrite(Id,xor,[input(a),input(b)]),
   immediate_model(W2,[Action],[exists(Id),table(y,T)],M),
   world_key(W2,K),
   evaluate(M,K,executable_box(Action,atom(exists(Id))),Identity),
   evaluate(M,K,diamond(Action,not(atom(table(y,T)))),Change).
```

Expected: `Identity = true`, `Change = true`. These are deductions of the
finite exact graph model, not measured neuromorphic outcomes.

## Run tests and a cross-language experiment

```powershell
python modal/test_graph_experiment.py
swipl -q -g run_tests -t halt modal/test_modal.pl
swipl -q -s modal/demo.pl -g "modal_demo:demo('modal_request_v1.json')" -t halt
python modal/graph_experiment.py modal_request_v1.json modal_result_v1.json
```

The demo constructs a minimal OR→AND composition from a bounded catalogue,
then compares intact, OR→XOR rewrite, and unused fork worlds. It exports
predicted tables with rigid IDs, local wire handles, and revisions. The
Python evaluator evaluates the graph independently and records all rows.
A mismatch is evidence, not a failed execution. Use a fresh request path:
Prolog refuses an existing file but assumes a single writer (the precheck
is not atomic). Python results are opened exclusively.

If SWI-Prolog is unavailable, the bundled **manually authored** example tests
only the Python graph consumer:

```powershell
python modal/graph_experiment.py modal/example_request.json modal_example_result.json
```

## Verification and limitations

The combined runner covers six Python and nineteen SWI-Prolog regression
tests. They check graph topology and JSON validation, artifact preservation,
rigid identity, bounded planning, and three-valued reasoning.

On Linux with Python 3.12 and SWI-Prolog 9.2.9, all 48 rows generated by the
Prolog demo matched the independent Python evaluator. The XOR rewrite changed
rows 14 and 15 (zero-based), and the unused fork preserved all 16 rows of the
intact table. This verifies the exact symbolic protocol for these examples. The
symbolic protocol runs separately from the ECL V1 batch compiler.

Future work includes integration with a versioned component contract registry
and validated evidence ingestion, multi-step frame construction, symbolic
experiment selection and resource-aware search. An ECL protocol for physical
graphs will need its own evidence for any physical contract.
