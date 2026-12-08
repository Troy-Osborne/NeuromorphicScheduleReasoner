"""Independent synthetic observation replay; never a physical evidence verifier."""
import copy
import itertools
import math
import random
from research import adaptive_partial_campaign as A

def require(ok,why):
    if not ok: raise ValueError(why)

def unknown(m):
    return sorted((e["key"],i) for e in m["registry"] for i,x in enumerate(e["table"]) if x is None)

def put(m,key,row,bit):
    m=copy.deepcopy(m)
    require((key,row) in unknown(m) and type(bit) is int and bit in (0,1),"invalid probe")
    next(e for e in m["registry"] if e["key"]==key)["table"][row]=bit
    return m

def outputs(m,rows):
    """Independent set interpreter: exact shared completions or relaxed wire sets."""
    tables={e["key"]:e["table"] for e in m["registry"]}
    missing=unknown(m)
    result={i:set() for i in rows}
    def evaluate(reg,i):
        env={p:{(i>>(3-j))&1} for j,p in enumerate(("a","b","n","e"))}
        seen={}
        def wire(w):
            if "input" in w: return env[w["input"]]
            if "const" in w: return {w["const"]}
            return seen[w["out"]]
        for node in m["nodes"]:
            possible=set()
            for args in itertools.product(*(wire(w) for w in node["args"])):
                idx=0
                for b in args: idx=2*idx+b
                v=reg[node["key"]][idx]
                possible.update((0,1) if v is None else (v,))
            seen[node["id"]]=possible
        return wire(m["output"])
    if len(missing)<=A.EXACT_LIMIT:
        for bits in itertools.product((0,1),repeat=len(missing)):
            reg=copy.deepcopy(tables)
            for (key,row),b in zip(missing,bits): reg[key][row]=b
            for i in rows: result[i].update(evaluate(reg,i))
    else:
        for i in rows: result[i].update(evaluate(tables,i))
    return result

def state(m,rows):
    p=outputs(m,rows)
    labels=["entailed" if v=={m["expected_table"][i]} else
            "contradicted" if m["expected_table"][i] not in v else "unknown"
            for i,v in p.items()]
    return ("contradicted" if "contradicted" in labels else
            "entailed" if all(x=="entailed" for x in labels) else "unknown",labels.count("unknown"))

def options(m,rows):
    _,before=state(m,rows)
    items=[]
    for k,i in unknown(m)[:64]:
        alt=[]
        for bit in (0,1):
            v,n=state(put(m,k,i,bit),rows)
            alt.append(dict(bit=bit,verdict=v,unresolved=n))
        left=[x["unresolved"] for x in alt]
        items.append(dict(key=k,row=i,remaining=left,worst_case_gain=before-max(left),
                          mean_gain_heuristic=before-sum(left)/2,alternatives=alt))
    return sorted(items,key=lambda p:(-p["worst_case_gain"],-p["mean_gain_heuristic"],p["key"],p["row"]))

def verify(r):
    """Reconstruct trusted fixture and replay events without calling producer assess/episode."""
    seed,size,policy=r["seed"],r["size"],r["policy"]
    require(type(seed) is int and 0<=seed<=100000 and size in A.SIZES and policy in A.POLICIES,"invalid fixture identity")
    oracle,m,rows=A.fixture(seed,size)
    require(A.digest(m)==A.digest(r["initial_model"]) and rows==r["target_rows"],"fixture mismatch")
    truth={e["key"]:e["table"] for e in oracle["registry"]}
    actual=outputs(oracle,rows)
    match=all(actual[i]=={m["expected_table"][i]} for i in rows)
    budget=r["budget"]; events=r["events"]
    require(type(budget) is int and 0<=budget<=24 and isinstance(events,list) and len(events)<=budget,"budget mismatch")
    require(type(r["cpu_seconds"]) in (int,float) and math.isfinite(r["cpu_seconds"]) and r["cpu_seconds"]>=0,"invalid timing")
    rng=random.Random(seed*1000+size)
    for step,e in enumerate(events):
        v,n=state(m,rows)
        require(v=="unknown" and e["step"]==step and e["prior_model_sha256"]==A.digest(m) and e["unresolved_before"]==n,"invalid prior state")
        if policy=="targeted":
            picked=options(m,rows)[0]; alt=picked.pop("alternatives")
            require(A.digest(e["ranking"])==A.digest(picked),"ranking mismatch")
            key,row=picked["key"],picked["row"]
        else:
            missing=unknown(m)
            key,row=rng.choice(missing) if policy=="random" else missing[0]
            alt=[dict(bit=b,verdict=state(put(m,key,row,b),rows)[0],
                      unresolved=state(put(m,key,row,b),rows)[1]) for b in (0,1)]
            require(e["ranking"] is None,"unexpected ranking")
        require((key,row)==(e["key"],e["row"]) and A.digest(alt)==A.digest(e["alternatives"]),"decision/branch mismatch")
        require(type(e["observed"]) is int and e["observed"]==truth[key][row],"observation mismatch")
        m=put(m,key,row,e["observed"])
        require(e["next_model_sha256"]==A.digest(m),"next model mismatch")
    v,n=state(m,rows)
    require(A.digest(m)==A.digest(r["final_model"]) and v==r["terminal"] and n==r["unresolved_targets"]
            and len(unknown(m))==r["remaining_unknown"] and match is r["goal_matches_oracle"],"terminal mismatch")
    require((v!="unknown" or len(events)==budget) and r["stop_reason"]==("budget_exhausted" if v=="unknown" else "sufficient_model_knowledge"),"stop mismatch")
    require(not (v=="entailed" and not match or v=="contradicted" and match),"unsound conclusion")
    if "probes" in r: require(r["probes"]==len(events),"probe count mismatch")
    return dict(schema="nsr.verified_partial/1",scope="synthetic_development_only",
                result_sha256=A.digest(r),model_sha256=A.digest(m),terminal=v,
                physical_status="unknown",execution_authority="none")
