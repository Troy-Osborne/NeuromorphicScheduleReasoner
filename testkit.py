"""Tiny shared test harness: runs test functions, prints PASS/FAIL, returns a process exit code."""
import time
import traceback


def run(tests):
    failed = []
    for t in tests:
        t0 = time.time()
        try:
            t()
            print(f"PASS {t.__name__} ({time.time() - t0:.1f}s)")
        except AssertionError as e:
            failed.append(t.__name__)
            print(f"FAIL {t.__name__}: {e}")
        except Exception:
            failed.append(t.__name__)
            print(f"ERROR {t.__name__}:")
            traceback.print_exc()
    print("ALL PASSED" if not failed else f"{len(failed)} FAILED: {', '.join(failed)}")
    return 0 if not failed else 1


def discover(namespace):
    """Test functions defined in a module, in definition order (no manual registration list to forget)."""
    return [v for k, v in namespace.items() if k.startswith("test_") and callable(v)]
