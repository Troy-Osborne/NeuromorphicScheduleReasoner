# Follow-up on calibration, repeated motifs and physical boundaries

[Summary and hashes](../experiments/results/remaining_research_evidence_v1.json) ·
[Raw trials](../experiments/results/remaining_research_evidence_v1.tar.gz)

## Carrier projection

A prospective development grid covered five carriers and eight stimulus
conditions. The data contain 100 ms histories collected from the driven
sensory node of the CPU substrate. The gate separates the fitted input-current
projection from state projection and the realized stimulus SNR.

The calibrated threshold is the midpoint of the largest negative score and
smallest positive score in development. The evaluation seeds are disjoint.
The negative conditions include silence, white and colored noise, ±3 Hz
neighbors and an off-band tone. Target and target-plus-noise at 10 dB are
positive conditions. The driver runs a matched growth pilot only after the
declared evaluation conditions pass. Synaptically driven nodes and other
noise levels require their own calibration. The fitted threshold was 6.2408
and classified all 480 evaluation trials correctly. Neither threshold
produced offspring in the matched 75-development-tick pilot.

```sh
python -m experiments.calibrated_projection_gate_v2 projection-v2.json --growth-pilot
```

## Repeated motif evidence

Two independently initialized instances per run of a proposed NAND circuit
receive the full Boolean input grid in two physical stimulus contexts. Each
live trial has a matched output-cut trial. The reader checks the complete
grid, recomputes the Boolean outputs from measured spike counts and checks
that the initial state fingerprints differ across instance seeds. It rejects
duplicate instances across successive evaluations.

A review keeps the decisions associated with each artifact. A counterexample
in the same scope invalidates the scoped entry. Insufficient intervention
evidence leaves it dormant. The supported state applies to the declared
NAND simulation protocol. Two runs produced 32 matched pairs across four initial states. All 32 live
outputs matched the NAND reference. Cutting the output changed the 24
expected high rows. Runtime motif induction still requires evidence
that ties telemetry-discovered instances to each measured circuit.

```sh
python -m experiments.repeated_motif_trials_v1 run motif-a.json --seeds 103 131
python -m experiments.repeated_motif_trials_v1 run motif-b.json --seeds 107 149
python -m experiments.repeated_motif_trials_v1 review motif-review.json motif-a.json motif-b.json
```

## Partitioned physical execution

`research.partitioned_substrate.PartitionedSubstrate` gives each CPU
compartment its own node allocation, policing, developmental reward and RNG
stream. The supported link carries a spike from a named, persistent sensory
slot in one compartment to a named persistent sensory slot in another. The
declared current arrives one sample later. Every compartment receives an
explicit per-slot current vector. The runner validates names, slot identity,
current values and a common sample period before starting.

The regression compares a branch in isolation against the same branch beside
a synchronously firing branch. It checks the final state after oscillator and
developmental updates. A second comparison measures the declared one-sample
link delay. Cross-compartment substitutions need separate tests of their
behavioral interface and the wider dense engine still has colony-wide resources.

```sh
python -m unittest research.test_partitioned_substrate -v
```
