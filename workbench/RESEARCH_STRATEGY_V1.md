# Research strategy V1 — controlled metareasoning

Integration of the owner-provided 30 November strategy/driver, triage gate,
context, logs, insights and route-guard proposal. The supplied logs are historical
reports, not imported verification or current checkout state. Earlier claims
of a flat cut arm were narrowed in the later insights: a structured sample
can find one witness without establishing exhaustive coverage.

## Use

From a clean checkout with Python and SWI-Prolog:

    python -m workbench.strategy_runner preview
    python -m workbench.strategy_runner run ../nsr-strategy-run-01
    python -m workbench.strategy_runner triage metrics.json

The runner is explicit opt-in, bounded (1–20 steps), and uses a fresh directory
outside the checkout. It never uses a live Workbench DB, starts a worker, runs
a native experiment, spends a holdout, edits sources, files a remote issue or
promotes evidence. A file action records a local stop for review. Unknown
holdout provenance remains a gate even after a documentation-only audit.
The route diagnostic uses bundled-in-code fixture data rather than missing
prototype fixtures. The CLI component checks are stateless; status/evidence
queries that might initialize the database are deferred.

Each prediction event includes the current context, alternatives, rule,
subjective confidence and rationale; it is flushed before running commands.
Outcome events link to prediction hashes and retain complete stdout/stderr
and machine-readable observations. Interruptions leave the prediction without
an outcome; do not infer a pass or auto-resume. New runs begin from unknown,
not a prior checkout's passes. The checkout revision and strategy fingerprint
are recorded; the clean-worktree check is a guard, not execution attestation.
No claim of calibrated probabilities is made.

## Triage

The versioned prototype policy uses the original null-arm > .05 and unstable
fraction > .25 thresholds; differing reported seed signs are flagged. It
requires a complete status, both numeric metrics and one sign per explicitly
expected seed. It retains all anomalies. Example input:

    {"id":"e1","status":"complete","null_arm_max":0.0,"unstable_frac":0.0,
     "expected_seeds":[0,1],"seed_signs":[{"seed":0,"sign":1},{"seed":1,"sign":1}]}

The verdict is policy triage of **reported metrics**, not a raw receipt verifier,
physical gate, evidence grade or scientific claim. No automatic projection
from heterogeneous native artifacts is made: metric semantics must be mapped
by protocol-specific verified adapters. Citation checks are exact record/value
checks, not proof that a claim is scientifically supported. No universal
threshold or minimum contrast fraction is asserted for other protocols.

## Next

Add verified evidence-to-fact adapters and append-only review decisions;
integrate recommendation and prediction views into Object Design/Workbench;
freeze strategy versions and evaluate paired strategies on matched research
tasks. Keep PR #60 follow-up predictions and PR #61 scoped component matching
separate from strategy governance. Never let a subjective recommendation
override a physical review gate. Holdout provenance still needs owner review.

See [Overnight context V1](OVERNIGHT_CONTEXT_V1.md) for the separately opt-in G0/G1 development campaign, budget and handoff limitations.
