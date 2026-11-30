# Overnight readiness — adaptive G1 development

PR #64's durable base passed the three Windows workflows before this
extension. Recheck CI on the final commit. The local machine is the essential
remaining verification environment, not another synthetic benchmark.

## Attended Windows trial (PowerShell, repository root)

Stop any live Workbench worker first. Use a clean separate LF worktree with
the normal NSR dependencies, Python/PyTorch and SWI-Prolog on PATH. Do not
change source-pinned files or use a concurrent queue. Avoid computer sleep
while the campaign runs (the display may turn off). Use a local disk with
adequate free space. Do not run if the host is overheating or unstable.

    git status --short
    python --version
    swipl --version
    python -m unittest workbench.test_durable_campaign workbench.test_discovery_strategy workbench.test_tournament_session -v
    python -m workbench.overnight_session start ../nsr-night-01 --hours 2 --until smoke --policy adaptive
    python -m workbench.overnight_session verify ../nsr-night-01 --require-stage smoke

The attended run exercises combined tests, Workbench tests, strategy Prolog,
HTTP and lifecycle smoke, then four **execution-only** native jobs. Confirm
summary reason smoke_complete and nine completed units; verify must report
9 of 16 verified with no pending or failed records. If budget_stop, resume
with an explicit new segment budget and --until smoke. If anything fails,
do not proceed; send the summary and failing log. If the version changes,
start a new campaign. CI does not establish local native smoke success.

After successful attended smoke, use the same frozen checkout and folder:

    python -m workbench.overnight_session resume ../nsr-night-01 --hours 8

The adaptive policy chooses only uncompleted candidates from the pinned
seven-candidate G1 plan. Diversity means distance between the two fixed
design weights; adaptive adds a small preference for contrasting nearby
unresolved candidates. It is a heuristic, not measured expected gain.
Every choice and alternative ranking is recorded before work. G0 and smoke
are fixed prerequisites. A complete grid is never split to save time,
and scientific negative observations advance the campaign; integrity
failure stops it. The full declared timeout plus reserve must fit before
launching a job. Median elapsed duration is descriptive, not a substitute
for that bound. The seven discovery job timeouts sum to 14 hours before
reserves, so eight hours may not complete them; do not expect continuous
compute if no remaining job fits. No cascade holdout, tuning or automatic
physical evidence promotion. The pinned G1 plan does not certify a gate.

## Morning handoff

    python -m workbench.overnight_session status ../nsr-night-01
    python -m workbench.overnight_session verify ../nsr-night-01
    python -m workbench.overnight_session export ../nsr-night-01 ../nsr-night-01.zip

Review summary.json for verified observations, unresolved compatible truth
tables, discriminating input partitions (uniform-prior entropy only),
cut changes, duration estimates and design-only follow-up proposals. Never
treat an unstable row as a known output. A nonconstant stable table is a
scoped observation, not a transferable physical contract. No follow-up
executes without a newly reviewed plan.

If all 16 units completed and verify passes:

    python -m workbench.overnight_session compare ../nsr-night-01

This re-verifies native receipts then replays the fixed, diversity and
adaptive policies against the **same actual G1 observations**, revealing
only each selected candidate's result. Compare resolved bits, distinct
nonconstant tables, stable rows and cut changes at matched 1–7 job prefixes.
This is one retrospective development grid, not new physical experiments,
independent validation or measured wall-clock advantage. It does not
automatically deploy a winner. Repeated use of the grid is tuning, not
validation. Run compare before export to include the report.

For synthetic optimiser studies use the separately checkpointed tournament
session. It is deliberately not a native scheduler; policies from its
search cannot override experimental gates. Real native multi-grid optimiser
evaluation needs more independent development campaigns and a reviewed
benchmark design. G2/G3/G5/G6 follow-ups remain proposals, not unattended
jobs; the existing cascade pack references a holdout plan.

If interrupted, inspect and verify first. A dangling intent requires
--confirm-interrupted only after confirming the old process tree stopped;
recorded failure is not retryable in the same campaign. Explicit resume
does not automatically reset the budget. The local trial must demonstrate
safe containment before leaving it unattended.
