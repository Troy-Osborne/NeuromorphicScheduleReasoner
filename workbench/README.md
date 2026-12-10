# NSR integrated research workbench (v0.3)

**[Command-line cheatsheet](../CHEATSHEET.md)** · [Root README](../README.md) · [Portable learned RF skills](../docs/RF_SKILL_BUNDLE_V1.md)

For signed-in research observation and owner goal selection on the VPS, see the [fleet portal setup](../docs/VPS_FLEET_V1.md#passive-research-and-the-two-sign-in-pages).
Install by extracting the archive **into the existing NSR repository root**. It adds
only `workbench/` and `docs/workbench_v0_3.md`; it does not replace `modal/`,
`experiments/`, `research/`, source-pinned plans or historical artifacts. The
existing `modal/encoded_worlds.py` at main 39e20899 matches the tested fixture
(Git blob a73275907d01540bb38096b7caffd4eb93ffa2b3).

From the root, install NSR's normal dependencies and SWI-Prolog (`swipl` on PATH):

```sh
python -m workbench.launch
```

Open http://127.0.0.1:8080/ (or use `--port 8081`). For the worker without HTTP:
`python -m workbench.launch --worker-only`. The server binds loopback only. It
requires a custom request header and checks the request Host. Do not expose it
through a proxy, port forward or public network; it has no authentication.


## Browser workflows and command line

Run `python -m workbench launch` and open `http://127.0.0.1:8080/`.
The research desk links to packs, patterns, composites and evidence. **Guided mode**
offers three optional walkthroughs. The current control is outlined, other
controls are dimmed, and **Exit guide** returns to normal navigation. Continue
after you explicitly complete each operation. If you import a pack, the worker
can start it immediately.

```sh
python -m workbench --help
python -m workbench guide
python -m workbench status
python -m workbench pack quick-check
python -m workbench composite list
python -m workbench composite check full_adder_carry
python -m workbench issues run batches/rapid-issue-check-01
```

Use `python -m workbench --db /path/to/workbench.sqlite launch` to select a
database explicitly. Other CLI commands use the same `--db` option. With no
override, the browser and CLI use `.nsr/workbench.sqlite`.

**Composite development** shows exact truth tables and internal wiring for
AND, NOT, XOR, NAND, EQUAL, adders, a multiplexer, parity and equality checks.
The physical screen records candidate behavior separately.
[Experiment walkthrough and evidence](../docs/rapid_issue_sweep_v1.md)


In **NSR evidence registry**, rescan the repository and expand **View JSON
evidence** on a current artifact. Experiment summaries can be read alongside
their fingerprints and review annotations. The preview checks the indexed
SHA-256 before displaying JSON up to 2 MiB.

```sh
python -m workbench evidence scan
python -m workbench evidence list
python -m workbench evidence inspect ARTIFACT_ID
```

## Goal-directed research

The Workbench schedules research investigations, not yet the formation of computational architecture itself. See the [Founding Vision](../docs/FOUNDING_VISION.md) and the [proposed temporal compilation research track](../docs/temporal_compilation_research_track.md) when deciding which experiment or development task advances the architectural objective.

Open **Research frontier** from the Research desk. The reviewed agenda distinguishes immediately useful experiments, diagnostics, and blocked follow-up work. Load focused packs for G0/G1/G2, preview the source pins and explicitly import only after reviewing prerequisites. No automatic scientific promotion or scheduling is performed. See [the agenda](../docs/research_agenda_2026-11-29.md) for commands, evidence and decisions.

## Native repository integration

* Native batch lab loads actual `experiments/plans/*.json`, previews via
  `experiments.experiment_batch.compile_plan`, saves content-addressed plan
  versions, queues, reprioritizes, cancels waiting jobs, and retries the same
  native batch folder. Source drift is rejected by the existing native runner.
  Preview is structural compilation, not source-pin or environment verification.
* The worker runs `experiments/experiment_batch.py run` with no shell and preserves
  native outputs, manifests and receipts under `batches/workbench-<run-id>/`.
  Launcher logs and copied immutable plans live in `.nsr/runs/<run-id>/`.
* Pause prevents new work; it does not kill a running native experiment. The
  running child may outlive the launcher. After a crash, confirm all original
  runner and child processes have stopped before recovering a stale run. Retry
  uses native resume and retains earlier attempt logs; a new queue entry is a
  separate repeat, not an independent sample or fresh holdout.
* SQLite stores campaigns, runs, immutable plans, pattern definitions, views,
  events, and catalog annotations in `.nsr/workbench.sqlite`. Add `.nsr/` and
  local `batches/workbench-*/` to your local git exclude (or root .gitignore after
  review); don't commit SQLite WAL files or local outputs by accident. Keep raw
  evidence in its original files; the DB is an index and execution ledger.
* Evidence catalog scans existing plans, manifests, result files, and batches.
  Changed content creates a different SHA-256 version. Review labels are manual,
  not verification or scientific promotion. Re-scan to see newly produced files.
* Browser designer edits versioned, allowlisted navigation facts. Prolog derives
  visibility and available actions from current state. It cannot evaluate arbitrary
  browser-supplied Prolog or shell code. Existing symbolic campaigns remain
  separate from native batch plans and from the existing modal experiment stream.

## Network pattern lab (Prolog)

A data-only recursive grammar: `leaf(name,neurons,input,output)` describes a
candidate specialist with one input and output; `repeat(bank,count,child)`
replicates independently exposed ports; `repeat(chain,count,child)` binds
corresponding ports between copies; `sequence(children)` joins different
compatible patterns. The JSON forms use `kind`, `mode`, `count`, `child`, and
`children` keys. Signal names are spike, rate, event, bit, symbol. Typed
compatibility checks exact labels and widths, not latency or physical behaviour.
The summary counts leaf instances, declared neurons and inter-module links
(not internal synapses) without materializing them. Depth, repetition and counts
are bounded. Saved designs are immutable, content-addressed hypotheses;
physical validity is always `unknown`. The next step is a compiler into NSR's
existing physical graph machinery, not more features in this counting grammar.

## Verification

```sh
python -m unittest discover -s workbench -p 'test_*.py' -v
swipl -q -g run_tests -t halt -s workbench/test_workbench.pl -s workbench/test_patterns.pl
python -m workbench.http_smoke
```

Python tests include temporary SQLite stores, fixture native subprocess execution,
recovery, priority, immutable definitions and evidence indexing. The integration
build has not run a real pinned NSR physical batch, SWI-Prolog, or HTTP runtime
in this environment. Run the commands above on the actual repository before
using it for long-running research. No scientific results were generated here.

## V0.4 bulk experiment packs and workspace studio

See [WORKBENCH_V04.md](WORKBENCH_V04.md) for the quick-check queue, 24-job issue sweep, evidence export and shared revisioned tab designer. Do the quick check before leaving the long campaign unattended.
## v0.4 reduction compiler (review branch)

Network pattern lab additionally accepts a bottom-up heterogeneous reduction:

    {"kind":"reduction","levels":[{"op":"or","fanin":2},{"op":"and","fanin":2},{"op":"majority","fanin":3}]}

Estimate and save as before; compile emits stable module IDs, scalar destination
ports and explicit one-tick wire delays. Exact symbolic cut screen compares a
separate hierarchical Boolean reference against the compiled DAG, live and with
root port zeroed. Up to eight inputs are exhaustive; larger designs use five
structured rows. The probe is steady-state Boolean evaluation, not a temporal
or physical simulation. The 4096-module expansion ceiling is independent of the
lazy summary ceiling. Download the graph or screen JSON from the browser. Designs
are saved immutably; screens are downloadable but not yet in the native queue.
No MCF dependency or Python execution code is introduced in this change.

    swipl -q -s workbench/test_reduction_patterns.pl -g run_tests -t halt

### User scripting and typed graphs

Open **Build → User scripting**, choose the quaternion or octonion template and select **Validate and run batch**. Edit the JSON array to submit several scripts together. Each script specifies its algebra, named properties and exact integer coefficient triples in basis order. One invalid script rejects the entire batch. Submissions run synchronously, with a limit of 256 comparisons. Replaying an identical batch with the same evaluator sources reuses the recorded runs.

In the computational property registry, select a run and inspect both sides of each equation. **Generate follow-up draft** uses the first counterexample to propose two operand permutations, or negates the first operand of a matching case. Submitting the generated draft records its parent. Editing the draft starts an independent run. The first recorded campaign is in [examples/octonion_followup.json](examples/octonion_followup.json). Results apply to the listed symbolic operands.

Open **Build → Typed graph editor** to select frozen inputs, add operations and wire them to earlier outputs of the required type. The final node supplies the result. **Evaluate and save** records the graph, inputs and output. The optional integer-valued **count_active** operation calls the sibling Spiking_Microcircuit_Composites project's mcf_ops module. Install NumPy in the launcher's Python environment and include the trusted MCF checkout on PYTHONPATH before starting the Workbench. Its source hash is included in the result.

Run the live HTTP regression with `python -m workbench.http_smoke` and the stop/restart check with `python -m workbench.lifecycle_smoke`. Both require SWI-Prolog on PATH. The lifecycle check runs the public launcher twice on one port and database and verifies that recorded evidence survives shutdown.

### Sprint autorun

Launch the Workbench with `python -m workbench launch`, open **Run → Sprint autorun** and choose **Start current sprint**. The local worker advances one stage at a time, respects the desk pause control, and resumes after a restart when launched with the same database. Starting the same manifest and evaluator versions again opens the same run. For a headless machine use `python -m workbench sprint start`, then `python -m workbench launch --worker-only`.

The first sprint tests whether repeating an operand restores equality of the two groupings. Review the quaternion control, the octonion witness, the repeated-operand cases and the sedenion mixture. The worker independently reconstructs both products with a signed basis table before interpreting a comparison. The report names the parent result required for each branch. A recorded disagreement between evaluators prevents dependent stages from running. A valid algebraic counterexample can trigger additional experiments.

Once the stages finish, inspect the operands and coefficient vectors, save your validation notes, then **Download evidence JSON** to share the result. The export contains the frozen plan, evaluator fingerprints, branch decisions, raw evidence and review. The CLI equivalent is `python -m workbench sprint report RUN_ID`.

For the next sprint, edit [the current manifest](sprints/current.json), change its revision, and commit it for review. Give each stage an ID, an explicit frozen property script, a human validation criterion and a `when` object. Use an empty object for an initial experiment. Each condition names an earlier stage and requires either `all_equal` or `counterexample`. Multiple conditions must all hold. Existing runs retain the plan they started with. Evaluator changes require starting a new run. This first runner supports exact finite algebra scripts.

### Keep a workspace across upgrades

Open **Preferences** to see the active SQLite file, batch directory and export directory. On Windows, save an absolute workspace folder under **Default for all Workbench versions**. Use **Override for Workbench 0.5.0** for a separate workspace for this release. An empty entry clears that preference. The launcher reads HKCU\Software\NeuromorphicScheduleReasoner\Workbench (DataRoot) and its Versions\0.5.0 subkey. NSR_DATA_ROOT takes precedence, followed by the version setting, the shared setting, and the checkout directory. Explicit --db or NSR_WORKBENCH_DB overrides the database location independently.

Restart the launcher after changing settings. New workspaces start empty. To preserve an existing workspace, stop the launcher and any native child first, then copy the entire .nsr and batches folders together into the new workspace; include exports if present. Verify the selected database and a saved run before archiving the old checkout. Start separate workers with separate workspaces if you want unrelated queues.

Use **Save pack archive to exports** in Bulk experiment packs for a ZIP with the terminal stages, and **Save to sprint exports** in Sprint autorun for reviewed or finished sprint evidence. Preferences accepts multiple pack and sprint export folders (one per line) for all versions or this release. Select a destination at save time. Defaults are exports/packs and exports/sprints under the active workspace. Browser downloads still use browser settings.

**Guided mode → Find out what actually ran** explains the queue, receipts and interrupted runs. In the pattern lab, use **Check and estimate** for repeat trees. Load a reduction to compile wiring or test a cut. Sampled reduction probes now include an input that exercises the selected root edge.

To try a queue pack from a public repository, paste its raw.githubusercontent.com JSON URL pinned to a full commit SHA into Bulk experiment packs. Preferences can remember a pinned source in this browser and load it automatically into an empty pack editor. Loading only fills the editor. Validate and preview, then queue it. This first release supports declarative queue packs referencing supported NSR plans.

### Object design

Open **Guided mode → Develop an object from candidate paths**. Declare an object's required output for all sixteen combinations of A, B, N and E. The carry example ignores E. Name a route, enter its rationale, then wire registered components to external inputs or earlier stages. The final stage supplies the proposed output.

Saving a route freezes its target, wiring and component tables. **Run the 16-row test** records the reference evaluator fingerprint, observed rows and physical obligations. Prolog compares recorded outputs to the declaration, retains counterexamples and flags an inconsistent mismatch list. Forking copies wiring into an editable draft. The saved parent and its evidence remain available alongside the child. With two tested alternatives, the desk selects the input separating the largest number of route pairs (domain order breaks ties). These worlds represent human-proposed alternatives; the implementation makes no general modal entailment or physical validity claim.

Guided controls carry a title, priority, confidence basis and impact description. Priority measures relevance to the active task. Confidence refers to the documented UI effect. **Hide distracting panels** is reversible; relevant and destructive controls retain their captions.

After a reproducible symbolic pass, download the generated physical test proposal with per-binding cut predictions and explicit execution prerequisites. See [Design follow-up V1](DESIGN_FOLLOWUP_V1.md).

## Strategy laboratory

Guided mode now includes **Design a strategy pool** and **Improve strategies with search**. See [Strategy pool V1](STRATEGY_POOL_V1.md). These matched synthetic development comparisons are separate from the native overnight campaign.
## Research strategy

See [Research strategy V1](RESEARCH_STRATEGY_V1.md) for the opt-in diagnostic runner and [Overnight context V1](OVERNIGHT_CONTEXT_V1.md) for the bounded G0/G1 campaign. Neither consumes holdouts or promotes physical evidence.

## Resumable overnight sessions

See [Overnight session V2](OVERNIGHT_SESSION_V2.md) for the contained, checkpointed G0/G1 CLI and recovery procedures. The old runner remains available; verify locally before unattended use.

## Adaptive G1 and local readiness

See [Overnight readiness](OVERNIGHT_READINESS.md) for the attended smoke-stage gate, adaptive native scheduling, verification, retrospective policy replay and morning handoff.


## Signal instrument (optional)
Open **Signal instrument** in the Workbench header. See [Instrument V1](INSTRUMENT_V1.md) for the frame format, composite routing, display targets, observation export and limitations.

## Current research priorities and external interfaces

Read the [December reconciliation](../docs/RESEARCH_STATUS_2026-12-03.md) alongside Research frontier. Existing G0–G7 identifiers and focused packs are unchanged; earlier results are scoped evidence, not a reason to automatically requeue completed campaigns. The [context-switch experiment](../docs/CONTEXT_SWITCH_V1.md) is the immediate core discriminator.

Under **Interfaces → Reciprocal exchange inspector**, import reference reports generated by `python -m supervisor.reciprocal_exchange --output reciprocal-demo.json` and `python -m supervisor.extension_review --output grammar-demo.json`. See [reciprocal exchange](../docs/RECIPROCAL_EXCHANGE_V1.md). These are synthetic reference records using the real symbolic interpreter, not native neural communication. The browser inspector does not independently verify them.

PrismPulse is an independent optional environment. The adapter is an offline package, not included here; see [interface status and installation boundaries](../docs/PRISMPULSE_INTERFACE_STATUS.md). Keep live observations separate from pinned experiments and reviewed evidence.

## Auto-work

Open **Auto-work** in the header. Choose **Both campaigns**, **Context switch**, or **Black-box ladder**. **Smoke** (the default) runs c03 at seed 9 and/or the fixed8 ladder at seed 0 and amplitude 0.85. **Development** runs all nine frozen context-switch shards and/or all eighteen black-box contexts and their regression suites. Development time depends on the machine. The two campaigns run sequentially. The research desk's pause holds new runs, and Auto-work waits for an already running native batch.

Download the run's **evidence ZIP** once it ends, including when it reports a failure. Share the whole ZIP so the raw measurements are available alongside the summaries. It holds the Auto-work plan and source hashes, runner logs, available context-switch shards with fresh and sham controls, and the native black-box return with frozen live/cut predictions, raw counts, recovery, clamp ticks and cross-seed revision files when available. The Workbench reruns the data-only checks for context trajectories and the black-box grid decisions. The latter can also be checked with `python -m research.box_ladder --verify return.zip` after retrieving the nested ZIP. A completed run can contain counterexamples. A failed run retains any evidence it collected.

Runs use separate folders under `.nsr/auto-work/` in the selected data root. Browser reloads keep the same run. If the machine stops during a run, relaunch using the same data root, SQLite database, checkout and dependencies to resume its checkpoints. If the runner exits with an error, use **Retry in the same folder** after addressing it. Keep the original run when changing the source or environment.

The **Design the next experiment** panel links the route discriminator, reference exchange and trace tools. Use it to specify the measurements and controls for a new protocol. Auto-work executes the two frozen development protocols. Their results are exploratory CPU simulation evidence.


## Operator guidance and isolated checks

The Research desk now includes a read-only next-action recommendation using
recorded worker health, queue state, outstanding reviews and index errors.
It does not start work, recover processes, promote evidence or certify readiness.
The historical G0–G7 research agenda and all specialist controls remain available.

The Auto-test action now runs the quick suite in a separate Python process with
temporary data paths and a bounded timeout. Existing clients retain the ok,
tests and log fields; new status, scope and truncation fields clarify results.
For the complete Workbench Python unittest discovery suite use
`python -m workbench.checks --profile all`. Both are software checks, not
the physical campaign or the full cross-language regression programme.

## Network teaching lab

Open **Network teaching lab** on the research desk. A seed grows a sparse
feed-forward graph with two continuous inputs, tanh hidden units and a binary
readout. Training adjusts hidden and output weights by backpropagation. This is
a browser-local exploratory model, independent of the resonate-and-fire simulator.

Try labelling the two left corners A and the two right corners B. Before fitting,
reserve four nearby interior points using **Checking only**, then compare the
untrained and trained decision maps. Check agreement reports a numerator and
denominator alongside a constant predictor learned from teaching labels (A wins
ties). Choose check points before inspecting predictions for a less biased test.
A useful disagreement is a candidate for another experiment. No score promotes
a rule or component contract.

Export before closing the tab. The version-1 JSON records seed, hidden size,
ordered examples and training state. Restore rebuilds the topology and repeats
the deterministic fit. External tools can prepare the same format with normalized
x/y features and explicit labels. The lab currently takes manual input or file
imports. Run the focused regression with `node --test workbench/learning_core.test.js`.

## Budgeted adaptive partial knowledge V2

From the repository root run `python -m research.adaptive_partial_campaign ../adaptive-v2-01` (fresh directory). The private VPS mailbox supports `NSR JOB adaptive-partial` after installing V2. See [protocol, limits and operator upgrade](../docs/ADAPTIVE_PARTIAL_V2.md). This is an external workbench-compatible evidence producer, not yet an integrated browser panel or a physical contract.

## Offline Prolog frontier (development reference)

See [offline frontier V1](../docs/OFFLINE_FRONTIER_V1.md) for an independent, bounded local research loop and a native loopback-only Prolog HTTP snapshot. It reuses partial-knowledge V2, records decisions and refuses ambiguous interrupted dispatches. No LLM or external API is needed; not yet integrated into the browser workbench or public dashboard.

### Verified follow-up experiments

Run `python -m workbench.verified_followup BASELINE NEW_FOLDER` after an offline frontier run. This independently checks selected synthetic records and asks Prolog to select up to three additional probes per unresolved model. See [verified follow-up V1](../docs/VERIFIED_FOLLOWUP_V1.md). Not a physical evidence verifier or browser panel.

### Native candidate evidence ledger

See [candidate evidence ledger V1](../docs/CANDIDATE_EVIDENCE_LEDGER_V1.md) for importing pinned discovery artifacts into a local SQLite ledger and producing Prolog research obligations. Candidate observations are unreviewed, not physical contracts. No browser integration or deployment yet.

## Capability launcher and visual switchboard

Open [local launcher](http://127.0.0.1:8080/capabilities) after starting the Workbench, or select Capability launcher in its header. See [the guide](CAPABILITY_SWITCHBOARD_V1.md) for guided recipes and scalar signal patching.

## Interactive Prolog and autonomous briefing

Open http://127.0.0.1:8080/query after starting the local Workbench. See [query console and catch-up](QUERY_CONSOLE_V1.md).

## Evidence-guided native follow-up

Use the launcher recipe and [native follow-through guide](../docs/NATIVE_FOLLOWTHROUGH_V1.md) to prepare an operator-approved round, run the existing batch and re-import verified observations.

## Compile computational objectives

See [goal-directed compilation](../docs/GOAL_COMPILE_V1.md) or the launcher recipe for synthesis, Prolog scheduling, reusable reference assets and an optional static RF screen.

## Overnight compiler research

See [overnight compiler and RF reuse](../docs/COMPILER_OVERNIGHT_V1.md) for a lightweight resumable VPS campaign and optional neural measurement.

## Network training userbench

Open /userbench to teach, compare spike-rate approximation and retain exact pretrained weights. See [the guide](USERBENCH_V1.md).

## Generational research strategies

See [Generational research V1](../docs/GENERATIONAL_RESEARCH_V1.md) for the bounded, independently replayed adaptive search-method experiment.

## Portable learned skills and compiled reuse

The [portable skill guide](../docs/RF_SKILL_BUNDLE_V1.md) closes the teacher-transfer-to-reconstruction-to-compiled-OR4 path in a bounded decoded-bit RF simulation. Use the capability launcher or the [command-line cheatsheet](../CHEATSHEET.md#portable-rf-skills). The main branch includes PRs #109–111; no automatic execution or registry promotion.
