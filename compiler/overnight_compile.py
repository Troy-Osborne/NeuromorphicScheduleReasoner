"""Single-worker resumable compiler research campaign, without LLM or network."""
from __future__ import annotations
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from compiler import goal_compile as G, model as M, planner as P, verifier as V
from compiler import reuse_screen as R
from experiments import experiment_batch as B
from modal import boolean_composites as L, composite_contract as C

SCHEMA="nsr.compiler_night/1"

def atomic(path,obj):
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        try:
            json.dump(obj,f,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno());f.close()
            os.replace(temp,path)
        finally:temp.unlink(missing_ok=True)

def cases(profile):
    if profile=="native":
        return [dict(kind="reuse",seed=s,amplitude=a) for s,a in itertools.product(R.SEEDS,R.AMPS)]
    if profile not in ("smoke","vps"):raise ValueError("Unknown profile")
    registry,_=L.check_library()
    names=["parity4","full_adder_carry","mux_pair_parity","equal2","mux2","xor_from_nand","full_adder_sum","equal_from_xor"]
    factors=list(itertools.product(names,(2,4,6),(2,4),(2,8,32),(8,32)))
    if profile=="smoke":factors=[("parity4",4,4,32,32),("parity4",2,4,32,32),("parity4",2,4,32,8)]
    # Each case compares budgets on the same nested reference component.
    return [dict(kind="schedule",component=n,capacity=c,storage=s,ttl=t,deadline=d) for n,c,s,t,d in factors]

def spec(case):
    registry,_=L.check_library();entry=registry[case["component"]]
    route=dict(schema=C.SCHEMA,id=entry["key"],registry=[entry],
        nodes=[dict(id="root",key=entry["key"],args=[{"input":p} for p in C.PORTS[:entry["arity"]]])],
        output={"out":"root"},expected_table=[entry["table"][i//(2**(4-entry["arity"]))] for i in range(16)],
        context="compiler_budget_screen_v1",physical_obligations=[])
    return dict(schema=M.SCHEMA,world=entry["key"],capacity=case["capacity"],
        storage_capacity=case["storage"],deadline=case["deadline"],route=route,
        timing=dict(slots=2,construct=1,execute=1,transfer=1,ttl=case["ttl"]))

def sources(profile):
    paths=[Path(__file__),Path(R.__file__)]
    result=G.pins()|{p.relative_to(G.ROOT).as_posix():B.sha(p) for p in paths}
    result.update({"compiler/"+k:v for k,v in M.source_pins().items() if k in ("model.py","planner.py","verifier.py")})
    if profile=="native":result.update(R.pins())
    return result

def config(profile,limit):
    grid=cases(profile)
    if limit is not None:
        if not 1<=limit<=len(grid):raise ValueError("Case limit outside profile")
        grid=grid[:limit]
    return dict(schema=SCHEMA,profile=profile,cases=grid,source_sha256=sources(profile),
                scope="exploratory_decoded_bit_rf_reuse" if profile=="native" else "exact_boolean_reference_only")

def asset(folder):
    root=folder/"compiled-or"
    if not root.exists():
        summary=G.compile_goal(root,"or4",2,32)
    else:summary=C.read(root/"summary.json")
    if summary["status"]!="compiled":raise ValueError("OR4 compilation failed")
    p=root/(summary["asset_id"]+".json")
    G.verify_asset(C.read(p))
    return p

def evaluate(case,folder,remaining):
    start=time.monotonic()
    if case["kind"]=="schedule":
        s=spec(case)
        try:serial=V.verify(P.compile_schedule(s))
        except ValueError:serial=None
        report,m=G.prolog_compile(s)
        if report["status"] not in ("found","budget_exhausted","no_schedule_within_model"):
            raise ValueError("Unexpected solver result")
        if m is None and serial is not None and report["status"]=="no_schedule_within_model":
            raise ValueError("Solver rejected independently verified serial schedule")
        result=dict(status=report["status"],manifest=m,serial_ticks=None if serial is None else serial["result_at"])
        if m is not None:
            verified=V.verify(m)
            if serial is not None and verified["result_at"]>serial["result_at"]:
                raise ValueError("Solver returned slower schedule than serial baseline")
            result.update(ticks=verified["result_at"],peak_slots=verified["peak_compute_slots"],
                          peak_storage=verified["peak_intermediate_bits"],correct_rows=len(verified["rows"]))
    else:
        a=asset(folder);p=folder/"active-native.json"
        # An interrupted uncommitted result is never accepted: replay the same
        # deterministic experiment in a fresh temporary path on resume.
        p.unlink(missing_ok=True)
        env=dict(os.environ,OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
        subprocess.run([sys.executable,"-B","-m","compiler.reuse_screen",str(a),str(p),
             "--seed",str(case["seed"]),"--amplitude",str(case["amplitude"])],
             cwd=G.ROOT,env=env,check=True,timeout=min(600,remaining),stdout=subprocess.DEVNULL)
        raw=C.read(p);checked=R.verify(C.read(a),raw)
        result=dict(status="measured",raw=raw,verification=checked)
        p.unlink()
    return dict(case=case,result=result,wall_seconds=round(time.monotonic()-start,3))

def check(record,case,folder):
    if record["case"]!=case:raise ValueError("Case identity changed")
    r=record["result"]
    if case["kind"]=="schedule":
        s=spec(case)
        try:serial=V.verify(P.compile_schedule(s))["result_at"]
        except ValueError:serial=None
        if r["serial_ticks"]!=serial:raise ValueError("Serial baseline changed")
        if r["status"]=="found":
            m=r["manifest"];v=V.verify(m)
            if (m["spec"]!=s or (r["ticks"],r["peak_slots"],r["peak_storage"],r["correct_rows"])!=
                (v["result_at"],v["peak_compute_slots"],v["peak_intermediate_bits"],16)):
                raise ValueError("Schedule receipt mismatch")
        elif r["status"] not in ("budget_exhausted","no_schedule_within_model") or r["manifest"] is not None:
            raise ValueError("Unexpected solver status")
        elif r["status"]=="no_schedule_within_model" and serial is not None:
            raise ValueError("Contradictory feasibility claim")
    else:
        raw=r["raw"]
        if (r["status"]!="measured" or raw["seed"]!=case["seed"] or raw["amplitude"]!=case["amplitude"]
            or R.verify(C.read(asset(folder)),raw)!=r["verification"]):
            raise ValueError("Native receipt mismatch")
    return r

def restore(folder,cfg):
    records=[]
    for i,case in enumerate(cfg["cases"]):
        path=folder/f"case-{i:04d}.json"
        if not path.exists():break
        obj=C.read(path)
        if obj["sha256"]!=M.digest(obj["record"]):raise ValueError("Receipt digest mismatch")
        check(obj["record"],case,folder);records.append(obj["record"])
    if len(list(folder.glob("case-*.json")))!=len(records):raise ValueError("Noncontiguous history")
    return records

def status(folder,cfg,records,state):
    results=[r["result"] for r in records]
    summary=dict(schema=SCHEMA,scope=cfg["scope"],state=state,completed=len(records),
        planned=len(cfg["cases"]),outcomes=dict(Counter(r["status"] for r in results)),
        faster_than_serial=sum(r["status"]=="found" and r["serial_ticks"] is not None and r["ticks"]<r["serial_ticks"] for r in results),
        feasible_when_serial_failed=sum(r["status"]=="found" and r["serial_ticks"] is None for r in results),
        native={a:dict(correct=sum(r["verification"]["arms"][a]["correct"] for r in results if r["status"]=="measured"),
                       trials=sum(r["verification"]["arms"][a]["trials"] for r in results if r["status"]=="measured"),
                       stage_errors=sum(r["verification"]["arms"][a]["stage_errors"] for r in results if r["status"]=="measured"))
                for a in R.ARMS},
        wall_seconds=sum(r["wall_seconds"] for r in records),physical_status="unknown",updated_at=time.time())
    atomic(folder/"status.json",summary);return summary

def run(folder,profile,hours,limit=None):
    if not 0<hours<=8:raise ValueError("Choose up to 8 hours")
    if shutil.which("swipl") is None:raise ValueError("SWI-Prolog required")
    deadline=time.monotonic()+hours*3600
    cfg=config(profile,limit)
    folder.mkdir(parents=True,exist_ok=True)
    with B.lock(folder):
        mp=folder/"manifest.json"
        if mp.exists():
            if C.read(mp)!=cfg:raise ValueError("Campaign changed: use a new directory or original options/revision")
        else:
            if any(p.name!="batch.lock" for p in folder.iterdir()):raise ValueError("Uninitialized nonempty folder")
            atomic(mp,cfg)
        records=restore(folder,cfg)
        for i,case in enumerate(cfg["cases"][len(records):],len(records)):
            remaining=deadline-time.monotonic()
            if (folder/"STOP").exists():return status(folder,cfg,records,"operator_stop")
            if remaining<(60 if profile=="native" else 20):return status(folder,cfg,records,"session_budget_exhausted")
            if shutil.disk_usage(folder).free<128*1024**2:return status(folder,cfg,records,"low_disk")
            status(folder,cfg,records,"running")
            try:record=evaluate(case,folder,remaining)
            except subprocess.TimeoutExpired:
                return status(folder,cfg,records,"worker_timeout_retry_pending")
            if sources(profile)!=cfg["source_sha256"]:raise ValueError("Source changed during campaign")
            check(record,case,folder)
            atomic(folder/f"case-{i:04d}.json",dict(record=record,sha256=M.digest(record)))
            records.append(record)
            print(f"{len(records)}/{len(cfg['cases'])}: {record['result']['status']}",flush=True)
        return status(folder,cfg,records,"frontier_exhausted")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    r=sub.add_parser("run");r.add_argument("folder",type=Path);r.add_argument("--profile",choices=["smoke","vps","native"],default="vps")
    r.add_argument("--hours",type=float,default=8);r.add_argument("--limit",type=int)
    s=sub.add_parser("status");s.add_argument("folder",type=Path)
    v=sub.add_parser("verify");v.add_argument("folder",type=Path)
    a=p.parse_args();folder=a.folder.resolve()
    if a.action=="run":result=run(folder,a.profile,a.hours,a.limit)
    elif a.action=="status":result=C.read(folder/"status.json")
    else:
        with B.lock(folder):
            cfg=C.read(folder/"manifest.json")
            if config(cfg["profile"],len(cfg["cases"]))!=cfg:raise ValueError("Manifest/source mismatch")
            records=restore(folder,cfg)
            result=dict(verified=len(records),planned=len(cfg["cases"]),scope=cfg["scope"],
                note="Positive schedules and native raw records rechecked; negative solver claims not proof-checked.")
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
