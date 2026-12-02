# NSR signal instrument V1

Optional, subordinate to core research. The instrument converts shared scalar
signals into visible/audible/byte representations without granting authority
over the compiler, scheduler, substrate or reviewed knowledge.

Open the Signal instrument link in the existing Workbench header. It is a
separate browser page with no new server POST endpoint or database mutation.
No new dependencies for synthetic/manual operation. A standalone producer
uses the existing Python/Torch dependencies:

    python -m workbench.instrument_source --output instrument-trace.json --candidate c03
    python -m workbench.launch

Import the JSON in the instrument. The source runs an existing frozen
three-node specialist on a continuous carrier with changing amplitude; it
samples raw x/y coordinates and spike bits. Sampling is decimated and may
miss spikes. This is not a verified campaign. Other programs can create
the same JSON schema: schema nsr.instrument.frames/1, scope synthetic,
manual or substrate_simulation, unique channel labels, and ordered frames
with tick, time_s, values. Frame count max 12,000, channels max 128.
Live external socket ingestion is not implemented; import/replay is the
first adapter. Frame timestamps denote source time; browser playback is
presentation time.

## Composition
The graph is a topologically ordered DAG of up to 64 named scalar nodes.
Operations: channel(index), constant(value), sum, product, scale(gain),
abs, delta(previous input), lowpass(alpha in [0,1]), threshold(level).
Inputs must reference earlier IDs. Delta and lowpass have explicit
presentation-frame state; apply changed graph/routes resets this state.
A graph can fan out to multiple targets. Save/load the routing JSON.
This is display-feature composition, not physical neural composite
compilation; reuse the existing Workbench composite lab for that.

## Targets
Square, triangular and offset hexagonal tessellations. Field mode modulates a procedural pattern; addressed writes map a separate signed scalar to one of 144 persistent cells, with a signed intensity route. Clear cells explicitly in write mode. The same indices and centroids are sampled by the projector. Byte target maps signed clipped scalar to 0–255 and appends
to a bounded rolling 256-byte buffer; displays hex and UTF-8.
Harmonic synthesis excites a four-partial decaying bank; the mass-spring
mode uses three coupled damped masses (unit masses, fixed restoring
springs, nearest-neighbour links), semi-implicit Euler at 24 kHz.
Output bounded to ±0.5, with short fades. Explicit half-second playback.
Surface targets: cubic through degree-eight polynomial height fields,
wave, torus, wall, imported triangle mesh. The polynomial is evaluated at
grid vertices, not analytically intersected. Ray origin lies above page;
rays traverse points on a virtual projector grid. Two-sided
Möller–Trumbore triangle tests select nearest positive intersection,
otherwise the z=0 page plane; parallel/upward rays may miss. The page is
mathematically unbounded though its drawn patch is finite. The ray color uses the sampled lattice cell intensity multiplied by the signed clipped projector scalar. The virtual projector grid is normalized from the actual cell centroids. Isometric canvas preview,
not a depth-buffered 3D renderer. Arbitrary embedded triangulated surfaces
within limits (2,500 vertices / 4,800 faces) accepted; manifoldness is not
certified. Custom coordinates bounded ±100. Nonlinear analytic surfaces,
adaptive tessellation, higher dimensional projections and acceleration
structures are future work. Default grid 12x12, 25 sampled rays, 288 faces;
custom meshes can cost more. Pause if your low-resource machine struggles.

## Observation
Opt-in in-browser capture of up to 2,000 processed frames or four million serialized JSON characters, whichever comes first, graph, routes,
display settings and relative wall time. No global input logging, no
automatic evidence promotion. Export JSON before closing. Not a complete
deterministic session replay protocol: audio clicks, skipped playback,
state resets and UI events are not fully captured; no dropped sample
attestation. Source scope labels are declarations, not authentication.
Do not infer intention, learned writing, music or drawing from displays.

## Verification
    node workbench/test_instrument_core.js
    python -m py_compile workbench/instrument_source.py
    python -m workbench.http_smoke

Core checks cover graph routing/state, malformed inputs, grids, mesh
nearest hit/background/miss, audio bounds and bytes. Browser and real
substrate smoke should be exercised locally; no changes to existing
scientific source pins. Next: typed vector/coordinate and event ports,
vector/coordinate drawing, recorded session replay, bounded localhost IPC, shared
composite descriptors, read-only integration with supervisor.
