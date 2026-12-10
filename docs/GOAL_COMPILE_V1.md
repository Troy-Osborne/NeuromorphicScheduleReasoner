# Goal-directed compilation V1

This is a first end-to-end narrow goal compiler, not a general neural compiler.
It takes a desired four-input truth table (OR, AND, parity examples), uses the
existing exact bounded synthesis search to select a DAG, expands known nested
components with the existing compiler, and sends the resulting graph to
SWI-Prolog CLP(FD). Prolog chooses construction, execution, transfer and release
times with dependency constraints, finite compute and storage capacity and
state lifetimes. The existing independent Python schedule verifier checks
all 16 input rows and interval constraints. The resulting asset is content
addressed and contains the route, schedule, evidence and implementation pins.
Verification replays that asset without synthesizing again.

This is genuine Prolog scheduling of reference computational systems. The
bounded synthesis search remains Python; the input capability tables are
declared reference semantics, not independently certified neural contracts.
The Prolog solver uses 8 seconds and max 32 expanded leaves; a timeout is
not infeasibility. The model uses abstract slots/ticks, not hardware energy.
The existing serial compiler is an unchanged baseline. No historical pins
are altered and no autonomous code execution or physical promotion is granted.

Run from repository root (SWI-Prolog on PATH):

    python -m compiler.goal_compile compile goal-or --goal or4 --capacity 4
    python -m compiler.goal_compile compile goal-parity --goal parity4 --capacity 2

Inspect summary.json, route.json, schedule.json and the SHA-named asset.
Use `python -m compiler.goal_compile verify goal-or/<asset-id>.json` to replay.
Fresh folders required. With existing Torch/NumPy, a separate optional step:

    python -m compiler.goal_compile native goal-or

This runs the automatically synthesized OR DAG through the existing static
RF simulator with a selected internal edge cut, all 16 rows, and fixed8
coupling. Independent data verification and replays are retained. It does
NOT execute the CLP(FD) temporal schedule in the RF substrate, or prove
physical equivalence. AND and parity have no supported native backend here.
Next: experimentally calibrated specialist ports and heterogeneous routes;
measured construct/release/rebind and state handover, then a temporal native
backend, with negative outcomes preserved.
