:- module(research_goals, [research_goals/1]).
% Reviewed agenda at main 98bda8bbbbda07c988988d9998a45d9ec574ace0; not dynamic scientific certification.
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
    "D1 has an archived c06 smoke and verified NAND instances in another protocol; neither establishes the full discovery grid.",
    "Run all seven D1 candidates, three seeds, two amplitudes, live and three cut arms.",
    "Complete raw grid and reverse replay; driven input separation, null arm zero, stable nonconstant rows and measured cut effects. Retain constant/unresolved cases.",
    "Freeze promising candidates and design fresh amplitude, phase, noise and history contexts; otherwise diagnose encoding/readout.",
    "packs",
    "discovery-goal.json").

goal("G2",
    "Run after G0",
    "Regenerative relay depth",
    "Can frozen fixed8 transmit and recover at depth 2, 4 and 8?",
    "Earlier relay insertion changed 6/16 identity outputs; fixed8 was selected in development.",
    "Run frozen fixed8 plan, four depths, no retuning; treat as replication unless untouched holdout provenance is established.",
    "All depth-2 live 0/1/0 and cut 0/0/0, clear spike margin, no near-clamp saturation; report depths 1/4/8 separately.",
    "If depth 2 fails, stop scale-up and diagnose phase, delivered current and gain; if it passes, proceed to physical composition.",
    "packs",
    "cascade-goal.json").

goal("G3",
    "Run after G0",
    "Scoped OR composition replication",
    "Does the fixed8 OR network reproduce its documented development behaviour?",
    "Fixed8 had 16/16 live and cut agreement in each of two dev contexts; native2 failed live rows.",
    "Run the documented physical OR dev command and independent raw verifier. Freeze new context grid before a separate holdout.",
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
    "Telemetry binding exists for measured NAND instances; no general autonomous grammar induction or physical large-scale composition established.",
    "After G4, discover canonical typed motifs, independently measure new instances, test substitution, then scale 2/4/8 modules.",
    "New-instance prediction, counterexample invalidation, isolation and compute/latency reporting; compare hand-built baseline.",
    "Keep maze held-out tests and large recursive networks blocked until relevant dev gates pass.",
    "patterns",
    "").

research_goals(Goals) :-
    findall(_{id:I,priority:P,title:T,question:Q,evidence:E,experiment:X,acceptance:A,next:N,tab:Tab,preset:Preset},
            goal(I,P,T,Q,E,X,A,N,Tab,Preset), Goals).
