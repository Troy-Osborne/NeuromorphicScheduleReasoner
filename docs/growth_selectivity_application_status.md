# Growth, selectivity and a reference application

Status: diagnostic and exploratory. Nothing here passes the G-action gate. Three seeds unless stated.

## 1. Selectivity metric (summary schema change)

The summary now reports, for each cell, selectivity split by whether the probed pool exists:

- **Present probes** (target pool populated): `on_target_rms`, `correct_fraction`, `selectivity_ratio`
  (on-target over the largest off-target response; `null` means the off-target response is exactly zero).
- **Absent probes** (target pool missing): `leak_rms` (largest response from any populated pool) and
  `false_positive_fraction` (decoded to any populated label).
- `populated_pools`.

An earlier version averaged over all probes and reported a selectivity ratio of about 70 for carrier-tuned
wiring. That number was an artefact of absent probes contributing zero, and it has been replaced. The test
`test_selectivity_separates_present_and_absent_probes` checks that an always-N decoder registers false positives.

## 2. Where growth stops (diagnosis)

Measured with `experiments/carrier_ladder_diagnostic.py`, anchor routing, legacy SNR, fan strategy, seed 0.
The drive steps 45 → 54 → 57 → 60 → 63 Hz, 60 ticks per stage.

| Drive | Forks in stage | Forks from 45 Hz | Forks from 48/51/54 Hz |
|---|---:|---:|---:|
| 54 Hz | 8 | 8 | 0 |
| 57 Hz | 9 | 9 | 0 |
| 60 Hz | 10 | 10 | 0 |
| 63 Hz | 7 | 7 | 0 |

Growth never climbs past the first generation. Every fork comes from the 45 Hz family, whatever the drive.

At the 57 and 63 Hz stages, 48, 51 and 54 Hz nodes fail at onset in 95–99% of node-ticks. The onset
conjunct is the binding gate for every carrier above 45 Hz.

Two separate causes were measured:

1. **Anchor routing starves non-anchor nodes.** After the 54 Hz stage, the RMS oscillation amplitude of
   non-anchor nodes is 0.002–0.05 under anchor routing and about 4 under broadcast. With error that small,
   the onset z-score cannot exceed about 2, so onset cannot fire. This is a routing effect.
2. **Onset is blind to tuned children even when they are driven.** Under broadcast, children have large
   amplitude but near-zero onset z, because their own baseline already reflects the drive. The earlier
   broadcast summary shows that inheriting the baseline fixes this part: gate-passing node-ticks rise from
   roughly 200–400 to 5,300–9,700 per run.

The anchor-routed run with inherited baselines gave outcomes identical to the run without them, to the last
count. That is what cause 1 predicts: inheritance cannot help when the onset signal is below threshold to begin
with. It is a clean negative for inheritance under anchor routing.

Fixing cause 1 is the precondition for growth above 45 Hz under anchor routing. The wiring changes below do
not address it.

## 3. Sibling-coupled fork wiring

New option `fork_wiring='sibling_coupled'`. It keeps the original inherit rule and adds recurrent edges, in
both directions, between a new child and every live node already at the same carrier (within 0.5 Hz). Edge
weight is the parent's mean nonzero incoming weight. The first node at a new carrier gets no extra edges.

Factorial, anchor routing, legacy SNR, 3 seeds (`experiments/results/g_action_factorial3.summary.json`):

| Strategy | Probe | Wiring | Forks | Pools | On-target RMS | Correct | False positives | Leak | Passes |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| fan | v1 | inherit | 45 | 1 | 0.000 | 0.000 | 0.000 | 0.000 | 0/3 |
| fan | v1 | carrier_tuned | 45 | 1 | 0.004 | 1.000 | 0.889 | 0.003 | 0/3 |
| fan | v1 | sibling_coupled | 45 | 1 | 0.000 | 0.000 | 0.000 | 0.000 | 0/3 |
| fan | v2 | inherit | 45 | 1 | 0.155 | 1.000 | 0.000 | 0.000 | 0/3 |
| fan | v2 | carrier_tuned | 45 | 1 | 0.683 | 1.000 | 0.889 | 0.003 | 0/3 |
| fan | v2 | sibling_coupled | 45 | 1 | 2.899 | 1.000 | 0.000 | 0.000 | 0/3 |
| single | any | any | 21 | 0 | n/a | n/a | 0.000 | 0.000 | 0/3 |

Reading:

- Sibling coupling is the only rule that is both selective and strong. With the v2 probe it gives the
  strongest on-target response of any cell (2.90 against 0.16 for inherit), with zero false positives and
  zero leak.
- Carrier-tuned wiring leaks onto absent probes in 89% of cases.
- Under v1 nothing is visible, because cause 1 starves the pool.
- No cell populates more than one pool, so growth is still the binding limit.

Sibling coupling does not change growth itself: forks are 45 in every wiring. It improves what an existing
pool can do once it exists.

## 4. Reference application: tempo-class detection

Task: a window of length `W` contains one tone at one of four frequencies (54, 57, 60, 63 Hz, the pool
carriers), random phase, and white noise at a stated SNR. Report the class. Harness:
`experiments/tempo_reference_baselines.py`, 400 trials per cell, 3 seeds.

Why this task: it reuses the exact four-frequency readout and needs no navigation, observation encoding or
action interface. It is the smallest application that tests the frequency-pool mechanism on its own terms.

Reference accuracy (mean over seeds):

| Window | SNR (dB) | Goertzel (classical) | Fixed resonator bank (no growth) |
|---:|---:|---:|---:|
| 100 ms | 0 | 0.958 | 0.922 |
| 100 ms | −10 | 0.533 | 0.483 |
| 100 ms | −20 | 0.298 | 0.289 |
| 333 ms | 0 | 1.000 | 1.000 |
| 333 ms | −10 | 0.985 | 0.977 |
| 333 ms | −20 | 0.458 | 0.452 |
| 1000 ms | −20 | 0.725 | 0.640 |

What these numbers imply:

- Frequency classes 3 Hz apart need about 333 ms to separate spectrally. At 100 ms the bins are 10 Hz wide,
  so every method is resolution-limited there, not just the substrate. The substrate's 100 ms decision window
  is a real constraint on this application.
- A substrate must beat the **no-growth resonator** to show that growth adds anything. Within this range the
  resonator is within 0.01–0.04 of Goertzel, so growth has a low bar to clear and little room to show gains.
- Any substrate result on this task has to be reported against the Goertzel and resonator rows at the same
  window and SNR, never against chance.

### Alternatives that solve the same application

| Approach | What it is | Status here |
|---|---|---|
| Goertzel bank | Single-bin DFT per class | Measured (reference) |
| Fixed resonator bank | Damped resonators, no growth or learning | Measured (reference) |
| Adaptive window | Longer window only when evidence is weak | Not implemented; 333 ms shows the gain available |
| Phase-locked loop bank | Per-class tracker | Not implemented |
| Growth substrate (this project) | Pools grow and read out by alpha-weighted RMS | Blocked by cause 1 in section 2 |

### Alternatives for the growth problem (same mechanism, different solution)

| Problem | Option | Trade-off |
|---|---|---|
| Anchor routing starves non-anchors | Drive the new carrier's presynaptic set during growth (the v2 idea, applied to growth rather than readout) | Changes the input contract; must be recorded as a protocol change |
| Starvation | Add a weak broadcast term to non-anchors | Reintroduces broadcast, which is the regime the maze must avoid |
| Onset blind to tuned children | Inherit the parent's onset baseline | Works under broadcast; no effect under anchors (measured) |
| Selectivity of new pools | Sibling coupling | Measured: selective and strong, one pool |
| Readout of pools | Spatial decoder (ADR-0001, not in this upload) | Avoids frequency pools entirely for the maze |

## 5. Recommended next steps

1. **Fix cause 1 first.** It is the precondition for everything above 45 Hz under anchor routing. Choose one
   option from the starvation rows and test it as a versioned protocol or substrate change, with the
   diagnostic in section 2 as its gate.
2. **Run the tempo task on the substrate** at the 100 ms window and report against section 4's rows. This
   gives a substrate result on a task whose classical bar is known.
3. **Keep sibling coupling** as an option for selectivity. It is the only wiring tested that is both
   selective and strong.
4. Do not report balanced accuracy alone. Report the selectivity block in section 1 and the populated-pool
   count with every result.
