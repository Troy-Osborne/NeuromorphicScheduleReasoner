# Vicarious learning workbench — bounded first milestone

A Prolog organism learns a scoped input/output model from its own experiments and other organisms' records. The learner maintains all sixteen possible exact two-input Boolean truth tables, uses existing microcircuit_reasoner:infer_two_input/2, and retains four-valued cell evidence (unknown, observed zero, observed one, mixed). This deliberately small environment makes abstention and experiment selection testable before extending to temporal and compositional circuits.

## Run

From NSR repository root (Python 3.10+, SWI-Prolog; no Torch or new server for this demo):
```sh
python3 -m unittest research.test_vicarious_learning -v
python3 -m research.vicarious_learning demo /tmp/nsr-vicarious-demo.json
```
The demo uses NSR's actual deterministic circuit_lab inhibit DAG with n=e=0. Both arms begin with one direct observation; the vicarious arm receives two teacher table entries. Prolog chooses the next input by maximizing the minimum number of hypotheses eliminated across possible binary outcomes. Fresh DAG evaluations supply direct results. Stop when the version space has one table or no discriminating query. Expected direct counts 4 vs 2 (including initial trial). Reference checks on all four inputs are not used in selection; same deterministic oracle, not blind or independently validated transfer. This is a reference learning-efficiency demonstration, not physical circuit training.

## Actual NSR experimental observations

Use existing supervisor/evidence_ledger.py to ingest a real validated discovery artifact and export a private snapshot:
```sh
python3 -m supervisor.evidence_ledger /path/to/private.sqlite snapshot > /tmp/nsr-evidence.json
```
Select one artifact SHA and an existing cell ID from the snapshot:
```sh
python3 -m research.vicarious_learning from-ledger /tmp/nsr-evidence.json ARTIFACT_SHA CELL_ID /tmp/observations.json
python3 -m research.vicarious_learning analyze /tmp/observations.json /tmp/learning-report.json
```
The projection includes only cells in the same artifact with identical full scope except input; it preserves candidate, weights, amplitude, arm, source hashes, seed context and trial fingerprints. It does not conflate cut and live circuits, independent seeds, or differing amplitudes. Trial IDs cannot be duplicated. An upstream snapshot is reported evidence, not independently rerun here. Actual direct observations for such a context require a separate reviewed experiment adapter; do not relabel borrowed results as direct. No automatic mutation of live NSR, worker ledger or NPC state.

## Model interface

Observation bundle: schema nsr.vicarious_observations/1, scope_id 64-hex, observations max256. Each row has id (unique SHA-256 witness), scope_id, input [a,b], bit (0/1), channel (direct/vicarious), phase (train/check). Context metadata outside rows is advisory; a hash is not authorization. Report has direct_only and combined candidate tables, per-cell counts, predictions, next_experiment and check outcomes. Conflicts yield zero exact candidates and a repeat recommendation; missing labels remain unknown. Checks never filter candidates. No negative inference from missing data.

## Next

Connect reviewed NSR experiment manifests and workers to answer the proposed discriminating queries; extend hypothesis grammar to timing/thresholds/contexts and compare model complexity; export scoped claims and counterexamples to Hollowmere's learning workbench as evidence, not executable actions or guaranteed applicability. This release is offline and intentionally avoids a new daemon on the VPS.
