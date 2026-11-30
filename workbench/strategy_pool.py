"""Bounded synthetic research-policy benchmark; never runs native experiments."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import math
import random
from pathlib import Path
from statistics import mean

SCHEMA = "nsr.strategy_pool/1"
FEATURES = ("importance","uncertainty","cheapness")
METRICS = ("gain","coverage","efficiency","budget_used")
BENCHMARKS = ("discrimination","broad_discovery","cost_pressure")
# Fixed task generation, independent of candidate weights. Only features are
# visible to the policy; latent reward is revealed when it selects a task.
PROFILES = {"discrimination":(.15,.7,.15), "broad_discovery":(.6,.3,.1),
            "cost_pressure":(.3,.2,.5)}
LIMIT = 4096


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),
                                     allow_nan=False).encode()).hexdigest()


def example():
    return dict(schema=SCHEMA,baseline="priority",candidates=[
        dict(name="priority",weights=[4,0,0]),
        dict(name="uncertainty",weights=[0,4,0]),
        dict(name="balanced",weights=[2,2,2])],
        benchmarks=list(BENCHMARKS),dev_seeds=[11,23,37,41],
        budget=24,objective=dict(gain=3,coverage=1,efficiency=1,budget_used=0),
        search=dict(method="grid",limit=12,seed=81))


def validate(p):
    require(type(p) is dict and set(p)=={"schema","baseline","candidates","benchmarks",
            "dev_seeds","budget","objective","search"} and p["schema"]==SCHEMA,
            "Invalid pool schema or fields")
    cs=p["candidates"]
    require(type(cs) is list and 2<=len(cs)<=16,"Choose 2–16 candidates")
    names=[]
    for c in cs:
        require(type(c) is dict and set(c)=={"name","weights"},"Invalid candidate")
        n,w=c["name"],c["weights"]
        require(type(n) is str and 1<=len(n)<=64 and n.isascii()
                and all(ch.isalnum() or ch in "_-" for ch in n),"Invalid name")
        require(type(w) is list and len(w)==3 and all(type(x) is int and 0<=x<=4 for x in w)
                and any(w),"Weights must be three integers 0–4, not all zero")
        names.append(n)
    require(len(set(names))==len(names) and p["baseline"] in names,"Duplicate names or missing baseline")
    # A scalar multiple induces exactly the same ranking. Allow it as an
    # explicit negative control, but expose the equivalence in the report.
    bs=p["benchmarks"]; seeds=p["dev_seeds"]
    require(type(bs) is list and 2<=len(bs)<=3 and all(b in BENCHMARKS for b in bs)
            and len(set(bs))==len(bs),"Choose 2–3 distinct benchmarks")
    require(type(seeds) is list and 2<=len(seeds)<=32
            and all(type(s) is int and 0<=s<=10**9 for s in seeds)
            and len(set(seeds))==len(seeds),"Choose 2–32 distinct development seeds")
    require(type(p["budget"]) is int and 4<=p["budget"]<=80,"Budget must be 4–80 units")
    o=p["objective"]
    require(type(o) is dict and set(o)==set(METRICS) and all(type(x) is int and 0<=x<=10 for x in o.values())
            and sum(o.values())>0,"Specify nonnegative integer objective weights")
    s=p["search"]
    require(type(s) is dict and set(s)=={"method","limit","seed"} and s["method"] in ("none","grid","genetic")
            and type(s["limit"]) is int and 0<=s["limit"]<=64
            and type(s["seed"]) is int and 0<=s["seed"]<=10**9,"Invalid search")
    require((len(cs)+s["limit"])*len(bs)*len(seeds)<=LIMIT,"Trial limit exceeded")
    return p


def tasks(benchmark,seed):
    rng=random.Random(seed)
    weights=PROFILES[benchmark]
    rows=[]
    for i in range(24):
        imp,unc=rng.random(),rng.random()
        cost=rng.randint(1,6)
        cheap=1-(cost-1)/5
        # Synthetic Bernoulli reward and hidden ground truth, fixed per task.
        chance=sum(a*b for a,b in zip(weights,(imp,unc,cheap)))
        reward=int(rng.random()<chance)
        rows.append(dict(id=i,features=[imp,unc,cheap],cost=cost,reward=reward,group=i%4))
    return rows


def trial(weights,benchmark,seed,budget):
    remaining=budget
    pool=tasks(benchmark,seed)
    trace=[]
    while True:
        eligible=[t for t in pool if t["cost"]<=remaining]
        if not eligible:
            break
        # Ranking uses only visible features, never latent reward.
        chosen=max(eligible,key=lambda t:(sum(a*b for a,b in zip(weights,t["features"])), -t["id"]))
        pool.remove(chosen);remaining-=chosen["cost"]
        trace.append(chosen)
    gain=sum(t["reward"] for t in trace)
    spent=budget-remaining
    metrics=dict(gain=gain/24,coverage=len({t["group"] for t in trace})/4,
                 efficiency=gain/spent if spent else 0,budget_used=spent/budget)
    return dict(benchmark=benchmark,seed=seed,metrics=metrics,spent=spent,
                gained=gain,trace=trace,scope="synthetic_development_only")


def score(metrics, objective):
    # Budget use is a cost, not a reward; all other metrics are higher-is-better.
    return sum(((-1 if k=="budget_used" else 1)*objective[k]*metrics[k])
               for k in METRICS)/sum(objective.values())


def evaluate(p, candidate):
    rows=[trial(candidate["weights"],b,s,p["budget"]) for b in p["benchmarks"] for s in p["dev_seeds"]]
    return dict(candidate=candidate, trials=rows, mean_metrics={k:mean(r["metrics"][k] for r in rows) for k in METRICS},
                objective=mean(score(r["metrics"],p["objective"]) for r in rows))


def compare(p, results):
    base=next(r for r in results if r["candidate"]["name"]==p["baseline"])
    paired=[]
    for result in results:
        if result is base: continue
        # Each contrast is within identical task seed, benchmark and budget.
        by={}
        for b in p["benchmarks"]:
            ds=[{k:y["metrics"][k]-x["metrics"][k] for k in METRICS}
                for x,y in zip(base["trials"],result["trials"]) if x["benchmark"]==b]
            by[b]=dict(n=len(ds),delta={k:mean(d[k] for d in ds) for k in METRICS},
                       pairs=ds)
        paired.append(dict(candidate=result["candidate"]["name"],baseline=p["baseline"],benchmarks=by))
    return paired


def distinct_key(w):
    g=math.gcd(*w)
    return tuple(x//g for x in w)


def experiment(pool, journal=lambda event:None):
    p=validate(pool)
    ident=digest(p)
    journal(dict(event="freeze",pool=p,pool_sha256=ident,
                 benchmark_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    results=[]; seen=set(); lineage=[]
    def run(c,parents,method):
        journal(dict(event="intent",candidate=c,parents=parents,method=method,
                     predicted="unknown",pool_sha256=ident))
        r=evaluate(p,c);results.append(r);seen.add(distinct_key(c["weights"]))
        lineage.append(dict(candidate=c["name"],parents=parents,method=method))
        journal(dict(event="outcome",result=r,pool_sha256=ident))
    for c in p["candidates"]:
        run(c,[],"human")
    rng=random.Random(p["search"]["seed"])
    grid=[w for w in itertools.product(range(5),repeat=3) if any(w)]
    rng.shuffle(grid)
    for i in range(p["search"]["limit"]):
        method=p["search"]["method"]
        if method=="none": break
        parents=[]
        if method=="genetic":
            elite=sorted(results,key=lambda r:(-r["objective"],r["candidate"]["name"]))[:4]
            a,b=rng.choices(elite,k=2)
            parents=[a["candidate"]["name"],b["candidate"]["name"]]
            proposal=None
            for _ in range(32):
                w=[rng.choice((x,y)) for x,y in zip(a["candidate"]["weights"],b["candidate"]["weights"])]
                j=rng.randrange(3);w[j]=min(4,max(0,w[j]+rng.choice((-1,1))))
                if any(w) and distinct_key(w) not in seen:
                    proposal=w;break
            if proposal is None: break
        else:
            proposal=next((list(w) for w in grid if distinct_key(w) not in seen),None)
            if proposal is None: break
        name=f"search-{i+1}"
        while name in {r["candidate"]["name"] for r in results}: name+="-x"
        run(dict(name=name,weights=proposal),parents,method)
    leaderboard=sorted([dict(candidate=r["candidate"],objective=r["objective"],metrics=r["mean_metrics"])
                        for r in results],key=lambda r:(-r["objective"],r["candidate"]["name"]))
    # Non-dominated on all reported metrics, not just the chosen scalar objective.
    def dominates(a,b):
        differences=[(a["metrics"][k]-b["metrics"][k])*(-1 if k=="budget_used" else 1) for k in METRICS]
        return all(x>=0 for x in differences) and any(x>0 for x in differences)
    pareto=[r["candidate"]["name"] for r in leaderboard if not any(dominates(s,r) for s in leaderboard)]
    return dict(schema="nsr.strategy_pool_result/1",pool=p,pool_sha256=ident,
                scope="synthetic_development_only",physical_status="unknown",
                leaderboard=leaderboard,pareto=pareto,paired=compare(p,results),lineage=lineage,
                equivalent_policies=[{"weights_ratio":list(key),"names":[r["candidate"]["name"] for r in results
                                     if distinct_key(r["candidate"]["weights"])==key]}
                                     for key in sorted(seen)
                                     if sum(distinct_key(r["candidate"]["weights"])==key for r in results)>1],
                results=results,warning="Selection uses development seeds; no independent validation or promotion.")


def main(argv=None):
    import os
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("pool",type=Path);a.add_argument("output",type=Path)
    args=a.parse_args(argv)
    from experiments.experiment_batch import read
    p=validate(read(args.pool))
    args.output.mkdir(parents=True,exist_ok=False)
    with (args.output/"ledger.jsonl").open("x",encoding="utf-8") as log:
        def journal(e):
            log.write(json.dumps(e,allow_nan=False)+"\n");log.flush();os.fsync(log.fileno())
        result=experiment(p,journal)
    with (args.output/"result.json").open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print("Synthetic strategy comparison complete; review result.json")


if __name__=="__main__":
    main()
