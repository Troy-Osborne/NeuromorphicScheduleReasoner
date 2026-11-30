# Measured component matching V1

A small additive bridge between the existing pinned Functional Discovery
raw verifier and the symbolic composite request format. Intended to follow
G1 and inform G4; not a replacement for the existing capability registry.

```sh
python -m workbench.measured_components modal/example_composite_contract.json path/to/discovery-result.json --output component-assessment.json
python -m unittest workbench.test_measured_components -v
```

With no scope, all matching observations are out-of-scope candidates.
For a scoped match, use `--scope scope.json` containing exactly
`{"context": ..., "sources": ...}`, copied from the relevant reviewed
discovery registry report. The entire context and producer pin map must
match; this intentionally does not generalize across seed sets, amplitudes,
versions, or platforms. Multiple raw artifacts can be passed. Output uses a
fresh path, and records evidence digests and all underlying observations.
The input is the frozen composite request (the request field of a PR #60
follow-up proposal), not the entire proposal. It is not necessary to merge
PR #60 to use this module.

Results:
- scoped_table_match: same two-input finite observed table, exact context and
  producer pins. Still not a validated physical implementation.
- other_scope_candidates: matching tables, but no exact scope match.
- measurement_needed: no matching eligible total table.
- conflicting or unresolved observations are retained. Do not stitch partial
  observations into a total table or ignore uncertainty in the same scope.

Raw evidence is re-imported on every assessment. There is no mutable cache,
promotion or autonomous execution. A failed raw verifier rejects the whole
assessment. Verified replay metadata is not execution attestation. Complete
observations are provisional; no inference of causal necessity or physical
substitution from table agreement. Bindings and physical execution always
remain unmeasured/blocked.

Next: add adapters for measured NAND/relay and OR evidence only with their
own protocol-specific verifier and interface scope. Then select physical
instances, validate bindings and freeze independent contexts and numeric
acceptance criteria before a proposal can be compiled into a runnable plan.
Keep physical claims separate from finite table predictions.

Tests use mocked raw-import results from the existing projection adapter;
they exercise matching, ambiguity, provenance grouping, idempotence and
fail-closed behavior, not real physical execution or end-to-end artifact
verification. No existing files or historical artifacts are modified.
