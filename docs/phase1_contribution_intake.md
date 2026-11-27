# Phase 1 contribution intake — 28 November 2026

Contributor archive: files (7).zip, SHA-256 253f2242c595d3cb526f65a8e7e2a968257306fc46419dff3a1d3bb095d90042. It contains a repository snapshot and phase1_d0_validation.patch. Review baseline main: 0bd204a2d6bcea09f0c21e725e0776f5295395fa.

This branch initially imports only the contributor's smoke-test telemetry isolation and reproduction report. The other 22 files are in a reconciled Git patch supplied to the repository owner, not yet in this branch. The report references reproduction artifacts that arrive with the remainder. Do not treat this initial intake as the completed #16/#20 implementation.

## Verification performed during intake

- All 32 contributor evidence-validation tests passed in the extracted archive and in the locally reconciled snapshot (Python 3.13.5, torch 2.10.0+cpu).
- All Python files in the changed modules/tests compiled.
- Verified original Git blob hashes for the four existing files changed by the patch against current main. The runner and Functional Discovery had advanced in PR #24; preserved four-input replay and existing regression coverage. The merged runner additionally includes the physical cascade suite.
- Re-ran the contributor's comparison tool on supplied raw data: 30/30 anchor conditions exactly equal in compared measurement fields; 7/10 broadcast conditions equal; three differing legacy-SNR fork conditions, maximum numeric count difference 6. Source and schema metadata differ. No independent simulation rerun was performed by the intake reviewer.
- Historical data unchanged. The patch adds new reproduction artifacts, not replacements. Retrospective manifests verify completeness of declared grids, not prospective experimental planning.

## Qualifications and remaining work

The contributor report is preserved as submitted; its wording about reproducing at the recorded source revision is stronger than the fingerprints support. This is agreement of compared fields across recorded revisions/environments, not proof of identical code or of valid SNR/growth claims. Environment dependence is a hypothesis, not an isolated causal explanation; determinism and thread-count observations concern only tested configurations.

Phase 1 is a G-action-specific evidence-validation foundation, not a complete common executor or trusted Prolog promotion pipeline. Keep #16 and #20 open: extend to prospective manifests with environment identity, other record schemas, safe resume, complete snapshots and intervention pairs, raw Functional Discovery validation and Prolog-driven experiment selection.

Full-suite execution of the reconciled repository, including SWI-Prolog and physical cascade, remains pending. Do not merge as complete until the remaining patch is applied and reviewed.
