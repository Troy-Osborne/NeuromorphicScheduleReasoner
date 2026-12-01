# Resource-aware research execution — draft V1

Status: enabling infrastructure, not a changed scientific protocol. The
operational instrument is a subordinate track, deferred until the active
repertoire evidence has been collected and reviewed. Do not merge or switch
the active experiment checkout during a run.

## Read-only progress

From the repository root (after review, or from a separate checkout with an
absolute path to the live run folder):

    python -B tools/campaign_progress.py runs/repertoire-discovery-01
    python -B tools/campaign_progress.py runs/or4-dev-01
    python -B -m unittest discover -s tools -p test_campaign_progress.py -v

This reads manifests and completed receipts or promoted OR4 files without
acquiring the batch lock, importing Torch or writing anything. It reports
observed completion markers, not independently verified scientific results.
A partially written receipt is skipped with a warning. A snapshot may race
with completion. OR4 timings are approximate differences between the raw file
write timestamp and the intent timestamp in the original live folder; copied
files or multiple attempts can make them unreliable. ETA uses the median of
at least two completed jobs multiplied by the number of unfinished jobs,
including the whole in-flight job. It assumes future sequential jobs cost
roughly the same; heterogeneous workloads and contention may invalidate it.
Do not treat an estimate as a deadline or as evidence certification.

## Reference platform

Reported Windows machine: Celeron N4000 (two physical/logical cores),
4,092,243,968 bytes installed RAM, Intel UHD 600. User observed two simultaneous
Python campaigns at 40–80% CPU and approximately 400 MB Python memory (whether
aggregate or per process is not established). Browser RAM use is not a measure
of available simulation capacity. No measured concurrency optimum yet.

## Future bounded concurrency benchmark

First complete and export current campaigns. Freeze a small representative
development-only workload and source/environment pins. Compare one and two
single-thread subprocess workers; only test three, four, six or eight if
memory headroom, paging and throughput justify escalating. Eight logical
helpers need not be eight CPU-intensive processes. No new automatic execution
or optimisation on a holdout.

- Use distinct new directories for each arm and repetition. Freeze seeds,
  trial order within each job, matched inputs, timeouts, verifier and workload.
- Record per-job wall time, whole-batch wall time, completed verified trials
  per second, process-tree peak RSS, system available memory, CPU usage,
  paging, failures and responsiveness. Keep monitoring overhead measurable.
- Alternate arm order, repeat each arm at least three times where affordable,
  use equal work and record contention, power policy and thermal conditions.
- Compare scientific fields and deterministic state receipts where specified;
  do not require wall-time/metadata bytes to match. Preserve negative results.
- Keep the original batch runner and verifier authoritative. A future bounded
  coordinator owns the existing directory lock, dispatches each job once,
  retains per-attempt receipts, handles cancellation and never counts a
  failed or incomplete attempt as complete. Prove sequential/parallel
  equivalence and Windows child-process cleanup before enabling by default.
- Default to no more than two CPU-intensive workers on the reference machine
  until evidence supports another setting. Resource admission and scientific
  authority are independent. Do not silently retune simulator settings.

## Deferred operational track

After data review, begin with instrument-scoped opt-in session recording,
bounded queues, monotonic time, dropped-sample markers, and deterministic
replay where possible. No global keystroke monitoring. Core research remains
primary and has no dependency on the instrument. Observation-derived patterns
are candidate hypotheses only; controlled tests and review gates govern any
knowledge promotion. Public displays clearly label real, reference and
illustrative behavior. Live use must not alter experimental source pins,
seed streams or active schedules. Run the instrument in an isolated optional
process with explicit resource limits; do not compete for resources by default.

No simulator, experiment plan, pinned source or existing runner is modified
by this draft. The concurrency benchmark and operational instrument remain
designs, not implemented capabilities.
