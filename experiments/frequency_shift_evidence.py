"""Validate a complete frequency-shift V3 run against a frozen manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from itertools import product
from pathlib import Path

from experiments.experiment_batch import canonical, read

SCHEMA = "nsr.frequency_shift_manifest/1"
PROTOCOL = "frequency_shift_independent_probes_phase_continuous_v3"
PRODUCER_SOURCES = {
    "experiments/frequency_shift_task.py", "experiments/trial_state.py",
    "symplectic_rf.py", "test_substrate_fixes.py",
}
TARGETS = (45.0, 54.0)
PHASES = (0.0, math.pi / 2)
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_manifest(manifest):
    require(manifest["schema"] == SCHEMA and manifest["protocol"] == PROTOCOL,
            "unsupported frequency-shift manifest")
    seeds = manifest["seeds"]
    require(isinstance(seeds, list) and seeds and all(type(seed) is int for seed in seeds)
            and len(set(seeds)) == len(seeds), "invalid or duplicate manifest seeds")
    require(isinstance(manifest["conditions"], dict) and manifest["conditions"],
            "manifest must contain conditions")
    config = manifest["common_config"]
    require(config["probe_targets_hz"] == list(TARGETS) and config["probe_phases_rad"] == list(PHASES),
            "invalid manifest probe grid")
    sources = manifest["source_sha256"]
    require(isinstance(sources, dict) and sources.keys() == PRODUCER_SOURCES,
            "incomplete manifest source fingerprints")


def verify_checkout(manifest):
    validate_manifest(manifest)
    for name, expected in manifest["source_sha256"].items():
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        require(actual == expected, f"checkout source fingerprint mismatch for {name}")


def unique_fields(items):
    fields = dict(items)
    require(len(fields) == len(items), "duplicate JSON field")
    return fields


def records(paths):
    for path in paths:
        with path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                try:
                    record = json.loads(line, object_pairs_hook=unique_fields)
                    canonical(record)  # Also rejects non-finite numbers.
                    require(isinstance(record, dict), "expected a record object")
                except ValueError as exc:
                    raise ValueError(f"{path}:{line_number}: {exc}") from exc
                yield record


def check_outcome(outcome, config):
    expected_probes = set(product(TARGETS, PHASES))
    seen = set()
    correct = dict.fromkeys(TARGETS, 0)
    abstentions = 0
    for probe in outcome["probes"]:
        target, phase = probe["target_hz"], probe["phase_offset_rad"]
        require(type(target) in (int, float) and type(phase) in (int, float)
                and (target, phase) in expected_probes and (target, phase) not in seen,
                "unexpected or duplicate probe frequency/phase")
        seen.add((target, phase))
        scores = probe["pool_rms"]
        require(isinstance(scores, dict) and scores.keys() == {"45", "54"} and all(
            type(score) in (int, float) and math.isfinite(score) and score >= 0
            for score in scores.values()
        ), "invalid pool scores")
        low, high = scores["45"], scores["54"]
        silent_or_tied = max(low, high) == 0 or math.isclose(low, high, rel_tol=1e-6, abs_tol=1e-8)
        prediction = None if silent_or_tied else (45 if low > high else 54)
        reported = probe["prediction_hz"]
        require(type(reported) is type(prediction) and reported == prediction
                and probe["abstained"] is silent_or_tied
                and probe["correct"] is (prediction == target), "probe classification mismatch")
        correct[target] += prediction == target
        abstentions += silent_or_tied
    require(seen == expected_probes, "missing probe frequency/phase")

    expected_accuracy = {str(target): count / len(PHASES) for target, count in correct.items()}
    accuracy = sum(correct.values()) / len(expected_probes)
    require(canonical(outcome["accuracy_by_target_hz"]) == canonical(expected_accuracy)
            and canonical(outcome["balanced_accuracy"]) == canonical(accuracy)
            and canonical(outcome["task_reward"]) == canonical(accuracy)
            and type(outcome["abstentions"]) is int and outcome["abstentions"] == abstentions,
            "reported accuracy or abstentions disagree with probes")
    forks, live = outcome["forks_created"], outcome["final_live_con_nodes"]
    require(type(forks) is int and forks >= 0 and (config["max_forks_per_tick"] > 0 or forks == 0),
            "invalid fork count")
    require(type(live) is int and 0 <= live <= config["max_nodes"], "invalid live node count")
    return correct, abstentions, forks


def validate_results(manifest, rows):
    validate_manifest(manifest)
    conditions = manifest["conditions"]
    expected = set(product(conditions, manifest["seeds"]))
    seen = set()
    totals = {
        name: {"correct_45_hz": 0, "correct_54_hz": 0, "abstentions": 0, "forks_created": 0}
        for name in conditions
    }
    for record in rows:
        name, seed = record["condition"], record["seed"]
        key = name, seed
        require(type(seed) is int and key in expected and key not in seen,
                f"unexpected or duplicate condition and seed {key!r}")
        seen.add(key)
        require(type(record["schema_version"]) is int and record["schema_version"] == 3
                and record["protocol"] == manifest["protocol"],
                f"{key!r}: wrong result protocol")
        sources = record["source_sha256"]
        require(isinstance(sources, dict), f"{key!r}: invalid source fingerprints")
        normalized = {path.replace("\\", "/"): digest for path, digest in sources.items()}
        require(len(normalized) == len(sources) and normalized == manifest["source_sha256"],
                f"{key!r}: source fingerprints differ")
        config = {**manifest["common_config"], **conditions[name]}
        require(canonical(record["config"]) == canonical(config), f"{key!r}: configuration differs")
        try:
            correct, abstentions, forks = check_outcome(record["outcome"], config)
        except ValueError as exc:
            raise ValueError(f"{key!r}: {exc}") from exc
        totals[name]["correct_45_hz"] += correct[45.0]
        totals[name]["correct_54_hz"] += correct[54.0]
        totals[name]["abstentions"] += abstentions
        totals[name]["forks_created"] += forks
    require(seen == expected, f"missing condition and seed records: {sorted(expected - seen)}")
    return {"records": len(seen), "probes": len(seen) * len(TARGETS) * len(PHASES),
            "probes_per_target_per_condition": len(manifest["seeds"]) * len(PHASES),
            "conditions": totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("results", type=Path, nargs="*",
                        help="JSONL batches. Omit to preflight the checkout against the manifest.")
    args = parser.parse_args()
    try:
        manifest = read(args.manifest)
        if args.results:
            print(json.dumps(validate_results(manifest, records(args.results)), indent=2))
        else:
            verify_checkout(manifest)
            print("Frequency-shift producer files match the manifest.")
    except (KeyError, TypeError, ValueError, OSError, OverflowError) as exc:
        parser.exit(1, f"Frequency-shift evidence rejected: {exc}\n")


if __name__ == "__main__":
    main()
