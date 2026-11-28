# Experiment construction language — NSR batch/1

## Purpose

A small data-only language for turning scientific questions into reproducible local
execution batches. This is an orchestration layer on top of the existing
protocols, not a replacement for the G-action manifest validator, Functional
Discovery verifier, run sidecars or golden test apparatus. It is the first
transport boundary for the later Prolog modal planner: a hypothetical world or
claim can request measurements, but the result is not a proof of the claim.

## Run

Install the Python dependencies from `requirements.txt` and use source files
that match the plan's required fingerprints. From the repository root
(PowerShell or ordinary terminal):

    python tests/test_experiment_batch.py
    python experiments/experiment_batch.py preview experiments/plans/smoke_v3.json
    python experiments/experiment_batch.py run experiments/plans/smoke_v3.json batches/smoke_v3
    python experiments/experiment_batch.py status batches/smoke_v3
    python experiments/experiment_batch.py pack batches/smoke_v3 smoke_v3_results.zip

The runner executes in the foreground, serially, with one Torch/BLAS thread per
supported protocol. Leave your computer running and prevent sleep if appropriate.
Ctrl+C stops the runner; rerun the same `run` command with the same plan and folder
to resume. Completed jobs are rechecked then skipped. A failed/interrupted job
gets a fresh attempt directory, not a replacement output. Timeout is per job;
large jobs can still take a long time. An abruptly killed process may leave an
incomplete attempt or a child finishing its own old attempt; it cannot reuse the
next attempt's output path. The OS advisory lock prevents cooperating batch runners
from concurrently writing the same folder. Do not edit inputs or run competing
processes against the same batch directory. An incomplete receipt is not trusted;
if verification refuses a damaged receipt or manifest, preserve the batch and
start a fresh directory. No automatic adaptive decisions or detached service.

## Initial research queue (separate batches)

The V3 plans pin the Functional Discovery runner, verifier and CPU shadow state
implementation. The job definitions are identical to V2. Resume older batches
with their original checkout and plan.

| Plan | Jobs | Scope |
| --- | ---: | --- |
| `smoke_v3.json` | 4 | Execution checks only: 4 cascade trials, 16 Functional Discovery trials, 6 fixed and 6 trained test observations, plus internal replays |
| `cascade_holdout_fixed8_v3.json` | 4 | 96 cascade trials, 4 driven replays; one frozen candidate fixed8, depths 1/2/4/8 |
| `discovery_dev_v3.json` | 7 | 672 held-carrier trials, 112 replays; all seven candidates, 3 seeds, 2 amplitudes, four input rows, four arms |
| `matched_tempo_v3_batch_v3.json` | 9 | Six fixed conditions and three trained conditions, 100 held test observations per condition shared by its arms; expensive |

Start with the smoke. Then prioritize the fixed8 cascade if the frozen holdout
has not yet been opened. If already run or inspected, retain the prior artifact and
label any new run a repeat, not a fresh holdout. The discovery batch is exploratory;
we do not use its results as a physical guarantee. The trained/fixed tempo batch
revisits #12 and can be left until after the shorter composition experiments.
The plans do not invent new experimental protocols: they execute the previously
specified experiments. Splitting by candidate, depth, seed or condition makes
progress resumable without changing within-job trial settings. Replay only within
each existing protocol; additional repeat jobs are not extra independent samples.

Example commands:

    python experiments/experiment_batch.py run experiments/plans/cascade_holdout_fixed8_v3.json batches/cascade_holdout
    python experiments/experiment_batch.py pack batches/cascade_holdout cascade_holdout_results.zip
    python experiments/experiment_batch.py run experiments/plans/discovery_dev_v3.json batches/discovery_dev
    python experiments/experiment_batch.py pack batches/discovery_dev discovery_dev_results.zip
    python experiments/experiment_batch.py run experiments/plans/matched_tempo_v3_batch_v3.json batches/matched_tempo
    python experiments/experiment_batch.py pack batches/matched_tempo matched_tempo_results.zip

`pack` may export an incomplete batch, returning a nonzero exit code to identify
that fact. Upload the resulting ZIPs in a new message when ready, including failed
attempts. Do not edit JSON or only return the successes. The runner cannot send
results to an assistant automatically, and does not need network access.

## Language

JSON root: `schema` = `nsr.batch/1`, `name`, human-readable `purpose`,
`required_sources` (relative file paths mapped to SHA-256), `max_jobs` (1–256),
`groups` (nonempty). Every group has `id`, `protocol`, `params`, `matrix`,
`timeout_seconds`, and a human-readable `claim` label. No free-form code,
commands, filenames or expressions are accepted. All protocol parameters are
explicit; parameters in `matrix` override nothing (they must be disjoint from
`params`). Each matrix element is the complete argument value; list-valued CLI
arguments thus require nested lists, e.g. `"depths": [[1], [2], [4], [8]]`.
The compiler forms the Cartesian product in deterministic key order and rejects
overlapping trial blocks, repeated values, unknown fields and budget overflow.
The overlap policy deliberately rejects multiple tempo designs sharing seed, SNR
and window in the same mode; declare a separately named batch for another design.
A holdout batch may contain only one cascade candidate across its groups. This
is a guard, not proof of prior development selection or blindness.

Registered protocols and required fields:

* `cascade`: `split`, `depths`, `candidates`.
* `discovery`: `seeds`, `amplitudes`, `candidates`.
* `tempo_fixed`: `seeds`, `snrs`, `window_ms`, `n_train`, `n_test`, `drive_amplitude`.
* `tempo_trained`: `seeds`, `snrs`, `window_ms`, `n_train`, `n_test`, `n_osc`, `epochs`, `lr_grid`.

Job IDs are content-derived from normalized job definitions (including claim and
timeout); matrix ordering is recorded in the immutable plan. `preview` expands
but does not execute or pin the local environment. The supplied plans pin the
reviewed execution sources; if line endings or code changed, the pin check will
refuse. Do not simply erase pins to bypass this; review the diff, generate a new
versioned plan and use a fresh folder. A manifest also pins all top-level Python
and Prolog files and experiment Python modules plus the local Python executable,
platform and Torch build. This intentionally makes resume conservative. It does
not hash the entire operating system, dependency tree or Python interpreter.

## Evidence package

`manifest.json` records the full plan, expanded jobs, source hashes and local
environment before computation. Each `job-id/attempt-NNNN/` contains:

* `intent.json`: job, exact argument vector, start time, manifest hash.
* `stdout.log`: all child stdout and stderr.
* `result.json`: native protocol output, if produced.
* `result.json.run.json`: native sidecar when supported by the protocol.
* `receipt.json`: terminal status, elapsed time, file hashes, and verification
  result or error. A complete receipt is reverified on resume/status/pack.

The adapter checks exact expected trial keys and output schema, source hashes,
then recalculates spike-based classifications and cascade summary, delegates to
the existing FD verifier and verifies replay coverage/identity and spike rates,
or recalculates tempo accuracy from raw recorded predictions and labels.
Scientific failures (e.g. failed live transmission or unstable Boolean rows)
are valid observations when their data pass integrity checks. Failed validation,
nonzero child exits, interruptions and timeouts are not completed jobs.

Limitations: this is a local integrity and orchestration layer, not a tamper-proof
signature, independent simulation reproduction, or comprehensive scientific
validator. Some raw secondary metrics, physical assumptions, cross-job data-hash
pairing, configuration equivalence, prospective G-action manifests and full
Prolog evidence promotion still require review. Native protocol outputs are not
rewritten or aggregated into a new scientific result. Independent seeds are not
assumed to be independent observations. Check the actual result fields and pair
identities before making claims. Resume is per job, not per inner simulation
trial. The `status` and `pack` commands need the original source snapshot to
revalidate. OS lock has not been exercised on Windows in this environment.

## Connection to modal planning

Next version: stable entity and revision IDs, world IDs, action-typed accessible
world transitions, graph/port constraints, declared preconditions and expected
observables. A Prolog planner can emit a JSON request with a claim identifier and
registered experiment protocol. It will then read validated observations as
scoped evidence of (or counterexamples to) a proposed capability. Possible-world
truth, empirical observation, and necessity across a complete bounded model must
remain distinct. V1 does not yet compile arbitrary graph topologies, run Prolog,
or generate new experiment implementations. Add an adapter with adversarial
tests for each new experiment family, then introduce a typed graph construction
language with explicit intervention arms and resource budgets.

## Local verification

Eight focused tests passed (expansion, budgets/overlap, untrusted protocol/option
rejection, holdout constraint, duplicate/nonfinite JSON and exclusive writes,
incomplete attempts, revalidation/tamper detection, preserved failed retries).
All four real smoke jobs ran successfully with PyTorch 2.10.0+cpu and were
revalidated/skipped on resume; a complete evidence ZIP was produced. Full
research runs, Windows-specific execution and SWI-Prolog are not tested here.
The original batch release preserved the combined repository files and historical
data. The batch tests now run through `python run_all_tests.py` as well.
