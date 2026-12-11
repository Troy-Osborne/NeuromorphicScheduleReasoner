# Embodiment bench V1 — cross-project reference experiment

## Architecture review and decision

Retain independent projects and their existing authority boundaries. Luanti's
EMERGENT_SPATIAL_COGNITION.md already separates mind, body, binding, execution,
task and lease. Its machine drive.lua is an executable kinematic baseline, and
its in-world operate() owns revision, proximity, protection and collision checks.
Its cognition composite already learns a steering sign and recruits a component.
PrismPulse's station implements an offline adapter and 16x9 procedural receptors;
its character construction workbench exports revisioned anatomical metadata, not
a complete skinned rig. NSR has scoped symbolic authority, reference controller
assets, neural experiments and an offline envelope validator. None establishes
a native neural organism inhabiting a live Luanti entity.

Missing integration layers: stable mind/body/rig identity and binding registry;
typed sensor and actuator frames, clocks and calibration; scoped grants and
fencing at the world authority; common keyboard/gamepad/webcam intent adapter;
recorded action/observation evidence and replay; model/rig conversion and license
provenance; independent held-out evaluation and explicit promotion; unified
installation/diagnostics/rollback. The original separate Character Forge design
was not available; do not replace its design with speculative requirements.

Decision: first close a finite offline cross-project loop, using actual pinned
peer code and existing NSR envelopes, without another service or a new world
mutation path. This is a reference controller and not a new neural substrate.
The experiment deliberately uses an artificial visual cue (not a camera view).
The later live adapter must use the existing Luanti checked movement path.

## Experiment

PrismPulse renders interference images with low/high drive as an artificial
left/right cue. Fit a threshold to the mean of the 144 measured luma receptors
using a paired training seed. Freeze it, then decode four held-out cues (two
seeds, two drive levels). The cue request's drive is not the decoder input.
Validate the actual NSR request/result envelopes and artifact hashes.

For each normal/reversed steering intervention, learn the sign from two observed
turns. The actual Luanti drive.lua computes movement and observations; the
Python adapter selects one discrete action at a time. Compare fixed sign,
adaptive sign, idle, and oracle-cue adaptive controls on the same cue and
intervention grid (8 trials per mode, 32 episodes total, 60 actions maximum each).
Score against the intended target, not the decoded target. The oracle separates
visual decoding failure from actuator adaptation failure. Training and evaluation
are distinct by seed, but this small development panel is not a scientific holdout
for future design decisions. Preserve failures. No automatic promotion.

The report and per-episode traces distinguish proposed action, intervened action,
pre/post observations and final intended-goal distance. Each run has a source
manifest, calibration, six visual receipts/PNGs, episode hashes and final report.
The hashes detect accidental changes; they are not signatures or independent
attestations. No full replay verifier yet. A failed run has no final report and
keeps its partial evidence. Repeat in a new folder. No background activity.

## VPS operator

Run from a clean dedicated checkout of this NSR revision:
    
    bash deploy/run-embodiment-bench.sh

Requires Git, Python 3, Lua 5.4 (or compatible Lua), timeout and nice. On Debian
install Lua explicitly if missing: apt-get install -y lua5.4. No Torch, Prolog,
camera, engine, network listener or daemon needed. The script reuses existing
peer Git objects when possible, otherwise fetches exact revisions into a new
private run folder under ~/embodiment-lab. It does not change /opt, systemd,
existing checkouts, station jobs or mailbox state. Private Git access may be
needed; never paste credentials into logs. Resource cap 256 MiB virtual memory
and 200 seconds for the bench process tree, not a disk quota or whole-install
timeout. A failed run can be inspected in its printed run directory. Keep or
archive evidence; delete unneeded dedicated run folders manually after review.

The CI workflow tests the reference policy using an independent synthetic
fixture and the actual pinned public Luanti Lua drive, plus the existing envelope
validator and shell syntax. Full pinned peer integration must be run by the
operator; CI has no private PrismPulse checkout credentials. A successful execution does not require all held-out cues to
classify correctly: report the measured results, including failures.

## Next gates

1. Actual pinned peer run and review; add replay verifier and matched perturbations.
2. Local Luanti one-step external proposal with explicit approval, fresh revision,
   receiver-clock deadline and no automatic retry. Test rejection and obstruction.
3. Scoped controller binding with local stop and bounded lease; human keyboard,
   gamepad and local webcam intent adapters share the same action contract.
4. Map measured NSR substrate ports onto the same observation/proposal interface;
   compare with reference policy, cuts and held-out tasks. No automatic promotion.
5. Character Forge versioned rig/asset export, named joints and local retargeting;
   separately test visual appearance, articulation, collision and control.
6. Nested character/vehicle bindings and skill transfer; preserve mind identity
   while fencing previous control. Introduce world sensing before calling
   procedural visual cues agent vision.
7. One idempotent stack installer with preflight, pinned releases, resource
   budgets, backups, health checks and rollback; keep services independently
   runnable and preserve existing state.
