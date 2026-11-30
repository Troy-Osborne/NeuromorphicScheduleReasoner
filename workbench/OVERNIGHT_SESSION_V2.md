# Durable overnight session V2

First of two readiness increments. Use the existing governance agenda and
pinned G0/G1 native plans, without changing native producer files or source pins.

    python -m workbench.overnight_session start ../night-02 --hours 8
    python -m workbench.overnight_session status ../night-02
    python -m workbench.overnight_session resume ../night-02 --hours 4

Each start/resume explicitly grants a new **active segment** budget; it is
not silently reset on crash. Completed work is not rerun. A clean exact Git
revision, producer fingerprints, environment and frozen plan/unit list must
match. G0 consists of individually journalled preflight checks, then four
smoke jobs, then seven complete discovery grids. No holdout, no automatic
retuning, and no scientific promotion. Recorded failures stop permanently in
this campaign; review and repair in a separate fresh campaign.

On interruption, inspect the directory. A native job with a complete verified
receipt but missing outcome is recovered without repeating computation.
A dangling intent without a complete receipt requires explicit
`--confirm-interrupted` after confirming the earlier process stopped. This
option does not override a recorded failure. Old native attempts remain
untouched. A timeout with recorded outcome is a failure, not automatic retry.

Each event is written to an individual temporary file, flushed/fsynced and
atomically published, linked to the preceding event hash. A local advisory
lock prevents two writers in the same folder. The event files are authoritative;
ledger.jsonl and summary.json are regenerated views. On resume, completed
preflight log hashes and native manifest, artifact hashes and protocol
verifier receipts are checked. Hashes are integrity checks, not attestation
against a malicious local writer. Use a local disk, not network storage.
A sudden power loss can still lose the latest filesystem metadata.

Windows containment uses a gated child wrapper and kill-on-close Job Object.
No command begins until job assignment succeeds. A timeout or parent exit
closes the job; the process test checks a delayed grandchild does not survive.
POSIX uses a new process group. This is not sandboxing arbitrary code and
does not prevent independent unrelated workers. Do not run a competing worker.
A failure to attach on a host with restrictive nested jobs is a blocker.
Native job timeouts remain unchanged, with 45 seconds wrapper reserve and
60 seconds admission reserve; cleanup/verification and OS delays may exceed
the nominal segment deadline. This is not a guarantee of an exact wall clock.

Morning handoff: summary.json reports completed units, elapsed receipt times,
remaining worst-case timeouts, provisional discovery classifications and
raw artifact paths. The per-unit logs and native receipts remain available.
Status only reads the journal; resume rechecks artifacts. Outputs can contain
local paths and environment data. Do not publish without review.

The old overnight_research CLI remains available for compatibility. This
new runner has not been certified for unattended use on the owner's Windows
host; next iteration adds real evidence-driven candidate selection and
integrated local test instructions. Do not run it unattended until that trial.

`python -m workbench.overnight_session verify ../night-02` independently rechecks completed receipts without starting work. It returns nonzero for a dangling intent or recorded failure. See the strategy pool guide for separate deterministic tournament recovery and full replay verification.

Export a partial or completed evidence bundle using `python -m workbench.overnight_session export ../night-02 ../night-02.zip`. Includes event files, derived views, logs and native evidence (including incomplete attempts), plus a SHA-256 manifest; excludes the isolated Workbench data directory and lock files. Export does not certify scientific results. Package inventory is part of the frozen resume environment; reinstalling or changing dependencies requires a fresh campaign.

The adaptive extension adds frozen `--policy fixed|diversity|adaptive` on start, `--until preflight|smoke|discovery` on each segment, and `compare` after a complete verified G1 grid. See [Overnight readiness](OVERNIGHT_READINESS.md). Only ordering changes; all native plan factors and timeouts remain frozen. The replay report is retrospective, not independently validated.
