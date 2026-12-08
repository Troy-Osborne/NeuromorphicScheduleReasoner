# Adaptive partial knowledge V2

The research goal is sufficient knowledge for a demanded function rather than exhaustive characterisation. Preserve V1 evidence and physical promotion gates. This is a bounded deterministic Boolean reference study, not a neural experiment or a general research scheduler.

## Study design

Six development seeds, three graph sizes (6, 16, 32 instances), four demanded input rows per graph, six shared specialist revisions, 6/10/14 masked entries respectively. Half the fixtures request an intentionally incompatible goal. Compare targeted, seeded random and lexicographic measurement selection on identical fixtures with a maximum of five probes per episode. The oracle supplies only the selected simulated observation; selection reads the partial model and goal. Every decision records two predicted observation branches before the selected bit is revealed in code, model digests and rationale. File records are persisted per completed episode; they are not independent timestamped preregistrations. Stop when entailed, contradicted or budget exhausted. Unknown remains a valid outcome; do not treat it as failure or count it as a false prediction. The evaluator uses conservative set propagation above four missing entries in this campaign, and exact correlated completions below that cap. Existing V1 default remains ten. Graphs are limited to four external bits and 32 internal instances; depth is not the same as hierarchical order.

Compare resolved episodes, probe counts, CPU seconds, unresolved cases and remaining unknowns. A targeted strategy can be slower or worse than alternatives; retain negative results. No probability calibration, physical action authority, held-out validation, or generalisation claim. No perpetual refill or automatic promotion.

## Run

    python -m unittest modal.test_partial_composite research.test_vps_mailbox research.test_adaptive_partial_campaign -v
    python -m research.adaptive_partial_campaign ../adaptive-v2-smoke --smoke
    python -m research.adaptive_partial_campaign ../adaptive-v2-01

The full campaign has 54 matched episodes. The fresh folder retains a source-hashed manifest, individual case records, progress and final summary. No automatic resume; interrupted cases remain inspectable. The mailbox accepts the exact command NSR JOB adaptive-partial and returns aggregate results; full traces stay on the VPS. Status excludes the status job itself and reports the allowlisted job names.

## Deploy on the existing VPS

Use a pinned tested release from GitHub; fetch with the existing read-only clone credential, never the mailbox token. Stage a separate root-owned release, copy the tested code (not .git, local logs or tokens) using git archive and build a fresh venv. Run all three test modules and the smoke in the staged release. Stop the mailbox service only after tests pass and it is idle. Retain /opt/nsr as rollback; replace it with the staged release, start the same service, preserve /var/lib/nsr-mailbox and /etc/nsr-mailbox.env and resource override unchanged. Verify the new revision via a new status command. No additional packages needed for symbolic work. No new public ports or new credentials. No automatic deployment.

## Next

Connect actual protocol-verified neural observations to incomplete typed state/port contracts; add cost-aware and reversible probes. Move toward a shared durable research frontier with independently verified evidence, leasing and Windows workers (issue #90); public redacted views (issue #89) consume the same events. No new workbench stack.
