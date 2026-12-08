"""Budgeted, adaptive, synthetic research episodes; no neural or physical claims."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import os
import random
import time
from pathlib import Path
from modal import composite_contract as C
from modal import partial_composite as P

SCHEMA = "nsr.adaptive_partial_campaign/2"
POLICIES = ("targeted", "random", "lexicographic")
SIZES = (6, 16, 32)
BUDGET = 5
EXACT_LIMIT = 4
SEEDS = tuple(range(120, 126))
SOURCES = (Path(__file__), Path(P.__file__), Path(C.__file__))

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def fixture(seed, size):
    if size not in SIZES:
        raise ValueError("unsupported graph size")
    rng = random.Random(seed*100+size)
    tables = [[0,0,0,1],[0,1,1,1],[0,1,1,0],[1,1,1,0],
              [1,0,0,1],[0,0,1,0]]
    registry = [dict(key="g"+str(i),arity=2,table=t) for i,t in enumerate(tables)]
    nodes=[]
    for i in range(size):
        # Ensure a backbone, with independent side inputs and shared specialist keys.
        a={"input":rng.choice(C.PORTS)} if i==0 else {"out":"n"+str(i-1)}
        b={"input":rng.choice(C.PORTS)} if i<2 or rng.random()<.55 else {"out":"n"+str(rng.randrange(i))}
        nodes.append(dict(id="n"+str(i),key=rng.choice(registry)["key"],args=[a,b]))
    oracle=dict(schema=C.SCHEMA,id="episode-"+str(seed)+"-"+str(size),registry=registry,
                nodes=nodes,output={"out":"n"+str(size-1)},expected_table=[0]*16,
                context="synthetic_static",physical_obligations=[])
    actual=C.execute(oracle)["observed_table"]
    rows=sorted(rng.sample(range(16),4))
    oracle["expected_table"]=list(actual)
    # Include incompatible requested goals, not just goals constructed to succeed.
    if seed%2:
        oracle["expected_table"][rng.choice(rows)]^=1
    model=copy.deepcopy(oracle)
    missing=6 if size==6 else 10 if size==16 else 14
    for k,i in rng.sample([(k,i) for k in range(len(registry)) for i in range(4)],missing):
        model["registry"][k]["table"][i]=None
    return oracle,model,rows

def verdict(model, rows, rank=False):
    return P.assess(model,rows,rank=rank,exact_limit=EXACT_LIMIT)

def unknown_rows(report):
    return sum(report["rows"][i]["verdict"]=="unknown" for i in report["target_rows"])

def episode(seed,size,policy,budget=BUDGET):
    if policy not in POLICIES or type(budget) is not int or not 0<=budget<=24:
        raise ValueError("invalid episode policy/budget")
    oracle,model,rows=fixture(seed,size)
    initial=copy.deepcopy(model)
    truth={e["key"]:e["table"] for e in oracle["registry"]}
    actual=C.execute(oracle)["observed_table"]
    goal_matches=all(actual[i]==model["expected_table"][i] for i in rows)
    rng=random.Random(seed*1000+size)
    events=[]
    start=time.process_time()
    while True:
        report=verdict(model,rows,rank=policy=="targeted")
        # Oracle only checks soundness and supplies the selected simulated measurement.
        # The selector sees the partial model, goals and remaining budget, never truth.
        if any(actual[i] not in row["possible"] for i,row in enumerate(report["rows"])):
            raise AssertionError("unsound bound")
        if report["verdict"]!="unknown" or len(events)>=budget:
            break
        missing=sorted(P.validate(model))
        if not missing:
            raise AssertionError("unknown with no unresolved entries")
        if policy=="targeted":
            selected=report["probes"][0]
            key,row=selected["key"],selected["row"]
            rationale="maximize worst-case ambiguity reduction, then heuristic mean"
        else:
            key,row=rng.choice(missing) if policy=="random" else missing[0]
            selected=None
            rationale=policy+" baseline"
        # Freeze predictions for both possible observations before revealing the oracle bit.
        alternatives=[]
        for bit in (0,1):
            next_report=verdict(P.observe(model,key,row,bit),rows)
            alternatives.append(dict(bit=bit,verdict=next_report["verdict"],
                                     unresolved=unknown_rows(next_report)))
        event=dict(step=len(events),prior_model_sha256=digest(model),key=key,row=row,
                   rationale=rationale,ranking=selected,alternatives=alternatives,
                   unresolved_before=unknown_rows(report))
        observed=truth[key][row]
        model=P.observe(model,key,row,observed)
        event.update(observed=observed,next_model_sha256=digest(model))
        events.append(event)
    terminal=report["verdict"]
    if (terminal=="entailed" and not goal_matches) or (terminal=="contradicted" and goal_matches):
        raise AssertionError("unsound terminal conclusion")
    return dict(seed=seed,size=size,policy=policy,budget=budget,target_rows=rows,
                initial_model=initial,final_model=model,events=events,
                terminal=terminal,stop_reason="sufficient_model_knowledge" if terminal!="unknown" else "budget_exhausted",
                goal_matches_oracle=goal_matches,remaining_unknown=report["unknown_component_rows"],
                unresolved_targets=unknown_rows(report),cpu_seconds=time.process_time()-start)

def summarize(records):
    totals={}
    for policy in POLICIES:
        subset=[x for x in records if x["policy"]==policy]
        totals[policy]=dict(episodes=len(subset),probes=sum(len(x["events"]) for x in subset),
                            resolved=sum(x["terminal"]!="unknown" for x in subset),
                            entailed=sum(x["terminal"]=="entailed" for x in subset),
                            contradicted=sum(x["terminal"]=="contradicted" for x in subset),
                            unresolved=sum(x["terminal"]=="unknown" for x in subset),
                            retained_unknown=sum(x["remaining_unknown"] for x in subset),
                            cpu_seconds=round(sum(x["cpu_seconds"] for x in subset),4))
    return totals

def atomic(path,value):
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(value,f,sort_keys=True,allow_nan=False,indent=2)
        f.write("\n"); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)

def campaign(folder, smoke=False):
    # Fresh output directory; individual case records survive a later interruption.
    folder.mkdir(parents=True,exist_ok=False)
    seeds=SEEDS[:1] if smoke else SEEDS
    sizes=SIZES[:1] if smoke else SIZES
    manifest=dict(schema=SCHEMA,scope="synthetic_development_only",seeds=list(seeds),
                  sizes=list(sizes),policies=list(POLICIES),budget=BUDGET,exact_limit=EXACT_LIMIT,
                  sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES})
    atomic(folder/"manifest.json",manifest)
    records=[]
    for size in sizes:
        for seed in seeds:
            for policy in POLICIES:
                record=episode(seed,size,policy)
                atomic(folder/("case-%d-%d-%s.json"%(size,seed,policy)),record)
                records.append(record)
            atomic(folder/"progress.json",dict(manifest_sha256=digest(manifest),complete=len(records),
                   expected=len(sizes)*len(seeds)*len(POLICIES),totals=summarize(records)))
    summary=dict(schema=SCHEMA,scope=manifest["scope"],manifest_sha256=digest(manifest),
                 complete=len(records),totals=summarize(records),
                 record_sha256=[digest(x) for x in records],
                 physical_status="unknown",execution_authority="none")
    atomic(folder/"summary.json",summary)
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--smoke",action="store_true")
    a=p.parse_args()
    print(json.dumps(campaign(a.folder,a.smoke),allow_nan=False))

if __name__=="__main__":
    main()
