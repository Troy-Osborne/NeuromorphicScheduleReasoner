# Native evidence follow-through V1

This is a consolidation step, not a second experimental engine. The existing
candidate evidence ledger, SWI-Prolog evidence obligations, discovery producer,
batch scheduler, raw verifier and receipt checker now form one bounded workflow.

1. Import an existing verified discovery artifact to a private ledger.
2. Prepare a frozen proposal. Prolog prioritizes mixed observations; Python
   groups related obligations by candidate/amplitude, selects at most four
   full matched live/cut grids, and reserves two development seeds per grid
   absent from the source ledger. The entire source snapshot and rationale
   are retained. Fresh-to-ledger does not mean globally unused or blind holdout.
3. Review the proposal, then explicitly run the existing batch machinery.
   The new adapter does not change any experiment definitions or source pins.
4. Verify completed receipts, compare new cells to each original artifact's
   scoped observations, and transactionally import raw artifacts. Mixed results,
   counterexamples and failure to reproduce mixed behaviour remain distinct.
   Collection is idempotent; no review or promotion is implied.

From repository root with SWI-Prolog and existing Python/NumPy/Torch:

    python -m supervisor.evidence_ledger evidence.sqlite ingest experiments/results/functional_discovery_shadow_c06_v3.json
    python -m research.native_followthrough prepare evidence.sqlite native-round-01 --jobs 1
    python -m research.native_followthrough run evidence.sqlite native-round-01

Use a fresh folder to prepare each round. The same run command resumes via the
existing batch runner; collect alone rechecks and imports completed results.
Each job has a 180-second worker timeout. This is a finite operator-approved
round, not a perpetual controller. Do not run two rounds concurrently against
one ledger: seed selection is a frozen snapshot, not an atomic cross-round
reservation. Results can differ across platforms; the comparison is explicitly
across seed rosters and recorded contexts, not an exact-context proof.
The source artifact and full original scope remain in the snapshot and ledger.
No automatic assertion of supervisor knowledge, no physical promotion, no
software rewrite, no new VPS listener. The next gate is a reviewed, durable
open-question lifecycle and genuinely discriminating new experiments rather
than unbounded repetition of confirmation grids.
