# G-action feasibility experiment: integration guide

## Purpose

`experiments/g_action_feasibility.py` is a standalone diagnostic experiment for the current substrate. It answers two separate questions:

1. **Carrier reachability:** does the existing fork machinery create live CON nodes in all four proposed action pools (54, 57, 60 and 63 Hz) within the configured node and per-tick fork limits?
2. **Readout separability:** when each of those frequencies is probed, does the alpha-weighted RMS readout select the corresponding N/E/S/W pool consistently across two input phases?

The experiment deliberately separates these outcomes. Creating a node at 63 Hz does not, by itself, demonstrate a usable 63 Hz action channel.

This script is a diagnostic addition. It does not modify `symplectic_rf.py`, change the fork gate, implement the proposed dual-conjunct SNR gate, add navigation learning, or implement `benchmark_maze.py`.

## Files and placement

Copy the files into the project with this layout:

```text
NeuromorphicScheduleReasoner-main/
├── experiments/
│   ├── climb_eval.py
│   ├── frequency_shift_task.py
│   └── g_action_feasibility.py       # new
├── docs/
│   ├── maze_benchmark_spec.md
│   └── g_action_feasibility_integration.md  # new
├── symplectic_rf.py
├── test_substrate_fixes.py
└── requirements.txt
```

The script expects the existing project root layout. In particular, it imports:

- `symplectic_rf.py` for `MorphogeneticSubstrate` and `CASTE_CON`;
- `test_substrate_fixes.py` for the repository's shared `CFG` baseline.

Run it from the repository root, not from inside `experiments/`.

## Dependencies

No new dependency is introduced. The project already declares `torch>=2.0` in `requirements.txt`.

The script defaults to one PyTorch CPU thread to reduce overhead from the substrate's small matrix operations. This can be changed with `--torch-threads`.

## Experiment protocol

### Growth phase

Each run creates a fresh substrate with the shared `T.CFG` and the following explicit experiment settings:

- `onset_mode="zgate"`;
- `input_routing` set to the selected `broadcast` or `anchors` condition;
- `snr_mode` set to the selected `input` or `legacy` condition;
- fork strategy and onset-baseline inheritance set by the selected strategy;
- a 45 Hz prelude for 35 developmental ticks;
- a 54 Hz drive after the shift for 110 developmental ticks;
- 100 oscillator integration steps per developmental tick, using the substrate's `dt=1 ms`;
- drive amplitude 0.85 and metabolic reward rebate 0.5, matching the existing frequency-shift experiment.

A developmental tick is 100 ms in this repository. The default growth protocol therefore matches the 35-tick prelude and 110-tick post-shift period used by `climb_eval.py` and `frequency_shift_task.py`.

### Compared SNR modes

The default run compares:

- `input`: the explicit mode used by `experiments/frequency_shift_task.py`;
- `legacy`: the substrate's current default mode, inherited by `experiments/climb_eval.py` because it does not override `snr_mode`.

These are deliberately separate conditions. Do not pool their results or assume that success under one validates the other. `x_analytic` is also accepted as an optional diagnostic mode, but is not included in the default comparison.

### Compared routing modes

- `broadcast`: external input is routed to every CON node, which matches the substrate's default.
- `anchors`: external input is routed only to nodes selected by `sensory_mask`, which is the intended constrained input path for the maze interface.

For the maze action-pool gate, the `anchors` condition is the critical one. A result that passes only under `broadcast` does not establish that the proposed maze interface is feasible.

### Compared growth strategies

| Strategy | Fork offsets | Maximum forks per tick | Inherited onset baseline |
|---|---:|---:|---|
| `no_fork` | +3 Hz | 0 | No |
| `single_plus3` | +3 Hz | 4 | No |
| `single_plus3_inherit` | +3 Hz | 4 | Yes |
| `fan_3_6_9` | +3, +6, +9 Hz | 4 | No |
| `fan_3_6_9_inherit` | +3, +6, +9 Hz | 4 | Yes |

The `--max-forks-per-tick` argument changes the cap for all growth strategies except `no_fork`, which remains zero by definition.

### Four-pool readout phase

After growth, the experiment checks whether there is at least one live CON node in each non-overlapping pool:

| Action | Carrier |
|---|---:|
| N | 54 Hz |
| E | 57 Hz |
| S | 60 Hz |
| W | 63 Hz |

A node belongs to a pool when it is a live CON node (`alpha > 0.1`) and its carrier is within the configured pool half-width of that target. The default half-width is 1.49 Hz, keeping adjacent 3 Hz pools separate.

Each pool is then probed at its target frequency with phases 0 and π/2. Each probe lasts 100 ms; the readout uses RMS state amplitude over the final 50 ms. The decoder computes the alpha-weighted mean RMS for each pool, applies the fixed N/E/S/W tie-break order, and reports `no_action` when the maximum score is below 1e-3.

No `step_metabolism_and_rewrites` call is made during probing. The topology, W/G weights, delays, node carriers and alpha values are therefore frozen during readout, although oscillator state evolves in response to each probe.

## Gate definition

A single run is marked `g_action_pass=true` only when all of the following hold:

1. All four carrier pools contain at least one live CON node at the end of growth.
2. All eight probes (four frequencies × two phases) decode to their matching action.
3. There are no ties and no `no_action` probes.
4. The observed peak live-CON count stays within `max_nodes`.
5. The observed forks created in any one developmental tick stay within the configured `max_forks_per_tick`.

This is intentionally a strict engineering gate. It is not a statistical claim about navigation performance. Multi-seed runs report pass counts and mean balanced accuracy; the script does not calculate confidence intervals.

## Commands

### 1. Smoke test the integration

Use shortened growth durations to check imports, execution, JSONL output and summary generation:

```bash
python experiments/g_action_feasibility.py \
  --routing anchors \
  --snr-modes input \
  --strategies fan_3_6_9_inherit \
  --pre-ticks 3 \
  --post-ticks 8 \
  --output results/g_action_smoke.jsonl
```

This is only a software smoke test. The shortened growth period is not a valid pass/fail result for the full G-action gate.

### 2. Run the focused anchor-only SNR/growth comparison

```bash
python experiments/g_action_feasibility.py \
  --routing anchors \
  --snr-modes input legacy \
  --strategies no_fork single_plus3 single_plus3_inherit fan_3_6_9 fan_3_6_9_inherit \
  --seeds 0 1 2 \
  --output results/g_action_anchor_sweep.jsonl
```

This is the most relevant first scientific run because it holds the maze's intended routing constraint and compares the two SNR gates alongside the fork variants.

### 3. Run the default full routing comparison

```bash
python experiments/g_action_feasibility.py
```

The default matrix is:

- both routing modes;
- both SNR modes (`input`, `legacy`);
- all five growth strategies;
- seed 0.

That is 20 independent substrate runs. The defaults use the full 35 + 110 developmental-tick schedule and eight 100 ms probes per run.

### 4. Repeat across seeds

For a ten-seed run:

```bash
python experiments/g_action_feasibility.py \
  --seeds 0 1 2 3 4 5 6 7 8 9 \
  --output results/g_action_feasibility_10_seeds.jsonl
```

This multiplies the default matrix to 200 substrate runs. Use a smaller `--routing`, `--snr-modes` or `--strategies` selection to focus the experiment when appropriate.

## Output files

The script writes two files:

- **JSONL detail:** one record per seed/routing/SNR/strategy condition. Each successful record includes the exact substrate configuration, probe protocol, `config_hash`, Python/PyTorch versions, SHA-256 hashes of the key source files, per-tick fork activity, first-reach tick for each pool, final carrier inventory, probe scores, confusion matrix, and gate result.
- **Summary JSON:** one aggregate row per routing/SNR/strategy group, including mean balanced accuracy, the number of runs reaching all four pools, and the number passing the strict G-action gate.

By default, the summary path is derived from the JSONL name. For example, `results/g_action_feasibility.jsonl` produces `results/g_action_feasibility.summary.json`. Override it with `--summary`.

Keep the JSONL and summary files with the experiment artefacts. The `config_hash` and source hashes allow a result to be tied to the precise code/configuration that produced it.

## How to read the outcomes

| Observation | Interpretation |
|---|---|
| `input` makes few/no forks while `legacy` forks | Evidence that the SNR-mode difference is materially affecting the fork gate; it does not by itself identify the best long-term SNR rule. |
| Forks occur, but one or more carrier pools remain empty | The current growth process has not reached the complete four-pool carrier set within this budget. |
| All four pools exist, but readout accuracy is low | Carrier reachability is established for that run, but recurrent dynamics or the pool readout do not provide distinct action outputs. |
| `broadcast` passes while `anchors` fails | The result depends on broadcast input and does not validate the intended anchor-routed maze interface. |
| `anchors` + `input` passes repeatedly across seeds | Stronger evidence that the current unmodified substrate supports the proposed frequency action interface under this specific diagnostic protocol. |

A failed run is useful evidence; do not change the thresholds, pool widths, post-shift duration or decoder after seeing held-out results without recording a new protocol version and hash.

## Project integration recommendations

1. Add `experiments/g_action_feasibility.py` and this guide at the paths shown above.
2. Run the smoke test, then the focused anchor-only comparison.
3. Preserve the detailed JSONL and summary as experiment artefacts; include the source revision and hashes in any report.
4. Do **not** add the full experiment to `run_all_tests.py`. It is a relatively expensive diagnostic experiment, not a deterministic unit test. The existing test runner should remain fast and focused on regression tests.
5. Do not mark G-action as met based on carrier counts alone. Require the readout portion of the gate as well.
6. Do not begin frequency-pool maze evaluation solely because the script passes in `broadcast` mode. The `anchors` + `input` condition is the critical validation for the intended maze input route.

## Scope limitations

This experiment does **not** validate:

- the 11-channel, 4 ms time-multiplexed observation encoder;
- goal-scent radius or no-goal-leakage invariants;
- a spatial-centroid decoder (the separate S5 alternative);
- navigation success, policy quality, held-out maze generalization or frozen-evaluation rules;
- the proposed dual-conjunct detuning/SNR gate (S2), because it does not change the substrate source;
- the statistical frequency-shift task gate or its confidence intervals.

It is specifically a controlled test of current carrier growth plus four-pool action readout. Use its findings to decide whether the frequency-based action interface is ready for further maze work, or whether the maze should use the separately specified spatial action decoder for v1.
