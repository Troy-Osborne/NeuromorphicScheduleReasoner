# Compiler overnight research V1

Run from a fresh or clean checkout with SWI-Prolog on PATH. Standard-library
Python and SWI-Prolog suffice for the VPS profile; no Torch, GPU, LLM or network
calls are used. One case at a time. Use separate output directories.

    python -B -m compiler.overnight_compile run ../nsr-compiler-smoke --profile smoke --hours 0.1
    python -B -m compiler.overnight_compile run ../nsr-compiler-night --profile vps --hours 8

The VPS matrix has 288 distinct scheduling cases: eight nested Boolean
functions, three capacities, two storage budgets, three state lifetimes and
two deadlines. Each has a serial reference and an independent positive
schedule verifier. Solver timeouts are not impossibility proofs. The grid
may finish well before eight hours; exhaustion is successful termination.
The bound is per invocation; startup/replay and one bounded solver may
overrun slightly. No artificial work is added merely to fill time.

Optional neural profile, only if CPU Torch/NumPy already work and there is
enough memory (prefer the desktop or a bigger VPS). Twenty-four contexts,
eight development seeds and three amplitudes. One reusable three-node RF
OR2 specialist is driven sequentially using a capacity-two compiled OR4
route. Compare a reset per stage with a single continuous state across
stages. Inter-stage bits are decoded from actual spike counts and re-encoded
as carrier inputs, not injected from expected truth tables. Both arms
perform all sixteen rows with replay controls. State-chain hashes and raw
counts are checked; failures retained. Not analog cascading, measured
time-optimal scheduling, proof of energy savings or hardware deployment.

    python -B -m compiler.overnight_compile run ../nsr-reuse-night --profile native --hours 8

For a one-context smoke use --limit 1 and keep that same option on resume.
Use one process only; avoid concurrent Torch jobs on the small VPS. Each
native worker has a 600-second timeout. A failed timeout leaves the case
pending, not a scientific counterexample. State/hash validation is
internal-consistency checking, not independent execution attestation.
The native compiled asset is initialized once; if interrupted during its
initial construction, use a fresh run folder or preserve and inspect it.

    python -B -m compiler.overnight_compile status ../nsr-compiler-night
    python -B -m compiler.overnight_compile verify ../nsr-compiler-night

Completed receipts are atomically committed and replay checked before resume.
Resume with the same profile, limit and pinned source checkout, with a new
wall budget. STOP in the output folder stops new cases; remove it to resume.
Do not run as root. For Linux SSH disconnect resilience use nohup and nice,
with the existing virtual environment's Python. Do not change service
deployments or install Torch just to run the lightweight profile.
