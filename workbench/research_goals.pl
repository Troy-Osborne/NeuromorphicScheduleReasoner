:- module(research_goals, [research_goals/1]).
% G0–G7 identity and pack bindings preserved from the November agenda.
% December status reconciliation: docs/RESEARCH_STATUS_2026-12-03.md.
% External records are scoped observations, not dynamic certification.
goal("G0",
    "Run first",
    "Local execution and evidence integrity",
    "Does this checkout execute and export trustworthy receipts?",
    "Earlier Windows SQLite failure was addressed in the current test, but local verification is still required.",
    "Run combined tests, HTTP smoke, then four-job quick-check. Review all receipts and export.",
    "All tests and four jobs pass, complete receipts and hashes; no stale processes or pin mismatch.",
    "If any check fails, fix the apparatus before interpreting physical results.",
    "packs",
    "quick-check.json").

goal("G1",
    "Run after G0",
    "Discover useful physical functions",
    "Can Prolog identify nonconstant functions from measured outputs rather than intended wiring?",
    "External repertoire archive: 2016 trials, 224 replays; c03 AND/OR/OR, c04 zero/A-and-not-B/XOR, c06 OR/OR/OR at .3/.6/1.0 for seeds 3–8. Not universal contracts.",
    "Inspect existing repertoire evidence before repeating D1. Run the separate context-switch V1 nine-shard campaign; smoke c03 seed 9 had 36/36 endpoint/reset/return agreement.",
    "Complete raw grid and reverse replay; driven input separation, null arm zero, stable nonconstant rows and measured cut effects. Retain constant/unresolved cases.",
    "Review full context development results, then freeze new independent amplitudes, phase, frequency, noise and history contexts. Do not promote endpoint tables to continuous ranges.",
    "packs",
    "discovery-goal.json").

goal("G2",
    "Run after G0",
    "Regenerative relay depth",
    "Can frozen fixed8 transmit and recover at depth 2, 4 and 8?",
    "Earlier relay insertion changed 6/16 outputs. External fixed8 replication archive has 96/96 live/cut decoded outcomes at depths 1/2/4/8; not untouched holdout evidence.",
    "Inspect existing four-depth receipts; rerun only for an explicit replication or apparatus check, no retuning. Treat as replication unless untouched holdout provenance is established.",
    "All depth-2 live 0/1/0 and cut 0/0/0, clear spike margin, no near-clamp saturation; report depths 1/4/8 separately.",
    "If depth 2 fails, stop scale-up and diagnose phase, delivered current and gain; if it passes, proceed to physical composition.",
    "packs",
    "cascade-goal.json").

goal("G3",
    "Run after G0",
    "Scoped OR composition replication",
    "Does the fixed8 OR network reproduce its documented development behaviour?",
    "External OR4 development archive: fixed8 384/384, native2 280/384, all native2 mismatches false negatives. Two dev contexts, repeated live grids; not independent holdout.",
    "Review OR4 raw verifier and topology-specific failures. Diagnose native2 propagation and freeze a new context grid before confirmation; repeat existing campaign only for a stated reason.",
    "Full grid/replay, cuts, recovery, margin, unaffected-node checks; dev reproduction is not independent validation.",
    "Compare to fresh holdout before declaring usable OR interfaces; no decoded-bit reinjection.",
    "frontier",
    "").

goal("G4",
    "Design after G1–G3",
    "Predict heterogeneous physical composites",
    "Can measured interfaces predict a new NAND/OR/relay graph before execution?",
    "Measured NAND and single-direction substitution support restricted scopes; heterogeneous composition is unestablished.",
    "Freeze candidate interfaces, predict complete truth table and cut tables; compare live graph, isolated twins, cuts and actual substitution under fresh contexts.",
    "Full finite table agreement, signal margin, recovery, delay and no unintended interference within declared resource scope.",
    "Store scoped contract or counterexample; do not promote symbolic equivalence to physical equivalence.",
    "composites",
    "").

goal("G5",
    "Targeted diagnostic",
    "Identify why useful growth fails",
    "Which gate prevents viable developmental changes?",
    "Anchor calibration classified 480/480 held trials; synaptic contrast improved separation; growth pilots still produced zero passes/forks.",
    "Inspect gate failure logs; use onset/shape, phase and matched fork-disabled controls, then a frozen development pilot.",
    "Measurable gate engagement, persistent lineage and paired behavioral improvement versus no-fork; count costs separately.",
    "Zero growth is informative. Do not run large growth or maze sweeps until mechanism engages.",
    "frontier",
    "").

goal("G6",
    "Secondary / defer long sweep",
    "Temporal substrate comparison",
    "Does coupling or nonlinear forcing add value over matched classical controls?",
    "333 ms fixed controls achieved 600/600 vs native 599/600; V3 training encountered nonfinite losses; stable V4 successor exists.",
    "Run short stable V4 comparison first; inspect finite gradients, paired inputs/splits and classical projection. Only then plan larger matched experiment.",
    "All arms and seeds complete, finite, matched data; report paired effect and uncertainty, not just best accuracy.",
    "If near ceiling, design shorter/noisier or changed-frequency task on development data; no tuning on test.",
    "frontier",
    "").

goal("G7",
    "Blocked / design only",
    "Autonomous induction and recursive scaling",
    "Can a learned contract generalize to new instances and guide graph construction?",
    "Telemetry binding exists for measured NAND; recursive compiler/leases and supervisor exchange are reference models. Native communication, learned consolidation and large-scale physical composition remain unestablished.",
    "After G4, discover canonical typed motifs in wake/sleep observations, independently measure new instances, test substitution, release/reconstruction and hierarchical budding; then scale 2/4/8 modules.",
    "New-instance prediction, counterexample invalidation, isolation and compute/latency reporting; compare hand-built baseline.",
    "Keep maze held-out tests and large recursive networks blocked until relevant dev gates pass.",
    "patterns",
    "").

research_goals(Goals) :-
    findall(_{id:I,priority:P,title:T,question:Q,evidence:E,experiment:X,acceptance:A,next:N,tab:Tab,preset:Preset},
            goal(I,P,T,Q,E,X,A,N,Tab,Preset), Goals).
