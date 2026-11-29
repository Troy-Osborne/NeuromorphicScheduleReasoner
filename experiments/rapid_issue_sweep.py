"""Run bounded, versioned diagnostics for the ten open NSR research issues."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

from experiments.experiment_batch import digest, sha, write

ROOT = Path(__file__).resolve().parents[1]
TEMPO_REFERENCE = Path("experiments/results/tempo_readout_fixed_drive0p05_win333.jsonl")


def suite(destination, swipl):
    def python(*args):
        return [sys.executable, *map(str, args)]

    def prolog(source, goal="run_tests", *args):
        return [swipl, "-q", "-s", source, "-g", goal, "-t", "halt", "--", *map(str, args)]

    def symbolic(path):
        return (
            python("-m", "modal.boolean_composites", path),
            prolog("modal/check_boolean_composites.pl",
                   "current_prolog_flag(argv,[Path]),verify_library(Path)", path),
        )

    def issue(number, kind, description, command_factory):
        folder = destination / str(number)
        return number, (kind, description, command_factory(folder))

    return dict([
        issue(9, "physical_diagnostic", "Calibrate input and state projection on actual histories", lambda d: (
            python("-m", "experiments.rapid_substrate_checks", "spectral", d / "projection.json"),
            python("tests/test_growth_gate_v2.py"),
        )),
        issue(12, "physical_smoke", "Compare fixed and trained matched controls on a small split", lambda d: (
            python("experiments/matched_tempo_v3.py", "--mode", "fixed", "--seeds", 0, "--snrs", 0, -10,
                   "--window-ms", 40, "--n-train", 12, "--n-test", 6, "--output", d / "fixed.json"),
            python("experiments/matched_tempo_v3.py", "--mode", "trained", "--seeds", 0, "--snrs", 0, -10,
                   "--window-ms", 40, "--n-train", 12, "--n-test", 6, "--n-osc", 4, "--epochs", 2,
                   "--output", d / "trained.json"),
            python("tests/test_matched_tempo_v3.py"),
        )),
        issue(13, "physical_diagnostic", "Compare blind and oracle routes after developmental ticks", lambda d: (
            python("-m", "experiments.rapid_substrate_checks", "routing", d / "routing.json"),
            python("research/test_blind_routing_v1.py"),
            python("tests/test_probe_fork_factors.py"),
        )),
        issue(14, "physical_diagnostic", "Compare observed fork gates, onset and fixed-gain phase locking", lambda d: (
            python("tests/test_growth_gate_v2.py"), python("test_onset_detectors.py"),
            python("experiments/fork_gate_diagnostic.py", "--conditions", "broadcast_projection_input_fan",
                   "--pre-ticks", 2, "--post-ticks", 2, "--output", d / "phase_continuous.jsonl"),
            python("experiments/fork_gate_diagnostic.py", "--conditions", "broadcast_projection_input_fan",
                   "--pre-ticks", 2, "--post-ticks", 2, "--phase-policy", "abrupt", "--output", d / "phase_abrupt.jsonl"),
            python("experiments/arnold_locking.py", "--duration-ms", 400, "--warmup-ms", 100,
                   "--output", d / "phase_locking.json"),
        )),
        issue(15, "physical_development", "Verify matched maze development and observation decoder calibration", lambda d: (
            python("benchmark_maze.py", "--split", "dev", "--layouts", "dev_100", "dev_102",
                   "--arms", "random", "linear_matched_centroid", "linear_matched_bfs", "linear_matched_filter",
                   "linear_matched_history", "C1_static_zero", "C3_growth_zero",
                   "--seeds", 0, 1, "--max-decisions", 4, "--output", d / "maze.jsonl"),
            python("experiments/analyze_maze.py", d / "maze.jsonl", "--output", d / "analysis.json"),
            python("tests/test_maze_memory_interface.py"),
        )),
        issue(16, "integrity_regression", "Reject malformed, incompatible and incomplete evidence", lambda d: (
            python("tests/test_maze_pairing.py"),
            python("tests/test_rapid_issue_repairs.py"),
            python("experiments/summarize_tempo.py", TEMPO_REFERENCE, "--output", d / "tempo-summary.json"),
        )),
        issue(17, "symbolic_regression", "Check typed motif grouping and exact composite references", lambda d: (
            prolog("test_inducer.pl"), *symbolic(d / "composites.json"),
        )),
        issue(18, "symbolic_and_physical", "Check boundary contracts, substitution and disconnected replay", lambda d: (
            prolog("test_subnetwork_contracts.pl"),
            python("-m", "experiments.rapid_substrate_checks", "isolation", d / "isolation.json"),
            *symbolic(d / "substitutions.json"),
        )),
        issue(19, "physical_diagnostic", "Measure discrete stability, reward weights and resource credit", lambda d: (
            python("-m", "experiments.rapid_substrate_checks", "dynamics", d / "dynamics.json"),
        )),
        issue(20, "physical_development", "Validate raw pilots and run a planner-selected matched intervention", lambda d: (
            python("tests/test_functional_discovery_v0.py"), prolog("test_functional_discovery.pl"),
            python("experiments/functional_discovery_v0.py", "--seeds", 0, "--amplitudes", .4, .85,
                   "--candidates", "c03", "--output", d / "pilot.json"),
            python("-m", "experiments.discovery_followup", d / "pilot.json", d / "followup.json"),
        )),
    ])


def fingerprints():
    paths = set(ROOT.glob("*.py")) | set(ROOT.glob("*.pl"))
    for area in ("experiments", "research", "modal", "tests"):
        paths.update(path for path in (ROOT / area).iterdir() if path.suffix in (".py", ".pl"))
    paths.add(ROOT / TEMPO_REFERENCE)
    return {path.relative_to(ROOT).as_posix(): sha(path) for path in sorted(paths)}


def run(destination, chosen, timeout, swipl):
    destination = destination.resolve()
    checks = suite(destination, swipl)
    if any(number not in checks for number in chosen):
        raise ValueError("choose issue numbers from the listed sweep")
    destination.mkdir(parents=True, exist_ok=False)
    kept = {number: checks[number] for number in chosen}
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    sources = fingerprints()
    manifest = {
        "schema": "nsr.rapid_issue_sweep/1", "scope": "bounded diagnostics and regressions",
        "python": platform.python_version(), "platform": platform.platform(), "timeout_seconds_each": timeout,
        "sources": sources, "checks": {str(k): {"kind": v[0], "description": v[1], "commands": v[2]}
                                        for k, v in kept.items()},
    }
    write(destination / "manifest.json", manifest)
    outcomes = []
    for number, (kind, description, commands) in kept.items():
        folder = destination / str(number)
        folder.mkdir()
        results = []
        for index, command in enumerate(commands, 1):
            log = folder / f"step-{index:02d}.log"
            started = time.monotonic()
            with log.open("xb") as out:
                try:
                    process = subprocess.run(command, cwd=ROOT, env=environment, stdout=out,
                                             stderr=subprocess.STDOUT, timeout=timeout)
                    code = process.returncode
                    status = "passed" if code == 0 else "failed"
                except subprocess.TimeoutExpired:
                    code, status = None, "timed_out"
                except OSError as exc:
                    out.write(f"{type(exc).__name__}: {exc}\n".encode())
                    code, status = None, "could_not_start"
            results.append({"step": index, "status": status, "exit_code": code, "log": log.name,
                            "seconds": round(time.monotonic() - started, 3)})
            if status != "passed":
                break
        passed = len(results) == len(commands) and all(r["status"] == "passed" for r in results)
        unchanged = sources == fingerprints()
        receipt = {"issue": number, "kind": kind, "description": description,
                   "status": "checks_passed" if passed and unchanged else "checks_failed",
                   "source_unchanged": unchanged, "manifest_sha256": digest(manifest),
                   "steps": results, "files": {p.name: sha(p) for p in sorted(folder.iterdir()) if p.is_file()}}
        write(folder / "receipt.json", receipt)
        outcomes.append(receipt)
        print(f"#{number} {receipt['status']} · {description}", flush=True)
    write(destination / "summary.json", {"schema": "nsr.rapid_issue_sweep_summary/1",
                                          "manifest_sha256": digest(manifest), "checks": outcomes})
    return int(any(receipt["status"] != "checks_passed" for receipt in outcomes))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", help="fresh directory for results, logs and receipts")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--issues", nargs="+", type=int, default=[9, 12, 13, 14, 15, 16, 17, 18, 19, 20])
    parser.add_argument("--timeout", type=int, default=120, help="maximum seconds per command")
    args = parser.parse_args(argv)
    swipl = shutil.which("swipl") or "swipl"
    if args.list:
        for number, (kind, description, _) in suite(Path("results"), swipl).items():
            print(f"#{number:<2} {kind:24} {description}")
        return 0
    if args.output is None or args.timeout < 1 or len(args.issues) != len(set(args.issues)):
        parser.error("use a fresh output directory, positive timeout and unique issue numbers")
    try:
        return run(args.output, args.issues, args.timeout, swipl)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
