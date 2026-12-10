# Local Prolog console and LLM-free catch-up V1

Start `python -m workbench launch`; open http://127.0.0.1:8080/query.
Write Prolog expressions or choose examples. Queries can enumerate variables,
combine predicates, inspect finite Boolean inference and plan OR composites.
The browser is a real SWI-Prolog interface, not an unrestricted remote shell.
The explicit AST grammar builds trusted goal closures, with no arbitrary
call/1 of supplied terms, consult, assert, module qualification, file or OS I/O.
Input size, time, inferences, page range and display lengths are bounded.
Results are stateless deterministic replays, not persistent top-level
choicepoints. The HTTP endpoint requires the local Workbench header and Host
guard. Keep loopback-only; do not forward this unauthenticated interface
or put it on the public portal. Use local swipl for unrestricted development.

Chat transfer: use a URL fragment, e.g.
http://127.0.0.1:8080/query#q=or_summary(1024%2CGates%2CDepth%2CSlots).
The fragment only fills the editor; you press Run. Copy result JSON back to
chat. This is not a direct ChatGPT-to-localhost connector. No query contents
are sent to external services by the console. The browser keeps page-local
history until closed. Example predicates and constraints are shown in the UI.

On VPS, from the installed checkout and using its actual fleet directory:

    python -m research.fleet_brief /var/lib/nsr-fleet
    python -m research.fleet_brief /var/lib/nsr-fleet --replay 3

The brief requires only the existing local fleet checkpoint and optionally
replays up to three recent receipts, using the existing independent verifier.
It explicitly distinguishes stale heartbeats and current activity; no claim
that a fresh idle state is continuously running jobs. It does not change
the fleet state, source pins, or permissions. Checkpoint counts are declarations
until independently replayed; replay failure is retained. No LLM call.
No automatic deployment or changes to the mailbox.

Remaining autonomy gates: verify real service deployment and eight-hour offline
run with restart and worker loss; incorporate correlation-aware probe selection
with matched baseline; bridge verified native evidence into scoped hypotheses,
then execute independently verified physical follow-ups; retain reusable
assets with evaluation and review; develop capability dispatch under explicit
authority. LLM-free execution and bounded decisions already exist, but
general research goal formation, software repair and physical knowledge
promotion remain outside this pipeline.
