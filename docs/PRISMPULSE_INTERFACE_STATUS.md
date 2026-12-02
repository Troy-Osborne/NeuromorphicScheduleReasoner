# PrismPulse external environment — integration status

**Optional, independent interface; adapter delivered offline, not installed
in repository baseline `efbe154776a4c8b1c2429338ebc3df2466f34229`.** This note documents the
user-supplied PrismPulse Studio v1.1 protocol and the separate
NSR_PrismPulse_Protocol1_Adapter.zip package. It does not add the adapter
source files or imply that installing NSR alone provides the bridge.

## Protocol and boundaries

Use the existing protocol 1: IPv4 loopback 127.0.0.1, default port 8765,
newline-delimited UTF-8 JSON, session token per request, hello/publish/telemetry/
clear, bounded requests and normalized 0–1 output values. Keep the token
private and out of records. Missing channels expire; do not send shared
session-wide clear on disconnect. Do not port-forward. The server is intended
for trusted local controllers. Socket acknowledgements are not render receipts.
NSR and PrismPulse remain independently executable.

Optional rendered-image receptors expose normalized luminance, contrast,
edge, motion, centroid and colour, plus three 16×9 uint8 maps when enabled.
The maps reveal coarse visible content, not raw camera frames. Opt in only
when appropriate. The existing adapter validates and normalizes maps;
it uses scalar luminance, not a spatial neural encoder.

## Offline package usage

Archive SHA-256:
79b25db43109264d03b85018d02946d453fd2ad22f5dd13b2dbe716dce880bd2

The package adds workbench/prism_bridge.py, workbench/test_prism_bridge.py
and docs/PRISM_BRIDGE_V1.md, with a test transcript. Obtain the earlier
delivered ZIP from the researcher, inspect it and extract into a separate
NSR checkout after active experiments finish. The following commands
require that patch, plus normal NSR dependencies. Open Neural Optics,
start the stage and bridge, copy the token; then run:

    python -m workbench.prism_bridge --seconds 30 --output runs/prism-open-01
    python -m workbench.prism_bridge --mode luma --seconds 30 --output runs/prism-loop-01

Use separate output directories, enter the token at the hidden prompt,
and enable --record-grid only if wanted. The existing routes ipc.activity,
ipc.drive, ipc.phase are compatible. The adapter uses actual continuous
three-node RF simulation, manually defined signal encodings and optional
negative-brightness feedback. It skips stale/duplicate/missing feedback in
closed-loop mode. Simulation and wall clocks are separate; no hard real-time
or stable-control claim. The saved JSONL is selected observational data,
not a full checkpoint. CSV replays acknowledged curves, not a closed loop.
Stop with Ctrl+C; published channels expire normally.

The supplied test transcript reports six passing tests against the actual
PrismPulse server/renderer and an available NSR snapshot on Linux, including
RF feedback, receptor validation and stale handling. Windows GUI, current
main compatibility and long-duration stress are not established.
No change to PrismPulse protocol is required now.

## Next acceptance gates

- Import the adapter through a separate reviewed code change, test on the
  current checkout and Windows, then expose its commands in-bench as optional
  external process controls (not automatic campaign jobs).
- Define typed port descriptors and explicit transforms; preserve sample scope,
  timing, provenance, missing data and channel ownership. Keep the transport
  separate from symbolic supervisor permissions.
- Add optional backwards-compatible render epoch/monotonic sample sequence,
  scoped channel clearing and port discovery only when a demonstrated need
  warrants a protocol revision.
- Establish matched open-loop, replay and closed-loop experiments before
  claiming useful control or learned behaviour. Full spatial encoding,
  deterministic session replay and native organism I/O remain open.

See [current priorities](RESEARCH_STATUS_2026-12-03.md) and
[internal instrument](../workbench/INSTRUMENT_V1.md).
