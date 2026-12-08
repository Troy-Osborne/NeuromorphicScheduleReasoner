# Scoped native candidate evidence ledger V1

An integration step for issues #17 and #90. Reuses the existing pinned discovery registry raw-trial verifier (including replay-record checks). No new simulator run is implied. A verifier accepting an archived receipt establishes internal consistency and declared source pins, not proof of execution or independent physical replication.

Local operator CLI, no network listener. Exact bytes copied to a temporary private file before verification and then stored in SQLite together with immutable content-addressed candidate cells. Transactions and uniqueness prevent duplicate imports; importing the same digest again checks stored contents. Scope includes candidate, weights, full protocol/configuration/environment/seed roster, amplitude, arm and two-bit input. Separate artifacts remain separate, even if their scopes match. Both decoded values are preserved when a cell is mixed; no majority vote or inferred universal law. All observations are unreviewed and have no physical execution authority. This ledger does not replace supervisor review_projection or automatically assert Horn facts.

Run from repository root:

    python -m supervisor.evidence_ledger evidence.sqlite ingest experiments/results/functional_discovery_shadow_c06_v3.json
    python -m supervisor.evidence_ledger evidence.sqlite snapshot > candidate-observations.json
    swipl -q -s supervisor/evidence_obligations.pl -g evidence_obligations:cli -t halt < candidate-observations.json > obligations.json

Use a private local directory and protect the database (contains raw records). Import size limit 32 MiB; snapshot cap 4096 cells. The trusted local snapshot is not an authenticated external input. Prolog prioritizes mixed outcomes for discriminating tests; otherwise proposes independent confirmation. These are typed obligations, not executable plans. No automatic scheduling, review, pooling, external API, physical promotion or new public endpoint. CI uses a committed historical discovery artifact plus mutation and idempotence tests; it does not rerun the neural experiment. Next: context-switch and composite adapters, explicit reviewed knowledge projection, bounded native experiment selection.
