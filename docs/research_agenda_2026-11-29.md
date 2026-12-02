# Goal-directed NSR research — 29 November 2026

Reviewed against main `98bda8bbbbda07c988988d9998a45d9ec574ace0`. This is an advisory agenda, not a certification of local tests or a new experimental result. The central objective is to predict and revise the behavior of new physical composites using independently measured scoped contracts.

**Status note (3 December 2026):** This document preserves the original agenda and acceptance gates. See the [current reconciliation](RESEARCH_STATUS_2026-12-03.md) for subsequent exploratory discovery, relay, OR4 and context-switch evidence and next actions. The Workbench goal text has been refreshed; original pack bindings and G0–G7 IDs are unchanged.

## G0 — Local execution and evidence integrity (Run first)

**Question:** Does this checkout execute and export trustworthy receipts?

**Evidence:** Earlier Windows SQLite failure was addressed in the current test, but local verification is still required.

**Run/design:** Run combined tests, HTTP smoke, then four-job quick-check. Review all receipts and export.

**Decision gate:** All tests and four jobs pass, complete receipts and hashes; no stale processes or pin mismatch.

**Next:** If any check fails, fix the apparatus before interpreting physical results.

## G1 — Discover useful physical functions (Run after G0)

**Question:** Can Prolog identify nonconstant functions from measured outputs rather than intended wiring?

**Evidence:** D1 has an archived c06 smoke and verified NAND instances in another protocol; neither establishes the full discovery grid.

**Run/design:** Run all seven D1 candidates, three seeds, two amplitudes, live and three cut arms.

**Decision gate:** Complete raw grid and reverse replay; driven input separation, null arm zero, stable nonconstant rows and measured cut effects. Retain constant/unresolved cases.

**Next:** Freeze promising candidates and design fresh amplitude, phase, noise and history contexts; otherwise diagnose encoding/readout.

## G2 — Regenerative relay depth (Run after G0)

**Question:** Can frozen fixed8 transmit and recover at depth 2, 4 and 8?

**Evidence:** Earlier relay insertion changed 6/16 identity outputs; fixed8 was selected in development.

**Run/design:** Run frozen fixed8 plan, four depths, no retuning; treat as replication unless untouched holdout provenance is established.

**Decision gate:** All depth-2 live 0/1/0 and cut 0/0/0, clear spike margin, no near-clamp saturation; report depths 1/4/8 separately.

**Next:** If depth 2 fails, stop scale-up and diagnose phase, delivered current and gain; if it passes, proceed to physical composition.

## G3 — Scoped OR composition replication (Run after G0)

**Question:** Does the fixed8 OR network reproduce its documented development behaviour?

**Evidence:** Fixed8 had 16/16 live and cut agreement in each of two dev contexts; native2 failed live rows.

**Run/design:** Run the documented physical OR dev command and independent raw verifier. Freeze new context grid before a separate holdout.

**Decision gate:** Full grid/replay, cuts, recovery, margin, unaffected-node checks; dev reproduction is not independent validation.

**Next:** Compare to fresh holdout before declaring usable OR interfaces; no decoded-bit reinjection.

## G4 — Predict heterogeneous physical composites (Design after G1–G3)

**Question:** Can measured interfaces predict a new NAND/OR/relay graph before execution?

**Evidence:** Measured NAND and single-direction substitution support restricted scopes; heterogeneous composition is unestablished.

**Run/design:** Freeze candidate interfaces, predict complete truth table and cut tables; compare live graph, isolated twins, cuts and actual substitution under fresh contexts.

**Decision gate:** Full finite table agreement, signal margin, recovery, delay and no unintended interference within declared resource scope.

**Next:** Store scoped contract or counterexample; do not promote symbolic equivalence to physical equivalence.

## G5 — Identify why useful growth fails (Targeted diagnostic)

**Question:** Which gate prevents viable developmental changes?

**Evidence:** Anchor calibration classified 480/480 held trials; synaptic contrast improved separation; growth pilots still produced zero passes/forks.

**Run/design:** Inspect gate failure logs; use onset/shape, phase and matched fork-disabled controls, then a frozen development pilot.

**Decision gate:** Measurable gate engagement, persistent lineage and paired behavioral improvement versus no-fork; count costs separately.

**Next:** Zero growth is informative. Do not run large growth or maze sweeps until mechanism engages.

## G6 — Temporal substrate comparison (Secondary / defer long sweep)

**Question:** Does coupling or nonlinear forcing add value over matched classical controls?

**Evidence:** 333 ms fixed controls achieved 600/600 vs native 599/600; V3 training encountered nonfinite losses; stable V4 successor exists.

**Run/design:** Run short stable V4 comparison first; inspect finite gradients, paired inputs/splits and classical projection. Only then plan larger matched experiment.

**Decision gate:** All arms and seeds complete, finite, matched data; report paired effect and uncertainty, not just best accuracy.

**Next:** If near ceiling, design shorter/noisier or changed-frequency task on development data; no tuning on test.

## G7 — Autonomous induction and recursive scaling (Blocked / design only)

**Question:** Can a learned contract generalize to new instances and guide graph construction?

**Evidence:** Telemetry binding exists for measured NAND instances; no general autonomous grammar induction or physical large-scale composition established.

**Run/design:** After G4, discover canonical typed motifs, independently measure new instances, test substitution, then scale 2/4/8 modules.

**Decision gate:** New-instance prediction, counterexample invalidation, isolation and compute/latency reporting; compare hand-built baseline.

**Next:** Keep maze held-out tests and large recursive networks blocked until relevant dev gates pass.

## Run commands (repository root)

Use a fresh output name, LF checkout, current dependencies and SWI-Prolog. Review existing local runs before importing another pack. Disable continuous symbolic refill if it competes with native execution.

```sh
python run_all_tests.py --require-prolog
python -m unittest discover -s workbench -p "test_*.py" -v
python -m workbench.http_smoke
python -m workbench.queue_pack preview workbench/queue_packs/quick_check_v1.json
python -m workbench.queue_pack import workbench/queue_packs/quick_check_v1.json
```

Start the launcher; review quick-check completion and exported receipts before separately previewing and importing either focused pack. The seven discovery jobs have a cumulative 14-hour timeout budget; the four cascade jobs have an 8-hour timeout budget, neither is an expected runtime. Imports queue execution, not a scientific review. Do not import the broad issue sweep as well unless intentional repeats are documented.

```sh
python -m workbench.queue_pack preview workbench/queue_packs/discovery_goal_v1.json
python -m workbench.queue_pack preview workbench/queue_packs/cascade_goal_v1.json
python -m workbench.queue_pack import workbench/queue_packs/discovery_goal_v1.json
python -m workbench.queue_pack import workbench/queue_packs/cascade_goal_v1.json
python -m workbench.queue_pack report PACK_ID
python -m workbench.queue_pack export PACK_ID goal-results-01.zip
```

For G3 and G5/G6, separate diagnostic commands (not native pack jobs):

```sh
python research/physical_or_v1.py research/example_or3.json physical_or_dev_repeat.json --cut-target g1 --cut-port 1 --split dev
python research/physical_or_evidence.py physical_or_dev_repeat.json
python -m experiments.calibrated_projection_gate_v2 anchor-new.json
python -m experiments.synaptic_projection_calibration_v1 synaptic-new.json --anchor-calibration anchor-new.json
python -m experiments.trained_matched_stable_v4 tempo-v4-64osc-new.json --n-osc 64
```

## Evidence policy

Keep raw trial grids, manifests, receipts, source and environment fingerprints, replay checks and negative outcomes. Execution completion, structural verification, development evidence, independent validation and counterexamples are separate states. Never pool old wrong-timebase/SNR results or treat previously viewed holdout as fresh. For numerical symbolic campaigns, use targeted counterexamples or independently verified finite laws tied to a physical research obligation rather than arbitrary continuous case counts. No claim of universal algebraic laws from finite sampling.

Sources: [integrity repairs](experimental_integrity_repairs_v1.md), [rapid experiments](rapid_issue_sweep_v1.md), [scoped follow-ups](remaining_research_checks_v1.md), [reproduction check](reproduction_check_2026-11-27.md), [functional discovery](functional_discovery_v0.md), [physical cascade](physical_cascade_v1.md), [physical OR](../research/PHYSICAL_OR_V1.md), [maze dev gates](protocol_D_dev_gates.md), [matched tempo](matched_tempo_v3.md), [numeric handoff audit](../workbench/HANDOFF_AUDIT_V1.md). No source pins, historical artifacts or simulator behavior changed by this agenda.
