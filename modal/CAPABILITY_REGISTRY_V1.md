# Scoped capability registry V1

Related to #17, #18 and #20. Additive modal extension based on main 9f8373d.
No existing root or experiment source is changed; running ECL batches retain
their pinned checkout. A registry key identifies an exact symbolic contract
or scoped observation, not a rigid identity of a runtime node.

## Workflow

1. The existing Functional Discovery raw verifier recomputes observations and
   requires successful recorded replay. The new adapter additionally checks
   declared source hashes against discovery_dev_v2.json, and the local verifier
   against its pin. Windows path separators are normalized; duplicate normalized
   paths are refused. This is consistency and declared provenance checking, not
   independent execution attestation. It is specific to the V2 producer.
2. A candidate with all four stable rows becomes a provisional observed table.
   Partial rows remain unresolved, with all consistent deterministic hypotheses
   retained. They do not become total specialist entries. Even complete
   observations are not physical composition guarantees.
3. Prolog imports entries plus their full report, which carries artifact SHA-256,
   source hashes, tested conditions, environment, interventions and hypotheses.
   Entry keys include the artifact digest and candidate; keep the report attached.
4. Compose arbitrary total tables of arity 0–4 over an acyclic network with
   explicit input order and unique instance handles. Derived symbolic contracts
   include the entire world key, output and ordered ports, since upstream
   changes can alter behaviour even when the output entity's revision is unchanged.
5. Generate physical validation obligations for instances, connections, output
   and joint behaviour. The Python table evaluator independently checks all
   sixteen assignments and reconstructs unsatisfied obligations. It never
   promotes a physical capability.

## Run

    python modal/test_composite_contract.py
    python modal/test_discovery_registry.py
    swipl -q -g run_tests -t halt modal/test_capability_registry.pl
    python modal/composite_contract.py modal/example_composite_contract.json composite_result.json

Use a real V2 discovery result from a completed job:

    python modal/discovery_registry.py path/to/result.json

In SWI-Prolog:

    ?- [modal/discovery_registry].
    ?- read_discovery_registry('path/to/result.json', R, Report),
       member(entry(K,2,[0,1,1,1]),R),
       N=[instance(g,K,[input(a),input(b)]),instance(h,K,[out(g),input(n)])],
       predict_composite(R,N,out(h),T,symbolic_exact),
       physical_obligations(R,N,out(h),Report.context,O).

For this OR-then-OR example the table is a conditional prediction for the
Boolean abstraction, not an observed three-input physical OR. The independent
evaluator accepts the request exported by write_composite_request/7. Use a
fresh output path; Prolog export has a single-writer existence check.

## Verification and limitations

Eight Python composite tests and five evidence-projection/source-check tests
passed locally. Tests use synthetic tables/observations; the latter exercise
projection and pin handling, not a real end-to-end artifact import. Nine PLUnit
tests included, not executed here (SWI-Prolog unavailable). Full suite, real V2
artifact import, end-to-end Prolog export and physical graph execution remain
pending. No experimental result or issue is closed by this work. A future
planner must handle actual state/lineage, validate physical interfaces and
maintain dependency invalidation. Imported entries are deliberately ordinary
symbolic premises; their report is required for provenance, but the raw
table API alone cannot enforce that a caller retains the report. Do not
interpret consistency with partial rows as evidence of deterministic behaviour
at the omitted unstable rows.
