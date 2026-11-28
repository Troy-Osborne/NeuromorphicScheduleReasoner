#!/usr/bin/env python3
"""Golden reproduction gate for G-action records.

Re-executes a small fixed set of conditions (tests/golden/g_action_golden.jsonl),
then classifies each against its stored golden record:

  reproduced               every measured field identical
  environment_divergent    different, but the golden record and this machine
                           ran in different environments: reported, not failed
  regression               different in the same environment: the code changed
                           behaviour, which fails the gate

The distinction is the point. Treating environment differences as failures
would make the gate unusable across machines; treating them as passes would
hide real regressions. Only same-environment differences fail.

  python experiments/golden_gate.py            run the gate (about 40 s)
  python experiments/golden_gate.py --check    classify only, from --rerun files

Writes into a temporary directory only; the golden fixture is never modified.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from compare_rerun import MEASURED, field_diffs, load  # noqa: E402
from run_environment import environment_fingerprint  # noqa: E402

GOLDEN = ROOT / "tests" / "golden" / "g_action_golden.jsonl"
RUNNER = HERE / "g_action_feasibility.py"

REPRODUCED = "reproduced"
ENV_DIVERGENT = "environment_divergent"
REGRESSION = "regression"


def condition(rec: Mapping[str, Any]) -> tuple:
    return (rec["seed"], rec["routing"], rec["snr_mode"], rec["strategy"])


def environment_of(rec: Mapping[str, Any]) -> tuple:
    software = rec.get("software", {})
    return (software.get("python_version"), software.get("torch_version"))


def measured_differences(golden: Mapping[str, Any], rerun: Mapping[str, Any]) -> list[tuple[str, Any, Any]]:
    out: list[tuple[str, Any, Any]] = []
    for name in MEASURED:
        out += field_diffs(golden[name], rerun[name], name)
    return out


def classify(golden: Mapping[str, Any], rerun: Mapping[str, Any], current_env: tuple) -> str:
    if not measured_differences(golden, rerun):
        return REPRODUCED
    if environment_of(golden) != current_env:
        return ENV_DIVERGENT
    return REGRESSION


def load_golden(path: Path = GOLDEN) -> list[dict]:
    return load(path)


def run_condition(cond: tuple, workdir: Path) -> dict:
    seed, routing, snr, strategy = cond
    output = workdir / f"{routing}_{snr}_{strategy}_s{seed}.jsonl"
    command = [sys.executable, str(RUNNER), "--output", str(output), "--seeds", str(seed),
               "--routing", routing, "--snr-modes", snr, "--strategies", strategy]
    done = subprocess.run(command, cwd=str(HERE), capture_output=True, text=True, timeout=900)
    if done.returncode != 0:
        raise RuntimeError(f"rerun of {cond} failed: {done.stderr.strip()[-400:]}")
    records = [r for r in load(output) if r.get("record_type") == "g_action_feasibility"]
    if len(records) != 1:
        raise RuntimeError(f"rerun of {cond} produced {len(records)} records")
    return records[0]


def gate(golden_records: list[dict], reruns: Mapping[tuple, dict], current_env: tuple) -> tuple[list[tuple], bool]:
    """Classify every golden condition. Returns (rows, passed)."""
    rows, passed = [], True
    for golden in golden_records:
        cond = condition(golden)
        rerun = reruns.get(cond)
        if rerun is None:
            rows.append((cond, "missing_rerun", "no rerun supplied"))
            passed = False
            continue
        verdict = classify(golden, rerun, current_env)
        detail = f"{len(measured_differences(golden, rerun))} measured field(s) differ"
        if verdict == REGRESSION:
            passed = False
        rows.append((cond, verdict, detail))
    return rows, passed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", type=Path, help="classify an existing rerun file instead of executing")
    args = parser.parse_args(argv)

    golden = load_golden()
    current = environment_fingerprint()
    current_env = (current["python_version"], current["torch_version"])

    if args.check:
        reruns = {condition(r): r for r in load(args.check) if r.get("record_type") == "g_action_feasibility"}
    else:
        reruns = {}
        with tempfile.TemporaryDirectory() as scratch:
            for golden_rec in golden:
                cond = condition(golden_rec)
                reruns[cond] = run_condition(cond, Path(scratch))

    rows, passed = gate(golden, reruns, current_env)
    print(f"golden gate on {current_env[0]} / {current_env[1]}")
    for cond, verdict, detail in rows:
        print(f"  {verdict:24s} {cond}  {detail}")
    print("PASSED" if passed else "FAILED: same-environment regression detected")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
