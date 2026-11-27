"""Exact, discrete reference for functional induction and context-dependent rewrites.

No claim about oscillatory learning. Gates have exact Boolean semantics; physical
implementations must independently earn the same contract. Synchronous grid
updates read only the previous generation. No learned state leaks into testing.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTS = ("a", "b", "n", "e")
DOMAIN = tuple(itertools.product((0, 1), repeat=4))
OPS = {"and": lambda a,b: a & b, "or": lambda a,b: a | b,
       "xor": lambda a,b: a ^ b, "not": lambda a: 1-a}
ARITY = {"and":2, "or":2, "xor":2, "not":1}


@dataclass(frozen=True)
class Gate:
    name: str
    op: str
    args: tuple[str, ...]


@dataclass(frozen=True)
class Circuit:
    gates: tuple[Gate, ...]
    output: str

    def __post_init__(self):
        known = set(PORTS) | {"0", "1"}
        for g in self.gates:
            if (g.name in known or g.op not in ARITY or len(g.args) != ARITY[g.op]
                    or not all(a in known for a in g.args)):
                raise ValueError("invalid DAG gate: " + repr(g))
            known.add(g.name)
        if self.output not in known:
            raise ValueError("unknown output")

    def evaluate(self, row):
        if len(row) != 4 or any(x not in (0,1) for x in row):
            raise ValueError("expected four binary inputs")
        v = dict(zip(PORTS, row))
        v.update({"0":0,"1":1})
        for g in self.gates:
            v[g.name] = OPS[g.op](*(v[a] for a in g.args))
        return v[self.output]

    def table(self):
        return tuple(self.evaluate(row) for row in DOMAIN)

    def cost(self):
        return len(self.gates)


def prune(c):
    """Remove nodes with no directed path to the output."""
    needed = {c.output}
    kept = []
    for g in reversed(c.gates):
        if g.name in needed:
            kept.append(g)
            needed.update(g.args)
    return Circuit(tuple(reversed(kept)), c.output)


def simplify(c):
    """Merge exact equivalent intermediate functions on the whole domain.

    Includes identities/constants and common-subexpression elimination.
    Does not claim globally minimal synthesis.
    """
    alias = {p:p for p in (*PORTS, "0", "1")}
    signatures = {tuple(row[i] for row in DOMAIN):p for i,p in enumerate(PORTS)}
    signatures.update({(0,)*16:"0", (1,)*16:"1"})
    kept = []
    for g in c.gates:
        new = Gate(g.name,g.op,tuple(alias[a] for a in g.args))
        signature = Circuit(tuple(kept+[new]),new.name).table()
        if signature in signatures:
            alias[g.name] = signatures[signature]
        else:
            kept.append(new)
            alias[g.name] = g.name
            signatures[signature] = g.name
    reduced = prune(Circuit(tuple(kept),alias[c.output]))
    # A whole-fragment synthesis pass: match all 16 two-input primitives
    # against the full four-input contract. A neighbour-sensitive function
    # cannot be contracted to a context-blind primitive by this test.
    table = reduced.table()
    alternatives = [q for q in primitive_candidates()
                    if q.cost() < reduced.cost() and q.table() == table]
    return min(alternatives,key=lambda q:(q.cost(),repr(q))) if alternatives else reduced


def fork_for_consumer(c, source, consumer, new_name):
    """Clone one node, rerouting only one declared consumer, not all fanout."""
    original = next(g for g in c.gates if g.name == source)
    dest = next(g for g in c.gates if g.name == consumer)
    if source not in dest.args:
        raise ValueError("not a consumer of source")
    out = []
    for g in c.gates:
        if g.name == consumer:
            out.append(Gate(new_name,original.op,original.args))
            g = Gate(g.name,g.op,tuple(new_name if a == source else a for a in g.args))
        out.append(g)
    return Circuit(tuple(out),c.output)


def injected(base_op, port, trigger_op, modify_op):
    """Expand a wire before the normal gate. No trigger -> no modification.

    XOR/OR insertion is identity when trigger=0; AND would not preserve
    the inactive path and is deliberately not in this rewrite grammar.
    """
    if port not in ("a","b") or modify_op not in ("xor","or"):
        raise ValueError("invalid insertion")
    g = (Gate("event",trigger_op,("n","e")),
         Gate("extended",modify_op,(port,"event")),
         Gate("out",base_op,("extended","b") if port=="a" else ("a","extended")))
    return Circuit(g,"out")


def selector(base_op, alternate_op, trigger_op):
    """Alternative graph: select a different full function on the event."""
    g = (Gate("event",trigger_op,("n","e")),
         Gate("base",base_op,("a","b")),
         Gate("alternate",alternate_op,("a","b")),
         Gate("not_event","not",("event",)),
         Gate("normal","and",("base","not_event")),
         Gate("exception","and",("alternate","event")),
         Gate("out","or",("normal","exception")))
    return Circuit(g,"out")


def primitive_candidates():
    for p in ("0","1","a","b"):
        yield Circuit((),p)
    for p in ("a","b"):
        yield Circuit((Gate("out","not",(p,)),),"out")
    for op in ("and","or","xor"):
        yield Circuit((Gate("out",op,("a","b")),),"out")
        yield Circuit((Gate("g",op,("a","b")),Gate("out","not",("g",))),"out")
    for op in ("and","or"):
        for p,q in (("a","b"),("b","a")):
            yield Circuit((Gate("inv","not",(p,)),Gate("out",op,("inv",q))),"out")


def candidates():
    # Predeclared finite hypothesis language; not universal grammar induction.
    for c in primitive_candidates():
        yield "primitive",c
    for base,port,trigger,mod in itertools.product(
            ("and","or","xor"),("a","b"),("and","or","xor"),("xor","or")):
        yield "insertion",injected(base,port,trigger,mod)
    for base,alt,trigger in itertools.product(
            ("and","or","xor"),("and","or","xor"),("and","or","xor")):
        if base != alt:
            yield "selector",selector(base,alt,trigger)


def errors(c, observations):
    return sum(c.evaluate(row) != y for row,y in observations)


def fit(observations, families=None):
    """Choose minimum training errors, then reachable gate count; no test labels."""
    pool = [(family,simplify(c)) for family,c in candidates()
            if families is None or family in families]
    return min(pool,key=lambda fc:(errors(fc[1],observations),fc[1].cost(),fc[0],repr(fc[1])))


def target(row):
    # Hidden teacher for this fixed experiment, independent of candidate evaluation.
    a,b,n,e = row
    return (1-a if n and e else a) & b


def observations(rows):
    return [(r,target(r)) for r in rows]


def describe(family,c,train,test):
    return {"family":family,"gates":c.cost(),"graph":[
        {"id":g.name,"op":g.op,"inputs":list(g.args)} for g in c.gates],
        "output":c.output,"truth_table":list(c.table()),
        "train_errors":errors(c,train),"train_n":len(train),
        "test_errors":errors(c,test),"test_n":len(test)}


def perceptron_fit(rows, epochs=40):
    """A separate, bounded single threshold-unit model; inputs include bias.

    Fixed order, unit learning rate, no label information at prediction time.
    """
    w = [0]*5
    def predict(row):
        return int(sum(a*b for a,b in zip(w,(*row,1))) > 0)
    for _ in range(epochs):
        for row,y in rows:
            delta=y-predict(row)
            w=[max(-64,min(64,a+delta*b)) for a,b in zip(w,(*row,1))]
    return w


def perceptron_predict(w,row):
    return int(sum(a*b for a,b in zip(w,(*row,1))) > 0)


def grid_step(grid,circuit):
    """Periodic von Neumann subset: a=self, b=west, n=north, e=east.

    Neighbour values are binary events from the previous generation. No
    within-tick updates or shared mutable state.
    """
    h,w=len(grid),len(grid[0])
    return [[circuit((grid[y][x],grid[y][(x-1)%w],
                      grid[(y-1)%h][x],grid[y][(x+1)%w]))
             for x in range(w)] for y in range(h)]


def run():
    normal = observations(r for r in DOMAIN if r[2:] != (1,1))
    exception = observations(r for r in DOMAIN if r[2:] == (1,1))
    # Separate two predeclared exception rows for validation. Once all 16 rows
    # are used for fitting, the full-table check is exhaustive verification,
    # NOT a held-out generalisation result.
    partial = normal + exception[:2]
    held = exception[2:]
    full = normal + exception
    normal_family,normal_c = fit(normal,{"primitive"})
    partial_family,partial_c = fit(partial)
    full_family,full_c = fit(full)
    # Keep competing exact hypotheses on observed rows, rather than
    # claiming the minimum-cost chosen circuit is uniquely identified.
    consistent = {}
    for family,c in candidates():
        c = simplify(c)
        if errors(c,partial)==0:
            key=c.table()
            entry=consistent.get(key)
            if entry is None or c.cost()<entry[1].cost():
                consistent[key]=(family,c)
    competing=[describe(f,c,partial,held) for f,c in consistent.values()]
    discriminating=[]
    for row,_ in held:
        zero=sum(c.evaluate(row)==0 for _,c in consistent.values())
        one=len(consistent)-zero
        discriminating.append(dict(input=list(row),predict_zero=zero,predict_one=one))
    discriminating.sort(key=lambda r:(-min(r["predict_zero"],r["predict_one"]),r["input"]))
    family_comparison = []
    for family in ("primitive","insertion","selector"):
        f,c = fit(partial,{family})
        family_comparison.append(describe(f,c,partial,held))
    w_normal = perceptron_fit(normal)
    w_full = perceptron_fit(full)
    redundant = Circuit((Gate("g","and",("a","b")),
                         Gate("h","or",("g","g")),
                         Gate("unused","xor",("n","e"))),"h")
    forked = fork_for_consumer(redundant,"g","h","g_copy")
    cleaned = simplify(forked)
    # Strong equivalence checks on the entire declared 16-row domain.
    assert redundant.table() == forked.table() == cleaned.table()
    assert normal_c.table() == cleaned.table()
    demorgan = Circuit((Gate("na","not",("a",)),Gate("nb","not",("b",)),
                        Gate("either","or",("na","nb")),Gate("out","not",("either",))),"out")
    demorgan_reduced=simplify(demorgan)
    assert demorgan.table()==demorgan_reduced.table() and demorgan_reduced.cost()==1
    assert full_c.table() == tuple(map(target,DOMAIN))
    assert all(full_c.evaluate(r)==normal_c.evaluate(r) for r,_ in normal)
    # Show a concrete context-blind simplification fails when exceptions exist.
    assert any(full_c.evaluate(r)!=normal_c.evaluate(r) for r,_ in exception)
    initial = [[int((x*13+y*7+x*y)%11 < 6) for x in range(8)] for y in range(8)]
    ref,learned,base = initial,initial,initial
    frames = []
    for tick in range(8):
        triggers=sum(ref[(y-1)%8][x] & ref[y][(x+1)%8] for y in range(8) for x in range(8))
        ref=grid_step(ref,target)
        learned=grid_step(learned,full_c.evaluate)
        base=grid_step(base,normal_c.evaluate)
        frames.append({"tick":tick+1,"trigger_cells":triggers,
                       "learned_mismatches":sum(a!=b for rr,ll in zip(ref,learned) for a,b in zip(rr,ll)),
                       "base_mismatches":sum(a!=b for rr,ll in zip(ref,base) for a,b in zip(rr,ll)),
                       "reference":ref,"learned":learned,"context_blind":base})
    return {"schema":"conditional_microcircuits_v0","domain_order":list(PORTS),
            "domain":[list(r) for r in DOMAIN],
            "observations":[{"input":list(r),"output":y} for r,y in full],
            "normal_model":describe(normal_family,normal_c,normal,exception),
            "partial_model":describe(partial_family,partial_c,partial,held),
            "verified_model":describe(full_family,full_c,full,[]),
            "family_comparison":family_comparison,
            "consistent_partial_hypotheses":competing,
            "discriminating_unobserved_rows":discriminating,
            "demorgan_rewrite":{"before":demorgan.cost(),"after":demorgan_reduced.cost(),"equivalent_all_rows":True},
            "threshold_unit":{"normal_weights":w_normal,"full_weights":w_full,
               "normal_train_errors":sum(perceptron_predict(w_normal,r)!=y for r,y in normal),
               "full_train_errors":sum(perceptron_predict(w_full,r)!=y for r,y in full)},
            "rewrite":{"before":redundant.cost(),"after_fork":forked.cost(),
                       "after_prune":prune(forked).cost(),"after_simplify":cleaned.cost(),
                       "equivalent_all_rows":True},
            "grid":{"initial":initial,"frames":frames}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=run()
    result["source_sha256"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    try:
        result["revision"]=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):
        result["revision"]=None
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:result[k] for k in ("normal_model","partial_model","verified_model","threshold_unit","rewrite")},indent=2))
    print("Wrote",a.output)


if __name__=="__main__":
    main()
