# NSR command-line cheatsheet

Updated 11 December 2026 · applies to the main branch including PRs 109–111.
[README](README.md) · [Workbench guide](workbench/README.md) · [VPS runbook](docs/VPS_FLEET_V1.md)

All commands start in the repository root unless stated otherwise. Use the
Python interpreter from your existing virtual environment. On Debian replace
`python` with `python3` if necessary; Windows PowerShell can use `py -3`
if that points to the correct environment. Linux examples use POSIX shell.
Paths like `REPLACE_WITH_TEACHER_SHA.json` are placeholders, not literal
existing files; substitute the actual path printed by the previous command.
Do not run all examples as one script. Choose one task and use fresh output
paths. A new folder for each campaign protects existing receipts.

## Choose a task quickly

| Goal | Command group | Resource profile |
| --- | --- | --- |
| Open the GUI / teach a network | [Workbench](#workbench) | Local UI |
| Leave research running on the VPS | [Generational research](#generational-research) or [compiler campaign](#compiler) | Light: Python + SWI-Prolog |
| Train a neural specialist | [Training and transfer](#training-and-transfer) | CPU Torch |
| Save, reconstruct or reuse acquired network | [Portable RF skills](#portable-rf-skills) | Inspection light; simulation CPU Torch |
| Investigate unknown computational functions | [Partial knowledge](#partial-knowledge) | Light |
| Run neural experiments | [Native simulation](#native-simulation) | CPU Torch |
| Check results / produce return archives | [Verification and evidence](#verification-and-evidence) | Protocol-dependent |
| Maintain the VPS research service | [VPS fleet](#vps-fleet) | Light |

## Setup and diagnostics

Check versions:

~~~sh
git status --short
git rev-parse HEAD
python --version
swipl --version
~~~

Python 3.12 is a tested CI configuration; install SWI-Prolog 9.x separately.
For lightweight research on Debian (no Torch required), if not installed:

~~~sh
sudo apt install python3 python3-venv swi-prolog-nox
~~~

For a full local simulator installation use an isolated environment:

~~~sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
~~~

Windows PowerShell equivalent:

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
~~~

CPU-only Torch is sufficient; follow the appropriate platform wheel instructions
if the default installation is too large. On a 1 GB VPS prefer symbolic
campaigns and avoid concurrent Torch workers. Do not install heavy dependencies
just to run a lightweight campaign.

## Workbench

~~~sh
python -m workbench --help
python -m workbench launch
python -m workbench guide
python -m workbench status
python -m workbench composite list
python -m workbench composite check full_adder_carry
python -m workbench issues list
python -m workbench pack quick-check
~~~

After launch, open these local pages:

| Page | Purpose |
| --- | --- |
| [Main desk](http://127.0.0.1:8080/) | Research and operator workflows |
| [Capabilities](http://127.0.0.1:8080/capabilities) | Searchable operation launcher |
| [Userbench](http://127.0.0.1:8080/userbench) | Label examples, train, compare and save |
| [Query](http://127.0.0.1:8080/query) | Bounded Prolog queries |
| [Switchboard](http://127.0.0.1:8080/switchboard) | Connect and preview recorded signals |

Use an explicit database or a worker without HTTP:

~~~sh
python -m workbench --db my-workbench.sqlite launch
python -m workbench launch --worker-only
~~~

Use these as alternatives, not concurrent launches against the same database.
The local Workbench has no authentication; do not expose it publicly.
Importing a pack can start queued work. See [guide](workbench/README.md).

## Generational research

Requires Python and SWI-Prolog only. Fixed finite synthetic benchmark; no
LLM, Torch or internet during execution.

~~~sh
python -B -m research.generational_research run ../generation-smoke --generations 4
python -B -m research.generational_research run ../generations-seed-1 --generations 64 --seed 1 --hours 8
python -m research.generational_research status ../generations-seed-1
python -m research.generational_research verify ../generations-seed-1
~~~

Read `status.json`, `manifest.json`, `generation-*.json` and
`final-evaluation.json`. Separate dev, acceptance and final public panels;
the adaptive method has not yet demonstrated a reliable advantage. A run
can finish in minutes rather than consuming the whole wall budget.
[Protocol](docs/GENERATIONAL_RESEARCH_V1.md).

## Compiler

Exact symbolic synthesis, scheduling and checking. Python + SWI-Prolog:

~~~sh
python -m compiler.goal_compile compile compiled-or --goal or4 --capacity 2
python -m compiler.goal_compile compile compiled-parity --goal parity4 --capacity 4
python -m compiler.goal_compile compile compiled-and --goal and4 --capacity 4
python -m compiler.goal_compile verify "compiled-or/REPLACE_WITH_ASSET_ID.json"
~~~

Read the asset ID in `compiled-or/summary.json`. Goals: or4, and4,
parity4; capacity 2, 4 or 6; deadline 1–64. Output is an exact reference
schedule, not a neural timing guarantee. Optional static RF OR4 screen
requires Torch:

~~~sh
python -m compiler.goal_compile native compiled-or
~~~

Bounded scheduling research, suitable for the VPS:

~~~sh
python -B -m compiler.overnight_compile run ../compiler-smoke --profile smoke --hours 0.1
python -B -m compiler.overnight_compile run ../compiler-night --profile vps --hours 8
python -m compiler.overnight_compile status ../compiler-night
python -m compiler.overnight_compile verify ../compiler-night
~~~

Native resource-reuse profile, preferably on desktop (CPU Torch):

~~~sh
python -B -m compiler.overnight_compile run ../reuse-smoke --profile native --limit 1 --hours 1
python -B -m compiler.overnight_compile run ../reuse-night --profile native --hours 8
python -m compiler.overnight_compile verify ../reuse-night
~~~

The vps grid has 288 cases. Native uses one decoded-bit specialist across
stages, not analog propagation. `--limit` must remain unchanged on resume.
[Goal compile guide](docs/GOAL_COMPILE_V1.md) ·
[overnight protocol](docs/COMPILER_OVERNIGHT_V1.md).

## Training and transfer

Start the Workbench and open /userbench. Label points or use XOR/OR/AND/circle,
train and export the frozen JSON. Example filename: `my-network.json`.

~~~sh
python -m research.pretrained_network verify my-network.json
python -m research.pretrained_network import my-network.json nsr-assets
python -m research.pretrained_network predict "nsr-assets/REPLACE_WITH_TEACHER_SHA.json" 0.5 -0.5
python -m research.pretrained_network project "nsr-assets/REPLACE_WITH_TEACHER_SHA.json"
~~~

The importer prints the exact SHA-named teacher asset. Prediction and
projection replay frozen ANN/signed-rate behaviour; the four-endpoint table
is an unreviewed candidate, not a continuous-domain proof.

Fit a three-node RF specialist using CPU Torch and NumPy:

~~~sh
python -m research.rf_teacher_transfer run "nsr-assets/REPLACE_WITH_TEACHER_SHA.json" ../rf-fit-smoke --profile smoke
python -m research.rf_teacher_transfer run "nsr-assets/REPLACE_WITH_TEACHER_SHA.json" ../rf-fit-full
python -m research.rf_teacher_transfer verify "nsr-assets/REPLACE_WITH_TEACHER_SHA.json" ../rf-fit-full
~~~

Check `../rf-fit-full/status.json`. Only full runs with
`scoped_recipe_eligible=true` can be retained. Rejected teachers and
counterexamples are useful; do not retry until a test happens to pass.
The signed-rate approximation is not end-to-end LIF training or direct
RF weight conversion. [Userbench](workbench/USERBENCH_V1.md) ·
[transfer protocol](docs/RF_TEACHER_TRANSFER_V1.md).

## Portable RF skills

After an eligible full transfer, package all the required evidence.
Inspection and packaging do not require Torch; reconstruct and compose do.

~~~sh
python -m research.rf_skill_bundle pack "nsr-assets/REPLACE_WITH_TEACHER_SHA.json" ../rf-fit-full bundles
python -m research.rf_skill_bundle inspect "bundles/REPLACE_WITH_BUNDLE_SHA.json"
python -m research.rf_skill_bundle reconstruct "bundles/REPLACE_WITH_BUNDLE_SHA.json" fresh.json
~~~

For an OR teacher only, compile the compatible OR4 route with capacity 2
(or use the existing valid compiled-or asset from the compiler section):

~~~sh
python -m compiler.goal_compile compile compiled-or --goal or4 --capacity 2
python -m research.rf_skill_bundle compose "bundles/REPLACE_WITH_BUNDLE_SHA.json" "compiled-or/REPLACE_WITH_ASSET_ID.json" composed.json
python -m research.rf_skill_bundle verify-composite "bundles/REPLACE_WITH_BUNDLE_SHA.json" "compiled-or/REPLACE_WITH_ASSET_ID.json" composed.json
python -m research.rf_skill_bundle compose "bundles/REPLACE_WITH_BUNDLE_SHA.json" "compiled-or/REPLACE_WITH_ASSET_ID.json" composed-context1.json --context 1
~~~

The second context uses a different registered seed/amplitude. The bundle
contains teacher examples; keep it private if these are sensitive. An
incompatible specialist or schedule is rejected, never replaced silently by
an exact reference output. The prior V1 `retain`/ `reconstruct` commands
remain available if you need the original recipe format:
`python -m research.rf_teacher_transfer --help`.
[Portable bundle guide](docs/RF_SKILL_BUNDLE_V1.md).

## Partial knowledge

Study finite graph predictions and targeted research follow-up, without Torch:

~~~sh
python modal/graph_experiment.py modal/example_request.json modal-example-result.json
python -m workbench.offline_frontier run ../frontier-01 --max-jobs 18 --seconds 180
python -m workbench.verified_followup ../frontier-01 ../frontier-followups-01 --seconds 180
~~~

The first is exact Boolean reference execution; the second and third are
synthetic partial-knowledge research. Follow-up starts from completed
unresolved models in the original frontier. Retain both folders.
[Modal guide](modal/README.md) · [verified follow-up](docs/VERIFIED_FOLLOWUP_V1.md).

## Native simulation

These commands require NumPy/Torch in the active environment and are best
run one at a time on a desktop or suitably provisioned machine.

~~~sh
python -m experiments.functional_discovery_v0 --candidates c06 --seeds 10 --amplitudes 0.6 --output discovery-c06.json
python -m research.context_switch_v1 run ../context-smoke --split smoke
python -m research.context_switch_v1 status ../context-smoke
python -m research.context_switch_v1 pack ../context-smoke --zip ../context-smoke.zip
python -B -m research.box_ladder ../box-smoke --profile smoke
python -B -m research.box_ladder ../box-night
~~~

The context-switch full development grid uses `--split dev` with a fresh
folder. Box ladder overnight includes the regression suite. Preserve its
`return.zip`. On Windows, `Run_Dumb_Smoke.cmd`, `Run_Dumb_Tests.cmd`
and `Run_Black_Box_Overnight.cmd` are operator shortcuts.

Optional audio/composite and signal traces:

~~~sh
python -m research.audio_composite ../audio-symbolic --symbolic --widths 8 32 128 512 1024
python -m research.audio_composite ../audio-native --widths 2 4 8
python -m research.audio_composite ../music-test --wav song.wav --seconds 10 --widths 4 8
python -m workbench.instrument_source --output specialist-trace.json --candidate c03
~~~

The symbolic audio hierarchy doesn't require Torch. Use a compatible PCM WAV
for the music test and a fresh folder. Import a recorded signal in the
switchboard to explore mappings; no live control is granted.

## Verification and evidence

Software regression and local UI checks (normal simulator dependencies +
SWI-Prolog):

~~~sh
python run_all_tests.py --require-prolog
python -m workbench.http_smoke
python -m workbench.lifecycle_smoke
python -m unittest research.test_pretrained_network research.test_rf_teacher_transfer research.test_rf_skill_bundle -v
python -m unittest research.test_generational_research -v
~~~

Pinned batch workflow (inspect a plan before execution):

~~~sh
python -m experiments.experiment_batch preview experiments/plans/smoke_v2.json
python -m experiments.experiment_batch run experiments/plans/smoke_v2.json ../batch-smoke
python -m experiments.experiment_batch status ../batch-smoke
python -m experiments.experiment_batch pack ../batch-smoke ../batch-smoke.zip
python -m research.box_ladder --verify ../box-night/return.zip
~~~

Evidence registry and native follow-through:

~~~sh
python -m workbench evidence scan
python -m workbench evidence list
python -m workbench evidence inspect REPLACE_WITH_ARTIFACT_ID
python -m supervisor.evidence_ledger evidence.sqlite ingest discovery-c06.json
python -m supervisor.evidence_ledger evidence.sqlite snapshot
python -m research.native_followthrough prepare evidence.sqlite ../native-round-01 --jobs 1
~~~

The ledger enforces registered protocol/source provenance; arbitrary discovery
files may be rejected. Review the generated proposal before running a round
with native dependencies:

~~~sh
python -m research.native_followthrough run evidence.sqlite ../native-round-01
python -m research.native_followthrough collect evidence.sqlite ../native-round-01
~~~

Collection is idempotent. Do not run overlapping rounds against one ledger.
[Native follow-through protocol](docs/NATIVE_FOLLOWTHROUGH_V1.md).
Verification checks are scoped: symbolic proofs, recorded evidence replay,
and independent fresh simulation are different kinds of evidence.

## VPS fleet

For an isolated local test on Linux, start one coordinator in terminal A:

~~~sh
python3 -B -m research.vps_fleet run /tmp/nsr-fleet-demo --workers 1
~~~

Terminal B (same checkout and state directory):

~~~sh
python3 -B -m research.vps_fleet submit /tmp/nsr-fleet-demo --first-seed 810 --jobs 12
python3 -B -m research.vps_fleet status /tmp/nsr-fleet-demo
python3 -B -m research.vps_fleet evidence /tmp/nsr-fleet-demo 1 --verify
python3 -B -m research.fleet_brief /tmp/nsr-fleet-demo --replay 3
python3 -B -m research.vps_fleet pause /tmp/nsr-fleet-demo
python3 -B -m research.vps_fleet resume /tmp/nsr-fleet-demo
~~~

For an already installed service, inspect rather than installing a second
coordinator. Use actual deployment paths and permissions:

~~~sh
systemctl status nsr-fleet nsr-fleet-http
journalctl -u nsr-fleet -u nsr-fleet-http -n 50 --no-pager
~~~

The service runbook documents private authenticated status access, owner
operations and backup. Do not expose unauthenticated worker endpoints.
[Installation and operation](docs/VPS_FLEET_V1.md).

## Long sessions, stop and resume

Linux example: one low-priority research process from a pinned checkout;
use a non-root research user.

~~~sh
nohup nice -n 10 python3 -B -m research.generational_research run ../generations-02 --generations 64 --seed 2 --hours 8 > ~/generations-02.log 2>&1 &
tail -n 30 ~/generations-02.log
python3 -m research.generational_research status ../generations-02
~~~

`tail -f` follows even a finished log; Ctrl+C exits the viewer without
stopping the detached research job. Use the supported STOP marker for
generational, compiler and RF fitting runs:

~~~sh
touch ../generations-02/STOP
~~~

After the process has stopped, remove the marker and repeat **exactly the
same run command**, with the original source checkout and options.
A new session wall budget is permitted by the supported campaign runners.
Do not update an active pinned checkout. To stage an upgrade separately:

~~~sh
git fetch origin
git worktree add --detach ../nsr-next origin/main
~~~

Review dependencies and run the lightweight smoke campaign in a new output
folder before starting new research. Avoid broad permission changes or
deleting old receipts. The run folder, manifest, raw trials and final
verification are the durable record, not just a screenshot of the score.

Archive a completed generation campaign on Linux (fresh archive filename):

~~~sh
tar -czf ../generations-02-results.tar.gz -C .. generations-02
~~~

For further commands use each module's `--help`. The cheatsheet is a curated
starting point, not a complete catalogue of every legacy script.

## Issue diagnostics and public observation

CPU Torch/NumPy (one process; preserve raw traces):

~~~sh
python -m experiments.projection_audit run projection-smoke.json
python -m experiments.projection_audit verify projection-smoke.json
python -m unittest research.test_partitioned_substrate -v
~~~

Offline replay and explicit local shareable export (no network/deployment):

~~~sh
python -m research.public_snapshot /var/lib/nsr-fleet/status.json public-preview --allow-public-export
~~~

Use the actual private fleet checkpoint path. Inspect the two generated files before publishing anything. It is a static, redacted snapshot, not a live connection. [Issue sweep guide](docs/ISSUE_SWEEP_2026-12-11.md).

## Staged VPS update and concurrent symbolic research

See [VPS parallel guide](docs/VPS_PARALLEL_V1.md). From an existing checkout:

~~~sh
git fetch origin main
git show FETCH_HEAD:scripts/nsr-vps-sync.sh > /tmp/nsr-vps-sync.sh
NSR_PROFILE=smoke NSR_WORKERS=2 bash /tmp/nsr-vps-sync.sh
~~~

For the full session use NSR_PROFILE=full. The script prints the staged checkout, session, log and exact status/stop commands. Never run a second supervisor against active campaign folders. No automatic service deployment.

## Private multi-device pool

See [device setup and downloads](docs/DEVICE_WORKERS_V1.md). On the VPS:

~~~sh
python3 -m research.device_workers init ~/nsr-devices-v1
python3 -m research.device_workers enroll ~/nsr-devices-v1 laptop ~/nsr-laptop.json
python3 -m research.device_workers submit ~/nsr-devices-v1 --first-seed 2000 --seeds 4
python3 -m research.device_workers package ~/nsr-worker-v1.zip
python3 -m research.device_workers serve ~/nsr-devices-v1
~~~

On a device after extracting the package and establishing an SSH tunnel:

~~~sh
python -m research.device_workers worker /path/to/credential.json --workers 2 --jobs 24
~~~

Use a unique credential per device; inspect and explicitly start each release. No owner SSH access for friends, no public HTTP or automatic code execution.

## Avoid repeated staged campaigns

The staged sync script skips checked-off campaigns in the same session parent. Use a justified variant or deliberate replication:

~~~sh
NSR_FIRST_SEED=21 bash /tmp/nsr-vps-sync.sh
NSR_REPEAT_REASON="Independent runtime replication after platform change" bash /tmp/nsr-vps-sync.sh
~~~

Inspect review_required records and resume original pinned runs instead of duplicating interrupted work. [Details](docs/VPS_PARALLEL_V1.md).
