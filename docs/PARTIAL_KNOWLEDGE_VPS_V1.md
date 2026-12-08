# Partial knowledge and Debian research worker V1

This is an additive reference increment, not a weakening of reviewed physical
contracts. Existing atomic, first- and second-order evidence gates stay intact.
Unknown is not false, and a model entailment is not authority to execute.
For larger objects seek sufficient task-specific knowledge, not exhaustive
characterisation. Future increments should track state/history, interface
uncertainty, reversible actions, recovery costs, incompatible hypotheses and
measured confidence; none is implemented by this finite Boolean evaluator.

## Reference use

Copy an existing modal composite contract request, replace unmeasured specialist
table entries with JSON null, and provide desired output values. Those values
are goals, not observations. Run from the repository root:

    python -m modal.partial_composite partial-request.json assessment.json --rows 0 1 2
    python -m research.partial_probe_benchmark benchmark.json
    python -m unittest modal.test_partial_composite research.test_vps_mailbox -v

The first command returns possible output sets, row verdicts, model scope and
a ranked next measurement. Up to ten missing table entries are enumerated
jointly (same specialist row shared by all instances). Beyond that cap the
evaluator uses sound set propagation that forgets correlations, so it may
overstate uncertainty. A maximum of 64 missing rows is considered for probes.
The ranking prefers worst-case reduction in target ambiguity, then a
uniform-outcome heuristic. It is not calibrated information gain. A zero
immediate gain does not establish irrelevance. These are finite 4-input,
combinational, deterministic reference graphs; no stateful neural inference,
physical promotion or automatic execution is authorised. The benchmark masks
known synthetic tables and compares paired policies, retaining the full probe
traces, target rows and CPU time. Development seeds are not a holdout.

## Debian setup: first run locally

Use an authenticated Git checkout on your own account. For a private repo use
your existing credential helper or SSH deploy key; never paste keys, tokens or
passwords into chat or commit them. Checkout the reviewed release commit
before installing. Run as a regular user:

    sudo apt update
    sudo apt install -y git python3 python3-venv swi-prolog
    git clone --branch research/partial-knowledge-vps-v1 --single-branch https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner.git ~/nsr-vps
    cd ~/nsr-vps
    python3 -m venv .venv
    .venv/bin/python -m unittest modal.test_partial_composite research.test_vps_mailbox -v
    .venv/bin/python -m research.partial_probe_benchmark /tmp/nsr-benchmark.json

For physical jobs install dependencies in a venv. On x86-64 CPU-only Debian,
prefer the PyTorch CPU wheel index to avoid large CUDA downloads:

    .venv/bin/python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python -B -m research.context_switch_v1 run ~/nsr-context-smoke-01 --split smoke

Verify actual architecture and memory before installing; wheels may not be
available on every Debian/Python combination. The smoke campaign is development
evidence, not independent confirmation.

## Optional private mailbox

The connected GitHub account can post and read comments in issue #87.
The VPS polls that private issue over outbound HTTPS; there is no incoming
HTTP/SSH service and no arbitrary shell command endpoint. The owner must
explicitly enable the worker and configure the permitted sender(s). The
transport check used the login Troy-Osborne. Use an expiring fine-grained
GitHub token scoped to this repository, with Issues read/write and Metadata
read only. A separate token/deploy key can be used for the initial clone.
Do not grant workflow, admin or contents write permissions to the VPS token.
GitHub issue permissions apply repo-wide, not only to issue #87.

Install into a fresh, root-owned directory after local verification. The
service user cannot update sources. Do not overwrite a live deployment.

    sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin nsr
    sudo mkdir /opt/nsr
    git archive HEAD | sudo tar -x -C /opt/nsr
    git rev-parse HEAD | sudo tee /opt/nsr/DEPLOYED_REVISION
    sudo python3 -m venv /opt/nsr/.venv
    sudo /opt/nsr/.venv/bin/python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
    sudo /opt/nsr/.venv/bin/python -m pip install -r /opt/nsr/requirements.txt
    sudo install -m 600 /dev/null /etc/nsr-mailbox.env
    sudoedit /etc/nsr-mailbox.env

In that local file set NSR_MAILBOX_ALLOWED=Troy-Osborne and
NSR_MAILBOX_TOKEN to the token. Never send the file to anyone. Then:

    sudo install -m 644 deploy/nsr-mailbox.service /etc/systemd/system/nsr-mailbox.service
    sudo systemctl daemon-reload
    sudo systemctl enable --now nsr-mailbox
    sudo systemctl status nsr-mailbox --no-pager
    sudo journalctl -u nsr-mailbox -n 30 --no-pager

Wait for the ready comment in issue #87 before posting a fresh exact command.
The first startup ignores existing comments. Commands are fixed:

- NSR JOB status
- NSR JOB partial-benchmark
- NSR JOB context-smoke
- NSR JOB context-dev

One at a time; max five minutes, one hour, or six hours respectively for
non-status jobs (context packing gets up to ten additional minutes).
Each job is keyed by the immutable GitHub comment ID and claimed in a local
SQLite ledger before execution. Interrupted jobs are marked interrupted
rather than replayed automatically. A new comment creates a fresh job.
Preserve the state directory across restarts and upgrades. For resuming an
interrupted native campaign, stop the service and use its documented pinned
resume procedure locally; automatic remote resume is not implemented.
Only compact aggregate results and hashes are posted; no raw logs, tokens,
local paths, or arbitrary command output. Raw benchmark JSON and context
ZIPs stay in /var/lib/nsr-mailbox/jobs/<comment-id> for operator collection.
The result outbox retries failed posts; a crash after posting but before
marking delivered may produce duplicate result comments. IDs disambiguate.
The issue is capped at 1000 comments per poll; rotate the mailbox in a
reviewed future version before reaching the cap. No automatic deletion.

Default systemd limits: one CPU equivalent, 2 GiB RAM, 128 tasks, dedicated
non-root user, read-only code, local state directory. Adjust only after
measuring VPS capacity. Disk usage is not yet quota-controlled: monitor it.
Stop immediately with sudo systemctl disable --now nsr-mailbox; revoke the
token in GitHub to cut access. No auto-updates, root execution or self-hosted
CI runner. The first remote test must be status, then partial-benchmark,
then context-smoke. Review results before context-dev.

## Next research work

Connect protocol-verified neural observations to partial port contracts
without filling unknown values from model predictions. Add conservative
stateful transition bounds and explicit recovery/rollback contracts; then
rank reversible probes by task relevance, worst-case risk and measured
cost. Compare with exhaustive discovery on small objects and fixed or random
policies on held-out larger structures. Extend the Workbench research frontier
to display the unknowns that actually block a demanded function. Keep the
existing native campaign and review gates until their replacement is verified.
