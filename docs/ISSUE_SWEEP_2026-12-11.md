# Issue sweep — spectral calibration and observation

11 December 2026. Baseline main dcbe5f3. This is a bounded step on the six
open issues; it does not close their broader acceptance criteria.

## #9: independent numerical audit

The existing engine's centered least-squares carrier/residual energy ratio
uses a pseudoinverse and is capped at 100; it is not a physical SNR in dB.
The new independent reference uses pivoted, twice-reorthogonalized
Gram–Schmidt and the same energy floor/cap. It compares 108 synthetic cases
(1, 2, 4, 17, 100, 333 samples; zero and ordinary carriers; silence, constant,
target, adjacent, off-band, random noise) and independently recalculates
actual recorded synaptic current traces from the existing controlled-spike
producer. The smoke panel has 80 measured cases; full 160, at 45 and 60 Hz,
100 and 333 ms, disjoint public development/evaluation seeds. Score and local
contrast thresholds are fitted only when the development classes separate,
then assessed by stimulus on evaluation rows. No threshold installation,
global tuning, growth/maze claim or independent execution attestation.
Failure to separate is retained as a result, not a software failure.
Raw traces, source pins and environment are preserved. Historical producers
and engine remain unchanged.

    python -m experiments.projection_audit run projection-smoke.json
    python -m experiments.projection_audit run projection-full.json --profile full
    python -m experiments.projection_audit verify projection-full.json

The run requires CPU Torch/NumPy; the offline replay uses standard library.
Use fresh filenames. Check numerical discrepancy, development separation,
and held-panel counts separately. The next gate is calibrated developmental
fork and maze behaviour under a new versioned protocol, not changing old
defaults.

## #89: local public projection milestone

    python -m research.public_snapshot /var/lib/nsr-fleet/status.json public-preview --allow-public-export

This creates a fresh directory with only index.html and status.json. The
flag is explicit consent to create a potentially shareable local export, NOT
permission to deploy. Inspect both files before sharing; only queue counts,
recent aggregate synthetic outcomes, a minute-resolution export time and
freshness/activity at export are exposed. No raw job IDs, seeds, logs, paths,
credentials, worker names, hashes, revision or policies. Stale or future
checkpoint clocks show activity unknown. Fixed HTML/CSP; no arbitrary HTML,
SVG, scripts, control endpoint, HTTP server, tracking or sensor collection.
No public upload, live update, automatic polling, or revocation of copies
already shared. The owner controls distribution; remove published copies
if they wish to withdraw them. This is the local privacy fixture and
precomputed static milestone, not completion of the live dashboard.
The opt-in phone sensor track remains separate and unimplemented.

## Other issue boundaries

- #18: repeat existing compartment isolation, delayed link, and substitution
  regression suite in CI. PR 111 already measured learned OR4 decoded-bit
  reuse with no stage errors, but not heterogeneous analog wiring or general
  policing isolation.
- #17: PR 105 executes one native evidence follow-through; PRs 110/111
  verify/reconstruct scoped learned recipes. Repeated causal motif
  induction, durable obligation lifecycle and reviewed rollback remain open.
- #90: same-host fleet and verified synthetic campaigns exist, including
  owner-replayed 64 generations. Two-host leasing, expiry/dropout acceptance
  and deployed-service verification remain open.
- #87: no confirmed recent mailbox response in the GitHub thread. Do not
  infer service status or deploy/restart anything from source review alone.

CI tests the numerical reference, redaction/consent, native compartment
regressions and full measured calibration. A green workflow establishes
protocol execution and replay, not scientific separation.

## Completed CI evidence

CI run [48703010091](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/actions/runs/48703010091): all 108 synthetic cases and 160 measured synaptic cases completed and passed independent numerical replay. Maximum synthetic discrepancy 3.55e-15. The raw target-projection metric did not separate the 100 ms development classes. Local contrast separated both windows and classified 40/40 evaluation rows at each window; raw projection also classified 40/40 at 333 ms. These finite controlled-spike findings do not certify developmental gates. Five new unit tests and three existing partition regressions passed. All six triggered workflows succeeded; PR #113 merged.

No threshold or deployment was changed. The positive local-contrast result motivates a role-specific developmental follow-up with independently checked provenance; the short-window projection failure must remain visible.
