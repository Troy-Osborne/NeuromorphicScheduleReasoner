# 2×2 factorial: probe protocol × fork wiring (anchor routing)

Status: exploratory diagnostic. Three seeds, two growth strategies, two SNR modes. Nothing here is a
G-action pass, and no result here is a multi-seed claim.

## 1. Factors and definitions

| Factor | Level | Definition |
|---|---|---|
| Probe protocol | `v1` (original) | Probe drives whatever `input_routing` selects. Under anchor routing, only the sensory anchors (42, 45, 48 Hz). |
| Probe protocol | `v2` (new) | Anchors plus every node with a nonzero W into the probed pool. Defined only for anchor routing; under broadcast it reduces to v1. The mask is fixed from topology before the probe starts. |
| Fork wiring | `inherit` (original) | The child copies the parent's incoming and outgoing W and G rows and columns, then shifts the carrier. |
| Fork wiring | `carrier_tuned` (new) | The child's incoming row is replaced by edges from its k = 3 nearest-carrier live CON nodes. Each edge takes the parent's mean nonzero incoming weight, and G takes the parent's mean nonzero gain (fallback 0.5). Outgoing edges are unchanged. |

The defaults (`v1`, `inherit`) reproduce the earlier anchor sweep exactly. The v1 + inherit cells
match the previous 30-run sweep: 45 forks for fan and 21 for single-step, with every probe `no_action`.

## 2. Command

```
python experiments/g_action_feasibility.py --routing anchors --snr-modes legacy input \
  --strategies single_plus3 fan_3_6_9 --probe-protocol v1 v2 --fork-wiring inherit carrier_tuned \
  --seeds 0 1 2 --output experiments/results/g_action_2x2.jsonl
```

48 runs, 0 errors. Output: `experiments/results/g_action_2x2.jsonl` and `.summary.json`.

## 3. Results (mean over seeds 0–2)

| SNR | Strategy | Probe | Wiring | Forks | Pools populated (mean) | Pools reached (all four) | Balanced accuracy | Passes |
|---|---|---|---|---:|---:|---:|---:|---:|
| legacy | fan_3_6_9 | v1 | inherit | 45 | 1.00 | 0 | 0.000 | 0/3 |
| legacy | fan_3_6_9 | v1 | carrier_tuned | 45 | 1.00 | 0 | 0.250 | 0/3 |
| legacy | fan_3_6_9 | v2 | inherit | 45 | 1.00 | 0 | 0.250 | 0/3 |
| legacy | fan_3_6_9 | v2 | carrier_tuned | 45 | 1.00 | 0 | 0.250 | 0/3 |
| legacy | single_plus3 | v1 | inherit | 21 | 0.00 | 0 | 0.000 | 0/3 |
| legacy | single_plus3 | v1 | carrier_tuned | 21 | 0.00 | 0 | 0.000 | 0/3 |
| legacy | single_plus3 | v2 | inherit | 21 | 0.00 | 0 | 0.000 | 0/3 |
| legacy | single_plus3 | v2 | carrier_tuned | 21 | 0.00 | 0 | 0.000 | 0/3 |
| input | fan_3_6_9 | all four | all | 0 | 0.00 | 0 | 0.000 | 0/3 |
| input | single_plus3 | all four | all | 0 | 0.00 | 0 | 0.000 | 0/3 |

Input SNR produced no forks in any cell, so neither factor can act there.

## 4. What the probes show (seed 0, legacy fan)

| Cell | N pool response to 54 Hz probe | Response to 57/60/63 Hz probes | Decoded as |
|---|---|---|---|
| v1 + inherit | 0.0 (silent) | 0.0 | no_action everywhere |
| v2 + inherit | ≈ 0.32, both phases | 0.0 | N for the N probe; no_action otherwise |
| v2 + carrier_tuned | ≈ 0.71–0.76, both phases | ≈ 0.003–0.009, above the 1e-3 floor | N for every probe |

## 5. Interpretation

**Probe factor.** The original probe cannot see the N pool at all. The v2 probe does, and the response
is phase-consistent and frequency-selective under inherited wiring. The 0.25 accuracy in that cell is a
real N-pool response: E, S and W have no pools, so nothing else can be decoded.

**Fork factor.** Carrier-tuned wiring does not change which or how many pools exist. Fork counts (45 and
21) and pool reach (one pool, N) are identical under both wiring rules. What changes is selectivity. The
carrier-tuned N pool responds to every probe above the no-action floor, so it decodes as N regardless of
frequency. Its 0.25 accuracy is the score of an always-N predictor.

**Metric caveat.** When only one pool exists, balanced accuracy cannot distinguish a selective decoder
from one that always answers the same label. The 0.25 values in the v2 + inherit and v1/v2 + carrier_tuned
cells look alike but mean different things. Future reports should include per-target confusion, the
off-target response ratio, and the count of populated pools, not balanced accuracy alone.

**Growth factor.** Neither factor changes the binding constraint. Under legacy SNR the fan strategy
populates only the N pool, and E, S and W are never reached. Growth to 57 Hz and above is still gated.
The probe fix shows that a populated pool can be read; it does not make the missing pools appear.

## 6. What this does not establish

- That a 54 Hz action pool is usable in general. This is one pool, three seeds, one routing mode.
- That carrier-tuned wiring improves the substrate. It increased the N pool's total response but removed
  its selectivity.
- That the v2 probe is a valid maze interface. v2 drives the pool's presynaptic set directly, which the
  maze cannot do. Passing under v2 would not validate the anchor-routed maze interface.
- Anything about input-SNR fork behaviour. Neither factor acted there.

## 7. Recommended next steps

1. Keep both factors as recorded options. The probe must be reported as v1 or v2 in every artifact.
2. Add an off-target selectivity metric (ratio of the target pool's response to the strongest off-target
   response) and a populated-pool count to the summary. Do not report balanced accuracy alone.
3. Diagnose growth to 57 Hz and above, since pool reach is the actual bottleneck. The fork gate is the
   place to look.
4. Only consider a carrier-tuned variant that preserves selectivity. The present rule copies a
   population-mean weight to every new edge, which is probably why it lost selectivity.
