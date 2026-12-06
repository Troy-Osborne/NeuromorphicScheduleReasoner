"""Isolated local software checks; never execute submitted commands or physical grids."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
# Preserve the previous browser suite, then add the new boundary tests.
QUICK = (
    "symbolic_queue", "native", "apparatus", "passive", "catalog",
    "queue_pack", "studio_layout", "property_lab", "sprint", "storage", "auto_work",
    "checks", "operator_advice",
)
PROFILES = {
    "quick": dict(title="Workbench quick checks", timeout=90,
                  description="Local database, queue, evidence and interface regression tests.",
                  args=["-m", "unittest", *("workbench.test_"+name for name in QUICK)]),
    "all": dict(title="All Workbench Python tests", timeout=600,
                description="Also includes research strategies, journals and other Workbench unit tests. CLI only.",
                args=["-m", "unittest", "discover", "-s", "workbench", "-t", ".", "-p", "test_*.py"]),
}
MAX_LOG = 128 * 1024


def describe():
    return {key: {k:v for k,v in spec.items() if k!="args"} for key,spec in PROFILES.items()}


def run(profile="quick", *, invoke=subprocess.run):
    if type(profile) is not str or profile not in PROFILES:
        raise ValueError("Unknown check profile")
    spec=PROFILES[profile]
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="nsr-checks-") as tmp:
        folder=Path(tmp).resolve()
        # Never inherit the live Workbench's data directory or SQLite connection.
        env=dict(os.environ, NSR_DATA_ROOT=str(folder), NSR_WORKBENCH_DB=str(folder/"checks.sqlite"),
                 PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                 OPENBLAS_NUM_THREADS="1", PYTHONIOENCODING="utf-8")
        log=folder/"checks.log"
        code=None
        status="failed"
        with log.open("wb") as stream:
            try:
                code=invoke([sys.executable,"-B",*spec["args"]],cwd=ROOT,env=env,
                            stdout=stream,stderr=subprocess.STDOUT,timeout=spec["timeout"]).returncode
                status="passed" if code==0 else "failed"
            except subprocess.TimeoutExpired:
                status="timeout"
                stream.write(b"\nCheck time limit exceeded.\n")
            except OSError as exc:
                status="launch_error"
                stream.write(("\n"+str(exc)+"\n").encode("utf-8",errors="replace"))
        with log.open("rb") as stream:
            size=log.stat().st_size
            stream.seek(max(0,size-MAX_LOG))
            content=stream.read(MAX_LOG).decode("utf-8",errors="replace")
        match=re.findall(r"^Ran (\d+) tests? in ",content,re.MULTILINE)
        count=int(match[-1]) if match else 0
        # unittest can report success with zero discovered tests; never label that a pass.
        if status=="passed" and not count:
            status="no_tests"
        return dict(ok=status=="passed", tests=count, log=content, status=status,
                    profile=profile, exit_code=code, truncated=size>MAX_LOG,
                    elapsed_seconds=round(time.monotonic()-start,3),
                    scope="isolated_software_checks_not_scientific_validation")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=PROFILES,default="quick")
    p.add_argument("--list",action="store_true")
    a=p.parse_args()
    if a.list:
        print(json.dumps(describe(),indent=2))
        return 0
    result=run(a.profile)
    print(json.dumps(result,indent=2))
    return 0 if result["ok"] else 1


if __name__=="__main__":
    raise SystemExit(main())
