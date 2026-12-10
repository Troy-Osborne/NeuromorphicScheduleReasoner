"""One reusable RF OR2 circuit, with explicit decoded-bit handoff.

Persistent versus reset state, not continuous analog inter-stage wiring.
The existing held-carrier measurement is unchanged.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
from compiler import goal_compile as G, model as M, verifier as V
from modal import composite_contract as C

SCHEMA="nsr.rf_reuse_screen/1"
SEEDS=(910,911,912,913,914,915,916,917)
AMPS=(0.3,0.6,1.0)
ARMS=("reset","persistent")

def pins():
    paths=[Path(__file__),G.ROOT/"experiments/functional_discovery_v0.py",
           G.ROOT/"experiments/functional_discovery_evidence.py",
           G.ROOT/"research/shadow_state.py",G.ROOT/"symplectic_rf.py"]
    import hashlib
    return {p.relative_to(G.ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

def plan(asset):
    G.verify_asset(asset)
    if asset["goal"]["id"]!="or4" or asset["schedule"]["spec"]["capacity"]!=2:
        raise ValueError("Use a serial-capacity OR4 compiled asset")
    graph=asset["schedule"]["graph"]
    stages={s["id"]:s for s in asset["schedule"]["stages"]}
    ordered=sorted(graph["nodes"],key=lambda n:(stages[n["id"]]["execute"],n["id"]))
    if len(ordered)!=3 or any(n["table"]!=[0,1,1,1] for n in ordered):
        raise ValueError("Only three OR2 instances supported")
    return ordered,graph["output"]

def args_for(node,env,values):
    return [V.value(w,env,values) for w in node["args"]]

def produce(asset,seed,amp):
    if seed not in SEEDS or amp not in AMPS: raise ValueError("Unregistered context")
    ordered,output=plan(asset)
    import torch
    from experiments.functional_discovery_v0 import build_snapshot,measure
    from research.shadow_state import state_hash
    torch.set_num_threads(1)
    base=build_snapshot((2.,2.),seed)
    def row_trial(row,arm):
        env=dict(zip(C.PORTS,row));values={};events=[]
        def invoke(s,n):
            args=args_for(n,env,values);before=state_hash(s)
            m=measure(s,*args,amp)
            values[n["id"]]=m["y"]
            events.append(dict(id=n["id"],inputs=args,counts=m["spike_counts"],
                 before=before,after=state_hash(s)))
        if arm=="persistent":
            with base.branch() as s:
                for n in ordered:invoke(s,n)
        else:
            for n in ordered:
                with base.branch() as s:invoke(s,n)
        return dict(events=events,output=V.value(output,env,values))
    trials=[dict(row=i,arm=arm,**row_trial(row,arm)) for i,row in enumerate(C.DOMAIN) for arm in ARMS]
    replay=[dict(row=5,arm=arm,**row_trial(C.DOMAIN[5],arm)) for arm in reversed(ARMS)]
    result=dict(schema=SCHEMA,scope="exploratory_decoded_bit_rf_reuse",asset_id=asset["id"],
        seed=seed,amplitude=amp,source_sha256=pins(),baseline=base.state_sha256,
        physical_status="unknown",trials=trials,replay=replay)
    verify(asset,result)
    return result

def verify(asset,raw):
    ordered,output=plan(asset)
    if (raw["schema"]!=SCHEMA or raw["scope"]!="exploratory_decoded_bit_rf_reuse"
        or raw["asset_id"]!=asset["id"] or raw["source_sha256"]!=pins()
        or raw["physical_status"]!="unknown" or raw["seed"] not in SEEDS or raw["amplitude"] not in AMPS):
        raise ValueError("Reuse screen identity mismatch")
    def sha(v):return isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) is not None
    if not sha(raw["baseline"]):raise ValueError("Missing baseline")
    expected=[(i,a) for i in range(16) for a in ARMS]
    if [(t["row"],t["arm"]) for t in raw["trials"]]!=expected:raise ValueError("Trial grid mismatch")
    totals={arm:dict(correct=0,trials=0,stage_errors=0) for arm in ARMS}
    for t in raw["trials"]:
        env=dict(zip(C.PORTS,C.DOMAIN[t["row"]]));values={};last=raw["baseline"]
        if len(t["events"])!=len(ordered):raise ValueError("Incomplete stage grid")
        for n,e in zip(ordered,t["events"]):
            args=args_for(n,env,values);counts=e["counts"]
            if (e["id"]!=n["id"] or e["inputs"]!=args or not sha(e["after"])
                or e["before"]!=(last if t["arm"]=="persistent" else raw["baseline"])
                or type(counts) is not list or len(counts)!=3
                or any(type(v) is not int or not 0<=v<=400 for v in counts)):
                raise ValueError("Invalid measured stage or state chain")
            bit=int(counts[2]>=8);values[n["id"]]=bit;last=e["after"]
            totals[t["arm"]]["stage_errors"]+=int(bit!=int(any(args)))
        bit=V.value(output,env,values)
        if type(t["output"]) is not int or t["output"]!=bit:raise ValueError("Decoded output mismatch")
        totals[t["arm"]]["correct"]+=int(bit==asset["route"]["expected_table"][t["row"]])
        totals[t["arm"]]["trials"]+=1
    if raw["replay"]!=[raw["trials"][11],raw["trials"][10]]:raise ValueError("Replay mismatch")
    return dict(scope=raw["scope"],seed=raw["seed"],amplitude=raw["amplitude"],arms=totals,
        physical_status="unknown",simulated_slots_per_active_specialist=3,
        persistent_specialist_instances_per_row=1,decoded_bit_handoff=True,
        analog_cascade=False,measured_schedule_timing=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("asset",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--seed",type=int,choices=SEEDS,required=True)
    p.add_argument("--amplitude",type=float,choices=AMPS,required=True)
    a=p.parse_args()
    if a.output.exists():raise FileExistsError(a.output)
    raw=produce(C.read(a.asset),a.seed,a.amplitude);G.write(a.output,raw)
    print(json.dumps(verify(C.read(a.asset),raw),indent=2))

if __name__=="__main__":main()
