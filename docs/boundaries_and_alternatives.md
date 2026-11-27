# Self-imposed boundaries and alternative methods

Status: review. Some items are measured, others are candidates. Each item says which kind it is.

## 1. New measurement that changes the picture

The unseeded fixed reservoir (no growth, no pre-tuning, 0.05 drive, 3 seeds, 150 test trials each):

| SNR | Node readout | Pool readout | Goertzel | Chance |
|---:|---:|---:|---:|---:|
| 0 dB | **0.620** (0.60, 0.62, 0.64 per seed) | 0.251 | 0.951 | 0.25 |
| −10 dB | 0.233 | 0.267 | 0.549 | 0.25 |
| −20 dB | 0.273 | 0.238 | 0.333 | 0.25 |

Reading: the reservoir's node responses carry usable class information at 0 dB with no pre-tuning, which beats the
seeded control (0.54). The frequency-pool readout contributes nothing here, because no pools exist in the 54–63 Hz
band. The bottleneck is the pool readout, not the substrate's information content. Usable range: moderate SNR only.

## 2. Self-imposed boundaries

Each row is a choice we made, what it constrains, and an alternative. "Origin" says whether it came from the
design documents, from a measured constraint, or from a convenience choice that we later treated as fixed.

| # | Boundary | Origin | What it blocks | Alternative | Can run in tandem? |
|---|---|---|---|---|---|
| 1 | Action and class readout = fixed frequency pools | Design choice (convenience) | Any task whose classes aren't on the comb; blocked the whole G-action gate | Linear readout on node responses (just shown to work at 0 dB) | Yes: pool readout as one feature set, node readout as another |
| 2 | Sensory input only to anchors under anchor routing | Design choice for maze framing | Starves every non-anchor node (≈100× amplitude loss); the cause of the growth blocker | Input gain per node, or a learned input projection, instead of a hard mask | Yes: mask for the maze interface, projection for pattern tasks |
| 3 | Drive amplitude fixed at 0.85 | Convenience default | Saturates nodes and removes frequency selectivity; invalidated early probe readings | Amplitude normalisation or automatic gain control | Yes: a parameter to sweep, not a fixed choice |
| 4 | Carriers must be created by forking (growth) | Design intent | Any carrier the protocol doesn't reach; growth stops at 45 Hz | Pre-allocated carriers (a tested control), random carriers with a readout on top (reservoir) | Yes: growth as an option on top of a fixed reservoir |
| 5 | Onset (a rise above baseline) is the only fork trigger | Design choice | Recruiting already-tuned nodes; no climb above 45 Hz under a constant drive | Population-level surprise; top-anchor climb; continuous drive sweep (listed in the starvation findings) | Yes: each is a separate trigger, switchable |
| 6 | Fixed 3 Hz comb in 42–48 Hz (three slots) | Derived from one-octave rule | Dense observation encodings; forced time-multiplexing | Wider comb, or phase-coded channels (the QFHRR bind/unbind already exists) | Partly: phase coding is a different channel type |
| 7 | Decision window fixed at 100 ms | Design choice | Resolution: 3 Hz classes need about 333 ms | Adaptive window, longer window when evidence is weak | Yes: method selection by window length |
| 8 | Protocol changes must be new versions, never tested in place | Our discipline; correct | Slows exploration, but it protects the record | Keep the discipline, but allow exploratory runs labelled as such | Yes |

Items 1, 2, 3, 4 and 5 are the ones that cost the most. Items 1 and 3 are the cheapest to change, and item 1 has
already shown a result.

## 3. Method selection by regime

Several methods solve the same application. They don't dominate each other, so a sensible system picks by situation:

- **Stationary, known-frequency tone in white noise:** Goertzel (classical, 0.95 at 0 dB). Use it unless the
  substrate has an advantage we can measure.
- **Non-stationary or unknown-carrier input:** the reservoir node readout, which doesn't need the carrier in
  advance. This is where the substrate has a potential role.
- **Resolution-limited (short window, closely spaced classes):** no method is good here. Use a longer window, and
  make window length a decision variable, not a fixed one.
- **Change detection:** onset-based detection, which the substrate already does.

A practical rule: run the classical method as the reference every time, and report any substrate method against it
at the same trials. A substrate method is worth keeping only where it beats the classical one in its own regime,
not merely beats chance.

## 4. What to change first, and what to keep

Cheapest and highest value:
1. Replace the pool readout with a node readout as the default decoder for the tempo task and for any new
   classification task. It has now shown above-chance performance without pre-tuning.
2. Make drive amplitude a recorded parameter in every result, and sweep it (0.01, 0.05, 0.2) before concluding
   that any carrier or pool fails.
3. Make window length a decision variable.

Worth keeping as is: the protocol-versioning discipline, the controls (seeded carriers, oracle features), and the
classical references at the same trials. These are what made the last few results interpretable.

Worth revisiting later: anchor routing as the maze default (item 2). It may be right for the maze, but it should be
a per-task choice, not the global default.

## 5. Limits of this review

- The node readout works at 0 dB and fails at −10 dB. It is not a general classifier yet.
- The 0.62 result is one task, one window length, one drive amplitude, three seeds. It is a candidate, not a
  finding about the substrate in general.
- Item 4's alternatives (pre-allocated or random carriers) are measured only as a control, not as a designed system.
