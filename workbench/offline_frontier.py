"""Bounded, LLM-free research frontier using the SWI-Prolog policy and V2 oracle.

This is a development-only synthetic campaign, not physical research authority.
One local coordinator, one worker. No shell, no network or external AI calls.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from research import adaptive_partial_campaign as A

ROOT=Path(__file__).resolve().parents[1]
PL=Path(__file__).with_suffix(".pl")
SCHEMA="nsr.offline_frontier/1"
SIZES=(6,16,32)
POLICIES=A.POLICIES
# Fresh development seeds relative to the fixed V2 comparison, not holdout.
GRID=tuple((size,200+i) for i in range(12) for size in SIZES)
SOURCES=(Path(__file__),PL,*A.SOURCES)

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

@contextmanager
def lock(folder):
    # Linux first: OS releases lock on process death. No unsafe stale-lock removal.
    import fcntl
    with (folder/"owner.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def invoke(argv,deadline,data=None):
    remaining=deadline-time.monotonic()
    if remaining<=0: raise TimeoutError("session budget exhausted")
    env={"PATH":os.defpath,"LANG":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1",
         "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"}
    proc=subprocess.run(argv,input=data,text=True,capture_output=True,cwd=ROOT,
                        env=env,timeout=min(60,remaining),check=True)
    return json.loads(proc.stdout)

def choose(context,deadline):
    exe=shutil.which("swipl")
    if exe is None: raise RuntimeError("SWI-Prolog required")
    answer=invoke([exe,"-q","-s",str(PL),"-g","offline_frontier:cli","-t","halt"],
                  deadline,json.dumps(context))
    if answer["policy"] not in POLICIES or not isinstance(answer["reason"],str):
        raise ValueError("invalid policy receipt")
    return answer

def config(max_jobs,probe_cost,cpu_cost,unresolved_cost):
    import math
    if type(max_jobs) is not int or not 1<=max_jobs<=len(GRID):
        raise ValueError("max_jobs must be 1..36")
    if not all(math.isfinite(v) and 0<=v<=100000 for v in (probe_cost,cpu_cost,unresolved_cost)) or unresolved_cost==0:
        raise ValueError("invalid costs")
    return dict(schema=SCHEMA,scope="synthetic_development_only",
                max_jobs=max_jobs,probe_cost=probe_cost,cpu_cost=cpu_cost,
                unresolved_cost=unresolved_cost,probe_budget=A.BUDGET,
                source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES})

def context(cfg,records,size):
    return dict(size=size,probe_cost=cfg["probe_cost"],cpu_cost=cfg["cpu_cost"],
                unresolved_cost=cfg["unresolved_cost"],history=[
                    {k:r[k] for k in ("size","policy","terminal","cpu_seconds","probes")}
                    for r in records if r["size"]==size])

def restore(folder,cfg,deadline):
    records=[]
    for i,(size,seed) in enumerate(GRID[:cfg["max_jobs"]]):
        path=folder/f"case-{i:03d}.json"
        intent=folder/f"intent-{i:03d}.json"
        if not path.exists():
            # Never replay an ambiguous interrupted dispatch.
            if intent.exists(): return records,"interrupted_dispatch_review"
            if any(folder.glob("case-*.json")) and len(list(folder.glob("case-*.json")))!=len(records):
                raise ValueError("noncontiguous case history")
            return records,None
        obj=read(path)
        prior=read(intent)
        ctx=context(cfg,records,size)
        if (prior["context_sha256"]!=A.digest(ctx) or prior["index"]!=i or
            prior["size"]!=size or prior["seed"]!=seed or
            obj["intent_sha256"]!=A.digest(prior)):
            raise ValueError("receipt/context mismatch")
        # Replay the actual Prolog choice against the prior measured context.
        if choose(ctx,deadline)!=prior["decision"]:
            raise ValueError("decision replay mismatch")
        r=obj["result"]
        if (obj["result_sha256"]!=A.digest(r) or r["size"]!=size or
            r["seed"]!=seed or r["policy"]!=prior["decision"]["policy"] or
            r["probes"]!=len(r["events"]) or r["probes"]>A.BUDGET or
            r["terminal"] not in ("entailed","contradicted","unknown")):
            raise ValueError("invalid result binding")
        records.append(r)
    return records,None

def snapshot(folder,cfg,records,state):
    view=dict(schema=SCHEMA,scope=cfg["scope"],state=state,
              completed=len(records),max_jobs=cfg["max_jobs"],
              resolved=sum(r["terminal"]!="unknown" for r in records),
              unresolved=sum(r["terminal"]=="unknown" for r in records),
              probes=sum(r["probes"] for r in records),
              cpu_seconds=round(sum(r["cpu_seconds"] for r in records),6),
              history=[{k:r[k] for k in ("size","seed","policy","terminal","probes","cpu_seconds")} for r in records],
              execution_authority="none",physical_status="unknown",
              manifest_sha256=A.digest(cfg))
    A.atomic(folder/"status.json",view)
    return view

def run(folder,seconds=600,max_jobs=18,probe_cost=1.,cpu_cost=1.,unresolved_cost=10.):
    if not 1<=seconds<=28800: raise ValueError("session seconds must be 1..28800")
    cfg=config(max_jobs,probe_cost,cpu_cost,unresolved_cost)
    deadline=time.monotonic()+seconds
    folder.mkdir(parents=True,exist_ok=True)
    with lock(folder):
        manifest=folder/"manifest.json"
        if manifest.exists():
            if read(manifest)!=cfg: raise ValueError("manifest changed; use a fresh directory")
        else:
            if any(p.name!="owner.lock" for p in folder.iterdir()): raise ValueError("nonempty uninitialised folder")
            A.atomic(manifest,cfg)
        records,blocked=restore(folder,cfg,deadline)
        if blocked: return snapshot(folder,cfg,records,blocked)
        for i,(size,seed) in enumerate(GRID[:max_jobs]):
            if i<len(records): continue
            if time.monotonic()>=deadline: return snapshot(folder,cfg,records,"session_budget_exhausted")
            if (folder/"STOP").exists(): return snapshot(folder,cfg,records,"operator_stop")
            ctx=context(cfg,records,size)
            try:
                decision=choose(ctx,deadline)
            except (TimeoutError,subprocess.TimeoutExpired):
                return snapshot(folder,cfg,records,"session_budget_exhausted")
            intent=dict(index=i,size=size,seed=seed,context_sha256=A.digest(ctx),decision=decision)
            A.atomic(folder/f"intent-{i:03d}.json",intent)
            snapshot(folder,cfg,records,"running")
            try:
                result=invoke([sys.executable,"-B","-m","workbench.offline_frontier",
                               "episode",str(seed),str(size),decision["policy"]],deadline)
                if (result["size"]!=size or result["seed"]!=seed or
                    result["policy"]!=decision["policy"] or result["probes"]>A.BUDGET):
                    raise ValueError("worker receipt mismatch")
            except (subprocess.SubprocessError,TimeoutError,ValueError,KeyError) as exc:
                A.atomic(folder/"blocked.json",dict(index=i,error=type(exc).__name__))
                return snapshot(folder,cfg,records,"interrupted_dispatch_review")
            A.atomic(folder/f"case-{i:03d}.json",dict(intent_sha256=A.digest(intent),
                     result_sha256=A.digest(result),result=result))
            records.append(result)
            snapshot(folder,cfg,records,"checkpoint")
        return snapshot(folder,cfg,records,"frontier_exhausted")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True)
    r=s.add_parser("run");r.add_argument("folder",type=Path)
    r.add_argument("--seconds",type=int,default=600);r.add_argument("--max-jobs",type=int,default=18)
    r.add_argument("--probe-cost",type=float,default=1.);r.add_argument("--cpu-cost",type=float,default=1.)
    r.add_argument("--unresolved-cost",type=float,default=10.)
    e=s.add_parser("episode");e.add_argument("seed",type=int);e.add_argument("size",type=int,choices=SIZES)
    e.add_argument("policy",choices=POLICIES)
    a=p.parse_args(argv)
    if a.action=="episode":
        if (a.size,a.seed) not in GRID: p.error("unregistered episode")
        result=A.episode(a.seed,a.size,a.policy);result["probes"]=len(result["events"])
    else:
        result=run(a.folder,a.seconds,a.max_jobs,a.probe_cost,a.cpu_cost,a.unresolved_cost)
    print(json.dumps(result,allow_nan=False))
if __name__=="__main__": main()
