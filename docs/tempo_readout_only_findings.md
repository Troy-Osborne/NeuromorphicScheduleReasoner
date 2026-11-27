# Step 1: readout-only supervised pipeline on the tempo-class task

Status: complete. The readout chain is validated. The substrate reservoir reaches above chance only under a
specific control and a weaker drive. It does not approach the classical bar. Not a gate result.

Harness: `experiments/tempo_readout_only.py`. Trials match `experiments/tempo_reference_baselines.py`:
100 ms window, four classes at 54/57/60/63 Hz, white noise at a stated SNR. 300 train and 150 test trials per
seed and SNR; 3 seeds; ridge readout with lambda chosen by 5-fold CV on train. Each trial starts from a reset
substrate. No growth, no metabolism, no weight updates.

## 1. Validation of the readout chain

The control `oracle_fourier_readout` feeds the four Goertzel powers through the same ridge readout. It matches
Goertzel: 0.947 against 0.951 at 0 dB, and 0.533 against 0.549 at −10 dB. The readout chain is sound. Any
substrate result below is a property of the substrate features, not of the readout.

## 2. Results

| Condition | Drive | 0 dB pool | 0 dB node | −10 dB node |
|---|---:|---:|---:|---:|
| Fixed reservoir (macro clones at 42/45/48 Hz) | 0.85 | 0.251 | 0.296 | 0.280 |
| Seeded carriers (control, not growth) | 0.85 | 0.318 | 0.333 | 0.247 |
| Seeded carriers (control, not growth) | 0.05 | **0.504** | **0.544** | 0.316 |

Values are means over 3 seeds. Reference rows at the same trials: Goertzel 0.951 (0 dB) and 0.549 (−10 dB); chance 0.25; majority class 0.31.
Per-seed node readout at 0 dB under drive 0.05: 0.60, 0.53, 0.50.

## 3. Why the fixed reservoir fails

The fixed reservoir has live carriers only at 42, 45 and 48 Hz. None sits at the 54–63 Hz classes. The
classes must therefore be read off off-resonance responses of 42–48 Hz nodes, which are weak. This is the same
carrier gap the growth work was about.

## 4. Why the seeded reservoir fails at drive 0.85: saturation

With carriers placed at 54/57/60/63 Hz, clean tones at each class frequency produce nearly the same RMS at every
carrier: 2.8–3.0 for all four pools and all four tones. Frequency selectivity is absent.

Sweeping the drive amplitude on the same reservoir shows that selectivity depends on it:

| Drive | Tone | RMS at 54 Hz nodes | RMS at 63 Hz nodes |
|---:|---|---:|---:|
| 0.85 | 54 Hz | 3.00 | 2.91 |
| 0.85 | 63 Hz | 2.77 | 2.78 |
| 0.05 | 54 Hz | 0.69 | 0.48 |
| 0.05 | 63 Hz | 0.59 | 0.76 |
| 0.01 | 54 Hz | 0.21 | 0.10 |
| 0.01 | 63 Hz | 0.12 | 0.21 |

At 0.85 the nodes saturate and their response is set by amplitude rather than frequency. The readout was
therefore tested in the wrong regime for the first two rows. Rerunning at 0.05 gives the result in section 2.

This also corrects an earlier implicit assumption. The G-action probes ran at 0.85 under anchor routing, where
starved non-anchor nodes respond weakly and near their carrier, so selectivity looked intact there. Under broadcast
at 0.85 the same nodes saturate. Drive amplitude is therefore part of the protocol and must be recorded.

## 5. What this does and does not establish

- Establishes: the readout pipeline is valid. A fixed, pre-tuned substrate at weak drive carries class information,
  and a linear readout decodes it above chance (0.50–0.54 at 0 dB, against 0.25).
- Does not establish: any result near the classical bar. Goertzel reaches 0.95 at the same trials. The substrate
  reaches about half of that at 0 dB and about 0.32 against 0.55 at −10 dB.
- Does not establish anything about growth. The seeded reservoir is a control that places carriers by hand. Growth
  still does not produce carriers above 45 Hz (see `docs/starvation_fix_findings.md`).
- Single drive amplitude (0.05) and three seeds of 150 test trials each. Standard error of a single seed's accuracy
  is about 0.04, so the per-seed spread (0.50–0.60) is about what sampling alone would produce.

## 6. Next steps, in order

1. Run the **unseeded** fixed reservoir at drive 0.05. This isolates whether pre-tuning is needed, or whether the
   existing macro clones already carry the signal at weak drive. Cheap, and it decides whether growth matters for
   this task at all.
2. Sweep drive amplitude (0.01, 0.05, 0.2) on the seeded reservoir to locate the selectivity window, and report
   the window as a protocol parameter.
3. Only then consider whether the readout needs growth, or whether a designed reservoir is enough for this task.
   The application decision depends on the answer to 1.
4. Record drive amplitude in every result file. It changes the regime.
