"""Tests for Functional Discovery V0 hardening (issue #20).

The physical substrate is replaced by a fast deterministic stand-in for
`execute`, so the runner's real artifact path is exercised in milliseconds.
A slow end-to-end run is kept for the golden tier, not this suite.

Each test states the defect it guards against. Several fail on the code as it
was uploaded; that is intended.
"""
import importlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT))

import functional_discovery_v0 as FD  # noqa: E402
from testkit import discover, run  # noqa: E402

CANDIDATE = "c01"
WEIGHTS = FD.CANDIDATES[CANDIDATE]


def fake_execute(flip=None, seed_dependent_input=None):
    """Deterministic stand-in for FD.execute.

    `flip`: a trial key whose second evaluation differs (a planted nondeterminism).
    `seed_dependent_input`: an input whose output depends on the seed (planted instability).
    """
    calls = Counter()

    def execute(weights, seed, arm, a, b, amplitude):
        key = (seed, arm, a, b, amplitude)
        calls[key] += 1
        if arm == "live":
            on = bool(a and b)
        else:
            on = bool(a or b) if arm != "disconnect" else False
        if seed_dependent_input is not None and (a, b) == seed_dependent_input and arm == "live":
            on = (seed == 0)
        rate = 0.05 if on else 0.0
        if flip is not None and key == flip and calls[key] > 1:
            rate += 0.01
        return dict(a=a, b=b, seed=seed, arm=arm, amplitude=amplitude,
                    spike_counts=[0, 0, 0], output_rate=rate, output_x_rms=0.0,
                    y=int(rate >= FD.THRESHOLD))

    return execute


def run_main(seeds, amplitudes, execute):
    """Run the real runner's main() with a stand-in execute; return the artifact."""
    folder = Path(tempfile.mkdtemp())
    output = folder / "fd.json"
    original_execute = FD.execute
    original_argv = sys.argv
    FD.execute = execute
    sys.argv = ["functional_discovery_v0.py", "--output", str(output),
                "--seeds", *map(str, seeds), "--amplitudes", *map(str, amplitudes),
                "--candidates", CANDIDATE]
    try:
        FD.main()
    finally:
        FD.execute = original_execute
        sys.argv = original_argv
    return json.loads(output.read_text(encoding="utf-8")), output


def candidate(artifact):
    return artifact["candidates"][0]


# ------------------------------------------------------ replay coverage

def test_replay_covers_every_input_and_arm():
    """Defect: only one live trial is replayed (live, input 00, first seed and amplitude)."""
    artifact, _ = run_main([0], [0.85], fake_execute())
    checks = candidate(artifact).get("replay_checks")
    assert checks is not None, "artifact has no replay_checks; only a single replay is recorded"
    cells = {(c["arm"], c["a"], c["b"]) for c in checks}
    expected = {(arm, a, b) for arm in FD.ARMS for a, b in FD.INPUTS}
    assert cells == expected, f"replay missing {sorted(expected - cells)}"
    assert all(c["identical"] for c in checks)


def test_replay_detects_nondeterminism_in_any_cell():
    """Defect: a nondeterministic cell other than live-00 goes undetected."""
    flip = (0, "remove_a", 1, 0, 0.85)
    artifact, _ = run_main([0], [0.85], fake_execute(flip=flip))
    assert candidate(artifact)["replay_identical"] is False, \
        "a planted nondeterminism in remove_a/10 was not detected"


# ------------------------------------------------- uncertainty retention

def test_unstable_input_is_reported_explicitly_not_omitted():
    """Defect: an input whose observations disagree vanishes from the summary."""
    artifact, _ = run_main([0, 1], [0.85], fake_execute(seed_dependent_input=(1, 1)))
    status = candidate(artifact).get("input_status", {}).get("live", {})
    assert status.get("11") == "unstable", f"input 11 should be unstable, got {status.get('11')!r}"
    assert {"a": 1, "b": 1} in candidate(artifact).get("unstable_rows", [])


def test_stable_rows_remain_available_for_the_prolog_consumer():
    """Compatibility: functional_discovery.pl reads stable_rows and the schema string."""
    artifact, _ = run_main([0, 1], [0.85], fake_execute())
    assert artifact["schema"] == "functional_discovery_v0"
    rows = candidate(artifact)["stable_rows"]
    assert {(r["a"], r["b"]) for r in rows} == set(FD.INPUTS)


# ----------------------------------------------------- incomplete evidence

def test_partial_coverage_is_not_reported_as_stable():
    """Defect: an input with fewer trials than declared is treated as stable."""
    artifact, _ = run_main([0, 1], [0.85], fake_execute())
    cand = candidate(artifact)
    # Simulate a tampered or truncated artifact: drop one seed's live trial for input 10.
    cand["trials"] = [t for t in cand["trials"]
                      if not (t["arm"] == "live" and (t["a"], t["b"]) == (1, 0) and t["seed"] == 1)]
    # The mechanism itself: a cell with fewer trials than declared is incomplete, never stable.
    records = cand["trials"]
    status = FD.input_status(records, "live", FD.expected_n([0, 1], [0.85]))
    assert status["10"] == "incomplete", f"truncated input 10 reported as {status['10']!r}"
    recomputed = FD.summarize(cand["id"], cand["weights"], records, [0, 1], [0.85])
    assert {"a": 1, "b": 0} not in recomputed["stable_rows"]
    # And the artifact is rejected as a whole, not just the one cell.
    problems = FD.verify_artifact({**artifact, "candidates": [cand]})
    assert any("10" in p and "live" in p for p in problems), problems


def test_summary_tampering_is_detected_by_recomputation():
    """Defect: summaries are trusted; a plausible but false stable row is not caught."""
    artifact, _ = run_main([0, 1], [0.85], fake_execute(seed_dependent_input=(1, 1)))
    cand = candidate(artifact)
    cand["stable_rows"].append({"a": 1, "b": 1, "y": 1})  # claim stability that does not exist
    verify = getattr(FD, "verify_artifact", None)
    assert verify is not None, "no verifier exists"
    assert verify(artifact), "a false stable row must be reported"


# ----------------------------------------------------- attribution

def test_run_writes_a_sidecar_before_results():
    """Defect: the runner writes no run sidecar, so its environment cannot be attributed."""
    _, output = run_main([0], [0.85], fake_execute())
    sidecar = output.with_name(output.name + ".run.json")
    assert sidecar.exists(), "no run sidecar written"
    payload = json.loads(sidecar.read_text(encoding="utf-8"))
    assert payload["schema"] == "nsr.run_sidecar/1"


def test_existing_output_is_never_overwritten():
    """Regression guard: already true; must stay true."""
    folder = Path(tempfile.mkdtemp())
    output = folder / "fd.json"
    output.write_text("historical", encoding="utf-8")
    original_argv = sys.argv
    sys.argv = ["functional_discovery_v0.py", "--output", str(output), "--seeds", "0",
                "--amplitudes", "0.85", "--candidates", CANDIDATE]
    try:
        try:
            FD.main()
        except (FileExistsError, SystemExit):
            pass
        else:
            raise AssertionError("existing output must be refused")
    finally:
        sys.argv = original_argv
    assert output.read_text(encoding="utf-8") == "historical"


if __name__ == "__main__":
    raise SystemExit(run(discover(globals())))
