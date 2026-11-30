# Design follow-up V1 — symbolic route to physical test proposal

The 29 November research agenda G4 calls for frozen predictions, live/cut
tables and measured interfaces. Object design now creates a downloadable
`nsr.design_followup/1` proposal after a reproducible 16-row symbolic pass.
It contains the full frozen request, evaluator/planner fingerprints, receipt
identity, instance truth tables, a predicted zero-clamp table per binding,
and changed/unchanged rows. Rejected routes retain their counterexamples.
Unused bindings can produce no changed rows: these are controls, not proof
of causal necessity.

The proposal is intentionally **not executable**. G0 and reviewed G1–G3
evidence precede physical selection. Select a compatible backend and measured
components, freeze fresh contexts and numeric acceptance criteria, then
measure physical live/cut trials, replay, recovery, margin, interference and
resource scope. The restricted OR backend cannot execute arbitrary Boolean
specialists. A symbolic clamp is not an observed physical cut. No automatic
queueing, contract promotion, or issue closure is introduced.

The desk rechecks the stored receipt against the current exact evaluator
and request. Stale, inconsistent or content-hash-invalid receipts remain
visible but are excluded from route discrimination and proposal generation.
A new check after evaluator changes creates a new receipt; old evidence is
retained. This is reproducibility under the same reference implementation,
not independent evaluation or proof of execution.

## Verification

    python -m unittest workbench.test_design_worlds workbench.test_design_followup -v
    python -m workbench.http_smoke
    python -m unittest discover -s workbench -p "test_*.py" -v
    python run_all_tests.py --require-prolog

Use an LF checkout and fresh output paths. No experimental data, historical
artifacts, source pins in existing native plans or simulator changed.
