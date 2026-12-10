
# Incremental refactor and independent research development

Baseline: main at 5b664c92a7c4448cab1312fce9ffbd54ea2f2d24.
PR #83 is a separate pending physical-hierarchy and operator campaign branch.
Do not alter a running checkout, historical evidence, source-pinned plans or
reviewed experimental definitions. Preserve CLI/HTTP compatibility and avoid
database migrations unless backed up and tested. No deletion by age alone.

| Slice | Deliverable | Acceptance gate |
| --- | --- | --- |
| A — isolate the apparatus | Move inline browser tests into a fixed subprocess runner; state-aware operator advice | Legacy HTTP fields, isolated storage, bounded failures, real Windows HTTP/lifecycle smoke |
| B — reconcile campaigns | Review #83, integrate its archive after CI and user smoke; establish common read-only status/receipt vocabulary across Auto-work, overnight and batch | Resume, corrupt/missing receipt rejection, no cross-run mixing; negative outcomes retained |
| C — guided scientific decisions | Explain alternatives, cost, prerequisite, counterexample and next experiment for each component candidate | Read-only previews; explicit approval; no automatic promotion |
| D — heterogeneous composites | Measured component ports, isolated twins and matched cuts; separate exact symbolic and RF physical models | Fresh contexts, frozen predictions, scoped claims and failure retention |
| E — adapter capability | One offline NSR manifest/request/result implementation and one independent synthetic participant | Deny unknown actions, budgets, idempotent receipts, provenance, no remote command execution |
| F — knowledge and architecture | Reviewed Prolog facts/rules, invalidation, model-bound grammars, temporal lease and compiler experiments | Separate evidence from hypotheses; demonstrate prediction, revision, release and reuse |
| G — retire legacy entry points | Inventory call sites and pinned inputs, document successor and migration, compare outputs, maintain compatibility wrappers, then remove only proven-unused code | CI, historical replay recipe, versioned deprecation notice, no loss of evidence |

## First retirement

The old inline unittest execution in workbench/apparatus.py is replaced with
workbench/checks.py. The browser action remains "test", with its original
ok/tests/log fields plus status metadata. The original test selection is
preserved and extended with boundary tests. Complete Workbench discovery is
CLI-only; root run_all_tests.py and all historical experiments are unchanged.
The test child uses temporary storage, not the live database. This is a
bounded software check, not process-tree containment or a scientific gate.

Operator guidance is separate from worker/scheduler authority. It describes
what to inspect next, never changes state. The existing desk, Prolog action
availability, guided workflows and saved layouts are kept. No code or old
evidence is deleted in this slice apart from replacing the inline runner.
Changing apparatus.py changes its source fingerprint for future integer
probe receipts; old receipts retain their original source identity.

## Evidence and dependencies

Keep each research branch reviewable. Check native and symbolic behavior
separately; regression success is not a physical claim. Never silently
rewrite prior manifests or classify a scientific counterexample as a crash.
The Workbench should progressively expose intent-level decisions while
retaining raw expert controls, explicit budgets and reproducible exports.

## 10 December reconciliation

See [current reassessment](REASSESSMENT_2026-12-10.md) and [native follow-through](NATIVE_FOLLOWTHROUGH_V1.md). These reuse existing machinery; no deletion or source-pin migration.
