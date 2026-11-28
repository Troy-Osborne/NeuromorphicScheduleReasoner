"""Tests for the extended test apparatus.

Covers the golden gate's classification rules (a same-environment change must
fail; an environment change must not), run sidecars, the cross-file environment
check, and integrity of the golden fixture. Fast: no substrate is executed.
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

from evidence_validation import Report, check_environment_consistency  # noqa: E402
from golden_gate import (  # noqa: E402
    ENV_DIVERGENT, REGRESSION, REPRODUCED, classify, condition, environment_of, gate, load_golden,
)
from run_environment import read_run_sidecar, sidecar_path, write_run_sidecar  # noqa: E402
from testkit import discover, run  # noqa: E402

GOLDEN_SHA256 = "4760b11fed8ced3153801824068dabdf77fbeb00f97764db4442c1869e3ba6f3"
SAME_ENV = ("3.12.3", "2.15.0+cu132")
OTHER_ENV = ("3.12.4", "2.15.0+cpu")


def golden_pair():
    golden = load_golden()
    anchor = next(r for r in golden if r["routing"] == "anchors" and r["snr_mode"] == "input")
    return golden, anchor


def perturbed(record):
    """A copy with one measured value changed, as a behavioural regression would produce."""
    changed = copy.deepcopy(record)
    changed["readout"]["balanced_accuracy"] = round(changed["readout"]["balanced_accuracy"] + 0.125, 6)
    return changed


# ------------------------------------------------ gate classification

def test_golden_fixture_is_pinned():
    actual = hashlib.sha256((ROOT / "tests/golden/g_action_golden.jsonl").read_bytes()).hexdigest()
    assert actual == GOLDEN_SHA256, "golden fixture changed; regenerate deliberately, never edit in place"


def test_identical_rerun_is_reproduced():
    _, anchor = golden_pair()
    assert classify(anchor, copy.deepcopy(anchor), SAME_ENV) == REPRODUCED


def test_same_environment_difference_is_a_regression():
    _, anchor = golden_pair()
    assert environment_of(anchor) == SAME_ENV, "fixture assumption: anchor record came from this environment"
    assert classify(anchor, perturbed(anchor), SAME_ENV) == REGRESSION


def test_environment_difference_is_not_a_regression():
    golden = load_golden()
    broadcast = next(r for r in golden if r["routing"] == "broadcast")
    assert environment_of(broadcast) == OTHER_ENV
    assert classify(broadcast, perturbed(broadcast), SAME_ENV) == ENV_DIVERGENT


def test_regression_fails_the_gate_but_divergence_does_not():
    golden, anchor = golden_pair()
    broadcast = next(r for r in golden if r["routing"] == "broadcast")
    reruns_ok = {condition(r): copy.deepcopy(r) for r in golden}
    _, passed = gate(golden, reruns_ok, SAME_ENV)
    assert passed
    reruns_div = dict(reruns_ok)
    reruns_div[condition(broadcast)] = perturbed(broadcast)
    rows, passed = gate(golden, reruns_div, SAME_ENV)
    assert passed, "environment-sensitive difference must not fail the gate"
    assert any(verdict == ENV_DIVERGENT for _, verdict, _ in rows)
    reruns_bad = dict(reruns_ok)
    reruns_bad[condition(anchor)] = perturbed(anchor)
    rows, passed = gate(golden, reruns_bad, SAME_ENV)
    assert not passed, "same-environment regression must fail the gate"
    assert any(verdict == REGRESSION for _, verdict, _ in rows)


def test_missing_rerun_fails_the_gate():
    golden, _ = golden_pair()
    rows, passed = gate(golden, {}, SAME_ENV)
    assert not passed
    assert all(verdict == "missing_rerun" for _, verdict, _ in rows)


# ------------------------------------------------------- run sidecars

def test_sidecar_records_environment_arguments_and_sources():
    folder = Path(tempfile.mkdtemp())
    output = folder / "run.jsonl"
    write_run_sidecar(output, ["g_action_feasibility.py", "--seeds", "0"], {"symplectic_rf.py": "ab" * 32},
                      extra={"purpose": "test"})
    payload = read_run_sidecar(output)
    assert payload["schema"] == "nsr.run_sidecar/1"
    assert payload["argv"] == ["g_action_feasibility.py", "--seeds", "0"]
    assert payload["source_hashes"] == {"symplectic_rf.py": "ab" * 32}
    assert {"python_version", "torch_version", "torch_threads"} <= set(payload["environment"])
    assert payload["extra"] == {"purpose": "test"}


def test_sidecar_is_never_overwritten():
    folder = Path(tempfile.mkdtemp())
    output = folder / "run.jsonl"
    write_run_sidecar(output, ["first"], {})
    before = sidecar_path(output).read_bytes()
    try:
        write_run_sidecar(output, ["second"], {})
    except FileExistsError:
        pass
    else:
        raise AssertionError("second sidecar must be refused")
    assert sidecar_path(output).read_bytes() == before


# ------------------------------------------- cross-file environment check

def record_in(environment, source="a" * 64):
    return {"source_hashes": {"symplectic_rf.py": source},
            "software": environment}


def test_same_source_in_two_environments_is_flagged():
    collections = {
        "run_a": [(1, record_in({"python_version": "3.12.3", "torch_version": "2.15.0+cu132"}))],
        "run_b": [(1, record_in({"python_version": "3.12.4", "torch_version": "2.15.0+cpu"}))],
    }
    report = Report()
    check_environment_consistency(collections, report)
    assert "environment_divergence" in report.codes(), report.render()
    assert all(i.severity == "warning" for i in report.issues)


def test_same_source_same_environment_is_not_flagged():
    env = {"python_version": "3.12.3", "torch_version": "2.15.0+cu132"}
    collections = {"run_a": [(1, record_in(env))], "run_b": [(1, record_in(env))]}
    report = Report()
    check_environment_consistency(collections, report)
    assert report.issues == [], report.render()


def test_different_sources_are_not_compared():
    collections = {
        "run_a": [(1, record_in({"python_version": "3.12.3", "torch_version": "x"}, source="a" * 64))],
        "run_b": [(1, record_in({"python_version": "3.12.4", "torch_version": "y"}, source="b" * 64))],
    }
    report = Report()
    check_environment_consistency(collections, report)
    assert report.issues == [], report.render()


def test_historical_environment_divergence_is_reported():
    """The known anchor-versus-broadcast divergence must stay visible until it is resolved."""
    from evidence_validation import read_jsonl
    collections = {}
    for name in ("g_action_anchor_sweep", "g_action_feasibility"):
        report = Report()
        collections[name] = read_jsonl(ROOT / f"experiments/results/{name}.jsonl", report)
    report = Report()
    check_environment_consistency(collections, report)
    assert "environment_divergence" in report.codes(), report.render()


if __name__ == "__main__":
    raise SystemExit(run(discover(globals())))
