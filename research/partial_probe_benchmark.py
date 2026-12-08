"""Paired masked-table benchmark. Simulated probes, not neural evidence."""
from __future__ import annotations
import argparse
import copy
import json
import random
import time
from pathlib import Path
from modal import composite_contract as C
from modal.partial_composite import assess, observe, validate

def fixture(seed):
    rng = random.Random(seed)
    # A chain with fan-out and shared component keys; all atomic tables exact in oracle.
    registry = [{"key":k,"arity":2,"table":t} for k,t in
                [("and",[0,0,0,1]),("or",[0,1,1,1]),("xor",[0,1,1,0])]]
    nodes = []
    for i in range(6):
        args = [{"input":rng.choice(C.PORTS)} if i == 0 or rng.random()<.4
                else {"out":"n"+str(rng.randrange(i))} for _ in range(2)]
        nodes.append(dict(id="n"+str(i),key=rng.choice(registry)["key"],args=args))
    oracle = dict(schema=C.SCHEMA,id="masked-"+str(seed),registry=registry,nodes=nodes,
                  output={"out":"n5"},expected_table=[0]*16,context="synthetic",
                  physical_obligations=[])
    oracle["expected_table"] = C.execute(oracle)["observed_table"]
    partial = copy.deepcopy(oracle)
    for k,i in rng.sample([(k,i) for k in range(3) for i in range(4)], 5):
        partial["registry"][k]["table"][i] = None
    return oracle, partial, sorted(rng.sample(range(16),4))

def trial(seed, policy):
    oracle, partial, rows = fixture(seed)
    truth = {e["key"]:e["table"] for e in oracle["registry"]}
    events = []
    start = time.process_time()
    while True:
        report = assess(partial, rows, rank=policy=="targeted")
        if report["verdict"] != "unknown":
            break
        unknown = sorted(validate(partial))
        if not unknown:
            break
        if policy=="targeted":
            probe = report["probes"][0]
            k,i = probe["key"],probe["row"]
        else:
            k,i = unknown[0]
        bit = truth[k][i]
        events.append(dict(key=k,row=i,observed=bit,
                           before_unknown=sum(report["rows"][j]["verdict"]=="unknown" for j in rows)))
        partial = observe(partial,k,i,bit)
    return dict(seed=seed,policy=policy,target_rows=rows,probes=len(events),
                events=events,verdict=report["verdict"],
                remaining_unknown=report["unknown_component_rows"],
                cpu_seconds=time.process_time()-start)

def run(count=12):
    if not 1 <= count <= 64:
        raise ValueError("count must be 1..64")
    records = [trial(seed, policy) for seed in range(count)
               for policy in ("targeted","lexicographic")]
    return dict(schema="nsr.partial_probe_benchmark/1",scope="synthetic_development_only",
                records=records,totals={p:sum(x["probes"] for x in records if x["policy"]==p)
                for p in ("targeted","lexicographic")},
                false_entailments=sum(x["verdict"]!="entailed" for x in records))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--count",type=int,default=12)
    a=p.parse_args()
    result=run(a.count)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="records"}))

if __name__=="__main__":
    main()
