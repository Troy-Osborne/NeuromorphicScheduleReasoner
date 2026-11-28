# Restricted physical OR composition V1

Refs #10, #18, #20 and D2/D5. First bridge from the existing symbolic
composite-contract format to an actual RF graph. Uses the merged
ShadowSnapshot state/RNG machinery. All files are additive in research/;
no existing experiment source or plan is changed.

## Scope and protocol

Only OR2 truth tables, acyclic ordered graphs of 1–6 specialists, four
external carrier ports, and an exposed specialist output are supported.
Reject constants, duplicate physical edges, unsupported tables, ambiguous
handles and inconsistent symbolic predictions. Each external port gets
one input oscillator; each specialist gets one CON oscillator. Edges
carry delivered spikes, never decoded Boolean values. W=2 and native G
on external-input edges; internal edges compare W=2/native G with
W=8/G=.5 enforced immediately before delivery. Weight and gain differ
together, so the comparison does not isolate either factor.

All carriers are 45 Hz. No police, reward, learning or development ticks.
Each row/arm starts from the same captured state and default CPU RNGs.
An intervention removes one internal edge (W, G and eligibility set zero).
The predicted cut table clamps the corresponding symbolic input to zero;
whether physical removal agrees with that hypothesis is measured, not assumed.
200 ticks settle + 300 measure + 200 recovery settle + 300 recovery measure.
Output bit = at least six spikes in the on measurement. Retain counts of
every node, recovery and near-clamp ticks, actual state receipts and
complete replay records. No independent history/noise/holdout coverage,
resource or hardware claim. Graph handles are local, not persistent lineage.

## Execution from repository root

    python research/test_shadow_state.py
    python research/test_physical_or_v1.py
    python research/test_physical_or_evidence.py
    python research/physical_or_v1.py research/example_or3.json physical_or_dev.json --cut-target g1 --cut-port 1 --split dev
    python research/physical_or_evidence.py physical_or_dev.json

Use fresh output filenames. The verifier checks pinned local sources, raw
trial grid, topology, prediction and spike-count consistency, matched
initial/action hashes and full replay records. Its input is the serialized
JSON format. It does not authenticate execution or independently reproduce
the numerical state hashes. Scientific failure is valid evidence.

## Locally executed development screen

Python 3.13.5 / Torch 2.10.0+cpu, exact source blobs checked.
The development contexts are seed 0, amplitudes [.4,.85,.6,.4],
phases [0,0,0,0]; seed 1, amplitudes [.85,.4,.6,.85],
phases [0,pi/2,pi,0]. Seeds and context factors are confounded; the
unused e input is retained in the sixteen-row symbolic interface, so
do not count the rows as sixteen independent functional contexts.

| Interface | Context | Live matches | Cut matches | Min live positive spikes |
|---|---:|---:|---:|---:|
| native2 | 0 | 12/16 | 16/16 | 2 |
| native2 | 1 | 10/16 | 16/16 | 2 |
| fixed8 | 0 | 16/16 | 16/16 | 23 |
| fixed8 | 1 | 16/16 | 16/16 | 22 |

All 128 trials verified; 64 live/cut pairs have matched initial state/RNG,
eight driven replay records match exactly, zero unaffected-node count
differences across the pairs, zero measured recovery spikes or near-clamp
ticks. This supports a provisional candidate for an independent holdout
test, not a general composability guarantee. Raw development artifact
SHA-256: 0702154d2c6e54a6d56b02ebd83926b0417d953fb0ebd09b90080d706273e0a1.
Raw artifact provided in the accompanying chat, not committed here.
Three compiler/physical tests and five adversarial verifier tests pass.
Next: freeze interface; independent input context holdout; actual
fork/reroute/substitution and heterogeneous gates. No issue closure yet.
