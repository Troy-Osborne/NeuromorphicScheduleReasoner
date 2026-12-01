# Repertoire campaign V1 — 1 December 2026

Goal: test whether independently measured small functional constituents can support
multiple constructions and, eventually, dynamic allocation of a finite substrate.
These experiments measure prerequisites, not autonomous self-assembly, learning,
physical hardware performance or general intelligence.

Use an LF checkout (`git -c core.autocrlf=false clone ...` for a fresh checkout),
Python with project requirements, SWI-Prolog, and distinct run directories.
Do not update code or dependencies mid-campaign. Do not run other queue workers
against the same batch. Stop on apparatus failure, not on a valid scientific
counterexample. All results are unreviewed until examined.

## Preflight
```sh
python run_all_tests.py --require-prolog
python -m workbench.http_smoke
python -m compiler.collective.lease_verify lease-repertoire-01.json
python -m experiments.experiment_batch preview experiments/plans/discovery_repertoire_v1.json
python -m research.repertoire_campaign_v1 preview
```
If preflight fails, diagnose rather than treating the run as valid.

## A — discover robust specialists
First run the existing G1 discovery_dev_v3 plan if it has not already been completed
and reviewed. The new frozen exploratory grid is six seeds (3–8), three amplitudes
(.3,.6,1.0), seven candidates, four inputs and four intervention arms. Fourteen
jobs, 2,016 primary rows plus 224 reverse-replay checks; 42-hour cumulative
timeout ceiling, not a runtime estimate. The original dev grid uses seeds 0–2
and amplitudes .4/.85. Report candidate stability, live/remove_a/remove_b/disconnect,
null response, measured cut effects, signal separation and any unresolved rows.
Individual seed blocks are not a single combined validated contract.
```sh
python -m experiments.experiment_batch run experiments/plans/discovery_repertoire_v1.json runs/repertoire-discovery-01
python -m experiments.experiment_batch pack runs/repertoire-discovery-01 repertoire-discovery-01.zip
```
Or preview/import workbench/queue_packs/repertoire_discovery_v1.json through
workbench.queue_pack. Do not run both paths unless an intentional repeat.

## B — frozen relay replication
Existing fixed8 four-depth plan, frozen contexts, no retuning. Four jobs, eight-hour
cumulative timeout ceiling. Report depth 1/2/4/8 separately, live and cut,
recovery, margins and clamp evidence. If depth 2 fails, do not advance to
larger physical graphs; diagnose signal transfer. Previously seen holdout is
replication only.
```sh
python -m experiments.experiment_batch run experiments/plans/cascade_holdout_fixed8_v3.json runs/repertoire-relay-01
python -m experiments.experiment_batch pack runs/repertoire-relay-01 repertoire-relay-01.zip
```

## C — equivalent function, alternative structures
Three OR4 graphs (chain, balanced, crossed balanced), three OR2 nodes each,
two internal cuts each. Exact reference OR4 predicted before execution, not
fitted to output. Same two development contexts, two modes native2/fixed8,
16 inputs and live/cut. Six jobs, 768 primary rows and 48 replay executions.
12-hour cumulative subprocess timeout ceiling; full campaign may be much faster.
Run only after relay review. First do one small smoke job; a deliberate
--limit returns 1 while other jobs remain. Full dev run and pack:
```sh
python -m research.repertoire_campaign_v1 run runs/or4-smoke-01 --split smoke --limit 1
python -m research.repertoire_campaign_v1 run runs/or4-dev-01
python -m research.repertoire_campaign_v1 pack runs/or4-dev-01 --zip or4-dev-01.zip
```
Repeat the same run command to resume after interruption. Completed files are
reverified and failed attempts kept separately. Keep logs and the zip. The
same live condition is repeated for each cut; don't treat those rows as
independent observations. Seeds and amplitudes/phases are confounded in these
existing development contexts. Cut semantics differ by graph; compare each
to its own counterfactual prediction. Report exact live/cut agreement,
positive minima and negative maxima against threshold six, recovery/clamp,
unaffected nodes and disagreement by topology. Fixed8 vs native2 jointly changes
weight and gain. A failed topology is informative, not a reason to tune on
these contexts. The OR screen initializes separate graphs; it is not yet a
live handover or shared resource benchmark. Future work: dynamic rerouting with
state continuity, verified resource costs and a fixed architecture comparator.

Send the three ZIPs and the lease receipt. No automatic promotion of observations
to reviewed contracts. Earlier results with invalid timebases/SNR are excluded.
