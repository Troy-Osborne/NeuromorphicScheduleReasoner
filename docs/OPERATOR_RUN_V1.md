# Operator mode v1 — run, return, resume

The operator does not need to select experimental seeds, models, circuit
topologies or scientific metrics. This campaign is a frozen development grid
and deliberately does not promote any contract automatically.

## Windows quick start

Use a separate clean Git checkout of this change. Do not update the checkout
while a campaign is running. Install the repository requirements and SWI-Prolog
before disconnecting. Ensure git, Python 3.12 and swipl are on PATH; a local
.venv is preferred by the launchers. Run one worker at a time on a 4 GB machine.
Keep the laptop plugged in and prevent sleep; do not disable thermal protections.

- Double-click Run_Dumb_Smoke.cmd first. Runs the new reference tests and the
  12-row physical OR2 panel plus three replay trials.
- Double-click Run_Dumb_Tests.cmd for the multi-day campaign. Runs the combined
  regression/golden suite, additional test directories, Prolog tests and
  workbench smoke tests; failures block new physical work. Then it runs the
  balanced hierarchy, with up to 72 hours per launch. It may finish much sooner
  if the frozen grid completes or the gates find counterexamples.
- To stop, use Ctrl+C. To resume, use the same launcher and unchanged checkout.
  A power failure may lose the current test group or at most one incomplete
  physical chunk; completed receipts are verified, not silently overwritten.
  A deadline is checked between chunks and suites, not on every simulator tick.
  Test subprocess timeout is bounded, but killing arbitrary subprocess trees on
  Windows is not guaranteed. If a timed-out worker remains, close it before resuming.
- Copy return.zip from the sibling NSR-operator-days-v1 folder and send the copy,
  even for a software failure. The smoke folder is NSR-operator-smoke-v1.
  The ZIP is refreshed after test groups and every completed 12-row chunk; do
  not open or hold the original ZIP while it is being replaced on Windows.
  After abrupt power loss, resume before collecting the freshest ZIP.

Terminal alternatives:

    python -B -m research.operator_run ../NSR-operator-smoke-v1 --profile smoke --hours 2
    python -B -m research.operator_run ../NSR-operator-days-v1 --hours 72
    python -B -m research.operator_run ../NSR-operator-days-v1 --hours 24
    python -B -m research.operator_run path/to/return.zip --verify

If code/dependencies changed, use a fresh output directory (do not delete the
old run). The source pin includes Git revision and tracked Python, Prolog,
JSON, CMD, TOML and TXT files. The environment pin includes the executable path,
Python, Torch, NumPy, platform and SWI-Prolog path; it is not a full environment
lockfile or a cryptographic attestation. The verifier checks the archive hashes
and recomputes completed context decisions, not simulator trajectories or
unreported partial stages. SHA-256 detects accidental changes, not forgery.
Use the standard runner separately for existing experiment campaigns; this does
not exhaust all research questions or every possible test invocation.

## What is being measured

A balanced OR tree composes two OR2 children to produce OR4, then two OR4 children
to produce OR8. Unlike exact Boolean evaluation, links are actual simulator
spikes. All stages reserve eight anchor slots, with unused anchors quiet.
The root has three matched arms: intact, left binding cut, right binding cut.
At each stage all binary rows are exercised, with a common reset snapshot.
The OR2 root is judged against OR truth; larger stages use the previously
measured child and OR2 output-count tables, frozen before simulation. Predictions
include both child counts (exact), decoded output, and final spike count (within
two spikes), plus quiet decoded recovery and zero clamp ticks. A driven row is
replayed in all three arms. An upstream mismatch or a count mismatch matters
even if all decoded bits are correct.

| Stage | Binary input rows | Primary trials incl. three arms |
| --- | ---: | ---: |
| OR2 | 4 | 12 |
| OR4 | 16 | 48 |
| OR8 | 256 | 768 |

The days profile crosses 3 seeds, 2 amplitudes and 2 internal coupling modes:
12 contexts, at most 9,936 primary trials plus 108 replay trials. Each failed
stage blocks only its descendants in that context; independent contexts remain
runnable. Each passing stage can supply the next isolated child table. A
failure is retained as a counterexample, not patched away or classified as a
software error. Fixed phase, fixed 45 Hz carrier, fresh initial state, finite
binary rows, CPU, fixed topology, no learning. Variation in total node count
and position is part of the tested transfer, not controlled away. This is
exploratory development, not untouched holdout evidence, general OR certification,
or proof of autonomous assembly. Future work: count-drift models, heterogeneous
functions, context switching, separate holdouts and reviewed Prolog induction.

## What the operator needs to interpret

- Testing: do nothing unless the launcher stops or the machine needs attention.
- Paused: run the same launcher again when convenient.
- Software failure: send the ZIP, plus any console errors if no ZIP exists.
- Counterexample: a useful scientific result; the runner continues other contexts.
- Complete: send the ZIP. Completion does not imply every composite passed.

The run is single-process for physical simulation, CPU-only, and has no network
calls. No automatic installation or code changes are made. Actual runtime on
your machine is unknown; use the smoke run to establish a local baseline.
