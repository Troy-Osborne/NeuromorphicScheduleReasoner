"""Goal -> known reference capabilities -> Prolog schedule -> verified reusable asset.

The optional OR backend is an actual RF simulator screen; it is not temporal
neural execution. The symbolic temporal asset grants no physical authority.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from compiler import model as M, planner as P, verifier as V
from modal import boolean_composites as L, composite_contract as C

ROOT=Path(__file__).resolve().parents[1]
SCHED=ROOT/"compiler/schedule_fd.pl"
SYNTH=ROOT/"modal/composite_synthesis.py"


def goal_request(goal):
    library,_=L.check_library()
    if goal=="or4":
        registry=[dict(key="or_v1",arity=2,table=[0,1,1,1])]
        target=[int(any(row)) for row in C.DOMAIN]
    elif goal=="parity4":
        registry=[library["xor"]]
        target=[sum(row)%2 for row in C.DOMAIN]
    elif goal=="and4":
        registry=[library["and"]]
        target=[int(all(row)) for row in C.DOMAIN]
    else: raise ValueError("Unsupported example goal")
    return dict(schema="nsr.composite_synthesis/1",id=goal,registry=registry,
        target=target,inputs=list(C.PORTS),allow_constants=False,max_nodes=3,
        max_evaluations=50000,context="declared_reference_goal_v1")


def write(path,obj):
    with path.open("x",encoding="utf-8") as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write("\n")


def prolog_compile(spec):
    graph=M.expand(spec)
    if len(graph["nodes"])>32: raise ValueError("Prolog backend limited to 32 expanded instances")
    # Bound the solver's time and separate exhaustion from proved infeasibility.
    data=dict(graph=graph,spec=spec)
    proc=subprocess.run(["swipl","-q","-s",str(SCHED),"-g","schedule_fd:cli","-t","halt"],
        input=json.dumps(data,allow_nan=False),capture_output=True,text=True,check=True,timeout=15)
    result=json.loads(proc.stdout)
    if result["status"]!="found": return result,None
    body=dict(schema=M.MANIFEST,scope="exact_boolean_temporal_reference_only",
        physical_status="unknown",spec=deepcopy(spec),spec_sha256=M.digest(spec),
        sources=M.source_pins(),graph=graph,stages=result["stages"],result_at=result["result_at"],
        policy="swipl_clpfd_bounded_minimum_makespan")
    manifest=dict(id=M.digest(body),**body)
    V.verify(manifest)
    return result,manifest


def pins():
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__).resolve(),SCHED,SYNTH,Path(L.__file__).resolve(),Path(C.__file__).resolve())}


def asset_body(request,route,manifest):
    result=V.verify(manifest)
    if (route!=manifest["spec"]["route"] or route["expected_table"]!=request["target"]
        or route["registry"]!=request["registry"] or route["id"]!=request["id"]
        or route["context"]!=request["context"] or len(route["nodes"])>request["max_nodes"]):
        raise ValueError("Goal/route mismatch")
    wires=[route["output"]]+[w for n in route["nodes"] for w in n["args"]]
    if any(("input" in w and w["input"] not in request["inputs"])
           or ("const" in w and not request["allow_constants"]) for w in wires):
        raise ValueError("Route exceeds goal input policy")
    return dict(schema="nsr.compiled_goal_asset/1",scope="exact_boolean_temporal_reference_only",
        physical_status="unknown",execution_authority="none",goal=request,route=route,
        schedule=manifest,verification=result,source_sha256=pins())


def verify_asset(asset):
    request=asset["goal"]
    if request!=goal_request(request["id"]):raise ValueError("Unknown goal specification")
    body=asset_body(request,asset["route"],asset["schedule"])
    expected=dict(id=M.digest(body),**body)
    if M.digest(expected)!=M.digest(asset):raise ValueError("Asset content or source drift")
    return body["verification"]


def compile_goal(folder,goal,capacity,deadline):
    request=goal_request(goal)
    folder.mkdir(parents=True,exist_ok=False)
    write(folder/"goal.json",request)
    subprocess.run([sys.executable,str(SYNTH),str(folder/"goal.json"),str(folder/"synthesis.json")],
        cwd=ROOT,check=True,timeout=30)
    result=C.read(folder/"synthesis.json")
    if result["status"]!="found":
        summary=dict(status=result["status"],scope="exact_boolean_reference_only")
        write(folder/"summary.json",summary);return summary
    route=result["candidate"]
    if result["request"]!=request or not C.execute(route)["prediction_matches"]:
        raise ValueError("Invalid synthesis result")
    write(folder/"route.json",route)
    spec=dict(schema=M.SCHEMA,world=goal,capacity=capacity,storage_capacity=8,deadline=deadline,
              timing=dict(slots=2,construct=1,execute=1,transfer=1,ttl=64),route=route)
    report,manifest=prolog_compile(spec)
    if manifest is None:
        write(folder/"summary.json",report);return report
    write(folder/"schedule.json",manifest)
    body=asset_body(request,route,manifest);asset=dict(id=M.digest(body),**body)
    verified=verify_asset(asset)
    write(folder/(asset["id"]+".json"),asset)
    try: serial=V.verify(P.compile_schedule(spec))
    except ValueError: serial=None
    summary=dict(status="compiled",scope=body["scope"],physical_status="unknown",
        goal=goal,asset_id=asset["id"],nodes=len(route["nodes"]),correct_rows=len(verified["rows"]),
        prolog_ticks=verified["result_at"],serial_ticks=None if serial is None else serial["result_at"],
        peak_slots=verified["peak_compute_slots"],permanent_slots=verified["permanent_compute_slots"],
        peak_storage=verified["peak_intermediate_bits"])
    if goal=="or4":
        # Existing physical backend accepts OR2 DAGs with an internal cut.
        for n in route["nodes"]:
            for i,w in enumerate(n["args"]):
                if "out" in w:
                    summary["native_screen"]=dict(cut_target=n["id"],cut_port=i,
                        note="static RF simulation only, not the scheduled temporal execution")
                    break
            if "native_screen" in summary:break
    write(folder/"summary.json",summary)
    return summary


def native_screen(folder):
    from research import physical_or_evidence as E
    summary=C.read(folder/"summary.json")
    if summary.get("status")!="compiled" or summary.get("goal")!="or4":
        raise ValueError("Only the compiled OR4 route has a supported native backend")
    ident=summary["asset_id"]
    if not isinstance(ident,str) or len(ident)!=64 or any(c not in "0123456789abcdef" for c in ident):
        raise ValueError("Invalid asset ID")
    asset=C.read(folder/(ident+".json"))
    verify_asset(asset)
    if C.read(folder/"route.json")!=asset["route"]:raise ValueError("Route drift")
    if asset["id"]!=ident or asset["goal"]["id"]!="or4":raise ValueError("Asset identity mismatch")
    cut=next(( (node["id"],i) for node in asset["route"]["nodes"] for i,w in enumerate(node["args"]) if "out" in w),None)
    n=summary["native_screen"]
    if cut!=(n["cut_target"],n["cut_port"]):raise ValueError("Cut selection changed")
    out=folder/"native.json"
    if not out.exists():
        subprocess.run([sys.executable,str(ROOT/"research/physical_or_v1.py"),
            str(folder/"route.json"),str(out),"--cut-target",n["cut_target"],
            "--cut-port",str(n["cut_port"]),"--split","smoke","--modes","fixed8"],
            cwd=ROOT,check=True,timeout=180)
    raw=C.read(out)
    if raw["graph"]!=asset["route"] or raw["cut"]!=[n["cut_target"],n["cut_port"]] or raw["modes"]!=["fixed8"] or raw["split"]!="smoke":
        raise ValueError("Native screen identity mismatch")
    verified=E.verify(raw)
    result=dict(scope="exploratory_static_rf_simulation",physical_status="unknown",
                asset_id=asset["id"],native_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
                verification=verified,correct=sum(t["passed"] for t in raw["trials"]),
                trials=len(raw["trials"]),temporal_neural_execution=False)
    p=folder/"native-verification.json"
    if p.exists():
        if C.read(p)!=result:raise ValueError("Conflicting native receipt")
    else:write(p,result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    c=sub.add_parser("compile");c.add_argument("folder",type=Path);c.add_argument("--goal",choices=["or4","parity4","and4"],default="or4")
    c.add_argument("--capacity",type=int,choices=[2,4,6],default=4);c.add_argument("--deadline",type=int,choices=range(1,65),default=32)
    v=sub.add_parser("verify");v.add_argument("asset",type=Path)
    n=sub.add_parser("native");n.add_argument("folder",type=Path)
    a=p.parse_args()
    result=compile_goal(a.folder.resolve(),a.goal,a.capacity,a.deadline) if a.action=="compile" else verify_asset(C.read(a.asset)) if a.action=="verify" else native_screen(a.folder.resolve())
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__": main()
