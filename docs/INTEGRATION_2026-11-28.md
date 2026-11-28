# Combined integration — 28 November 2026

## Source provenance

- Owner-supplied `NeuromorphicScheduleReasoner_through_fd_v0 (2).zip` (SHA-256 `f96005c45676993b0ea0bf523b7a9b1f6f15f3efce09b0b5fdb1fb2cb43ebcbf`) is the test version the owner identifies as producing the immediately preceding Windows regression log. It is preserved unchanged outside this integration. This attribution is owner-supplied, not a recovered Git revision or proof that every experiment in the archive was executed with those exact sources.
- GitHub main base `0bd204a2d6bcea09f0c21e725e0776f5295395fa`; staged integration commit `99a2b90d6cb9d18b396225ce901aa73b4d3436ae` combines PRs #26, #27 and #28, including PRs #24 and #25 already on main. Staging tree `328c948a21f82ac38cda6a2daebda3fb71ac08ce` was reconstructed and verified byte-for-byte before applying the remaining contributor changes.
- The full contributor snapshot includes evidence validation, retrospective manifests, reproduction artifacts, golden apparatus, and Functional Discovery V0 hardening. All 173 supplied files are retained; 167 are byte-identical and six are intentionally reconciled. All 65 pre-existing GitHub result/telemetry files remain byte-identical.

## Reconciliation decisions

- `symplectic_rf.py`: both the scratch-directory smoke telemetry fix and pre-rewrite growth trace are retained; merged Git blob `11777875a9e01c9093733e474e156162ca971a9c`.
- Restore frequency V3, its five regression tests, and physical cascade V1 from current main; retain the matched tempo V3 and growth gate V2 repairs from their original branches.
- Keep the contributor's richer Functional Discovery replay over every arm/input cell, explicit unstable/incomplete rows, raw-summary recomputation and sidecar. Unlike the older PR #24 replay-abort behavior, this version records a failed replay as a diagnostic artifact; this must not be treated as validated evidence. Prolog ingestion still needs hardening (#20). No change to the supplied FD implementation or fixtures.
- The runner includes all 17 Python regression suites, compiled smoke, and four Prolog suites (22 groups), plus optional `--golden`. No historical result was overwritten; original result provenance remains as recorded, and new runs must receive new fingerprints.
- Original notes, reports and README are retained as historical documents; their earlier status statements may be superseded by this integration note. Use `docs/matched_tempo_v3.md`, `docs/growth_gate_v2.md` and `docs/MERGE_NOTES.md` for current protocols and caveats.

## Verification

Local combined run: `OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python run_all_tests.py` in Python 3.13.5 / PyTorch 2.10.0+cpu. 148 individual Python tests passed; all 18 executable Python/smoke groups passed. Exit 0. Compiled smoke wrote telemetry to scratch. SWI-Prolog was unavailable, so four Prolog suites were skipped; run `python run_all_tests.py --require-prolog` on the owner machine to verify all 22 groups. Optional golden gate and full scientific reruns were not executed. Owner's prior reported 19-group pass applies to the input snapshot, not this combined tree. Combined test log SHA-256 `14a828d97f8dc116db313b7fc0dd8879e836872e5798d49bde6b15389b8a82b3`.

Do not interpret passing regression tests as independent replication of physical research or as resolution of #9–#20. In particular, complete state/RNG snapshots, safe resume, independent phase reference, validated Prolog evidence promotion and corrected historical experimental reproductions remain open. Golden environment divergence is a diagnostic, not a cross-environment pass certificate.
