# Private device workers V1

A private, opt-in first slice of distributed research (#90). One authoritative
SQLite ledger on VPS; authenticated pull and result submission over an owner
SSH tunnel. No direct public port, arbitrary code execution, sensors, payment,
automatic downloads/execution or update. Existing same-host fleet and parallel
session runner remain unchanged. Python 3.10+ standard library only for clients.
SWI-Prolog, NumPy/SciPy and FreePascal are useful future approved task backends,
but not required or remotely callable by this V1. The first task catalogue
runs existing matched synthetic partial-knowledge episodes across sizes 6/16/32
and targeted/random/lexicographic policies. All outcomes including unknown
count if verified. No live Prolog policy choice, neural simulation, physical
promotion or general self-improvement claim.

## Stage on the VPS

From a clean checkout of this release, use a separate state directory
(prefer non-root operator, no service install):

    umask 077
    python3 -m research.device_workers init ~/nsr-devices-v1
    python3 -m research.device_workers enroll ~/nsr-devices-v1 laptop ~/nsr-laptop.json
    python3 -m research.device_workers enroll ~/nsr-devices-v1 phone ~/nsr-phone.json
    python3 -m research.device_workers submit ~/nsr-devices-v1 --first-seed 2000 --seeds 4
    python3 -m research.device_workers package ~/nsr-worker-v1.zip
    nohup nice -n 10 python3 -B -m research.device_workers serve ~/nsr-devices-v1 > ~/nsr-devices.log 2>&1 &

36 independent tasks. One credential per device; do not reuse a token on
multiple running client instances. Use a fresh unused seed range for more
tasks, 1–16 seeds (9 jobs per seed) per submission. Limit 144 pending, 4096
total tasks, 128 device credentials (including revoked), four slots each.
Use new versioned ledger after source changes; preserve old evidence.
Private credential files are sensitive; never share in GitHub or chat.

## Join an owner-controlled device

Transfer ~/nsr-worker-v1.zip and only that device's credential using your
existing SSH/SCP access. The package is deliberately an allowlist of five
Python source modules, manifest hashes, and Windows/Linux start scripts,
not the private repo. No compiled native binaries yet. Inspect source and
compare SHA-256 of archive to the VPS output. Extract to a fresh directory.
From another terminal, keep this SSH tunnel open (substitute actual host):

    ssh -N -L 127.0.0.1:8093:127.0.0.1:8093 OWNER@VPS

In extracted folder, run:

    python -B -m research.device_workers worker /path/to/credential.json --workers 2 --jobs 24 --idle-seconds 300

Windows example from CMD in extracted folder:

    python -B -m research.device_workers worker "%USERPROFILE%\nsr-laptop.json" --workers 1 --jobs 24

Use 1–4 workers; one OS process per active slot, thread-based local
coordination. Jobs is the maximum **per slot**; after the queue empties the
client waits up to idle-seconds (0–3600) then exits. Cooldown defaults to
2 seconds between jobs. Ctrl+C or a local STOP file prevents new tasks;
running tasks may finish, with a 60-second subprocess timeout. Delete STOP
and explicitly restart to opt in again. No startup persistence. These are
concurrency limits, not hard CPU/temperature quotas. On phone/low-memory PC
use one slot first, stop if hot or unresponsive.

An already installed worker can explicitly download a new minimal source
archive over authenticated loopback HTTP:

    python -m research.device_workers download /path/to/credential.json new-worker.zip

Never auto-run it. A source update may require a new coordinator ledger.
The package command works offline on the VPS. Source hashes gate the
protocol, not signatures of a trusted release; use SSH and compare hashes.
Do not hand friends the VPS owner SSH password/key. This first private
release is for owner-controlled devices; a dedicated restricted tunnel
account or separate reviewed HTTPS ingress and enrollment flow is needed
before inviting others.

## Monitor, pause and revoke (VPS)

    python3 -m research.device_workers status ~/nsr-devices-v1
    python3 -m research.device_workers pause ~/nsr-devices-v1
    python3 -m research.device_workers resume ~/nsr-devices-v1
    python3 -m research.device_workers evidence ~/nsr-devices-v1 1
    python3 -m research.device_workers revoke ~/nsr-devices-v1 laptop

Pause stops leases, not accepted in-flight results. A revoked token cannot
lease, download or submit; unfinished leases requeue up to three attempts.
120 s leases are short and fixed (no heartbeat extension); dropped tasks
requeue when status/submit/lease calls expire them. Unique fencing tokens
reject late and cross-slot results; identical accepted result retries are
idempotent. Replay reconstructs fixture and verifies probe outcomes. Timing
is client-reported and not payment evidence. One serial HTTP server limits
memory; replay consumes VPS CPU so throughput improvement is not guaranteed.
This is not the two-host WAN/dropout performance acceptance yet. CI tests
two local clients with two slots each, source package extraction, fencing,
revocation, tamper rejection and idempotence. No real devices or server
configuration changed by the repository change.
