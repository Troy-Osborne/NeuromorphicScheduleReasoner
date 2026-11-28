# Counterfactual planning V1

Follows #35 and #36, D5/M5 foundation, refs #17 #18 #20. This is an
exact symbolic experiment-design layer, not a physical executor. No existing
source, ECL plan, or historical artifact is changed.

Given a verified symbolic composite request or a found synthesis result, the
planner independently evaluates the baseline and refuses a mismatching table.
It enumerates one-action variants: clamp each input binding to 0 or 1 (omitting
no-op literal clamps), replace a specialist with another registered table of
equal arity, or clone an internal producer and redirect exactly one consumer
port while leaving its original instance intact. At the 32-node graph limit
forks are unavailable. Equal arity is symbolic compatibility only. Clamps are
not a model of physical edge removal. The child handle is graph-local, not a
globally rigid runtime identity. Multi-step interventions and physical pruning
are not yet implemented.

The planner keeps distinct action variants even if their tables coincide.
For the included variants it greedily chooses rows that separate the largest
number of still-unseparated pairs of output tables (ties use the lowest row
index). It does not claim a globally minimum row set. Variant and row budgets
are independent: variant truncation is explicit, and completed row coverage
applies only to included variants. The ledger records equivalent groups,
remaining distinguishable pairs, full graphs, predictions and code/source
hashes. It never promotes physical knowledge.

## Local verification

    python modal/test_counterfactual_planner.py
    python modal/test_composite_synthesis.py
    python modal/test_composite_contract.py
    swipl -q -s modal/test_counterfactual_rows.pl -g run_tests -t halt

    python modal/counterfactual_planner.py modal/example_composite_contract.json counterfactual_test.json
    swipl -q -s modal/counterfactual_rows.pl -g "verify_counterfactual_rows('counterfactual_test.json',R),writeln(R)" -t halt

Expected example: 12 variants (including intact), 61 distinguishable pairs,
5 selected rows (zero-based 2,6,4,10,14), zero remaining pairs; Prolog should
print coverage(12,61,0). All 16 rows of every graph are independently evaluated
by the Prolog checker, which also verifies row predictions and pair-count
reductions. It does not authenticate source fingerprints, verify action
derivation or enumeration completeness, or prove optimality. A synthesis
result is accepted as a symbolic graph, not as attested search provenance.
Use fresh output paths. To investigate a generated construction, pass the
synthesis result JSON instead of the example contract.

Eight new Python tests plus nine synthesis and eight contract tests passed
locally against exact dependency blobs. Five new PLUnit tests and the
cross-language row check await SWI-Prolog execution. These are symbolic
demonstrations, not physical evidence. Next: typed physical bindings,
state/lineage snapshots, experiment compilation and independently measured
intervention arms before evidence-based promotion.
