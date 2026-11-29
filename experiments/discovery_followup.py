"""Execute a Prolog-selected unresolved discovery input from matched snapshots."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess

import torch

from experiments import functional_discovery_v0 as discovery
from experiments.functional_discovery_evidence import (
    ARMS, CANDIDATES, check_matched_receipts, check_trial, validated_observations,
)
from experiments.experiment_batch import read, write
from experiments.run_environment import environment_fingerprint, file_sha256

ROOT = Path(__file__).resolve().parents[1]
PLANNER = ROOT / "experiments/discovery_followup.pl"
PLANNER_GOAL = "discovery_followup:emit_followups"


def followup(pilot, seed, amplitude):
    torch.set_num_threads(1)
    evidence = read(pilot)
    observations = validated_observations(evidence)
    if seed in evidence["seeds"] or not math.isfinite(amplitude) or amplitude <= 0:
        raise ValueError("Use a new seed and a positive, finite drive amplitude")
    relevant = {
        "symplectic_rf.py", "functional_discovery.pl", "research/shadow_state.py",
        "experiments/functional_discovery_v0.py", "experiments/functional_discovery_evidence.py",
    }
    hashes = {name.replace("\\", "/"): value for name, value in evidence["source_sha256"].items()}
    for name in relevant:
        if hashes.get(name) != file_sha256(ROOT / name):
            raise ValueError(f"Pilot source identity differs for {name}")

    swipl = shutil.which("swipl")
    if swipl is None:
        raise ValueError("Install SWI-Prolog to select a follow-up")
    child = subprocess.run(
        [swipl, "-q", "-s", str(PLANNER), "-g", PLANNER_GOAL, "-t", "halt", "--", str(pilot.resolve())],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    requests = json.loads(child.stdout)["requests"]
    known = {o["id"]: {(row["a"], row["b"]) for row in o["stable_rows"]} for o in observations}
    cases = []
    seen = set()
    for request in requests:
        name, a, b = (request[key] for key in ("candidate", "a", "b"))
        if name not in known or name in seen or type(a) is not int or type(b) is not int or (
                a not in (0, 1) or b not in (0, 1) or (a, b) in known[name]):
            raise ValueError("Planner returned an invalid or previously resolved input")
        seen.add(name)
        weights = CANDIDATES[name]
        snapshot = discovery.build_snapshot(weights, seed)
        trials = [discovery.execute(snapshot, seed, arm, a, b, amplitude) for arm in ARMS]
        for trial in trials:
            check_trial(trial)
        check_matched_receipts(trials, weights)
        replays = [discovery.execute(snapshot, seed, arm, a, b, amplitude) for arm in reversed(ARMS)]
        if trials != replays[::-1]:
            raise ValueError("Follow-up changed under reversed intervention order")
        cases.append({"request": request, "trials": trials, "replay_identical": True})
    return {
        "schema": "nsr.discovery_followup/1", "pilot_sha256": file_sha256(pilot),
        "seed": seed, "amplitude": amplitude, "scope": "follow-up trials in one new context",
        "device": "cpu", "weight_policy": "W frozen after the intervention; G evolves during each trial",
        "source_sha256": {name: file_sha256(ROOT / name) for name in
                          sorted(relevant | {"experiments/discovery_followup.py", "experiments/discovery_followup.pl"})},
        "environment": environment_fingerprint(), "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=101)
    parser.add_argument("--amplitude", type=float, default=.6)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh output path")
    try:
        result = followup(args.pilot, args.seed, args.amplitude)
    except subprocess.CalledProcessError as exc:
        parser.error(exc.stderr.strip() or "Prolog could not import the discovery pilot")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    write(args.output, result)
    print(f"Executed {len(result['cases'])} Prolog-selected input(s)")


if __name__ == "__main__":
    main()
