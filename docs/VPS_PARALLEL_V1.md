# Staged VPS update and parallel session V1

For the small Linux VPS (one vCPU, roughly 1 GiB memory), prefer independent
symbolic workloads. This is an operational wrapper around existing verified
campaigns, not a new scheduler for neural dynamics or a distributed cluster.

From an existing NSR Git checkout:

    git fetch origin main
    git show FETCH_HEAD:scripts/nsr-vps-sync.sh > /tmp/nsr-vps-sync.sh
    bash /tmp/nsr-vps-sync.sh

Review the fetched script first if desired. It fetches main again, stages a
new detached worktree in ~/nsr-staged, runs three lightweight unit tests,
and launches a nohup supervisor with logs in ~/nsr-sessions. It prints
exact checkout, status, log and stop commands. It does not edit or restart
any existing worktree, fleet, mailbox, nginx or systemd service, install
packages, change credentials or enable external access. Existing Git access,
Python 3.10+ and SWI-Prolog are prerequisites. Use a non-root account where
possible; no privilege changes are performed. Optional environment:

    NSR_WORKERS=1 NSR_PROFILE=smoke bash /tmp/nsr-vps-sync.sh

NSR_STAGE_BASE, NSR_RUN_BASE, NSR_PYTHON (absolute interpreter or command),
NSR_EXPECTED_REVISION (exact fetched main SHA), NSR_WORKERS (1 or 2) and
NSR_PROFILE (smoke or full) are supported. Smoke is 3 compiler cases and
4 generations on seed 11. Full is 288 compiler cases and three independent
64-generation campaigns on seeds 11,12,13 (192 generations total).
The compiler and first seed launch first; later seeds queue behind them.

The supervisor gates launches on Linux MemAvailable >=256 MiB for one
child, >=400 MiB for two, and >=1 GiB free disk. These are conservative
admission checks, not hard memory guarantees or cgroup limits. Other
services can consume resources after admission. On one CPU simultaneity
means time-sharing, not expected speedup. No Torch jobs are admitted.
One supervisor per session parent, at most two active children including
verification. Low disk, session STOP, signal or wall budget halts new
dispatch and requests cooperative STOP in initialized campaigns. The
8-hour limit is cooperative; a current bounded solver can finish afterward.
If insufficient resources persist without active jobs for 30 seconds,
the session exits incomplete. Exit zero means every child campaign completed
and its original verifier returned zero; a scientifically negative result
can be verified. Nonzero, partial, blocked or verification failure must be
inspected rather than described as success. Logs are separate per run and
verification. Session status is a checkpoint, not proof of live processes.

The launcher uses a fresh session folder by design. If the supervisor is
killed unexpectedly, its children may continue. Inspect the printed PIDs,
process list, run status and logs first. Do not start a duplicate campaign.
To resume a partial campaign, after ensuring its child has exited, remove
that campaign's STOP marker and repeat its run_command from manifest.json
in the original staged checkout with the original interpreter/options.
Do not automatically rerun or overwrite failed or orphaned receipts.
The standalone campaign commands remain available in CHEATSHEET.md.
No public export is automatic. Inspect the separate private fleet status
if installed; this wrapper is not a replacement for the fleet.

Return the session manifest/status, individual run status and raw receipts
for research review. The full session may exhaust all jobs quickly.

## Persistent experiment checkoff

New sessions in the same NSR_RUN_BASE automatically consult earlier session
receipts before dispatch. Exact campaign identity is the versioned module,
case grid or generation count/seed; source/config mismatch for the same
identity triggers review. A previously checked-off campaign is
already_verified, including a valid negative outcome. It is not launched or
replayed. A prior partial, missing, changed, or unverified record for the
same identity becomes review_required rather than a new experiment. Resume
or verify the original folder using its pinned checkout. The previous
verifier's successful log and full receipt inventory must exist; newer
sessions also record a SHA-256 fingerprint of the raw receipts and manifest.
Legacy sessions without fingerprints rely on their local status and
verification log (not independent re-verification). Trust the local operator
and keep all evidence; never fabricate checkoff records.

To request a seed variant (compiler remains checked off if already completed):

    NSR_FIRST_SEED=21 bash /tmp/nsr-vps-sync.sh

Choose a seed range for a scientific reason, not endless practice. To repeat
a completed exact campaign intentionally, document the reason (12–400
characters); this applies to all already-verified jobs selected in the session:

    NSR_REPEAT_REASON="Independent runtime replication after platform change" bash /tmp/nsr-vps-sync.sh

An incomplete or conflicting previous session still requires review; this
flag does not bypass it. Exact duplicate detection is scoped to the same
session parent and named catalogue jobs; it does not yet import unrelated
standalone campaigns, identify overlap between smoke/full grids or reconcile
other coordinators. A solver budget-exhausted outcome is an executed case,
not a proof of infeasibility. Verification failure remains a blocker.
No change to pinned experimental producers or the existing fleet ledger.
