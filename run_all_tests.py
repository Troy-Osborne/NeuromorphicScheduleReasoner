"""One command, one exit status:  python run_all_tests.py [--require-prolog]
Runs the Python tests, the Prolog (plunit) tests and the compiled-organism smoke test."""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def run(label, cmd):
    print(f"\n=== {label} ===", flush=True)
    code = subprocess.call(cmd, cwd=HERE)
    print(f"--- {label}: {'OK' if code == 0 else f'FAILED (exit {code})'}", flush=True)
    return code


def main(argv):
    results = {}
    py = sys.executable
    results["substrate tests"] = run("substrate tests", [py, "test_substrate_fixes.py"])
    results["filter characterization"] = run("filter characterization", [py, "test_step2_filter.py"])
    results["onset detector tests"] = run("onset detector tests", [py, "test_onset_detectors.py"])
    results["frequency task tests"] = run("frequency task tests", [py, "test_frequency_shift_task.py"])
    results["axonal delay tests"] = run("axonal delay tests", [py, "test_axonal_delay.py"])
    results["compiled organism smoke"] = run("compiled organism smoke", [py, "compiled_organism.py"])
    swipl = shutil.which("swipl")
    if swipl:
        results["prolog tests"] = run("prolog tests", [swipl, "-q", "-g", "run_tests", "-t", "halt", "test_inducer.pl"])
    elif "--require-prolog" in argv:
        print("\n=== prolog tests === swipl not found and --require-prolog given")
        results["prolog tests"] = 1
    else:
        print("\n=== prolog tests === SKIPPED (swipl not found on PATH)")
    print("\nSummary:")
    for k, v in results.items():
        print(f"  {k:28s} {'OK' if v == 0 else 'FAILED'}")
    return 0 if all(v == 0 for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
