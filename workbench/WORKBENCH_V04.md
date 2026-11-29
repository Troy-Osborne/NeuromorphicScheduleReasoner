# Workbench V0.4 — first small tests and bulk queues

This update extends the existing SQLite schema additively. Stop the previous launcher
before changing checkout; use a separate checkout or back up the local database.
No experiment source, plan, or historical artifact is replaced.

## Small verification first

From repository root, with dependencies installed and SWI-Prolog on PATH:

    python -m unittest workbench.test_queue_pack workbench.test_studio_layout -v
    python -m unittest discover -s workbench -p "test_*.py" -v
    swipl -q -s workbench/test_studio.pl -g run_tests -t halt
    python -m workbench.http_smoke
    python -m workbench.queue_pack preview workbench/queue_packs/quick_check_v1.json
    python -m workbench.launch

Open http://127.0.0.1:8080/ and select **Bulk experiment packs**. Drop
workbench/queue_packs/quick_check_v1.json into the drop area, or select it with
the file chooser. Validate and preview, then import once. Expected: four jobs
in one native stage, 1200 seconds aggregate job timeout budget (not a runtime
estimate). Click Refresh to see current stage status; pause prevents claiming
new native runs but does not stop a running batch. Stop symbolic refill if you
want the native runs to have the machine to themselves. A failed stage blocks
all successors; use the native queue retry after diagnosing a failure.

The command-line equivalent is:

    python -m workbench.queue_pack import workbench/queue_packs/quick_check_v1.json

Copy the returned pack_id. This action queues work; a running launcher or
worker-only process is still required. Repeat import of the same pack is
idempotent, even if priority differs. To intentionally repeat, change the pack
name and record why; this is not fresh holdout evidence. The preview checks
the exact on-disk Git plan blob and the existing native source pins. Do not
change or normalize the pins to get past a mismatch. On Windows use a checkout
with LF bytes (for example configure core.autocrlf=false before a fresh checkout);
inspect the checkout before retrying. Source or environment drift can block
native resume. Use the original checkout for completed artifact validation.

## Long queue

Once the smoke pack has completed and its receipts have been inspected, import
workbench/queue_packs/issue_sweep_v1.json. 24 jobs: 4 smoke, 4 frozen cascade,
7 functional discovery, 9 matched tempo. Cumulative timeout budget 166800 s
(46 h 20 min). This is per initial pass, excluding retry, scheduling and
verification overhead; no promised 2–3-day runtime. A 48 h pack cap bounds the
sum of declared job timeouts, not wall-clock duration. The smoke stage repeats
even if a separate smoke pack was already run. Native runner validates each
stage. Scientific failures are retained; execution success does not certify
a hypothesis. If cascade holdout was already inspected, label it replication.

## Asynchronous review

Download the queue report from the bulk tab (status, immutable plan versions
and event histories), and copy the export command displayed below it. Or run:

    python -m workbench.queue_pack report PACK_ID
    python -m workbench.queue_pack export PACK_ID nsr-results-01.zip

Export terminal stages, including failed attempts, with native batch receipts,
logs, raw artifacts and a SHA-256 file inventory. Queued and running stages
are explicitly listed as skipped. Stop the worker or avoid retries during
export; if a native lock is held, retry when it is released. Use a fresh ZIP
filename. The export captures files, not new scientific validation. Do not
send the entire local SQLite database or unrelated files. Native logs and
receipts may include local paths and environment information; review before sharing.

## Shared workspace studio

Open **Workspace studio**, drag available widgets into the preview, reorder
with drag/drop or arrow buttons, set stable tab ID/title, save. Enabled saved
layouts appear as tabs. Reload a saved definition to edit or disable it. Current
palette: worker, native runs, campaigns, packs, evidence and research controls.
This is an ordered single-column widget workspace, not yet a free-form dock or
a graph wiring editor. Prolog supplies widget descriptors and permitted controls;
JavaScript renders generic tables, fields and buttons. Human/system/joint are
authorship labels (not authentication identities). Expected revision is checked
atomically; a stale write fails instead of overwriting a newer definition.

The system can submit the same data via the localhost API or CLI:

    python -m workbench.studio_layout save layout.json
    python -m workbench.studio_layout list
    python -m workbench.studio_layout history my_workspace

Example layout JSON:

    {"name":"my_workspace","title":"My research workspace","widgets":["worker","packs","evidence"],"enabled":true,"author":"system","expected_revision":0}

Set expected_revision to the current revision to edit; use author "joint" for
a reviewed human/system revision. No arbitrary executable predicates or browser
code are accepted. Automatic interface proposal generation is future work.

## Verification scope

Six new Python tests passed locally with exact new module/test blobs, a fixture
of the native queue schema, transactions and patched claim logic, and archived
native plan compiler. JavaScript syntax checked with Node. Full integration,
the actual HTTP/Prolog tests and real physical execution were not executed in
this container (no complete current checkout or SWI-Prolog). The extended
HTTP smoke test exercises the actual pack and layout API in a disposable
database; it queues a smoke run but starts no worker, so does not run research.
Keep source pins and failed evidence intact. Refs #10 #12 #17 #18 #20;
no scientific issue is closed by this infrastructure.
