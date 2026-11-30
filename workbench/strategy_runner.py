"""Bounded research diagnostics with a pre-execution prediction ledger."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
ACTIONS = {"unit_tests", "prolog_tests", "cli_readonly", "modal_example",
           "route_repro", "cut_probe_diag", "holdout_audit"}
FIXTURE = {"kind":"repeat","mode":"bank","count":2,
           "child":{"kind":"leaf","name":"relay","neurons":4,"input":"spike","output":"spike"}}
REDUCTION = {"kind":"reduction","levels":[{"op":"or","fanin":3},{"op":"and","fanin":2},
                                           {"op":"or","fanin":2}]}


def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(v):
    return hashlib.sha256(canonical(v).encode("utf-8")).hexdigest()


def invoke(argv, *, data=None, timeout=900):
    try:
        p = subprocess.run(argv, cwd=ROOT, env=ENV, input=data, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return dict(argv=argv, exit=p.returncode, stdout=p.stdout, stderr=p.stderr)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return dict(argv=argv, exit=None, stdout="", stderr=str(exc))


def checkout():
    revision = invoke(["git","rev-parse","HEAD"],timeout=15)
    status = invoke(["git","status","--porcelain","--untracked-files=all"],timeout=15)
    if revision["exit"] != 0 or status["exit"] != 0 or status["stdout"].strip():
        raise ValueError("Strategy execution requires a clean Git checkout; use a separate worktree.")
    return revision["stdout"].strip()


def prolog(file, goal, data):
    receipt = invoke(["swipl","-q","-s",file,"-g",goal,"-t","halt"],
                     data=canonical(data),timeout=30)
    if receipt["exit"] != 0:
        raise RuntimeError("Prolog request failed: " + receipt["stderr"])
    return json.loads(receipt["stdout"])


def recommend(context):
    return prolog("workbench/research_strategy.pl","research_strategy:strategy_cli",context)["actions"]


def initial_context(physical_requested=False):
    # Never inherit a previous run's passes or accept a freshness assertion.
    return {"holdout":"unknown","physical_requested":physical_requested}


def run_action(name, directory):
    if name not in ACTIONS:
        raise ValueError("Action not allowlisted")
    py = sys.executable
    if name == "unit_tests":
        receipts = [invoke([py,"-m","unittest","discover","-s","workbench","-p","test_*.py"])]
    elif name == "prolog_tests":
        receipts = [invoke(["swipl","-q","-s",f"workbench/{f}","-g","run_tests","-t","halt"])
                    for f in ("test_workbench.pl","test_patterns.pl","test_reduction_patterns.pl",
                              "test_research_strategy.pl")]
    elif name == "cli_readonly":
        receipts = [invoke([py,"-m","workbench","composite","list"]),
                    invoke([py,"-m","workbench","composite","check","full_adder_carry"])]
    elif name == "modal_example":
        output = directory / "modal_result.json"
        receipts = [invoke([py,"-m","modal.graph_experiment","modal/example_request.json",str(output)])]
        try:
            ok = receipts[0]["exit"] == 0 and json.loads(output.read_text(encoding="utf-8"))["all_predictions_match"] is True
        except (OSError,ValueError,KeyError,TypeError):
            ok = False
        return ("match" if ok else "fail"), receipts, {}
    elif name == "route_repro":
        path = directory / "repeat.json"
        path.write_text(canonical(FIXTURE),encoding="utf-8")
        receipts = [invoke([py,"-m","workbench","pattern",task,str(path)]) for task in ("check","compile","probe")]
        if receipts[0]["exit"] != 0 or any(x["exit"] != 2 for x in receipts[1:]):
            return "fail", receipts, {}
        guarded = all("reduction design" in x["stderr"].lower() for x in receipts[1:])
        return ("guarded" if guarded else "untyped"),receipts,{}
    elif name == "cut_probe_diag":
        path = directory / "reduction.json"
        path.write_text(canonical(REDUCTION),encoding="utf-8")
        receipts = [invoke([py,"-m","workbench","pattern","probe",str(path)])]
        try:
            if receipts[0]["exit"] != 0:
                raise ValueError("probe failed")
            p = json.loads(receipts[0]["stdout"])
            summary = {k:p[k] for k in ("coverage","cut_sensitive_inputs","total","matched","verified")}
            if p["total"] <= 0 or p["total"] % 2 or p["coverage"] not in ("exhaustive","structured_sample"):
                raise ValueError("invalid coverage")
            summary["tested_inputs"] = p["total"]//2
            pairs = {}
            for row in p["rows"]:
                inputs = tuple(row["inputs"])
                if len(inputs) != 12 or any(type(x) is not int or x not in (0,1) for x in inputs):
                    raise ValueError("invalid input")
                arm = row["arm"]
                if arm not in ("live","cut") or arm in pairs.setdefault(inputs,{}):
                    raise ValueError("duplicate or invalid arm")
                expected, observed = row["expected"], row["observed"]
                if any(type(x) is not int or x not in (0,1) for x in (expected,observed)):
                    raise ValueError("invalid bit")
                if row["passed"] is not (expected == observed):
                    raise ValueError("pass flag disagrees with row")
                pairs[inputs][arm] = (expected,observed)
            if len(pairs) != summary["tested_inputs"] or any(set(x) != {"live","cut"} for x in pairs.values()):
                raise ValueError("incomplete pairs")
            if sum(a==b for arms in pairs.values() for a,b in arms.values()) != p["matched"]:
                raise ValueError("match count disagrees with rows")
            contrast = sum(arms["live"][1] != arms["cut"][1] for arms in pairs.values())
            if contrast != p["cut_sensitive_inputs"]:
                raise ValueError("contrast disagrees with rows")
            summary["contrast_fraction"] = contrast/summary["tested_inputs"]
            if p["matched"] != p["total"]:
                return "fail",receipts,summary
            if p["verified"] is not (p["cut_sensitive_inputs"]>0):
                return "fail",receipts,summary
            return ("witness" if p["cut_sensitive_inputs"] else "no_witness"),receipts,summary
        except (ValueError,KeyError,TypeError):
            return "fail",receipts,{}
    elif name == "holdout_audit":
        # Only documentation, not physical result files or held-out inputs.
        try:
            matches = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT/"docs").glob("*.md"))
                       if "holdout" in p.read_text(encoding="utf-8").lower()]
            return "audit_only",[],{"documentation_references":matches,"freshness":"unknown"}
        except OSError:
            return "fail",[],{"freshness":"unknown"}
    else:
        raise AssertionError(name)
    return ("pass" if all(r["exit"] == 0 for r in receipts) else "fail"),receipts,{}


def append(path, event):
    with path.open("a",encoding="utf-8") as out:
        out.write(canonical(event)+"\n")
        out.flush()
        os.fsync(out.fileno())


def execute(directory, max_steps=12, physical_requested=False):
    if not 1 <= max_steps <= 20:
        raise ValueError("Use 1–20 steps")
    directory = Path(directory).resolve()
    if directory == ROOT or ROOT in directory.parents:
        raise ValueError("Use a fresh output directory outside the checkout")
    revision = checkout()
    directory.mkdir(parents=True,exist_ok=False)
    ledger = directory / "ledger.jsonl"
    context = initial_context(physical_requested)
    append(ledger,dict(event="start",schema="nsr.strategy_ledger/1",revision=revision,
                       python=sys.version,context=context,max_steps=max_steps,
                       strategy_sha256=hashlib.sha256((ROOT/"workbench/research_strategy.pl").read_bytes()).hexdigest()))
    for step in range(1,max_steps+1):
        if checkout() != revision:
            raise RuntimeError("Checkout changed; start a new run")
        alternatives = recommend(context)
        if not alternatives:
            append(ledger,dict(event="stop",reason="idle",step=step))
            break
        selected = alternatives[0]
        planned = dict(event="prediction",step=step,context=dict(context),
                       selected=selected,alternatives=alternatives)
        ident = sha(planned)
        append(ledger,dict(planned,id=ident))  # durable before any command
        kind,name = selected["kind"],selected["action"]
        if kind in ("gate","file"):
            append(ledger,dict(event="stop",step=step,prediction=ident,reason=kind,action=name))
            break
        if kind != "run" or name not in ACTIONS:
            raise ValueError("Unapproved strategy action")
        step_dir = directory / f"step-{step:02d}"
        step_dir.mkdir()
        actual,receipts,details = run_action(name,step_dir)
        context[name] = actual
        append(ledger,dict(event="outcome",step=step,prediction=ident,actual=actual,
                           predicted=selected["predicted"],matches=actual==selected["predicted"],
                           receipts=receipts,details=details,context=dict(context)))
    else:
        append(ledger,dict(event="stop",reason="step_limit"))
    return dict(ledger=str(ledger),context=context,revision=revision)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="task",required=True)
    preview=sub.add_parser("preview")
    preview.add_argument("--physical-requested",action="store_true")
    run=sub.add_parser("run")
    run.add_argument("directory",type=Path)
    run.add_argument("--max-steps",type=int,default=12)
    run.add_argument("--physical-requested",action="store_true")
    triage=sub.add_parser("triage")
    triage.add_argument("record",type=Path)
    a=p.parse_args(argv)
    try:
        if a.task=="preview":
            result={"actions":recommend(initial_context(a.physical_requested))}
        elif a.task=="triage":
            from modal.composite_contract import read
            result=prolog("workbench/evidence_triage.pl","evidence_triage:triage_cli",read(a.record))
        else:
            result=execute(a.directory,a.max_steps,a.physical_requested)
        print(json.dumps(result,indent=2,allow_nan=False))
        return 0
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as exc:
        p.exit(2,f"strategy: {exc}\n")


if __name__=="__main__":
    raise SystemExit(main())
