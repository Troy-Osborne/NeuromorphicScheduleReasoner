# Capability launcher and signal switchboard V1

Start the existing local Workbench with `python -m workbench launch` and
open http://127.0.0.1:8080/capabilities. No second server or database.
The Workbench remains loopback-only and unauthenticated: do not expose it.
The launcher categorises a curated catalogue of entry points, explains
prerequisites and offers copyable CLI recipes. No command is executed from
this page. Native experiments can be run separately using fresh output folders.

Open /switchboard for a visual, keyboard-accessible scalar patch editor.
Choose the demo or import a bounded instrument frame stream; use recipes
for mixing, motion, thresholding or root traces. Change input selectors,
parameters, and destination selectors. Add processors, disconnect before
removing, preview a waveform and export routing JSON or derived frames.
All arithmetic and state evolution use the existing instrument core.
No arbitrary code, cycles, cross-clock conversion, remote calls, server
writes, or physical circuit activation. Reusing a routing patch with another
trace requires checking channel order. Derived frames preserve source scope
and explicitly mark display derivation; they are not native measurements.
A new recipe/source replaces the current in-memory patch; export first.

Music example: from repo root run
`python -m research.audio_composite audio-test --widths 2 4 8`.
Import audio-test/w8/live-trace.json, choose Neural root trace, adjust
processors and preview. Compare the cut trace after exporting the patch.
For the existing instrument load the original source and import the patch,
then Apply. Listen to the actual spike WAV separately; the switchboard
does not play music or drive an external application.

Next integration: registry-backed capability discovery with revision and
scope badges, richer typed vector/event ports, explicit clock conversion,
owner-approved dependency resolution, and allowlisted job submission through
the existing authenticated director. Browser contribution and external
simulator execution remain separate trust boundaries.
