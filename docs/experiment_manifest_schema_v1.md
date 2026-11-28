# Experiment manifest and evidence validation, schema v1

Schema identifier: `nsr.experiment_manifest/1`. Implemented in
`experiments/evidence_validation.py`; command-line checker in
`experiments/validate_evidence.py`.

A manifest declares the trial population an experiment is meant to produce,
before or independently of its results. Validation then checks the recorded
results against that declaration. The validator never runs a substrate and
never edits a result file.

## Manifest fields

| Field | Required | Meaning |
| --- | --- | --- |
| `schema` | yes | Must be `nsr.experiment_manifest/1`. |
| `experiment_id` | yes | Human-readable identifier, unique within the repository. |
| `record_type` | yes | Record type the experiment writes, e.g. `g_action_feasibility`. |
| `schema_version` | yes | Version of the record schema the manifest expects. |
| `provenance` | yes | `prospective` (declared before running) or `retrospective` (declared from existing records). |
| `dimensions` | yes | Lists of values that define the trial population: `seed`, `routing`, `snr_mode`, `strategy` (required), and optionally `probe_protocol`, `fork_wiring`. |
| `paired_on` | yes | Dimensions that define a paired comparison. Every arm (`strategy`) must be present in each group. |
| `expected_source_hashes` | no | SHA-256 fingerprints of the source files the experiment must have been run with. |
| `expected_config_fixed` | no | Configuration keys that must hold one value across the whole experiment. Keys that define a condition belong in `dimensions`. |
| `provenance_note` | no | Free text describing how the manifest was produced. |

The trial population is the Cartesian product of `dimensions`. Its size must
equal the number of distinct conditions observed in the records.

## Provenance

A `retrospective` manifest documents what a set of records contains and
checks that they form a complete grid. It cannot show that the run was planned
in advance, because its fingerprints and fixed configuration are copied from
the records themselves. Treat retrospective manifests as completeness and
consistency evidence only.

`expected_source_hashes` and `expected_config_fixed` in a prospective manifest
must be written before the run. A prospective manifest without them cannot
detect a change in code or configuration between runs.

## Validation rules

Errors mark a record or summary as unusable as evidence. Warnings are usable
only with the stated caveat. Failed or invalid rows are reported with their
line numbers and quarantined, never silently dropped.

| Code | Severity | Condition |
| --- | --- | --- |
| `malformed_json` | error | A line is not a JSON object. |
| `non_finite` | error | A value is NaN, infinite, or overflows to infinity. |
| `missing_field` | error | A required record field is absent. |
| `unexpected_record_type` | error | The record type is not the one the experiment writes. |
| `schema_version_mismatch` | error | The record's schema version differs from the expected one. |
| `failed_trial` | error | The run wrote a failure row for this condition. |
| `config_hash_mismatch` | error | The stored `config_hash` does not match the stored fields. |
| `budget_mismatch` | error | `budget.respected` disagrees with the growth counts. |
| `pass_flag_mismatch` | error | `g_action_pass` disagrees with the stored inventory, readout and budget. |
| `invalid_measurement` | error | A balanced accuracy is outside [0, 1]. |
| `duplicate_trial` | error | Two records share a condition; every copy is quarantined. |
| `unexpected_condition` | error | A record's condition is not in the declared population. |
| `missing_trial` | error | A declared condition has no record. |
| `incomplete_pair` | error | A paired group lacks one or more arms. |
| `mixed_source_fingerprints` | error | Records in one collection were produced from different source sets; none are used. |
| `mixed_software` | error | Records were produced in different software environments; none are used. |
| `source_mismatch` | error | A record's source fingerprints differ from `expected_source_hashes`. |
| `config_mismatch` | error | A record's fixed configuration differs from `expected_config_fixed`. |
| `manifest_incomplete` | error | A manifest field is missing or invalid. |
| `manifest_schema` | error | The manifest's `schema` is not `nsr.experiment_manifest/1`. |
| `summary_missing` | error | A summary was expected but no file exists. |
| `summary_mismatch` | error | A summary value disagrees with the values recomputed from raw records. |
| `summary_group_missing` | error | The records contain a group the summary omits. |
| `summary_group_unsupported` | error | The summary contains a group the records do not support. |
| `summary_unverifiable` | error | The records lack fields needed to recompute the summary. |
| `source_drift` | warning | The working tree's source files differ from those recorded in the results. |
| `summary_field_missing` | warning | The summary omits a field the current builder writes, e.g. `error_count`. |

## Summary verification

Summaries are never trusted. `check_summary` recomputes run counts, pass
counts, per-group means, pool-reach counts and group membership from the raw
records, using the same grouping as the summary builder. Summaries written by
older builders are compared only on the fields they contain, and omissions are
reported as warnings.

## Overwrite protection

Output files are never replaced. `refuse_existing` is called before a run
starts, so a refused run fails before any computation. `write_new_text` creates
files exclusively. Historical artifacts are additionally fingerprinted in
`tests/fixtures/historical_artifact_hashes.json`, and a test fails if any of
them changes.

## Usage

    python experiments/validate_evidence.py RECORDS.jsonl \
        --manifest experiments/manifests/MANIFEST.json \
        --summary experiments/results/SUMMARY.json

    python experiments/make_retrospective_manifest.py RECORDS.jsonl OUT.json --id EXPERIMENT_ID

The first command exits with status 1 when any error is found. The second
refuses to declare a manifest for a record set that is not a complete grid.

## What validation does not establish

Validation checks completeness, internal consistency and agreement with
declared fingerprints. It does not establish that the substrate computes what
the experiment claims, that a measurement is physically meaningful, or that a
result would reproduce on a different machine or at a different source
revision. Source drift warnings state that limitation directly.
