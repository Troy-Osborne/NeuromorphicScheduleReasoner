"""Portable evidence-backed RF recipes and decoded-bit composite execution.

Keeps the V1 fitting protocol and all historical source pins unchanged.
A bundle includes the teacher, manifest, all fit receipts and confirmation.
Offline inspection does not import Torch; execution is explicit and bounded.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from research import rf_teacher_transfer as R, pretrained_network as P
from research import adapter_contract as A, controller_assets as S
from experiments import experiment_batch as B
from experiments import functional_discovery_evidence as E

SCHEMA="nsr.rf_skill_bundle/1"
SCOPE="exploratory_rf_simulation_teacher_endpoints"
CONTEXTS=((1950,.6),(1951,1.0))
ARMS=("reset","persistent")

def teacher_check(s):
    A.fields(s,"schema kind scope network network_sha256 evaluation physical_status execution_authority interface")
    n=s["network"]
    expected=dict(schema="nsr.skill_asset/1",kind="pretrained_signed_rate_network",
        scope="learned_development_only",network=n,network_sha256=A.content_id(n),
        evaluation=P.verify(n),physical_status="unknown",execution_authority="none",
        interface=dict(inputs=["x","y"],input_range=[-1,1],output="class_probability_or_rate",
                       output_range=[0,1],encoding="float",clock="event_sequence"))
    A.require(A.content_id(s)==A.content_id(expected),"Invalid teacher skill")
    return P.probe(n)

def checked_config(cfg,teacher):
    # The producer environment is provenance. Offline verification must not
    # pretend to have run the simulator on that environment.
    env=cfg["environment"]
    A.fields(env,"python torch numpy platform threads")
    A.require(all(A.text(env[k]) for k in ("python","torch","numpy","platform")) and A.integer(env["threads"],1,1),
              "Invalid environment")
    expected=dict(schema=R.SCHEMA,scope=SCOPE,teacher_skill_sha256=A.content_id(teacher),
        teacher=teacher_check(teacher),weights=[list(w) for w in R.WEIGHTS],
        training=[list(x) for x in R.TRAIN],confirmation=[list(x) for x in R.CHECK],
        profile="full",source_sha256=R.pins(),environment=env,
        physical_status="unknown",execution_authority="none")
    A.require(B.digest(cfg)==B.digest(expected),"Full profile or source identity differs")

def verify(bundle):
    A.fields(bundle,"schema kind scope teacher manifest fit confirmation physical_status execution_authority")
    A.require(bundle["schema"]==SCHEMA and bundle["kind"]=="rf_three_node_endpoint_bundle" and
        bundle["scope"]==SCOPE and bundle["physical_status"]=="unknown" and bundle["execution_authority"]=="none",
        "Invalid bundle scope")
    cfg=bundle["manifest"];checked_config(cfg,bundle["teacher"])
    fit=bundle["fit"]
    A.require(type(fit) is list and len(fit)==len(R.WEIGHTS),"Incomplete candidate history")
    for i,r in enumerate(fit):
        A.require(B.digest(r)==B.digest(R.training_receipt(cfg,i,r["panel"])),"Fit receipt changed")
    c=bundle["confirmation"]
    A.require(B.digest(c)==B.digest(R.confirmation_receipt(cfg,R.select(fit),c["panel"])),"Confirmation receipt changed")
    A.require(c["scoped_recipe_eligible"] is True,"Unqualified transfer")
    return dict(bundle_sha256=A.content_id(bundle),weights=c["weights"],
        table=cfg["teacher"]["registry_entry"]["table"],confirmation=c["scores"],
        physical_status="unknown",execution_authority="none",
        verification="offline raw-count and recorded replay consistency only")

def read(path):
    bundle=A.read(path)
    A.require(path.stem==A.content_id(bundle),"Bundle filename/content mismatch")
    verify(bundle)
    return bundle

def pack(skill,folder,library):
    with B.lock(folder):
        teacher=P.read_skill(skill)
        cfg=B.read(folder/"manifest.json")
        checked_config(cfg,teacher)
        fit=R.restore(folder,cfg)
        c=B.read(folder/"confirmation.json")
        bundle=dict(schema=SCHEMA,kind="rf_three_node_endpoint_bundle",scope=SCOPE,
            teacher=teacher,manifest=cfg,fit=fit,confirmation=c,physical_status="unknown",execution_authority="none")
        verify(bundle)
        A.require(len(A.canonical(bundle))<=A.MAX_JSON,"Bundle exceeds size limit")
        return S.store(library,bundle)

def plan(bundle,compiled):
    from compiler import goal_compile as G
    summary=verify(bundle)
    G.verify_asset(compiled)
    schedule=compiled["schedule"];graph=schedule["graph"]
    stages={s["id"]:s for s in schedule["stages"]}
    ordered=sorted(graph["nodes"],key=lambda n:(stages[n["id"]]["execute"],n["id"]))
    # One reusable specialist, no hidden symbolic fallback or alternate weights.
    A.require(schedule["spec"]["capacity"]==2 and 1<=len(ordered)<=8 and
        all(n["table"]==summary["table"] and len(n["args"])==2 for n in ordered),
        "Compiled serial-capacity route requires a different specialist")
    return ordered,graph["output"],summary

def execution_pins():
    from compiler import goal_compile as G, model as M
    return dict(transfer=R.pins(),compiler=G.pins(),model=M.source_pins(),
        bundle=B.sha(Path(__file__)),verifier=B.sha(R.ROOT/"compiler/verifier.py"))

def composite(bundle,compiled,seed,amp):
    from compiler import verifier as V
    from modal import composite_contract as C
    import torch
    from experiments.functional_discovery_v0 import build_snapshot,measure
    from research.shadow_state import state_hash
    ordered,out,summary=plan(bundle,compiled)
    A.require((seed,amp) in CONTEXTS,"Unregistered context")
    torch.set_num_threads(1)
    base=build_snapshot(tuple(summary["weights"]),seed)
    def row(i,arm):
        env=dict(zip(C.PORTS,C.DOMAIN[i]));values={};events=[]
        def stage(s,n):
            args=[V.value(w,env,values) for w in n["args"]]
            before=state_hash(s);m=measure(s,*args,amp)
            values[n["id"]]=m["y"]
            events.append(dict(id=n["id"],inputs=args,counts=m["spike_counts"],before=before,after=state_hash(s)))
        if arm=="persistent":
            with base.branch() as s:
                for n in ordered:stage(s,n)
        else:
            for n in ordered:
                with base.branch() as s:stage(s,n)
        return dict(row=i,arm=arm,events=events,output=V.value(out,env,values))
    raw=dict(schema="nsr.rf_bundle_composite/1",scope="decoded_bit_rf_simulation",
        bundle_sha256=summary["bundle_sha256"],compiled_id=compiled["id"],seed=seed,amplitude=amp,
        baseline=base.state_sha256,source_sha256=execution_pins(),environment=R.environment(),
        trials=[row(i,a) for i in range(16) for a in ARMS],replay=[row(5,a) for a in reversed(ARMS)],
        physical_status="unknown",execution_authority="none")
    verify_composite(bundle,compiled,raw)
    return raw

def verify_composite(bundle,compiled,raw):
    from compiler import verifier as V
    from modal import composite_contract as C
    ordered,out,summary=plan(bundle,compiled)
    A.fields(raw,"schema scope bundle_sha256 compiled_id seed amplitude baseline source_sha256 environment trials replay physical_status execution_authority")
    A.require(raw["schema"]=="nsr.rf_bundle_composite/1" and raw["scope"]=="decoded_bit_rf_simulation" and
        raw["bundle_sha256"]==summary["bundle_sha256"] and raw["compiled_id"]==compiled["id"] and
        (raw["seed"],raw["amplitude"]) in CONTEXTS and raw["source_sha256"]==execution_pins() and
        A.digest(raw["baseline"]) and raw["physical_status"]=="unknown" and raw["execution_authority"]=="none",
        "Composite identity mismatch")
    env=raw["environment"];A.fields(env,"python torch numpy platform threads")
    A.require(all(A.text(env[k]) for k in ("python","torch","numpy","platform")) and A.integer(env["threads"],1,1),
        "Invalid runtime environment")
    A.require([(t["row"],t["arm"]) for t in raw["trials"]]==[(i,a) for i in range(16) for a in ARMS],"Trial grid")
    totals={a:dict(correct=0,trials=0,stage_errors=0) for a in ARMS}
    for t in raw["trials"]:
        A.fields(t,"row arm events output")
        env=dict(zip(C.PORTS,C.DOMAIN[t["row"]]));values={};last=raw["baseline"]
        A.require(len(t["events"])==len(ordered),"Missing stages")
        for n,e in zip(ordered,t["events"]):
            A.fields(e,"id inputs counts before after")
            args=[V.value(w,env,values) for w in n["args"]]
            counts=e["counts"]
            A.require(e["id"]==n["id"] and e["inputs"]==args and
                type(counts) is list and len(counts)==3 and all(A.integer(v,0,E.MEASURE) for v in counts) and
                A.digest(e["after"]) and e["before"]==(last if t["arm"]=="persistent" else raw["baseline"]),
                "Stage or state chain mismatch")
            bit=int(counts[2]/E.MEASURE>=E.THRESHOLD);values[n["id"]]=bit;last=e["after"]
            totals[t["arm"]]["stage_errors"]+=int(bit!=summary["table"][2*args[0]+args[1]])
        output=V.value(out,env,values)
        A.require(A.integer(t["output"],0,1) and t["output"]==output,"Output does not follow measured bits")
        totals[t["arm"]]["correct"]+=int(output==compiled["route"]["expected_table"][t["row"]])
        totals[t["arm"]]["trials"]+=1
    A.require(B.digest(raw["replay"])==B.digest([raw["trials"][11],raw["trials"][10]]),"Replay mismatch")
    return dict(scope=raw["scope"],bundle_sha256=raw["bundle_sha256"],compiled_id=compiled["id"],
        seed=raw["seed"],amplitude=raw["amplitude"],arms=totals,
        actual_simulated_specialist_nodes=3,decoded_bit_handoff=True,
        analog_cascade=False,measured_schedule_timing=False,physical_status="unknown",execution_authority="none")

def reconstruct(bundle,output):
    summary=verify(bundle)
    if output.exists():raise FileExistsError(output)
    panel=R.measure_panel(summary["weights"],R.RECONSTRUCT,list(E.ARMS))
    rows=R.verify_panel(panel,summary["weights"],R.RECONSTRUCT,list(E.ARMS))
    result=dict(schema="nsr.rf_bundle_reconstruction/1",scope=SCOPE,bundle_sha256=summary["bundle_sha256"],
        environment=R.environment(),source_sha256=execution_pins(),contexts=[list(x) for x in R.RECONSTRUCT],
        panel=panel,scores=R.report(rows,summary["table"]),physical_status="unknown",execution_authority="none")
    B.write(output,result)
    return {k:v for k,v in result.items() if k!="panel"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True)
    q=s.add_parser("pack");q.add_argument("teacher",type=Path);q.add_argument("run",type=Path);q.add_argument("library",type=Path)
    q=s.add_parser("inspect");q.add_argument("bundle",type=Path)
    q=s.add_parser("reconstruct");q.add_argument("bundle",type=Path);q.add_argument("output",type=Path)
    for name in ("compose","verify-composite"):
        q=s.add_parser(name);q.add_argument("bundle",type=Path);q.add_argument("compiled",type=Path);q.add_argument("receipt",type=Path)
        if name=="compose":q.add_argument("--context",type=int,choices=range(len(CONTEXTS)),default=0)
    a=p.parse_args()
    if a.action=="pack":result=dict(path=str(pack(a.teacher,a.run,a.library)))
    else:
        bundle=read(a.bundle)
        if a.action=="inspect":result=verify(bundle)
        elif a.action=="reconstruct":result=reconstruct(bundle,a.output)
        else:
            from modal import composite_contract as C
            compiled=C.read(a.compiled)
            if a.action=="compose":
                if a.receipt.exists():raise FileExistsError(a.receipt)
                raw=composite(bundle,compiled,*CONTEXTS[a.context])
                result=verify_composite(bundle,compiled,raw);B.write(a.receipt,raw)
            else:result=verify_composite(bundle,compiled,A.read(a.receipt))
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
