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
