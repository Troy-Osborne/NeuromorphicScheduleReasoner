"""Bounded multigenerational improvement of synthetic experiment selection.

A fixed evaluator, frozen seed schedule and two matched lineages. The adaptive
lineage learns which candidate generator to use from past acceptance receipts.
No generated code, capability grants, live fleet changes or neural promotion.
"""
from __future__ import annotations
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import itertools
import json
from pathlib import Path
import random
import shutil
import subprocess
import time

from compiler.overnight_compile import atomic
from experiments import experiment_batch as B
from workbench import strategy_pool as S
from research import generation_verify as V

ROOT=Path(__file__).resolve().parents[1]
PL=Path(__file__).with_name("generation_policy.pl")
SCHEMA="nsr.generational_research/1"
METHODS=("local","axis","wide")
LIMIT=4
# Public, disjoint, deterministic panels, not secret holdouts.
DEV=6
ACCEPT=12
FINAL=32

def config(generations,seed):
    if type(generations) is not int or not 1<=generations<=64 or type(seed) is not int or not 0<=seed<=999:
        raise ValueError("Choose 1..64 generations and campaign seed 0..999")
    return dict(schema=SCHEMA,scope="synthetic_development_only",generations=generations,seed=seed,
        source_sha256={p.relative_to(ROOT).as_posix():B.sha(p) for p in
        (Path(__file__),PL,Path(V.__file__),Path(S.__file__),ROOT/"compiler/overnight_compile.py",Path(B.__file__))},
        parent=V.PARENT,methods=list(METHODS),candidates_per_lineage=LIMIT,budget=V.BUDGET,
        acceptance="mean_delta>=1/200; each_benchmark_delta>=-1/100",
        physical_status="unknown",execution_authority="none")

def panel_seeds(cfg,g):
    base=10000000+cfg["seed"]*10000+g*100
    return list(range(base,base+DEV)),list(range(base+20,base+20+ACCEPT))

def final_seeds(cfg):
    base=10000000+cfg["seed"]*10000+9000
    return list(range(base,base+FINAL))

def canon(w):
    return tuple(S.distinct_key(w))

def candidates(parent,method,seed,g):
    V.check_weights(parent)
    if method not in METHODS:raise ValueError("Unknown candidate generator")
    rng=random.Random(seed*1000+g)
    all_weights=sorted({canon(w) for w in itertools.product(range(5),repeat=3) if any(w)})
    def distance(w):return sum(abs(a-b) for a,b in zip(canon(parent),w))
    # Compare generators under the same candidate evaluation budget.
    rng.shuffle(all_weights)
    if method=="local":all_weights.sort(key=distance)
    elif method=="axis":all_weights.sort(key=lambda w:(sum(a!=b for a,b in zip(canon(parent),w)),distance(w)))
    # wide keeps the random permutation; all methods exclude the parent.
    return [list(w) for w in all_weights if w!=canon(parent)][:LIMIT]

def decide(history,g):
    p=subprocess.run(["swipl","-q","-s",str(PL),"-g","generation_policy:cli","-t","halt"],
        input=json.dumps(dict(generation=g,history=history)),text=True,capture_output=True,
        check=True,timeout=10)
    r=json.loads(p.stdout)
    if r["method"] not in METHODS or r["execution_authority"]!="none":raise ValueError("Invalid Prolog decision")
    return r

def lineage(parent,method,cfg,g,produce):
    dev,accept=panel_seeds(cfg,g)
    proposals=candidates(parent,method,cfg["seed"],g)
    rows=[dict(weights=w,development=V.panel(w,dev,produce)) for w in proposals]
    # Freeze one candidate using only the development panel.
    picked=min(rows,key=lambda r:(-V.mean(r["development"]),r["weights"]))["weights"]
    parent_panel=V.panel(parent,accept,produce)
    child_panel=V.panel(picked,accept,produce)
    decision=V.acceptance(parent_panel,child_panel)
    return dict(parent=parent,method=method,development=rows,selected=picked,
        parent_evaluation=parent_panel,challenger_evaluation=child_panel,acceptance=decision,
        retained=picked if decision["accepted"] else parent)

def prior(records):
    if not records:return V.PARENT,V.PARENT,[]
    return records[-1]["adaptive"]["retained"],records[-1]["fixed"]["retained"],[
        dict(method=r["adaptive"]["method"],accepted=r["adaptive"]["acceptance"]["accepted"]) for r in records]

def generation(cfg,records,produce):
    g=len(records);adaptive,fixed,history=prior(records)
    choice=decide(history,g)
    return dict(generation=g,parent_receipt=B.digest(records[-1]) if records else None,
        manifest_sha256=B.digest(cfg),method_knowledge=history,decision=choice,
        adaptive=lineage(adaptive,choice["method"],cfg,g,produce),
        fixed=lineage(fixed,"local",cfg,g,produce),
        physical_status="unknown",execution_authority="none")

def restore(folder,cfg):
    records=[]
    for g in range(cfg["generations"]):
        path=folder/f"generation-{g:03}.json"
        if not path.exists():break
        stored=B.read(path)
        if stored!=generation(cfg,records,False):
            raise ValueError("Generation receipt failed independent replay")
        records.append(stored)
    if len(list(folder.glob("generation-*.json")))!=len(records):raise ValueError("Noncontiguous generation history")
    return records

def summary(folder,cfg,records,state):
    a,f,h=prior(records)
    methods={m:dict(attempted=sum(r["method"]==m for r in h),
        accepted=sum(r["method"]==m and r["accepted"] for r in h)) for m in METHODS}
    result=dict(schema=SCHEMA,scope=cfg["scope"],state=state,completed=len(records),
        planned=cfg["generations"],adaptive_policy=a,fixed_generator_policy=f,
        adaptive_acceptances=sum(r["adaptive"]["acceptance"]["accepted"] for r in records),
        fixed_acceptances=sum(r["fixed"]["acceptance"]["accepted"] for r in records),
        method_knowledge=methods,latest_receipt=B.digest(records[-1]) if records else None,
        physical_status="unknown",execution_authority="none")
    if state=="complete":
        seeds=final_seeds(cfg)
        panels={k:V.panel(w,seeds) for k,w in (("initial",V.PARENT),("adaptive",a),("fixed_generator",f))}
        final=dict(seeds=seeds,panels=panels,
            scores={k:float(V.mean(v)) for k,v in panels.items()},
            adaptive_vs_initial=V.acceptance(panels["initial"],panels["adaptive"]),
            adaptive_vs_fixed=V.acceptance(panels["fixed_generator"],panels["adaptive"]))
        fp=folder/"final-evaluation.json"
        if fp.exists():
            if B.read(fp)!=final:raise ValueError("Final evaluation changed")
        else:atomic(fp,final)
        result["final_scores"]=final["scores"]
        result["adaptive_beats_fixed_gate"]=final["adaptive_vs_fixed"]["accepted"]
    atomic(folder/"status.json",result)
    return result

def run(folder,generations,seed,hours):
    if not 0<hours<=8:raise ValueError("Choose up to 8 hours")
    if not shutil.which("swipl"):raise ValueError("SWI-Prolog required")
    deadline=time.monotonic()+hours*3600
    cfg=config(generations,seed)
    folder.mkdir(parents=True,exist_ok=True)
    with B.lock(folder):
        mp=folder/"manifest.json"
        if mp.exists():
            if B.read(mp)!=cfg:raise ValueError("Manifest/source drift; use original checkout/options")
        else:
            if any(p.name!="batch.lock" for p in folder.iterdir()):raise ValueError("Uninitialized nonempty folder")
            atomic(mp,cfg)
        records=restore(folder,cfg)
        for g in range(len(records),generations):
            if (folder/"STOP").exists():return summary(folder,cfg,records,"operator_stop")
            if time.monotonic()>=deadline:return summary(folder,cfg,records,"session_budget_exhausted")
            if shutil.disk_usage(folder).free<128*1024**2:return summary(folder,cfg,records,"low_disk")
            r=generation(cfg,records,True)
            if config(generations,seed)!=cfg:raise ValueError("Source drift during generation")
            # Replay full proposal, choice and all panels before committing.
            if r!=generation(cfg,records,False):raise ValueError("Independent replay mismatch")
            atomic(folder/f"generation-{g:03}.json",r);records.append(r)
            print(f"Generation {g+1}/{generations}: {r['decision']['method']}; accepted={r['adaptive']['acceptance']['accepted']}",flush=True)
            summary(folder,cfg,records,"checkpoint")
        return summary(folder,cfg,records,"complete")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    r=sub.add_parser("run");r.add_argument("folder",type=Path)
    r.add_argument("--generations",type=int,default=24);r.add_argument("--seed",type=int,default=0)
    r.add_argument("--hours",type=float,default=8)
    for action in ("status","verify"):
        q=sub.add_parser(action);q.add_argument("folder",type=Path)
    a=p.parse_args();folder=a.folder.resolve()
    if a.action=="run":result=run(folder,a.generations,a.seed,a.hours)
    elif a.action=="status":result=B.read(folder/"status.json")
    else:
        with B.lock(folder):
            cfg=B.read(folder/"manifest.json")
            if cfg!=config(cfg["generations"],cfg["seed"]):raise ValueError("Source drift")
            records=restore(folder,cfg)
            result=summary(folder,cfg,records,"complete" if len(records)==cfg["generations"] else "verified_checkpoint")
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
