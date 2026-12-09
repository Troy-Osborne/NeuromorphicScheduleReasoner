# NSR VPS research workers

The VPS fleet advances the same-host worker and private observation work in [issue #90](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/90). One coordinator runs one to three local auto-workers. The jobs use the existing partial Boolean research episodes. SWI-Prolog picks a policy using the verified history for the same graph size. Python executes the bounded episode and independently replays its observations before the coordinator accepts it. Unknown and negative conclusions are retained and included in the next policy decision. Accepted receipts are synthetic development evidence. Physical measurements and promotion still use the existing evidence pipeline and review gates.

The coordinator accepts new batches without a restart. It waits when the queue is exhausted. Jobs from different graph sizes can run together. Within a size, each new policy decision sees the previous accepted observation. Submissions name a starting seed and request 1–36 episodes across 6, 16, and 32 instances. A seed and size pair can be registered once in a state directory. An identical submission reuses its ID and an overlapping submission is rejected as a whole. Up to 72 queued or active jobs are admitted at once. Each attempt has a fixed wall deadline, with 60 seconds by default, and each job gets at most three attempts. The coordinator requeues interrupted attempts with the same frozen decision and a fresh token. A result can commit only for the current token. It pauses dispatch when free disk space falls below 128 MiB.

## Run and inspect on Linux

This uses Python's standard library and SWI-Prolog. Start in a checkout with a fresh data directory. Use two terminals with the same directory path.

```sh
python3 -B -m research.vps_fleet run /tmp/nsr-fleet-demo --workers 2
python3 -B -m research.vps_fleet submit /tmp/nsr-fleet-demo --first-seed 810 --jobs 20
python3 -B -m research.vps_fleet status /tmp/nsr-fleet-demo
python3 -B -m research.vps_fleet evidence /tmp/nsr-fleet-demo 1 --verify
```

The status has one entry per worker slot, with job, attempt, current policy, and lease time for running workers. It also includes queue totals, terminal conclusions, recent attempt timing and receipt hashes. Polling status leaves the workers running. `evidence --verify` exports an individual job with its frozen inputs, policy context, timing, attempts and raw evidence, and replays the stored Prolog decision and independent evidence check against the installed source pins.

Run `pause` or `resume` with the same data directory. Pause lets current attempts finish and holds later launches. Use Ctrl+C or stop the coordinator service to interrupt it. Restart with the same revision and state directory to recover its bounded retries. The independent status server serves the last checkpoint while the coordinator is stopped or restarting, and labels it stale after 15 seconds.

## Stage on the VPS

These install commands assume Debian, systemd, a working owner SSH account, and a reviewed checkout already available on the VPS. The unit examples use a separate non-login account and installation. The mailbox service stays under its existing account and directory. The fleet starts with one worker, one thread per episode, an aggregate CPU quota of 65%, and a 192 MiB worker-service memory limit. The small status service has its own 64 MiB memory limit. Test with one slot first on the VPS from issue #90 and check combined usage before increasing concurrency, especially if a mailbox campaign is also running.

```sh
sudo apt install python3 swi-prolog-nox openssl
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin nsr-fleet
sudo mkdir /opt/nsr-fleet
git archive HEAD | sudo tar -x -C /opt/nsr-fleet
git rev-parse HEAD | sudo tee /opt/nsr-fleet/DEPLOYED_REVISION
sudo sh -c 'umask 077; set -e; password=$(openssl rand -hex 32); printf %s "$password" | sha256sum | cut -d" " -f1 > /etc/nsr-fleet.sha256; printf "Status password: %s\n" "$password"'
sudo install -m 644 deploy/nsr-fleet.service deploy/nsr-fleet-http.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nsr-fleet.service nsr-fleet-http.service
```

Save the generated 64-character status password in your password manager. The service reads its SHA-256 digest. To rotate it, recreate the file and restart `nsr-fleet-http.service` so systemd reloads its credential. To use two slots after checking capacity, run `sudo systemctl edit nsr-fleet.service` and set:

```ini
[Service]
Environment=NSR_FLEET_WORKERS=2
```

Restart the coordinator to apply the change. The service accepts up to three slots, corresponding to the three supported graph sizes. On the VPS, submit or manage work from the existing SSH shell:

```sh
cd /opt/nsr-fleet
sudo -u nsr-fleet /usr/bin/python3 -B -m research.vps_fleet submit /var/lib/nsr-fleet --first-seed 810 --jobs 20
sudo -u nsr-fleet /usr/bin/python3 -B -m research.vps_fleet pause /var/lib/nsr-fleet
sudo -u nsr-fleet /usr/bin/python3 -B -m research.vps_fleet resume /var/lib/nsr-fleet
```

From your computer, forward the status port over your existing SSH connection:

```sh
ssh -N -L 127.0.0.1:8091:127.0.0.1:8091 OPERATOR@VPS
```

Open `http://127.0.0.1:8091/status` and sign in as `operator`. The native SWI-Prolog server binds to VPS loopback and requires Basic authentication for the fleet snapshot. SSH provides transport encryption. Keep the endpoint private and loopback-bound. It accepts read-only requests, and operator actions use the SSH shell. If the SSH client already uses local port 8091, change the first port after `-L` and use that port in your browser.

Use `systemctl status nsr-fleet nsr-fleet-http` and `journalctl -u nsr-fleet -u nsr-fleet-http` on the VPS. Back up the fleet database and manifest together, using a SQLite online backup or stopping the coordinator before copying the state directory. Consider an independent state directory on a new pinned release. The coordinator refuses to mix changed experiment source pins in an existing ledger.

## Verification scope

The automated test submits 20 episodes, sees two live worker slots through the authenticated Prolog server, replays their decisions and receipts, and submits another episode across a coordinator restart. It also checks expired and interrupted attempts, stale-token rejection, authentication, queue deduplication, pause and stale snapshots. This slice is same-host and LLM-independent. Off-host worker credentials and leasing, a live eight-hour VPS trial, and the bridge from scoped native neural evidence to the next physical hypothesis remain follow-up work in issue #90.

```sh
python3 -B -m unittest research.test_vps_fleet workbench.test_offline_frontier research.test_adaptive_partial_campaign workbench.test_verified_followup -v
```

## Passive research and the two sign-in pages

This increment builds on the same-host fleet. Physical context-switch evidence, spectral/SNR validation (see the open P0 audit), independently measured induction (#17) and cross-boundary transfer (#18) remain research priorities. Idle practice addresses a narrower question that can run independently: given incomplete component truth tables, which observations decide a target on a newly generated graph? Reviewed physical evidence and the existing campaign queue keep their own gates.

Idle practice starts off. The owner can choose balanced rotation or concentrate on graphs of 6, 16 or 32 components. After manual work drains, the coordinator admits at most one new case per minute, beginning at development seed 50000 per size. It skips registered cases, respects fleet pause and low-disk suspension, and stops at seed 100000. Changing a goal applies to future admissions. If a practice case exhausts retries, inspect its attempts and complete a verified manual case to release the hold. A fresh ledger is required when revision or source pins change. Plan capacity for the retained evidence.

On each case Prolog uses the verified history for its size to choose a probe policy. The worker records both possible consequences before each observation, then an independent evaluator replays the result. The observer sees which policy and graph size are running, fleet totals, and replayed outcomes in two successive windows of up to eight cases per size. A contradicted target is informative. Windows use different cases. Calibrated prediction accuracy, superiority over matched baselines and transfer to physical composites need separate tests.

### Configure access on the existing HTTPS server

Use an owner-controlled HTTPS hostname. The examples below use `research.example.org` as a placeholder. Keep the existing Workbench and private detailed status outside the proxy. Install the reviewed checkout and fleet as above, using a fresh state directory for this revision. The optional portal also requires Debian's `gunicorn` package and a reverse proxy on the same host. The fleet can continue operating when the portal is offline.

1. Install Gunicorn and the unit with `sudo apt install gunicorn` and `sudo install -m 644 deploy/nsr-research-portal.service /etc/systemd/system/`. Set `NSR_PORTAL_ORIGIN=https://research.example.org` in `/etc/nsr-portal.env`, substituting your actual origin without a trailing slash.
2. Create credentials with the command below on the VPS. It creates a new root-only JSON file and prints two generated passwords once. Save each in a password manager and share only the observer login with viewers. For individual accounts, add a unique name mapped to the observer role and the SHA-256 digest of a separately generated high-entropy password. Remove the entry and restart the portal to revoke it.
3. Run `sudo systemctl daemon-reload` and `sudo systemctl enable --now nsr-research-portal`. On the selected hostname, forward only the two exact paths to loopback port 8092. The application verifies credentials and the owner's form origin. An example for an existing Caddy HTTPS configuration follows.

```sh
sudo python3 - <<'PY'
import hashlib, json, os, secrets
accounts = {}
passwords = {}
for role in ("observer", "owner"):
    password = secrets.token_hex(32)
    accounts[role] = [role, hashlib.sha256(password.encode()).hexdigest()]
    passwords[role] = password
with os.fdopen(os.open("/etc/nsr-portal-accounts.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
    json.dump(accounts, f)
for name, password in passwords.items():
    print(name, password)
PY
```

```caddyfile
research.example.org {
    @portal path /research /director
    reverse_proxy @portal 127.0.0.1:8092
    respond 404
}
```

After staging, open `/research` on that hostname with an observer login. Check the freshness and window denominators. Open `/director` in a separate owner browser profile, select a goal, and confirm it in the next checkpoint. Select **Manual campaigns only** to stop additional idle admissions. Login failures return 401, observer access to the director returns 403, and the observer route accepts only GET. Reloading the portal unit refreshes credentials via a restart (`systemctl restart nsr-research-portal`). Existing SSH mailbox commands and local administration remain available.

## Run a single circuit experiment

From a checkout containing the lab, use Python 3.10+ and a writable local Linux directory.
The CLI runs independently of the fleet, portal and SWI-Prolog.

```sh
state="$HOME/nsr-lab"
python3 -B -m research.circuit_lab "$state" status
python3 -B -m research.circuit_lab "$state" next
python3 -B -m research.circuit_lab "$state" fit-sum
```

Each next invocation runs one pending task in recommended order. You can select
any task by name. To share progress with the portal use its NSR_FLEET_STATE
directory as the service user. After installing the reviewed portal revision,
open /director with the owner login. No new proxy route is required.
Buttons run tiny synchronous checks even when the separate fleet is paused.
The observer page and mailbox remain unchanged.

| Order | Tasks | Question |
| --- | --- | --- |
| 1 | inhibit, select | Does inhibition or selection match its specification? |
| 2 | carry, sum | Do two half adders and their carry merge implement full addition? |
| 3 | fit-carry, fit-sum, fit-mixed | Can a supervised threshold readout extrapolate from the middle input counts? |

Each task checks all 16 rows in ascending binary A,B,N,E order. E is a nuisance
bit. Training uses rows with one or two active signal bits among A,B,N.
The four held-out rows represent only two distinct signal patterns, 000 and 111.
Perceptrons start at zero, predict one for a strictly positive score and
train for up to 32 ordered passes. Weight order is bias,A,B,N,E. The mixed
sum model appends AB,AN,BN. No held-out labels enter updates. On training rows
sum equals inverted carry, a shortcut that fails at both extremes. Inspect
predictions before considering reuse. This is synthetic evidence only.

Each task publishes one immutable JSON receipt in circuit-lab-v1 via local
hard link. Status recomputes and compares every saved result. A conflict
preserves the original and is skipped by next. Investigate the file and use a
fresh state directory for a separate run. A completed task can have zero
held-out successes. Replays do not count as additional trials.

### Director menu

Sign in as owner at /director. **Run suggested task** runs one pending experiment.
To choose your own order, open **Microcircuits**, **Composite circuits** or
**Supervised training**. Each section expands independently. After a run the
page returns to that section. Use **Back to menu** to see the next suggestion.
A low held-out score remains visible even after every task has finished.

**Idle research** controls future fleet work. **Fleet status** opens the
read-only checkpoint view. Owners can return to the director from that view.
The menus use ordinary links and HTML disclosure controls without JavaScript.
