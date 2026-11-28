# Reproduction check of stored G-action records, 27 November 2026

## Question

Do the stored G-action records (`experiments/results/g_action_*.jsonl`) reproduce
when the same conditions are re-executed with the current code?

## Method

Each condition was re-executed with `experiments/g_action_feasibility.py`
(current writer, schema version 2) and compared with its stored counterpart by
`experiments/compare_rerun.py`. Conditions are matched on
(seed, routing, snr_mode, strategy).

Measured fields are compared exactly: `readout`, `carrier_inventory`, `growth`,
`budget` and `g_action_pass`. Metadata is compared separately: code
fingerprints, software versions, schema version, config hash and protocol
additions. A metadata difference is therefore never counted as a measurement
difference.

Commands (run from `experiments/`):

    python3 g_action_feasibility.py --output /tmp/repro/anchor_rerun.jsonl \
        --seeds 0 1 2 --routing anchors --snr-modes input legacy \
        --strategies no_fork single_plus3 single_plus3_inherit fan_3_6_9 fan_3_6_9_inherit
    python3 g_action_feasibility.py --output /tmp/repro/feasibility_rerun.jsonl \
        --seeds 0 --routing broadcast --snr-modes input legacy \
        --strategies no_fork single_plus3 single_plus3_inherit fan_3_6_9 fan_3_6_9_inherit

Reruns are stored in `experiments/results/reproductions_2026-11-27/`.

## Results

| Stored set | Conditions | Identical in every measured field | Notes |
| --- | --- | --- | --- |
| `g_action_anchor_sweep.jsonl` | 30 | 30 | Largest numeric difference 0.0. |
| `g_action_feasibility.jsonl` (broadcast) | 10 | 7 | Three differ, all in legacy SNR mode (see below). |

Metadata differs in every condition for both sets. The stored records predate
the `probe_protocol` and `trial_state` fields, so the config hash and
`schema_version` differ too. None of these metadata differences affect the
measurements.

### The three differing conditions

All three are legacy-SNR, broadcast-routing runs with forking strategies:
`single_plus3_inherit`, `fan_3_6_9` and `fan_3_6_9_inherit` (seed 0). The
differences appear in per-pool RMS values (absolute differences from about
10⁻³ to 1.3 × 10⁻¹), in some probe predictions, and in some confusion-matrix entries. The
largest difference in a count is 6.

The five SNR-`input` conditions and the two non-forking legacy conditions
(`no_fork`, `single_plus3`) match exactly.

## What was ruled out

- **Run-to-run nondeterminism.** Re-running the three differing conditions gave
  identical measurements on both repeats.
- **Thread count.** `fan_3_6_9` in legacy mode gave identical measurements with
  one and four torch threads, so floating-point reduction order does not explain
  the difference.

## What was not ruled out

**Environment.** The anchor sweep and the broadcast feasibility file record the
same source fingerprints (`g_action_feasibility.py` = `85af1887…`,
`symplectic_rf.py` = `3ccaa29b…`), but different software environments:

| Stored set | Python | torch |
| --- | --- | --- |
| anchor sweep | 3.12.3 | 2.15.0+cu132 |
| broadcast feasibility | 3.12.4 | 2.15.0+cpu |
| this rerun | 3.12.3 | 2.15.0+cu132 |

The anchor sweep was produced in the same environment as this rerun and
reproduces exactly. The broadcast feasibility file was produced in a different
environment and reproduces only in the non-forking and SNR-`input` conditions.
That pattern is consistent with an environment effect in the forking regime,
but it is an inference from recorded metadata. I could not test it, because no
CPU-only torch build is available in this environment, and the cause could also
be something the recorded fingerprints do not capture.

## Consequences

- The anchor-sweep results are reproduced in the current environment, at the
  recorded source revision.
- Legacy-SNR forking results from the broadcast feasibility file should be
  treated as environment-dependent until they are reproduced in the recorded
  environment or in a second independent one.
- The validator checks software consistency within one file, but not across
  files that share source fingerprints. That comparison is what would have
  flagged this difference, and it should be added.
- Manifests should record software environment as a declared field, so a
  prospective manifest can require it.

## Not changed

No historical artifact was modified. The reruns are new files in a new
directory, and the original result files and summaries are unchanged.
