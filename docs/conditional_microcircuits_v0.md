# Conditional microcircuits V0

Goal: learn a small computational function, preserve it by default, add a
local exceptional computation when observations require it, and simplify
when the entire declared contract permits it. This is a non-temporal
reference layer plus a separate physical substrate screening protocol.
Neither is a claim of autonomous morphogenesis or general reasoning.

## Exact reference

Four binary inputs a,b,n,e; n,e are local neighbour events. The teacher is
normally a AND b, except when n AND e is true, when it computes (NOT a) AND b.
Candidate families are finite and predeclared: primitives, guarded wire
insertion (XOR or OR with an event), and guarded alternate gate selection.
Rank by observed errors then gate count. Fit normal contexts first, then
reveal two of four exceptional rows; evaluate on the other two. The final
full-table fit is exhaustive verification, not held-out prediction.
A separate single threshold-unit perceptron is trained as a baseline.

Fork duplicates a node and reroutes one consumer, not all consumers.
Prune removes unreachable gates; simplification merges nodes with the same
truth table across all 16 inputs (including neighbour contexts). Verify
equivalence before accepting structural contraction. Insertion extends the
path before a gate and must be identity in inactive contexts. The reference
runs an 8x8 periodic grid synchronously for 8 generations, using previous
generation self/west/north/east states; compare the learned circuit and
context-blind circuit against the teacher. This is a local-pattern
demonstration, not an independent generalisation benchmark.

The model observes labelled outputs, not teacher internals. Its candidate
language contains the teacher's function by design. It does not invent
new grammar productions. Exact truth-table enumeration is deliberately
limited to four inputs and is not a scalable verification algorithm.

## Physical substrate screen

Use the current MorphogeneticSubstrate, independent fast-loop copies and
a fixed held-carrier encoding. Test six weight configurations including
null, excitatory and inhibitory candidates. Measure output spike fraction,
continuous RMS, input spike counts, live nodes and actual edges over all
four inputs, two amplitudes and two phases. A stable table requires
agreement across all tested contexts and seeds. A constant table is not
evidence of useful logic.

Interventions: remove A/B edge, force same-carrier fork of output node,
fork then kill child, insert relay into A path. These are explicit
mechanism interventions, NOT autonomous learning or pruning. No metabolism
or dopamine updates; eligibility and G still evolve within probes. The
actual fork splits energy and sets child alpha=.6, so it is not assumed to
be a semantics-preserving copy. Each arm starts with matching initial
tensor hash and separate execution. Replay driven 11 condition. Report raw
paired deltas; test input encoding and null arm before interpreting tables.
An inserted relay that changes behaviour is a useful counterexample.

Physical learning (reward-modulated weights), automatic growth trigger
and metabolic pruning are subsequent independently controlled tests, not
silently simulated by this reference. No contract promotion until fresh
input contexts and measured interventions support it.

## Run (new output paths, exclusive create)

    python tests/test_conditional_microcircuits.py
    python experiments/conditional_microcircuits.py --output experiments/results/conditional_microcircuits_v0.json
    python experiments/microcircuit_substrate_screen.py --seeds 0 --candidates null a sum_high --output experiments/results/microcircuit_substrate_smoke_v0.json

Full physical screen (1728 trials + 18 driven replay checks):

    python experiments/microcircuit_substrate_screen.py --output experiments/results/microcircuit_substrate_screen_v0.json

Return the JSON results and any errors. Do not retune on the held-out
exception rows or label a physical candidate by intended wiring.
This branch adds only new files. No prior protocol or artifacts modified.
Author has not run the Python files in the repository environment.

## Physical learning and development (additional pilot)

`microcircuit_learning_growth.py` compares no reward, signed output error,
and positive correct-output reinforcement on AND/OR/XOR. Identical initial
weights, eight epochs, training amplitude .6 and phase 0; transfer only
weights between independent samples, with explicit [-4,4] clamp. Test
with dopamine zero and disjoint phase/amplitude contexts. This local
eligibility rule cannot create edges, and may fail to learn even simple
functions. Record that outcome, not a tuned replacement.

Growth enabled vs disabled both execute metabolism and the same phase-continuous
45 -> 54 Hz input, differing only by fork cap. Compare input coherence
and uncalibrated corrected projection gates separately. A second paired
arm explicitly reduces the non-anchor output neuron's starting energy;
both pruning arms have zero reward and forks disabled. Record actual
alpha/caste/edge counts. This is a targeted pruning intervention, not a
claim of task-directed pruning. No autonomous useful growth assumed.

    python experiments/microcircuit_learning_growth.py --seeds 0 --tasks and --output experiments/results/microcircuit_learning_growth_smoke_v0.json
    python experiments/microcircuit_learning_growth.py --output experiments/results/microcircuit_learning_growth_v0.json

`microcircuit_reasoner.pl` is an independent exact symbolic reference:
infer all consistent two-input tables, distinguish equivalent/changed
rewrites, and check exceptional changes are confined to the specified
neighbour trigger. The tables must be grounded and fully measured before
being treated as contracts; importing physical results and validating
their evidence is still future work.

    swipl -q -g run_tests -t halt test_microcircuit_reasoner.pl

These added scripts/tests have not been executed in the repository environment.

Whole-fragment primitive synthesis now contracts De Morgan's four-gate AND expression to a single AND after checking every row. Partial observations retain a set of distinct consistent truth tables, with unobserved rows ranked by the balance of predicted outputs. The chosen low-cost hypothesis is not automatically a validated contract. No global minimisation claim.
