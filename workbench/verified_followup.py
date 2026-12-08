"""Follow up independently replayed V1 episodes, without LLM or physical promotion."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time
from research import adaptive_partial_campaign as A
from research import verified_partial as V
from workbench import offline_frontier as F

PL=Path(__file__).with_name("followup_policy.pl")
SCHEMA="nsr.verified_followup/1"

def decide(options,remaining,deadline):
    exe=shutil.which("swipl")
    if not exe: raise RuntimeError("SWI-Prolog required")
    return F.invoke([exe,"-q","-s",str(PL),"-g","followup_policy:cli","-t","halt"],deadline,
                    json.dumps(dict(options=options,remaining=remaining)))

def follow(record,budget,deadline):
    receipt=V.verify(record)
    model=record["final_model"]; rows=record["target_rows"]
    oracle,_,_=A.fixture(record["seed"],record["size"])
    truth={e["key"]:e["table"] for e in oracle["registry"]}
    events=[]
    for remaining in range(budget,0,-1):
        v,n=V.state(model,rows)
        if v!="unknown": break
        proposals=V.options(model,rows)
        choice=decide(proposals,remaining,deadline)
        p=next((p for p in proposals if (p["key"],p["row"])==(choice["key"],choice["row"])),None)
        if p is None: raise ValueError("unregistered choice")
        key,row=p["key"],p["row"]
        before=A.digest(model)
        bit=truth[key][row]
        model=V.put(model,key,row,bit)
        new_v,new_n=V.state(model,rows)
        if p["alternatives"][bit]!={"bit":bit,"verdict":new_v,"unresolved":new_n}:
            raise ValueError("branch replay mismatch")
        events.append(dict(prior_model_sha256=before,choice=choice,
                           alternatives=p["alternatives"],observed=bit,
                           next_model_sha256=A.digest(model),terminal=new_v))
    v,n=V.state(model,rows)
    return dict(receipt=receipt,seed=record["seed"],size=record["size"],initial_terminal=record["terminal"],
                terminal=v,remaining_unknown=len(V.unknown(model)),unresolved_targets=n,
                final_model=model,events=events)

def run(source,output,max_cases=18,budget=3,seconds=600):
    if not 1<=max_cases<=36 or not 1<=budget<=3 or not 1<=seconds<=28800: raise ValueError("invalid limit")
    # Only accepted local frontier schema, fixed source revision and manifest.
    manifest=F.read(source/"manifest.json")
    cfg=F.config(manifest["max_jobs"],manifest["probe_cost"],manifest["cpu_cost"],manifest["unresolved_cost"])
    if manifest!=cfg: raise ValueError("source manifest/revision mismatch")
    deadline=time.monotonic()+seconds
    with F.lock(source):
        records,blocked=F.restore(source,cfg,deadline)
        if blocked: raise ValueError("source interrupted; review required")
        if not records: raise ValueError("no source evidence")
        # Verify all selected inputs before producing derived knowledge.
        selected=records[:max_cases]
        receipts=[V.verify(r) for r in selected]
        output.mkdir(parents=True,exist_ok=False)
        pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),PL,Path(V.__file__))}
        A.atomic(output/"manifest.json",dict(schema=SCHEMA,scope=manifest["scope"],source_manifest_sha256=A.digest(manifest),
                 inputs=receipts,budget=budget,sources=pins))
        results=[]
        for i,r in enumerate(selected):
            if time.monotonic()>=deadline or (output/"STOP").exists(): break
            if r["terminal"]!="unknown": continue
            item=follow(r,budget,deadline)
            A.atomic(output/f"followup-{i:03d}.json",item)
            results.append(item)
        report=dict(schema=SCHEMA,scope=manifest["scope"],verified_inputs=len(receipts),
                    unresolved_inputs=sum(r["terminal"]=="unknown" for r in selected),
                    followups=len(results),newly_resolved=sum(x["terminal"]!="unknown" for x in results),
                    additional_probes=sum(len(x["events"]) for x in results),
                    results=[dict(seed=x["seed"],size=x["size"],terminal=x["terminal"],
                                  evidence_sha256=A.digest(x)) for x in results],
                    physical_status="unknown",execution_authority="none")
        A.atomic(output/"summary.json",report)
        return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--max-cases",type=int,default=18);p.add_argument("--budget",type=int,default=3)
    p.add_argument("--seconds",type=int,default=600)
    a=p.parse_args()
    print(json.dumps(run(a.source,a.output,a.max_cases,a.budget,a.seconds),allow_nan=False))
if __name__=="__main__": main()
