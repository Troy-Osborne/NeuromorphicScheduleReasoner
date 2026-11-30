"""Opt-in G0/G1 campaign using the pinned native runner; no holdout or promotion."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from workbench import strategy_runner as S

PLAN_FILES = {"smoke":"smoke_v3.json", "discovery":"discovery_dev_v3.json"}
PLAN_BLOBS = {"smoke":"9b24ed9fc812f001a6c8c32b6260febfc573ab99",
              "discovery":"7d356da85d3321d67b0d4b18883dec678878b17d"}
CANDIDATES = {f"c{i:02}" for i in range(7)}
PREFLIGHT = (
    ("combined", ["run_all_tests.py","--require-prolog"], 1800),
    ("workbench", ["-m","unittest","discover","-s","workbench","-p","test_*.py"], 300),
    ("strategy_prolog", None, 120),
    ("http", ["-m","workbench.http_smoke"], 120),
    ("lifecycle", ["-m","workbench.lifecycle_smoke"], 180),
)
RESERVE = 60


def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def load_plans():
    from experiments import experiment_batch as B
    plans = {}
    pins = B.sources()
    for kind, filename in PLAN_FILES.items():
        path = S.ROOT/"experiments"/"plans"/filename
        if git_blob(path.read_bytes()) != PLAN_BLOBS[kind]:
            raise ValueError("Frozen plan blob differs: "+filename)
        plan = B.read(path)
        jobs = B.compile_plan(plan)
        if not all(pins.get(k)==v for k,v in plan["required_sources"].items()):
            raise ValueError("Native source pins differ: "+filename)
        if kind=="smoke":
            if len(jobs)!=4 or any(j["claim"]!="execution_only" for j in jobs):
                raise ValueError("Unexpected smoke jobs")
        else:
            if (len(jobs)!=7 or any(j["protocol"]!="discovery" or
                    j["params"]["seeds"]!=[0,1,2] or j["params"]["amplitudes"]!=[.4,.85]
                    or len(j["params"]["candidates"])!=1 for j in jobs)
                    or {j["params"]["candidates"][0] for j in jobs}!=CANDIDATES):
                raise ValueError("Unexpected discovery grid")
        if any(j["params"].get("split")=="holdout" for j in jobs):
            raise ValueError("Holdout forbidden")
        plans[kind]=(plan,jobs)
    return plans


def recommend(context):
    return S.prolog("workbench/research_strategy.pl","research_strategy:overnight_cli",context)


def admit(remaining, timeout):
    return remaining >= timeout + RESERVE


def preflight(directory, deadline):
    for name,args,timeout in PREFLIGHT:
        if not admit(deadline-time.monotonic(),timeout):
            return "budget_stop"
        argv = [sys.executable,*args] if args else [
            "swipl","-q","-s","workbench/test_research_strategy.pl","-g","run_tests","-t","halt"]
        receipt = S.invoke(argv,timeout=timeout)
        S.append(directory/"preflight.jsonl",dict(check=name,**receipt))
        if receipt["exit"]!=0:
            return "fail"
    return "pass"


def native_job(kind, job, plan, jobs, folder):
    # Reuse native manifests, exclusive attempts, raw verifier and file hashes.
    from experiments import experiment_batch as B
    folder.mkdir(exist_ok=True)
    with B.lock(folder):
        sources=B.sources()
        if not all(sources.get(k)==v for k,v in plan["required_sources"].items()):
            raise ValueError("Source drift")
        manifest=dict(schema=B.SCHEMA,plan=plan,jobs=jobs,sources=sources,environment=B.environment())
        mp=folder/"manifest.json"
        if mp.exists():
            if B.read(mp)!=manifest:
                raise ValueError("Native manifest drift")
        else:
            B.write(mp,manifest)
        if B.completed(folder,job,manifest):
            raise ValueError("Unexpected duplicate completed job")
        if not B.run_job(folder,job,manifest) or not B.completed(folder,job,manifest):
            return None
        results=[]
        for attempt in (folder/job["id"]).glob("attempt-*"):
            path=attempt/"receipt.json"
            if path.is_file() and B.read(path)["status"]=="complete":
                results.append(attempt/"result.json")
        if len(results)!=1:
            raise ValueError("Expected one verified result")
        path=results[0]
        details=dict(job=job["id"],artifact=str(path.relative_to(folder.parent)),
                     sha256=B.sha(path),scope="execution_only" if kind=="smoke" else "development_observation")
        if kind=="discovery":
            from experiments.functional_discovery_evidence import validated_observations
            observations=validated_observations(B.read(path),require_replay=True)
            details["observations"]=observations
            stable=observations[0]["stable_rows"]
            details["classification"]=("unresolved" if len(stable)!=4 else
                "constant" if len({row["y"] for row in stable})==1 else "nonconstant_candidate")
        return details


def authorize_action(context, action):
    """Independent execution boundary: the Prolog policy cannot skip gates."""
    if action.get("kind") != "run":
        raise ValueError("Expected a run action")
    name = action.get("action")
    if name == "preflight" and "g0" not in context:
        return
    if name == "smoke" and context.get("g0") == "pass" and "smoke" not in context:
        return
    if (name == "discovery" and context.get("g0") == "pass"
            and context.get("smoke") == "pass" and context.get("failed") is False
            and action.get("candidate") in CANDIDATES
            and action["candidate"] not in context["completed"]):
        return
    raise ValueError("Action violates overnight execution prerequisites")


def run(directory, hours=8.0):
    if type(hours) not in (int,float) or not 1<=hours<=24:
        raise ValueError("Budget must be 1–24 hours")
    directory=Path(directory).resolve()
    if directory==S.ROOT or S.ROOT in directory.parents:
        raise ValueError("Fresh output directory outside checkout required")
    revision=S.checkout()
    plans=load_plans()
    directory.mkdir(parents=True,exist_ok=False)
    ledger=directory/"ledger.jsonl"
    deadline=time.monotonic()+hours*3600
    context=dict(completed=[],failed=False,holdout="unknown")
    S.append(ledger,dict(event="start",schema="nsr.overnight_ledger/1",revision=revision,
              budget_seconds=hours*3600,context=context,plan_blobs=PLAN_BLOBS,
              policy_sha256=hashlib.sha256((S.ROOT/"workbench/research_strategy.pl").read_bytes()).hexdigest()))
    reason="unknown"
    try:
        for step in range(1,20):
            if S.checkout()!=revision:
                raise RuntimeError("Checkout changed")
            action=recommend(context)
            prediction=dict(event="prediction",step=step,context=context.copy(),
                            selected=action,remaining_seconds=max(0,deadline-time.monotonic()))
            ident=S.sha(prediction)
            S.append(ledger,dict(prediction,id=ident))
            if action["kind"]=="gate":
                reason=action["action"]
                break
            name=action["action"]
            authorize_action(context, action)
            if name=="preflight":
                actual=preflight(directory,deadline)
                if actual=="budget_stop":
                    reason=actual
                    break
                context["g0"]=actual
                details={}
            else:
                plan,jobs=plans[name]
                selected=jobs if name=="smoke" else [
                    j for j in jobs if j["params"]["candidates"]==[action.get("candidate")]]
                if name=="discovery" and (len(selected)!=1 or action["candidate"] in context["completed"]):
                    raise ValueError("Unexpected candidate")
                details=[]
                actual="verified_grid"
                for job in selected:
                    if not admit(deadline-time.monotonic(),job["timeout_seconds"]):
                        actual="budget_stop"
                        break
                    if S.checkout()!=revision:
                        raise RuntimeError("Checkout changed")
                    S.append(ledger,dict(event="native_intent",prediction=ident,job=job))
                    result=native_job(name,job,plan,jobs,directory/name)
                    S.append(ledger,dict(event="native_outcome",prediction=ident,job=job["id"],result=result))
                    if result is None:
                        actual="fail"
                        break
                    details.append(result)
                if actual=="budget_stop":
                    S.append(ledger,dict(event="partial",prediction=ident,details=details))
                    reason=actual
                    break
                if name=="smoke":
                    context["smoke"]="pass" if actual=="verified_grid" else "fail"
                elif actual=="verified_grid":
                    context["completed"].append(action["candidate"])
                else:
                    context["failed"]=True
            S.append(ledger,dict(event="outcome",prediction=ident,actual=actual,
                         predicted=action["predicted"],matches=actual==action["predicted"],
                         details=details,context=context))
        else:
            reason="step_limit"
    except (Exception,KeyboardInterrupt) as exc:
        reason="interrupted" if isinstance(exc,KeyboardInterrupt) else "error"
        S.append(ledger,dict(event="error",reason=reason,detail=str(exc)))
        raise
    finally:
        S.append(ledger,dict(event="stop",reason=reason,context=context,
                 remaining_seconds=max(0,deadline-time.monotonic())))
        summary=dict(schema="nsr.overnight_summary/1",reason=reason,context=context,
                     revision=revision,physical_status="unknown",
                     scope="execution_and_development_only")
        with (directory/"summary.json").open("x",encoding="utf-8") as f:
            f.write(json.dumps(summary,indent=2)+"\n")
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--hours",type=float,default=8)
    a=p.parse_args(argv)
    result=run(a.directory,a.hours)
    print(json.dumps(result,indent=2))
    return 0 if result["reason"] in ("review_discovery","budget_stop") else 1


if __name__=="__main__":
    raise SystemExit(main())
