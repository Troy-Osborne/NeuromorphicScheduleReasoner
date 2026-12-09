# Reusable controller assets and capability injection V1

## Scope

Build an opt-in public browser training campaign alongside the existing Boolean
campaign without resetting its ledger. 64 proportional/derivative gain pairs,
8 fixed scalar motion scenarios each, 40 integer ticks per scenario. The browser
worker evaluates a maximum of eight candidates per explicit click; stop
terminates computation, not already submitted receipts. No camera, identities,
private research jobs, arbitrary code, WebGPU requirement, or background mining.
The coordinator independently recomputes all scores before conditional storage.
This is a contribution/verification pilot, not proof of distributed speedup:
full replay still costs the server compute.

The asset importer independently recomputes the entire panel in Python, selects
only by training scores (first four scenarios), reports the other four scores,
and saves content-addressed data. Evaluation scenarios are public development
fixtures, not blind holdouts. The policy is an integer scalar PD controller,
not a trained SNN, VTuber animation system, or octonion autopilot. Its units and
bounds do not match either application's real interface yet.

## Operation

    cd workbench/browser_observatory
    node build.mjs
    node test.mjs

Redeploy the existing Worker through the existing deployment owner; retain the
BUCKET binding. New keys use a distinct namespace. Existing results remain
intact. When all 64 controller results are present, download the JSON export.
From the NSR repository root:

    python -m research.controller_assets nsr-controller-results.json ../nsr-assets
    python -m unittest research.test_controller_assets -v

Content-addressed JSON is immutable by convention. Keep the export as evidence;
the asset digest does not itself establish empirical validity. This version
does not automatically ingest the public ledger into the private fleet.

## Capability injection

Use the existing adapter manifest rather than allowing dynamic remote imports.
A trusted operator supplies an allowlist of (manifest hash, capability ID)
and explicit dependency edges. Resolve dependency-first, rejecting cycles,
stale revisions, missing and ungranted providers. Port contracts must agree
on encoding, shape, unit, timebase and missing-data semantics. A resolver
output is a plan, never authority to launch an arbitrary executable.
A future runtime binds only owner-installed providers to audited handlers,
with budgets, revocation, sandboxing, receipt verification and explicit
simulation-only grants. Browser workers advertise bounded public job types;
they never receive private capabilities or credentials.

## Applied learning milestones

VTuber: start with numeric blendshape smoothing and target tracking using
synthetic pose curves, then consented derived landmark sequences (not uploaded
raw webcam images by default). Measure temporal error, jitter, latency and
expression fidelity in offline replay. Compare baseline controller with
learned SNN candidates. Keep retargeting, blink timing and gesture primitives
as separate versioned assets. Preview only before authorizing live output.

Octonion Spaceflight: simulator-only reset/step/observe; typed coordinate
frame, orientation and rotational planes, angular and translational velocities,
actuator constraints, collision geometry. Practise target alignment and braking
before 8D navigation/docking. Reward arrival, fuel/effort and safety constraints;
compare fixed autopilot, learned controllers and hybrid planning. Preserve
manual override, no control of real-world vehicles.

Promote scoped skills only after independent task replay, out-of-distribution
stress tests, and measured physical/neuromorphic evidence where claimed.
A trained candidate remains distinct from a proven contract. Keep previous
asset revisions and counterexamples for rollback. The next integration gate
is an actual simulator adapter with frozen training/evaluation episodes and
a private fleet importer. No remote deployment or changes to other repos
are implied by this commit.
