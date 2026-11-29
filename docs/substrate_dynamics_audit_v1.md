# Substrate dynamics and resource audit

The CPU diagnostic uses three damped CON nodes with carriers at 45, 54 and
57 Hz, two directed synapses, and no developmental forks. It records the exact
source fingerprints and PyTorch runtime in the result.

## Dynamics

The two-state split integrator uses the dimensionless damping multiplier
`d = 1 + b Δt` and angular increment `ω` per sample. With drive, spikes and
clamping disabled its transition matrix is

```text
[d − ω²    −ω d]
[  ω         d ]
```

The observed maximum pole radius is 0.990575 at all three tested carriers.
This local calculation applies to the unforced linear step in bandwidth
mode. Legacy positive pumping, resets, delayed spike coupling, reward,
and adaptive gains change the system. A bounded oscillator state from
clipping alone supplies no evidence that the network is stable or useful.

A forced 20-tick coincidence trace increased a rewarded edge from 2.0 to
3.6841. The `elig` update applies decayed same-tick post and pre coincidence.
The delivered-spike mode adds the configured axonal delay before pairing
the spikes. The update has no independently signed pre-before-post and
post-before-pre time windows. The sigmoid bounds `G`, while repeated
positive updates to a nonzero `W` remain additive. `W × G` is the
effective synaptic weight. New learning protocols can use explicit weight
limits and report both effective weight and state clipping.

## Resource semantics and masks

With matched direct reward, the presynaptic node gained 0.6167 with
retrograde credit and 0.4167 after clearing eligibility. The postsynaptic
node gained 0.4167 in both cases. Retrograde credit adds a local
bookkeeping incentive without debiting the postsynaptic balance.
Network-wide conservation is therefore not a property of the resource
heuristic. Fork allocation, metabolic expenditure, reward, death and
credit should each be tallied when comparing development protocols.

Spike emission and metabolic updates use the live mask at alpha above 0.1.
Apoptosis continues through the inactive interval until each slot is freed
at alpha at or below 0.05, with sensory anchors protected. Slot reuse resets
per-node eligibility, history, and onset counters. Diagnostic lineage IDs
include the creation tick. A global policing rule counts live nodes across
the colony. A separate paired diagnostic drove the current of a disconnected
branch from 0 to −1.5 by crossing that shared guardrail.

Carrier rank counts unique rounded live CON frequency bins. It requires
a scan and a distinct-count operation. It estimates carrier diversity.
The denominator currently named `solved_patterns` is a cumulative
epistemic-gate count. The quotient of current-tick metabolic cost, that count,
and carrier diversity is a telemetry heuristic. Task success must be
reported from independent accuracy, abstentions, control contrasts, counterexamples,
and evaluation coverage, with compute and energy costs reported separately.

## Sparse execution path

Start with a fixed graph and stable IDs, per-source delay queues, edge-local
`W/G/elig`, and an explicit declaration of the resource scope. Validate spike
delivery, per-edge updates, lifecycle and reset identity against dense replay
under the same seeds. With delivered events known, sparse accumulation can
visit only outgoing edges of the active presynaptic set. Continuous resonator
state and decaying eligibility still need equivalent time advancement on
quiet intervals. Keep measured timing, phase, and delay contracts at the
interface. Benchmark the dense fork Hamming comparison separately, since it
materializes candidate × slot × presynaptic comparisons. Incremental carrier
bin counts and sparse adjacency comparisons come after correctness checks.

```sh
python -m experiments.rapid_substrate_checks dynamics dynamics-v1.json
python -m experiments.rapid_substrate_checks isolation isolation-v1.json
```
