# Label-independent routing development control (issue #13)

A nine-node manually seeded graph isolates the route-selection problem.
One anchor, four 45 Hz presynaptic oscillators, four output pools at
54/57/60/63 Hz. The anchor reaches only the first output pool. Each pool has
its own presynaptic node. Four routes: anchor only, fixed union of all pool
predecessors and anchors, broadcast, and target-conditioned oracle (diagnostic
only). The blind route API never accepts the stimulus label. All route masks
are frozen before each trial. The oracle explicitly accepts a label. This
does not implement label-independent developmental growth or reanalyse the
old target-aware artifacts. Structural reachability uses nonzero W and live
CON nodes, not evidence of transmitted spikes or effective gain.

Each seed has one captured initial state/RNG shared by all probes. Two seeds,
four carriers, two amplitudes (.05/.85), two phases (0/pi/2), four routes,
333 ms input and RMS over the final 167 ms. Tied, absent or sub-floor scores
abstain; absent pools are distinguished from unreachable pools. No reward,
metabolism or growth. Retain scores, counts, masks, inventory, clamp counts
and state receipts. Different route masks drive different numbers of nodes:
not matched energy or a claim of physical efficiency. The seeded graph is
a mechanism control, not a newly grown topology.

Locally executed on CPU, Python 3.13.5, Torch 2.10.0+cpu. 128 trials.

| Route | .05 correct/16 | .85 correct/16 | Abstentions/32 |
|---|---:|---:|---:|
| anchors | 0 | 4 | 16 |
| fixed_union | 0 | 4 | 16 |
| broadcast | 4 | 4 | 0 |
| oracle_target | 0 | 16 | 16 |

Zero near-clamp node ticks. The fixed union makes all pools structurally
reachable but does not produce useful classification on this graph.
Target-informed routing at high amplitude achieves 16/16 only because it
receives label information; it is not blind recognition. No general
conclusion about the existing developmental substrate. The blind test
uses a single controlled topology and two seed labels; not independent
topology replications. Three focused tests passed, including identical
waveform under independently varied evaluation labels, oracle mask
difference, and missing vs unreachable pools. Raw artifact SHA-256:
3dcc2506ca475f7c04b05786cbf29e52eece05905b2c7e1155da402f3b975e69.
Raw artifact supplied separately; not committed in this PR.

    python research/test_blind_routing_v1.py
    python research/blind_routing_v1.py blind_routing_v1.json

Next: apply the fixed-route policy to a frozen actual developed topology,
version growth stimulus routing, and verify complete raw grid coverage and
waveform/provenance hashes. Keep issue #13 open until these are addressed.
Historical experiments and pins unchanged.
