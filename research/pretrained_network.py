"""Data-only pretrained ANN and signed-rate spike-code skill importer.

Independently replay stored weights, labels and finite evaluation. No pickle,
arbitrary executable code, or native resonant-frequency equivalence claim.
"""
from __future__ import annotations
import argparse
import math
from pathlib import Path
import json
from research import adapter_contract as A, controller_assets as S

SCHEMA="nsr.pretrained_network/1"
TICKS=(16,32,64,128)

def finite(x,bound=100):
    return type(x) in (int,float) and math.isfinite(x) and abs(x)<=bound

def validate(a):
    A.fields(a,"schema kind scope name session nodes ticks metrics physical_status execution_authority")
    A.require(a["schema"]==SCHEMA and a["kind"]=="ann_signed_rate_network" and
        a["scope"]=="learned_development_only" and a["physical_status"]=="unknown" and a["execution_authority"]=="none","invalid scope")
    A.require(type(a["name"]) is str and 0<len(a["name"].strip())<=len(a["name"])<=80,"invalid name")
    s=a["session"];A.fields(s,"version seed size rows")
    A.require(s["version"]==1 and A.integer(s["seed"],0,2**32-1) and A.integer(s["size"],2,32),"invalid settings")
    A.require(type(s["rows"]) is list and 2<=len(s["rows"])<=1000,"invalid examples")
    seen={};labels=set()
    for r in s["rows"]:
        A.fields(r,"x y label split")
        A.require(finite(r["x"],1) and finite(r["y"],1) and A.integer(r["label"],0,1) and r["split"] in ("teach","check"),"invalid example")
        point=(r["x"],r["y"]);v=(r["label"],r["split"])
        A.require(seen.setdefault(point,v)==v,"conflicting point or split")
        if r["split"]=="teach":labels.add(r["label"])
    A.require(labels=={0,1},"both classes required")
    A.require(type(a["nodes"]) is list and len(a["nodes"])==s["size"]+1,"network size")
    for i,n in enumerate(a["nodes"]):
        A.fields(n,"parents weights bias")
        p=n["parents"];w=n["weights"]
        A.require(type(p) is list and 1<=len(p)<=34 and all(A.integer(k,0,i+1) for k in p)
            and len(set(p))==len(p) and type(w) is list and len(w)==len(p) and all(finite(x) for x in w)
            and finite(n["bias"]),"invalid network topology or weight")
    A.require(type(a["ticks"]) is int and a["ticks"] in TICKS,"invalid window")
    return a

def activate(z,last):
    if not last:return math.tanh(z)
    return 1/(1+math.exp(-z)) if z>=0 else math.exp(z)/(1+math.exp(z))

def count(x,ticks):
    n=math.floor(abs(max(-1,min(1,x)))*ticks+.5)
    return -n if x<0 else n

def predict(a,x,y,mode):
    A.require(finite(x,1) and finite(y,1) and mode in ("ann","snn"),"invalid inputs")
    ticks=a["ticks"]
    values=[x,y] if mode=="ann" else [count(x,ticks)/ticks,count(y,ticks)/ticks]
    for i,n in enumerate(a["nodes"]):
        z=n["bias"]
        for p,w in zip(n["parents"],n["weights"]):z+=values[p]*w
        v=activate(z,i==len(a["nodes"])-1)
        values.append(v if mode=="ann" else count(v,ticks)/ticks)
    return values[-1]

def metrics(a):
    out={s:dict(total=0,ann=0,snn=0,agreement=0) for s in ("teach","check")}
    for r in a["session"]["rows"]:
        x,y=r["x"],r["y"];v=out[r["split"]]
        ann=int(predict(a,x,y,"ann")>=.5);snn=int(predict(a,x,y,"snn")>=.5)
        v["total"]+=1;v["ann"]+=int(ann==r["label"]);v["snn"]+=int(snn==r["label"]);v["agreement"]+=int(ann==snn)
    return out

def verify(a):
    validate(a);actual=metrics(a)
    A.require(A.canonical(actual)==A.canonical(a["metrics"]),"independent prediction replay disagrees")
    return actual

def import_asset(a,library):
    report=verify(a)
    asset=dict(schema="nsr.skill_asset/1",kind="pretrained_signed_rate_network",
        scope="learned_development_only",network=a,network_sha256=A.content_id(a),
        evaluation=report,physical_status="unknown",execution_authority="none",
        interface=dict(inputs=["x","y"],input_range=[-1,1],output="class_probability_or_rate",
                       output_range=[0,1],encoding="float",clock="event_sequence"))
    return S.store(library,asset)

def read_skill(path):
    s=A.read(path)
    A.fields(s,"schema kind scope network network_sha256 evaluation physical_status execution_authority interface")
    A.require(s["schema"]=="nsr.skill_asset/1" and s["kind"]=="pretrained_signed_rate_network" and
        s["scope"]=="learned_development_only" and s["physical_status"]=="unknown" and
        s["execution_authority"]=="none" and s["network_sha256"]==A.content_id(s["network"]),"invalid skill")
    A.require(s["evaluation"]==verify(s["network"]),"skill evaluation mismatch")
    A.require(s["interface"]==dict(inputs=["x","y"],input_range=[-1,1],output="class_probability_or_rate",
        output_range=[0,1],encoding="float",clock="event_sequence"),"invalid interface")
    A.require(path.stem==A.content_id(s),"skill file identity mismatch")
    return s

def probe(a):
    # Explicit discrete endpoint projection for Prolog reference experiments.
    # This is exhaustive on four endpoints only, never a continuous-domain proof.
    verify(a)
    rows=[dict(inputs=[x,y],ann=int(predict(a,x,y,"ann")>=.5),
               snn=int(predict(a,x,y,"snn")>=.5)) for x in (-1,1) for y in (-1,1)]
    return dict(schema="nsr.learned_endpoint_projection/1",network_sha256=A.content_id(a),
        scope="frozen_model_four_endpoints_only",rows=rows,
        registry_entry=dict(key="learned-"+A.content_id(a),arity=2,table=[r["snn"] for r in rows]),
        physical_status="unknown",execution_authority="none",review_status="unreviewed",
        native_rf_status="not_converted")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    i=sub.add_parser("import");i.add_argument("network",type=Path);i.add_argument("library",type=Path)
    v=sub.add_parser("verify");v.add_argument("network",type=Path)
    q=sub.add_parser("predict");q.add_argument("skill",type=Path);q.add_argument("x",type=float);q.add_argument("y",type=float)
    t=sub.add_parser("project");t.add_argument("skill",type=Path)
    a=p.parse_args()
    if a.action=="import":result=dict(path=str(import_asset(A.read(a.network),a.library)))
    elif a.action=="verify":result=verify(A.read(a.network))
    else:
        n=read_skill(a.skill)["network"]
        result=probe(n) if a.action=="project" else dict(ann=predict(n,a.x,a.y,"ann"),snn=predict(n,a.x,a.y,"snn"))
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
