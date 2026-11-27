# Experiment registry

Every result file in `experiments/results/`, with its record count and type. Hashes are of the file contents.

| File | Records | Record type | SHA-256 (12) |
|---|---:|---|---|
| `carrier_ladder_anchors_legacy_fan.jsonl` | 1 | carrier_ladder_diagnostic | `bf47104bc59f` |
| `carrier_ladder_anchors_legacy_fan_inherit.jsonl` | 1 | carrier_ladder_diagnostic | `842b9ce2ee1c` |
| `carrier_ladder_anchors_legacy_fan_v2g.jsonl` | 1 | carrier_ladder_diagnostic | `5728e3ab7fa0` |
| `carrier_ladder_anchors_legacy_fan_v2g_inherit.jsonl` | 1 | carrier_ladder_diagnostic | `8d0daeed9a46` |
| `g_action_2x2.jsonl` | 48 | g_action_feasibility | `4f5c6d406b1c` |
| `g_action_anchor_sweep.jsonl` | 30 | g_action_feasibility | `929ac603e025` |
| `g_action_factorial3.jsonl` | 36 | g_action_feasibility | `0aa202828046` |
| `g_action_feasibility.jsonl` | 10 | g_action_feasibility | `2b3a161a5ac0` |
| `tempo_baselines.jsonl` | 96 | tempo_reference_baseline | `af1587d7a787` |

Notes:
- `frequency_shift_results.jsonl` at the top of `experiments/` is a partial 5-record run from an upload. The complete 10-seed run lives in `results/` when produced by the harness; both paths are accepted.
- `g_action_feasibility.jsonl` (10 records) is broadcast-only. Anchor-routed data is in `g_action_anchor_sweep.jsonl`, `g_action_2x2.jsonl`, and `g_action_factorial3.jsonl`.
- Diagnostics (`carrier_ladder_*`, `tempo_baselines`) are not gates.
