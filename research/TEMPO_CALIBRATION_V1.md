# Completion evidence for issue #11: calibrated tempo stimuli and majority labels

Existing corrected V2 stimulus and readout functions are preserved byte-for-byte.
The matched V3 dataset records measured finite-window tone and noise power.
This additive reference protocol uses that same dataset and checks exact equality
with the V2 reference generator for each condition. It records every realised
SNR, power, label and prediction, train/test hashes and software/source pins.
The majority baseline is trained from training labels only; a targeted test
exercises the actual V2 evaluate function with opposing train/test distributions
(mocking feature extraction and fitting, not the majority decision).

Executed locally on Python 3.13.5, PyTorch 2.10.0+cpu, one thread:
3 seeds, 4 windows (100, 200, 333, 1000 ms), 4 SNR levels (0, -10, -20, -30 dB);
48 complete conditions, 200 training and 400 test signals per condition.
28,800 generated signals; 19,200 test signals. Maximum absolute aggregate
test SNR deviation from nominal = 0.05415061767418905 dB. Individual realised
SNRs vary, as expected for Gaussian noise. Each method uses the same test
signals. The classical reference results are not a substrate comparison.

333 ms window, correct predictions out of 1200 per SNR (pooled across three seeds):

| Nominal dB | Train majority | Goertzel | Resonator | Finite projection |
|---:|---:|---:|---:|---:|
| 0 | 303 | 1200 | 1200 | 1200 |
| -10 | 290 | 1200 | 1198 | 1200 |
| -20 | 315 | 744 | 709 | 743 |
| -30 | 316 | 355 | 351 | 355 |

Three new regression tests and five existing matched V3 tests passed locally.
Raw result SHA-256: c6b934ede5b6bc15aa3cac1b1c7518f783fab80ba49ca30cf5a0f35cbc57c36a.
Raw artifact supplied separately; reproducible from:

    python research/test_tempo_calibration_v1.py
    python tests/test_matched_tempo_v3.py
    python research/tempo_calibration_v1.py tempo_calibration_v1.json

Use a fresh output path. Verification checks internal consistency, not execution
attestation or reconstruction of waveform hashes from archived powers. Old
artifacts retain their original nominal SNR and label-leakage caveats.
The legacy V2 CLI logs are not retroactively upgraded; use the new versioned
reference or matched V3 for measured-SNR results. Full matched fixed/trained
substrate comparisons remain issue #12. No cross-environment equality claim.
