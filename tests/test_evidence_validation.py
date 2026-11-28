"""Adversarial tests for manifest, record and summary validation.

Synthetic cases are built from a real stored record (tests/fixtures), so they
exercise realistic structure without the large result files. The final tests
audit the historical artifacts themselves.
"""
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT))

from evidence_validation import (  # noqa: E402
    Report,
    check_rows,
    check_summary,
    read_jsonl,
    recompute_budget_respected,
    recompute_config_hash,
    recompute_gate_pass,
    refuse_existing,
    reconstruct_summary,
    retrospective_manifest,
    validate_against_manifest,
    write_new_text,
)
from testkit import discover, run  # noqa: E402

SEEDS = [0, 1, 2]
SNR = ["input", "legacy"]
STRATEGIES = ["no_fork", "single_plus3", "single_plus3_inherit", "fan_3_6_9", "fan_3_6_9_inherit"]
TEMPLATE = json.loads((ROOT / "tests/fixtures/g_action_template_record.json").read_text())


def finalize(rec):
    """Recompute the derived fields so a record is internally consistent."""
    rec["budget"]["respected"] = recompute_budget_respected(rec)
    rec["g_action_pass"] = recompute_gate_pass(rec)
    rec["config_hash"] = recompute_config_hash(rec)
    return rec


def make_grid():
    records, i = [], 0
    for seed in SEEDS:
        for snr in SNR:
            for strategy in STRATEGIES:
                rec = copy.deepcopy(TEMPLATE)
                rec["seed"], rec["snr_mode"], rec["strategy"] = seed, snr, strategy
                rec["readout"]["balanced_accuracy"] = round(0.25 + 0.05 * (i % 7), 6)
                if i % 4 == 0:  # make some runs pass so pass counts are non-trivial
                    rec["carrier_inventory"]["all_four_pools_reached"] = True
                    rec["readout"].update(all_phases_correct=True, phase_consistent_by_target=True,
                                          tie_count=0, no_action_count=0)
                records.append(finalize(rec))
                i += 1
    return records


def as_rows(records):
    return [(line, rec) for line, rec in enumerate(records, start=1)]


def manifest_for(records):
    return retrospective_manifest(as_rows(records), "synthetic_grid")


def codes_of(report):
    return report.codes()


# ---------------------------------------------------------------- happy path

def test_complete_grid_validates():
    records = make_grid()
    report = Report()
    usable = validate_against_manifest(manifest_for(records), as_rows(records), report)
    assert report.ok, report.render()
    assert len(usable) == len(records) == len(report.accepted)


def test_summary_recomputed_from_raw_matches():
    records = make_grid()
    summary = reconstruct_summary(as_rows(records))
    report = Report()
    check_summary(summary, as_rows(records), report, error_count=0)
    assert report.ok, report.render()


# -------------------------------------------------------- completeness

def test_missing_trial_is_reported_and_pair_flagged():
    records = make_grid()
    manifest = manifest_for(records)
    dropped = records.pop(3)
    report = Report()
    validate_against_manifest(manifest, as_rows(records), report)
    assert "missing_trial" in codes_of(report), report.render()
    assert "incomplete_pair" in codes_of(report), report.render()
    assert not report.ok


def test_incomplete_pair_when_one_arm_absent_for_all_seeds():
    records = [r for r in make_grid() if r["strategy"] != "fan_3_6_9"]
    report = Report()
    manifest = manifest_for(make_grid())  # manifest still declares every arm
    validate_against_manifest(manifest, as_rows(records), report)
    assert "incomplete_pair" in codes_of(report)
    assert "missing_trial" in codes_of(report)


def test_duplicate_trial_quarantines_every_copy():
    records = make_grid()
    records.append(copy.deepcopy(records[0]))
    rows = as_rows(records)
    report = Report()
    usable = check_rows(rows, report)
    assert "duplicate_trial" in codes_of(report), report.render()
    lines = {line for line, _ in usable}
    assert 1 not in lines and len(records) not in lines, "both duplicate copies must be quarantined"


def test_unexpected_condition_is_rejected():
    records = make_grid()
    rogue = copy.deepcopy(records[0])
    rogue["seed"] = 9
    records.append(finalize(rogue))
    report = Report()
    validate_against_manifest(manifest_for(make_grid()), as_rows(records), report)
    assert "unexpected_condition" in codes_of(report), report.render()
    assert len(records) not in report.accepted


# ------------------------------------------------- internal consistency

def test_tampered_configuration_detected_by_hash():
    records = make_grid()
    records[2]["config"]["phasor_dim"] = 2048  # change config, leave hash stale
    report = Report()
    check_rows(as_rows(records), report)
    assert "config_hash_mismatch" in codes_of(report), report.render()


def test_flipped_pass_flag_detected():
    records = make_grid()
    records[1]["g_action_pass"] = not records[1]["g_action_pass"]
    report = Report()
    check_rows(as_rows(records), report)
    assert "pass_flag_mismatch" in codes_of(report), report.render()


def test_budget_flag_disagreeing_with_growth_detected():
    records = make_grid()
    records[0]["growth"]["peak_live_con_nodes"] = records[0]["budget"]["max_nodes"] + 1
    report = Report()
    check_rows(as_rows(records), report)
    assert "budget_mismatch" in codes_of(report), report.render()


def test_out_of_range_measurement_rejected():
    records = make_grid()
    records[4]["readout"]["balanced_accuracy"] = 1.5
    report = Report()
    check_rows(as_rows(records), report)
    assert "invalid_measurement" in codes_of(report), report.render()


def test_non_finite_values_rejected_when_read():
    rec = make_grid()[0]
    rec["readout"]["balanced_accuracy"] = float("nan")
    text = json.dumps(rec)  # serialises NaN as the literal token NaN
    assert "NaN" in text
    tmp = Path(tempfile.mkdtemp()) / "nan.jsonl"
    tmp.write_text(text + "\n", encoding="utf-8")
    report = Report()
    rows = read_jsonl(tmp, report)
    assert "non_finite" in codes_of(report), report.render()
    assert rows == []


def test_overflowing_number_rejected_when_checked():
    rec = make_grid()[0]
    # Outside the measurement range check, so only the finiteness scan can catch it.
    rec["carrier_inventory"]["live_con_nodes"] = 1e999  # parses to inf
    report = Report()
    check_rows([(1, rec)], report)
    assert "non_finite" in codes_of(report), report.render()
    assert not report.ok


def test_malformed_line_reported_and_others_kept():
    good = json.dumps(make_grid()[0])
    tmp = Path(tempfile.mkdtemp()) / "mixed.jsonl"
    tmp.write_text(good + "\n{not json\n" + good + "\n", encoding="utf-8")
    report = Report()
    rows = read_jsonl(tmp, report)
    assert [line for line, _ in rows] == [1, 3], "valid lines keep their line numbers"
    assert any(i.code == "malformed_json" and i.line == 2 for i in report.issues), report.render()


def test_failed_trial_is_identifiable_not_silent():
    records = make_grid()
    failure = {"schema_version": 1, "record_type": "g_action_feasibility_error", "seed": 1,
               "routing": "anchors", "snr_mode": "input", "strategy": "fan_3_6_9",
               "error_type": "RuntimeError", "error": "boom"}
    rows = as_rows(records) + [(len(records) + 1, failure)]
    report = Report()
    check_rows(rows, report)
    assert "failed_trial" in codes_of(report), report.render()
    summary = reconstruct_summary(as_rows(records))
    check_summary(summary, as_rows(records), report, error_count=1)  # summary covers G-action records only
    assert not any(i.code == "summary_mismatch" for i in report.issues), report.render()


# --------------------------------------------------- provenance

def test_mixed_source_fingerprints_refused():
    records = make_grid()
    records[5]["source_hashes"]["symplectic_rf.py"] = "0" * 64
    finalize(records[5])
    report = Report()
    usable = check_rows(as_rows(records), report)
    assert "mixed_source_fingerprints" in codes_of(report), report.render()
    assert usable == [], "incompatible sources must not be combined"


def test_manifest_source_mismatch_quarantines_records():
    records = make_grid()
    manifest = manifest_for(records)
    manifest["expected_source_hashes"] = {k: "f" * 64 for k in manifest["expected_source_hashes"]}
    report = Report()
    usable = validate_against_manifest(manifest, as_rows(records), report)
    assert "source_mismatch" in codes_of(report), report.render()
    assert usable == []


def test_manifest_with_wrong_provenance_rejected():
    manifest = manifest_for(make_grid())
    manifest["provenance"] = "probably_planned"
    report = Report()
    validate_against_manifest(manifest, as_rows(make_grid()), report)
    assert "manifest_incomplete" in codes_of(report), report.render()


def test_fixed_configuration_drift_detected():
    records = make_grid()
    manifest = manifest_for(records)
    records[7]["config"]["max_nodes"] = 512
    finalize(records[7])
    report = Report()
    validate_against_manifest(manifest, as_rows(records), report)
    assert "config_mismatch" in codes_of(report), report.render()


# --------------------------------------------------------- summaries

def test_plausible_but_wrong_mean_accuracy_detected():
    records = make_grid()
    summary = reconstruct_summary(as_rows(records))
    summary["groups"][0]["mean_balanced_accuracy"] += 0.01
    report = Report()
    check_summary(summary, as_rows(records), report)
    assert "summary_mismatch" in codes_of(report), report.render()


def test_inflated_pass_count_detected():
    records = make_grid()
    summary = reconstruct_summary(as_rows(records))
    summary["groups"][1]["g_action_pass_runs"] += 1
    summary["pass_count"] += 1
    report = Report()
    check_summary(summary, as_rows(records), report)
    mismatches = [i for i in report.issues if i.code == "summary_mismatch"]
    assert len(mismatches) >= 2, report.render()


def test_summary_missing_a_group_detected():
    records = make_grid()
    summary = reconstruct_summary(as_rows(records))
    summary["groups"].pop()
    report = Report()
    check_summary(summary, as_rows(records), report)
    assert "summary_group_missing" in codes_of(report), report.render()


def test_summary_with_unsupported_group_detected():
    records = make_grid()
    summary = reconstruct_summary(as_rows(records))
    ghost = dict(summary["groups"][0], strategy="invented_strategy")
    summary["groups"].append(ghost)
    report = Report()
    check_summary(summary, as_rows(records), report)
    assert "summary_group_unsupported" in codes_of(report), report.render()


# ---------------------------------------------- manifests and retrospection

def test_retrospective_manifest_refuses_incomplete_grid():
    records = make_grid()[:-1]
    try:
        retrospective_manifest(as_rows(records), "partial")
    except ValueError as exc:
        assert "not a complete grid" in str(exc)
    else:
        raise AssertionError("an incomplete grid must not be declared")


def test_refuse_existing_and_exclusive_write_preserve_original():
    folder = Path(tempfile.mkdtemp())
    artifact = folder / "result.json"
    artifact.write_text("original", encoding="utf-8")
    try:
        refuse_existing(artifact)
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing artifact must be refused")
    try:
        write_new_text(artifact, "replacement")
    except FileExistsError:
        pass
    else:
        raise AssertionError("exclusive write must not replace a file")
    assert artifact.read_text(encoding="utf-8") == "original"


# ------------------------------------------------------- schema versions

def schema_two_record(**protocol_overrides):
    rec = copy.deepcopy(make_grid()[0])
    rec["schema_version"] = 2
    rec["protocol"].update({"probe_protocol": "v1", "trial_state": "independent_probe_v2"})
    rec["protocol"].update(protocol_overrides)
    return finalize(rec)


def test_schema_two_record_accepted_when_its_fields_are_present():
    report = Report()
    usable = check_rows([(1, schema_two_record())], report)
    assert report.ok and len(usable) == 1, report.render()


def test_schema_two_record_without_probe_protocol_rejected():
    rec = schema_two_record()
    del rec["protocol"]["probe_protocol"]
    finalize(rec)
    report = Report()
    check_rows([(1, rec)], report)
    assert "missing_field" in codes_of(report), report.render()


def test_unknown_schema_version_rejected():
    rec = make_grid()[0]
    rec["schema_version"] = 3
    finalize(rec)
    report = Report()
    check_rows([(1, rec)], report)
    assert "schema_version_mismatch" in codes_of(report), report.render()


def test_retrospective_manifest_refuses_mixed_schema_versions():
    records = make_grid()
    records[0] = schema_two_record()
    try:
        retrospective_manifest(as_rows(records), "mixed")
    except ValueError as exc:
        assert "mix schema versions" in str(exc)
    else:
        raise AssertionError("mixed schema versions must not be declared as one experiment")


# ------------------------------------------------- historical audit

def test_historical_artifacts_are_unchanged():
    expected = json.loads((ROOT / "tests/fixtures/historical_artifact_hashes.json").read_text())
    for rel, digest in expected.items():
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert actual == digest, f"historical artifact modified: {rel}"


def test_historical_g_action_records_are_internally_consistent():
    """Every stored G-action record recomputes its hash and pass flag from its own fields."""
    total = 0
    for name in ("g_action_2x2", "g_action_factorial3", "g_action_anchor_sweep", "g_action_feasibility"):
        report = Report()
        rows = read_jsonl(ROOT / f"experiments/results/{name}.jsonl", report)
        check_rows(rows, report)
        assert not [i for i in report.errors if i.code != "failed_trial"], f"{name}: {report.render()}"
        total += len(rows)
    assert total == 124


def test_historical_anchor_sweep_validates_against_its_declared_grid():
    rows_report = Report()
    rows = read_jsonl(ROOT / "experiments/results/g_action_anchor_sweep.jsonl", rows_report)
    manifest = json.loads((ROOT / "experiments/manifests/g_action_anchor_sweep.retrospective.v1.json").read_text())
    report = Report()
    validate_against_manifest(manifest, rows, report)
    assert report.ok, report.render()
    summary = json.loads((ROOT / "experiments/results/g_action_anchor_sweep.summary.json").read_text())
    check_summary(summary, rows, report, error_count=0)
    assert report.ok, report.render()


def test_historical_feasibility_run_has_no_summary_on_record():
    """The 10-record broadcast run has no summary file; the audit must say so, not invent one."""
    report = Report()
    rows = read_jsonl(ROOT / "experiments/results/g_action_feasibility.jsonl", report)
    manifest = json.loads((ROOT / "experiments/manifests/g_action_feasibility.retrospective.v1.json").read_text())
    validate_against_manifest(manifest, rows, report)
    assert not (ROOT / "experiments/results/g_action_feasibility.summary.json").exists()
    assert report.ok, report.render()


if __name__ == "__main__":
    raise SystemExit(run(discover(globals())))
