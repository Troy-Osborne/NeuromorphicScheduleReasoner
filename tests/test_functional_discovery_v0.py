"""Tests for Functional Discovery V0 hardening (issue #20).

The physical substrate is replaced by a fast deterministic stand-in for
`execute`, so the runner's real artifact path is exercised in milliseconds.
A slow end-to-end run is kept for the golden tier, not this suite.

Each test states the defect it guards against. Several fail on the code as it
was uploaded; that is intended.
"""
import copy
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT))

import functional_discovery_v0 as FD  # noqa: E402
from functional_discovery_evidence import validated_observations  # noqa: E402
from research.shadow_state import fingerprint, rng_state  # noqa: E402
from testkit import discover, run  # noqa: E402

CANDIDATE = "c01"
WEIGHTS = FD.CANDIDATES[CANDIDATE]


def fake_execute(flip=None, seed_dependent_input=None):
    """Deterministic stand-in for FD.execute.

    `flip`: a trial key whose second evaluation differs (a planted nondeterminism).
    `seed_dependent_input`: an input whose output depends on the seed (planted instability).
    """
    calls = Counter()

    def execute(snapshot, seed, arm, a, b, amplitude):
        key = (seed, arm, a, b, amplitude)
        calls[key] += 1
        if arm == "live":
            on = bool(a and b)
        else:
            on = bool(a or b) if arm != "disconnect" else False
        if seed_dependent_input is not None and (a, b) == seed_dependent_input and arm == "live":
            on = (seed == 0)
        count = 20 if on else 0
        if flip is not None and key == flip and calls[key] > 1:
            count += 4
        rate = count / FD.MEASURE
        initial = snapshot.state_sha256
        rng = snapshot.rng_sha256
        ports = FD.REMOVED_PORTS[arm]
        state = fingerprint((initial, ports)) if any(WEIGHTS[port] != 0 for port in ports) else initial
        receipt = dict(initial_state=initial, intervention_state=state, final_state=state,
                       initial_rng=rng, intervention_rng=rng, final_rng=rng)
        return dict(a=a, b=b, seed=seed, arm=arm, amplitude=amplitude,
                    spike_counts=[0, 0, count], output_rate=rate, output_x_rms=0.0,
                    y=int(rate >= FD.THRESHOLD), state=receipt)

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
    """The Prolog consumer receives rows recomputed from the raw observations."""
    artifact, _ = run_main([0, 1], [0.85], fake_execute())
    cand = candidate(artifact)
    cand["trials"].reverse()
    observation, = validated_observations(artifact)
    assert observation["stable_rows"] == candidate(artifact)["stable_rows"]
    assert observation["intervention_changes"] == cand["intervention_changes"]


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


def test_rejects_invalid_raw_outcomes_and_replays():
    artifact, _ = run_main([0], [0.85], fake_execute())
    mutations = (
        ("trials", lambda rows: rows.append(rows[0]), "duplicate trial"),
        ("trials", lambda rows: rows[0].update(seed=9), "unexpected trial"),
        ("trials", lambda rows: rows[0].update(y=1), "disagrees with spike counts"),
        ("replay_checks", lambda rows: rows.__setitem__(0, rows[1]), "duplicate trial"),
        ("stable_rows_by_arm", lambda rows: rows.update(live=[]), "disagrees with the trials"),
    )
    for field, mutate, message in mutations:
        changed = copy.deepcopy(artifact)
        mutate(candidate(changed)[field])
        assert any(message in problem for problem in FD.verify_artifact(changed))


def test_replay_failure_remains_diagnostic_and_is_refused_for_import():
    flip = (0, "remove_a", 1, 0, 0.85)
    artifact, _ = run_main([0], [0.85], fake_execute(flip=flip))
    assert FD.verify_artifact(artifact) == []
    try:
        validated_observations(artifact)
    except ValueError as exc:
        assert "deterministic replay failed" in str(exc)
    else:
        raise AssertionError("a failed replay cannot contribute symbolic observations")


def test_receipts_and_raw_replays_are_verified():
    artifact, _ = run_main([0], [0.85], fake_execute())
    changed = copy.deepcopy(artifact)
    trials = candidate(changed)["trials"]
    first = trials[0]["state"]
    first.update(initial_state="a" * 64, intervention_state="a" * 64)
    assert any("unmatched initial state" in reason for reason in FD.verify_artifact(changed))

    changed = copy.deepcopy(artifact)
    candidate(changed)["replay_checks"][0]["trial"]["output_x_rms"] = 1.0
    assert any("replay flag disagrees" in reason for reason in FD.verify_artifact(changed))


def test_version_two_evidence_retains_its_original_validation():
    artifact, _ = run_main([0], [0.85], fake_execute())
    artifact["artifact_version"] = 2
    for trial in candidate(artifact)["trials"]:
        del trial["state"]
    for check in candidate(artifact)["replay_checks"]:
        del check["trial"]
    assert FD.verify_artifact(artifact) == []


def test_real_shadow_trials_are_matched_and_reordered():
    caller = fingerprint(rng_state())
    snapshot = FD.build_snapshot(FD.CANDIDATES["c06"], 0)
    forward = {arm: FD.execute(snapshot, 0, arm, 1, 1, 0.85) for arm in FD.ARMS}
    reverse = {arm: FD.execute(snapshot, 0, arm, 1, 1, 0.85) for arm in reversed(FD.ARMS)}
    assert forward == reverse
    assert fingerprint(rng_state()) == caller
    assert {r["state"]["initial_state"] for r in forward.values()} == {snapshot.state_sha256}
    assert {r["state"]["initial_rng"] for r in forward.values()} == {snapshot.rng_sha256}
    assert len({r["state"]["intervention_state"] for r in forward.values()}) == 4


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
