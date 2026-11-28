"""Data-only validation for held-carrier Functional Discovery V0 evidence."""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
from pathlib import Path

CONFIG = dict(max_nodes=3, phasor_dim=32, seed_nodes=3,
              resonant_band_hz=(45,45), n_anchors=2,
              input_routing="anchors", damping_mode="bandwidth",
              resonance_bw_hz=3.0, telemetry_mode="lazy_provenance")
A, B, OUT = 0, 1, 2
# All values are design choices, not tuned or proven gates.
CANDIDATES = {
    "c00": (0.0, 0.0),
    "c01": (1.0, 0.0),
    "c02": (0.0, 1.0),
    "c03": (1.0, 1.0),
    "c04": (1.0, -1.0),
    "c05": (0.25, 0.25),
    "c06": (2.0, 2.0),
}
INPUTS = list(itertools.product((0,1), repeat=2))
ARMS = ("live", "remove_a", "remove_b", "disconnect")
REMOVED_PORTS = {"live": (), "remove_a": (A,), "remove_b": (B,), "disconnect": (A, B)}
ARTIFACT_VERSION = 3
STATE_FIELDS = {"initial_state", "initial_rng", "intervention_state",
                "intervention_rng", "final_state", "final_rng"}
THRESHOLD = 0.02  # fraction of measurement ticks with an output spike
SETTLE = 400
MEASURE = 400

def expected_n(seeds, amplitudes):
    """Trials each (arm, input) cell must contain for a complete comparison."""
    return len(seeds) * len(amplitudes)


def input_status(records, arm, n_expected):
    """Per-input status for one arm: stable_0, stable_1, unstable or incomplete.

    A cell with fewer or more trials than declared never contributes a stable row.
    """
    status = {}
    for a, b in INPUTS:
        vals = [r["y"] for r in records if r["arm"] == arm and (r["a"], r["b"]) == (a, b)]
        if len(vals) != n_expected:
            state = "incomplete"
        elif len(set(vals)) == 1:
            state = f"stable_{vals[0]}"
        else:
            state = "unstable"
        status[f"{a}{b}"] = state
    return status


def _rows_with(status, want):
    rows = []
    for a, b in INPUTS:
        state = status[f"{a}{b}"]
        if want == "stable" and state.startswith("stable_"):
            rows.append(dict(a=a, b=b, y=int(state[-1])))
        if want == "unstable" and state == "unstable":
            rows.append(dict(a=a, b=b))
        if want == "incomplete" and state == "incomplete":
            rows.append(dict(a=a, b=b))
    return rows


def stable_rows(records, arm, n_expected):
    """Return complete, agreeing observations for one arm."""
    return _rows_with(input_status(records, arm, n_expected), "stable")


def summarize(cid, weights, records, seeds, amplitudes):
    n = expected_n(seeds, amplitudes)
    live = {(r["a"], r["b"], r["seed"], r["amplitude"]): r for r in records if r["arm"] == "live"}
    changes = {}
    for arm in ARMS[1:]:
        pairs, unpaired = [], 0
        for r in records:
            if r["arm"] != arm:
                continue
            base = live.get((r["a"], r["b"], r["seed"], r["amplitude"]))
            if base is None:
                unpaired += 1  # intervention without its matched live trial: reported, never paired
            else:
                pairs.append((base, r))
        changes[arm] = dict(
            n=len(pairs),
            unpaired=unpaired,
            changed_bits=sum(x["y"] != y["y"] for x, y in pairs),
            mean_abs_rate_delta=(sum(abs(x["output_rate"] - y["output_rate"]) for x, y in pairs) / len(pairs))
            if pairs else None,
        )
    status = {arm: input_status(records, arm, n) for arm in ARMS}
    return dict(
        id=cid,
        weights=list(weights),
        input_status=status,
        stable_rows=_rows_with(status["live"], "stable"),
        unstable_rows=_rows_with(status["live"], "unstable"),
        incomplete_rows=_rows_with(status["live"], "incomplete"),
        stable_rows_by_arm={arm: _rows_with(status[arm], "stable") for arm in ARMS},
        intervention_changes=changes,
        trials=records,
    )


def replay_plan(seeds, amplitudes):
    """One trial per (arm, input) at the first seed and amplitude, re-executed and compared."""
    seed, amp = seeds[0], amplitudes[0]
    return [(seed, amp, arm, a, b) for arm in ARMS for a, b in INPUTS]


def expected_trials(seeds, amplitudes):
    return {(seed, amp, arm, a, b) for seed in seeds for amp in amplitudes
            for arm in ARMS for a, b in INPUTS}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def json_value(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def trial_key(record):
    seed, amplitude, arm, a, b = (record[k] for k in ("seed", "amplitude", "arm", "a", "b"))
    require(type(seed) is int and finite_number(amplitude) and amplitude > 0
            and arm in ARMS and type(a) is int and type(b) is int and (a, b) in INPUTS,
            "invalid trial key")
    return seed, amplitude, arm, a, b


def check_grid(keys, seeds, amplitudes):
    seen = set(keys)
    require(len(seen) == len(keys), "duplicate trial key")
    seeds_set, amplitudes_set = set(seeds), set(amplitudes)
    require(all(seed in seeds_set and amplitude in amplitudes_set for seed, amplitude, *_ in keys),
            "unexpected trial key")
    if len(keys) != len(seeds) * len(amplitudes) * len(ARMS) * len(INPUTS):
        for seed, amplitude, arm, (a, b) in itertools.product(seeds, amplitudes, ARMS, INPUTS):
            if (seed, amplitude, arm, a, b) not in seen:
                raise ValueError(f"missing trial {arm} input {a}{b} seed {seed} amplitude {amplitude}")


def check_trial(trial):
    counts = trial["spike_counts"]
    require(type(counts) is list and len(counts) == 3
            and all(type(x) is int and 0 <= x <= MEASURE for x in counts), "invalid spike counts")
    rate = counts[OUT] / MEASURE
    require(finite_number(trial["output_rate"]) and trial["output_rate"] == rate
            and type(trial["y"]) is int and trial["y"] == int(rate >= THRESHOLD),
            "output rate or bit disagrees with spike counts")
    require(finite_number(trial["output_x_rms"]) and trial["output_x_rms"] >= 0,
            "invalid output RMS")


def check_receipt(trial, weights):
    receipt = trial["state"]
    require(type(receipt) is dict and receipt.keys() == STATE_FIELDS
            and all(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
                    for value in receipt.values()),
            "invalid shadow state or RNG fingerprint")
    changed = any(weights[port] != 0 for port in REMOVED_PORTS[trial["arm"]])
    require((receipt["initial_state"] != receipt["intervention_state"]) is changed,
            "intervention receipt disagrees with the removed edges")
    require(receipt["initial_rng"] == receipt["intervention_rng"] == receipt["final_rng"],
            "unexpected RNG change in deterministic trial")
    return receipt


def check_matched_receipts(trials, weights):
    initial, interventions = {}, {}
    for trial in trials:
        receipt = check_receipt(trial, weights)
        seed, arm = trial["seed"], trial["arm"]
        baseline = receipt["initial_state"], receipt["initial_rng"]
        require(initial.setdefault(seed, baseline) == baseline, "unmatched initial state or RNG")
        action = receipt["intervention_state"]
        require(interventions.setdefault((seed, arm), action) == action,
                "unmatched post-intervention state")


def check_candidate(candidate, seeds, amplitudes, require_replay, shadow_receipts):
    name = candidate["id"]
    require(json_value(candidate["weights"]) == json_value(CANDIDATES[name]),
            "candidate weights disagree with the protocol")
    trials = candidate["trials"]
    require(type(trials) is list, "trials must be a list")
    check_grid([trial_key(trial) for trial in trials], seeds, amplitudes)
    for trial in trials:
        check_trial(trial)
    if shadow_receipts:
        check_matched_receipts(trials, CANDIDATES[name])

    recomputed = summarize(name, CANDIDATES[name], trials, seeds, amplitudes)
    for field in ("input_status", "stable_rows", "unstable_rows", "incomplete_rows",
                  "stable_rows_by_arm"):
        require(json_value(candidate[field]) == json_value(recomputed[field]),
                f"{field} disagrees with the trials")

    interventions = candidate["intervention_changes"]
    measured = recomputed["intervention_changes"]
    require(type(interventions) is dict and interventions.keys() == measured.keys(),
            "invalid intervention arms")
    for arm, expected in measured.items():
        actual = interventions[arm]
        require(type(actual) is dict and actual.keys() == expected.keys(),
                f"invalid intervention summary for {arm}")
        rate_delta = actual["mean_abs_rate_delta"]
        require(all(type(actual[key]) is int and actual[key] == expected[key]
                    for key in ("n", "unpaired", "changed_bits"))
                and finite_number(rate_delta)
                and math.isclose(rate_delta, expected["mean_abs_rate_delta"], rel_tol=0, abs_tol=1e-9),
                f"intervention_changes {arm} disagrees with the trials")

    checks = candidate["replay_checks"]
    require(type(checks) is list, "replay checks must be a list")
    check_grid([trial_key(check) for check in checks], seeds[:1], amplitudes[:1])
    require(all(type(check["identical"]) is bool for check in checks), "invalid replay outcomes")
    if shadow_receipts:
        originals = {trial_key(trial): trial for trial in trials}
        for check in checks:
            key = trial_key(check)
            replay = check["trial"]
            require(trial_key(replay) == key, "replay trial key disagrees")
            check_trial(replay)
            check_receipt(replay, CANDIDATES[name])
            require(check["identical"] is (json_value(replay) == json_value(originals[key])),
                    "replay flag disagrees with the raw trial")
    identical = all(check["identical"] for check in checks)
    require(candidate["replay_identical"] is identical, "replay summary disagrees with its checks")
    require(not require_replay or identical, "deterministic replay failed")
    return {key: recomputed[key] for key in ("id", "stable_rows", "intervention_changes")}


def validated_observations(artifact, *, require_replay=True):
    """Return observations derived from complete, internally consistent raw trials."""
    version = artifact["artifact_version"]
    require(artifact["schema"] == "functional_discovery_v0"
            and type(version) is int and version in (2, ARTIFACT_VERSION)
            and artifact["protocol"] == "held_carrier_v0", "unsupported evidence format")
    shadow_receipts = version == ARTIFACT_VERSION
    require(json_value(artifact["config"]) == json_value(CONFIG)
            and json_value(artifact["measure_ticks"]) == json_value(MEASURE)
            and json_value(artifact["settle_ticks"]) == json_value(SETTLE)
            and json_value(artifact["threshold"]) == json_value(THRESHOLD),
            "measurement settings disagree with held_carrier_v0")
    sources = artifact["source_sha256"]
    require(type(sources) is dict and all(
        type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v) for v in sources.values()
    ), "invalid source fingerprints")
    paths = {path.replace("\\", "/") for path in sources}
    require(len(paths) == len(sources) and
            {"experiments/functional_discovery_v0.py", "symplectic_rf.py",
             "functional_discovery.pl"} <= paths, "missing or duplicate source fingerprints")
    if shadow_receipts:
        require({"research/shadow_state.py", "experiments/functional_discovery_evidence.py"} <= paths,
                "missing shadow or verifier source fingerprints")

    seeds, amplitudes = artifact["seeds"], artifact["amplitudes"]
    require(type(seeds) is list and seeds and all(type(s) is int for s in seeds)
            and len(set(seeds)) == len(seeds), "invalid or duplicate seeds")
    require(type(amplitudes) is list and amplitudes and all(
        finite_number(a) and a > 0 for a in amplitudes
    ) and len(set(amplitudes)) == len(amplitudes), "invalid or duplicate amplitudes")

    candidates = artifact["candidates"]
    require(type(candidates) is list and candidates, "candidates must be a nonempty list")
    names = [candidate["id"] for candidate in candidates]
    require(all(type(name) is str and name in CANDIDATES for name in names)
            and len(set(names)) == len(names), "invalid or duplicate candidate IDs")
    observations = []
    for candidate in candidates:
        try:
            observations.append(check_candidate(candidate, seeds, amplitudes, require_replay,
                                                 shadow_receipts))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{candidate['id']}: {exc}") from exc
    return observations


def verify_artifact(artifact):
    """Check structure and consistency, allowing a recorded replay failure for diagnosis."""
    try:
        validated_observations(artifact, require_replay=False)
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        return [str(exc)]
    return []


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    try:
        with args.artifact.open(encoding="utf-8") as stream:
            artifact = json.load(stream, object_pairs_hook=unique_object)
        json_value(artifact)  # Reject non-finite numbers anywhere in the file.
        observations = validated_observations(artifact)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
        print(f"Functional Discovery evidence rejected: {exc}", file=sys.stderr)
        return 1
    json.dump({"candidates": observations}, sys.stdout, allow_nan=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
