# Frequency-shift V3 reproduction

The corrected probe generator produced 45 Hz and 54 Hz over a one-second
window at both configured phases. The regression test checks the dominant
frequency and the initial phase of the actual samples sent to the substrate.
The readout excludes carriers at the midpoint of the two pools and abstains on
tied or silent scores.

The reproduction used seeds 0–9, all four conditions, 35 pre-shift ticks,
110 post-shift ticks and four probes per condition and seed. Every condition
retained the V3 analytic input-current carrier score (`snr_mode=input`) and its
default growth threshold of 3.0. The manifest pins the reviewed producer at revision
`7347c3e775d22b8a37eaf8f97d9705dba2694c5d` and the recorded source hashes and
settings. [Frozen manifest](../experiments/manifests/frequency_shift_r1_v3.json)

| Condition | Correct at 45 Hz | Correct at 54 Hz | Balanced accuracy | Abstentions | Forks |
| --- | ---: | ---: | ---: | ---: | ---: |
| No-fork shift | 20/20 | 0/20 | 50% | 0 | 0 |
| Single +3 Hz shift | 20/20 | 0/20 | 50% | 0 | 0 |
| +3, +6, +9 Hz fan shift | 20/20 | 0/20 | 50% | 0 | 0 |
| No-fork stationary | 20/20 | 0/20 | 50% | 0 | 0 |

All 160 probes predicted 45 Hz. Neither fork strategy produced a new node at
these settings. Calibrating the growth gate and investigating the absence of
forks remain part of the spectral audit.
[#9](https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/issues/9)

The 40 raw records are the bytewise concatenation of two disjoint seed batches
and retain every per-probe score, phase and prediction. Their SHA-256 is
`68ba9c3fe4babb2948c34db089d0df138ce3ce80b4358ba89bd3bd85005e0148`.
The earlier result file is retained as a historical record of the run with
0.045 and 0.054 Hz classification stimuli.
[V3 raw records](../experiments/results/frequency_shift_r1_v3.jsonl)
[Earlier raw records](../experiments/frequency_shift_results.jsonl)

## Verify and reproduce

From the repository root, validate the committed records against the complete
condition, seed, frequency and phase grid. The verifier recomputes predictions
and aggregate outcomes from the recorded pool scores.

```sh
python -m experiments.frequency_shift_evidence \
    experiments/manifests/frequency_shift_r1_v3.json \
    experiments/results/frequency_shift_r1_v3.jsonl
```

The run used Linux x86-64, Python 3.12.14 and PyTorch 2.15.0+cpu. Use a checkout
with the pinned producer files and a fresh directory for the two batches.

```sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
manifest=experiments/manifests/frequency_shift_r1_v3.json
python -m experiments.frequency_shift_evidence "$manifest"
run_dir=$(mktemp -d)
python experiments/frequency_shift_task.py --seeds 0 1 2 3 4 --output "$run_dir/seeds-0-4.jsonl"
python experiments/frequency_shift_task.py --seeds 5 6 7 8 9 --output "$run_dir/seeds-5-9.jsonl"
python -m experiments.frequency_shift_evidence "$manifest" \
    "$run_dir/seeds-0-4.jsonl" "$run_dir/seeds-5-9.jsonl"
```
