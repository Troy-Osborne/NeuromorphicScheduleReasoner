"""Matched synthetic optimiser tournament with isolated evaluation seeds.

No optimiser can access native execution, evidence gates or validation outcomes.
The conditional policy grammar is deliberately finite and data-only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import random
from statistics import mean
from workbench import strategy_pool as P

SCHEMA = "nsr.strategy_tournament/1"
METHODS = ("random", "combinatorial", "genetic", "pso")
PARAMETERS = ("importance", "uncertainty", "cheapness", "unvisited_group", "late_cheapness")
LIMIT = 8192


def example(pool=None):
    p=copy.deepcopy(pool if pool is not None else P.example())
    p["search"]={"method":"none","limit":0,"seed":0}
    seeds=[s for s in range(101,200) if s not in p["dev_seeds"]][:4]
    return dict(schema=SCHEMA,pool=p,methods=list(METHODS),search_seeds=[83,97],
                evaluations=4,evaluation_seeds=seeds)


def validate(s):
    P.require(type(s) is dict and set(s)=={"schema","pool","methods","search_seeds",
              "evaluations","evaluation_seeds"} and s["schema"]==SCHEMA,"Invalid tournament")
    p=P.validate(s["pool"])
    P.require(p["search"]["method"]=="none" and p["search"]["limit"]==0,
              "Tournament owns search; disable pool search")
    methods=s["methods"]
    P.require(type(methods) is list and 2<=len(methods)<=4 and all(m in METHODS for m in methods)
              and len(set(methods))==len(methods),"Choose 2–4 distinct optimisers")
    for key in ("search_seeds","evaluation_seeds"):
        seeds=s[key]
        P.require(type(seeds) is list and 2<=len(seeds)<=16 and
                  all(type(x) is int and 0<=x<=10**9 for x in seeds)
                  and len(set(seeds))==len(seeds),"Choose 2–16 unique "+key)
    P.require(not set(p["dev_seeds"]) & set(s["evaluation_seeds"]),
              "Development and evaluation seeds overlap")
    P.require(type(s["evaluations"]) is int and 1<=s["evaluations"]<=32,
              "Choose 1–32 additional evaluations per optimiser and search seed")
    P.require(trial_budget(s)<=LIMIT,"Tournament trial budget exceeded")
    return s


def trial_budget(s):
    p=s["pool"]
    arms=len(s["methods"])*len(s["search_seeds"])
    return len(p["benchmarks"])*(arms*(len(p["candidates"])+s["evaluations"])*len(p["dev_seeds"])
                                  +(arms+1)*len(s["evaluation_seeds"]))


def key(w):
    return tuple(x//math.gcd(*w) for x in w)


def domain():
    return [w for w in itertools.product(range(5),repeat=5)
            if any(w[:3]) and math.gcd(*w)==1]


def trial(w,b,seed,budget):
    remaining=budget
    tasks=P.tasks(b,seed)
    visited=set();trace=[]
    while True:
        eligible=[t for t in tasks if t["cost"]<=remaining]
        if not eligible:break
        # Two typed conditional rules, applied only to visible state.
        def priority(t):
            f=t["features"]
            return (sum(x*y for x,y in zip(w[:3],f))
                    +w[3]*(t["group"] not in visited)
                    +w[4]*f[2]*(2*remaining<=budget))
        t=max(eligible,key=lambda t:(priority(t),-t["id"]))
        tasks.remove(t);remaining-=t["cost"];visited.add(t["group"])
        trace.append(t)
    gain=sum(t["reward"] for t in trace);spent=budget-remaining
    return dict(benchmark=b,seed=seed,trace=trace,spent=spent,
                metrics=dict(gain=gain/24,coverage=len(visited)/4,
                             efficiency=gain/spent if spent else 0,budget_used=spent/budget))


def evaluate(w,p,seeds):
    rows=[trial(w,b,s,p["budget"]) for b in p["benchmarks"] for s in seeds]
    return dict(weights=list(w),trials=rows,metrics={k:mean(t["metrics"][k] for t in rows) for k in P.METRICS},
                objective=mean(P.score(t["metrics"],p["objective"]) for t in rows))


def best(records):
    return min(records,key=lambda x:(-x["objective"],tuple(x["weights"])))


def search(p,method,seed,count,emit,evaluate_fn=None):
    evaluate_fn=evaluate_fn or evaluate
    # p contains development seeds only. The evaluation seed list is not
    # passed to this function or to candidate generation.
    rng=random.Random(seed)
    records=[];seen=set();space=domain();history=[]
    def run(w,origin):
        emit(dict(event="candidate_intent",weights=list(w),origin=origin))
        result=evaluate_fn(w,p,p["dev_seeds"])
        records.append(result);seen.add(key(w))
        history.append(dict(weights=list(w),objective=result["objective"],
                            best_so_far=best(records)["objective"],origin=origin))
        emit(dict(event="candidate_outcome",result=result,origin=origin))
        return result
    for c in p["candidates"]:
        run(c["weights"]+[0,0],dict(method="human",name=c["name"]))
    # Quantised PSO: four persistent particles with continuous position and
    # velocity, projected into the finite legal integer policy domain.
    particles=[dict(x=[float(x) for x in records[i%len(records)]["weights"]],
                    v=[0.0]*5,pbest=records[i%len(records)]) for i in range(4)]
    for i in range(count):
        w=None;origin={"method":method}
        if method=="combinatorial":
            w=next(x for x in space if key(x) not in seen)
        elif method=="random":
            w=rng.choice([x for x in space if key(x) not in seen])
        elif method=="genetic":
            elite=sorted(records,key=lambda x:(-x["objective"],tuple(x["weights"])))[:4]
            for _ in range(32):
                a,b=rng.choices(elite,k=2)
                z=[rng.choice((x,y)) for x,y in zip(a["weights"],b["weights"])]
                j=rng.randrange(5);z[j]=min(4,max(0,z[j]+rng.choice((-1,1))))
                if any(z[:3]) and key(z) not in seen:
                    w=z;origin["parents"]=[a["weights"],b["weights"]];break
        elif method=="pso":
            particle=particles[i%4];g=best(records)["weights"];local=particle["pbest"]["weights"]
            for j in range(5):
                v=.6*particle["v"][j]+1.2*rng.random()*(local[j]-particle["x"][j])+1.2*rng.random()*(g[j]-particle["x"][j])
                particle["v"][j]=max(-4,min(4,v))
                particle["x"][j]=max(0,min(4,particle["x"][j]+particle["v"][j]))
            z=[round(x) for x in particle["x"]]
            origin["particle"]=i%4
            if any(z[:3]) and key(z) not in seen:w=z
        if w is None:
            w=rng.choice([x for x in space if key(x) not in seen])
            origin["fallback"]="distinct_random"
            if method=="pso":
                particle["x"]=[float(x) for x in w];particle["v"]=[0.0]*5
        result=run(w,origin)
        if method=="pso" and result["objective"]>particle["pbest"]["objective"]:
            particle["pbest"]=result
    return dict(winner=best(records),history=history,evaluations=len(records),
                fallback_count=sum("fallback" in h["origin"] for h in history))


def contrast(p,a,b):
    # Explicit alignment; benchmark families share seeds and are not pooled
    # as independent samples. Retain individual paired differences.
    aa={(t["benchmark"],t["seed"]):t for t in a["trials"]}
    bb={(t["benchmark"],t["seed"]):t for t in b["trials"]}
    P.require(len(aa)==len(a["trials"]) and len(bb)==len(b["trials"]) and aa.keys()==bb.keys(),"Unmatched trials")
    by={}
    for family in p["benchmarks"]:
        rows=[dict(seed=s,delta={k:bb[(f,s)]["metrics"][k]-t["metrics"][k] for k in P.METRICS})
              for (f,s),t in aa.items() if f==family]
        by[family]=dict(n=len(rows),mean_delta={k:mean(t["delta"][k] for t in rows) for k in P.METRICS},pairs=rows)
    return by


def experiment(study,journal=lambda e:None,evaluate_fn=None):
    evaluate_fn=evaluate_fn or evaluate
    s=validate(copy.deepcopy(study));p=s["pool"]
    ident=P.digest(s)
    journal(dict(event="freeze",study=s,study_sha256=ident,
                 sources={f.name:hashlib.sha256(f.read_bytes()).hexdigest()
                          for f in (Path(__file__),Path(P.__file__))}))
    arms=[]
    for method in s["methods"]:
        for seed in s["search_seeds"]:
            def emit(e):journal(dict(e,optimiser=method,search_seed=seed,study_sha256=ident))
            outcome=search(p,method,seed,s["evaluations"],emit,evaluate_fn)
            arms.append(dict(method=method,search_seed=seed,**outcome))
    # Selection for EVERY optimiser completes before evaluation starts.
    frozen=[dict(method=a["method"],search_seed=a["search_seed"],weights=a["winner"]["weights"])
            for a in arms]
    journal(dict(event="evaluation_freeze",study_sha256=ident,selected=frozen,
                 evaluation_seeds=s["evaluation_seeds"]))
    baseline=next(c for c in p["candidates"] if c["name"]==p["baseline"])
    baseline_weights=baseline["weights"]+[0,0]
    journal(dict(event="evaluation_intent",study_sha256=ident,role="baseline",weights=baseline_weights))
    reference=evaluate_fn(baseline_weights,p,s["evaluation_seeds"])
    journal(dict(event="evaluation_outcome",study_sha256=ident,role="baseline",result=reference))
    for a in arms:
        role=dict(method=a["method"],search_seed=a["search_seed"])
        journal(dict(event="evaluation_intent",study_sha256=ident,role=role,weights=a["winner"]["weights"]))
        e=evaluate_fn(a["winner"]["weights"],p,s["evaluation_seeds"])
        journal(dict(event="evaluation_outcome",study_sha256=ident,role=role,result=e))
        a["evaluation"]=e
        a["paired"]=contrast(p,reference,e)
    summary=[dict(method=m,search_replicates=len(s["search_seeds"]),
                  mean_development=mean(a["winner"]["objective"] for a in arms if a["method"]==m),
                  mean_evaluation=mean(a["evaluation"]["objective"] for a in arms if a["method"]==m),
                  mean_evaluation_delta=mean(a["evaluation"]["objective"]-reference["objective"] for a in arms if a["method"]==m),
                  total_fallbacks=sum(a["fallback_count"] for a in arms if a["method"]==m),
                  evaluations_per_search=len(p["candidates"])+s["evaluations"]) for m in s["methods"]]
    return dict(schema="nsr.strategy_tournament_result/1",study_sha256=ident,study=s,
                scope="synthetic_seed_disjoint_evaluation",physical_status="unknown",
                trial_budget=trial_budget(s),summary=summary,baseline=reference,arms=arms,
                warning="Disjoint seeds, not proven fresh: results are synthetic and repeated search seeds share evaluation tasks. No native promotion or independent real-world validation.")


def main(argv=None):
    from experiments.experiment_batch import read
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("study",type=Path);a.add_argument("output",type=Path)
    args=a.parse_args(argv)
    s=validate(read(args.study))
    args.output.mkdir(parents=True,exist_ok=False)
    with (args.output/"ledger.jsonl").open("x",encoding="utf-8") as log:
        def journal(e):
            log.write(json.dumps(e,allow_nan=False)+"\n");log.flush();os.fsync(log.fileno())
        result=experiment(s,journal)
    with (args.output/"result.json").open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print("Tournament complete; review synthetic evaluation and search lineage.")


if __name__=="__main__":
    main()
