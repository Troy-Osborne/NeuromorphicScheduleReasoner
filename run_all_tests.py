#!/usr/bin/env python3
"""One command, one exit status: python run_all_tests.py [--require-prolog]

Runs the Python tests, Prolog PLUnit tests and compiled-organism smoke test.
Long-running research experiments are intentionally separate.
"""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(label: str, cmd: list[str]) -> int:
    print(f"\n=== {label} ===", flush=True)
    code = subprocess.call(cmd, cwd=str(HERE))
    print(f"--- {label}: {'OK' if code == 0 else f'FAILED (exit {code})'}", flush=True)
    return code


def main(argv: list[str]) -> int:
    results: dict[str, int] = {}
    py = sys.executable
    for label, file_name in (
        ("substrate tests", "test_substrate_fixes.py"),
        ("fork-gate diagnostic tests", "tests/test_fork_gate_diagnostics.py"),
        ("probe and fork factor tests", "tests/test_probe_fork_factors.py"),
        ("maze memory interface tests", "tests/test_maze_memory_interface.py"),
        ("filter characterization", "test_step2_filter.py"),
        ("mobile sensor replay tests", "mobile/test_sensor_replay.py"),
        ("onset detector tests", "test_onset_detectors.py"),
        ("frequency task tests", "test_frequency_shift_task.py"),
        ("experimental integrity tests", "tests/test_experimental_integrity.py"),
        ("axonal delay tests", "test_axonal_delay.py"),
        ("conditional microcircuit tests", "tests/test_conditional_microcircuits.py"),
        ("maze pairing tests", "tests/test_maze_pairing.py"),
        ("rapid issue evidence tests", "tests/test_rapid_issue_repairs.py"),
        ("maze interface tests", "tests/test_maze_interface.py"),
        ("evidence validation tests", "tests/test_evidence_validation.py"),
        ("test apparatus tests", "tests/test_apparatus.py"),
        ("experiment batch tests", "tests/test_experiment_batch.py"),
        ("functional discovery v0 tests", "tests/test_functional_discovery_v0.py"),
        ("modal graph experiment tests", "modal/test_graph_experiment.py"),
        ("physical cascade V1 tests", "tests/test_physical_cascade_v1.py"),
        ("matched tempo V3 tests", "tests/test_matched_tempo_v3.py"),
        ("growth gate V2 tests", "tests/test_growth_gate_v2.py"),
    ):
        results[label] = run(label, [py, file_name])
    results["compiled organism smoke"] = run("compiled organism smoke", [py, "compiled_organism.py"])

    swipl = shutil.which("swipl")
    if swipl:
        for label, file_name in (
            ("prolog tests", "test_inducer.pl"),
            ("subnetwork contract tests", "test_subnetwork_contracts.pl"),
            ("functional discovery prolog tests", "test_functional_discovery.pl"),
            ("microcircuit reasoner prolog tests", "test_microcircuit_reasoner.pl"),
            ("modal worlds prolog tests", "modal/test_modal.pl"),
        ):
            results[label] = run(label, [swipl, "-q", "-g", "run_tests", "-t", "halt", file_name])
    elif "--require-prolog" in argv:
        print("\n=== prolog tests === swipl not found and --require-prolog given")
        results["prolog tests"] = 1
    else:
        print("\n=== prolog tests === SKIPPED (swipl not found on PATH)")

    if "--golden" in argv:
        # Tier 1: re-executes canonical conditions (about 40 s). Opt-in.
        results["golden gate"] = run("golden gate", [py, "experiments/golden_gate.py"])

    print("\nSummary:")
    for label, code in results.items():
        print(f"  {label:28s} {'OK' if code == 0 else 'FAILED'}")
    return 0 if all(code == 0 for code in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
