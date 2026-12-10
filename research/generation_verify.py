"""Independent finite research-policy evaluator for generational experiments.

Shares the frozen strategy_pool task generator only. Reconstructs choices,
rewards and scores without calling its trial/evaluate/score/search functions.
"""
from fractions import Fraction as F
from workbench import strategy_pool as S

BUDGET=24
BENCHMARKS=tuple(S.BENCHMARKS)
PARENT=[4,0,0]

def check_weights(w):
    if type(w) is not list or len(w)!=3 or any(type(x) is not int or not 0<=x<=4 for x in w) or not any(w):
        raise ValueError("Invalid research policy")
    return w

def evaluate(w,benchmark,seed):
    check_weights(w)
    # Exact binary rational arithmetic over the generator's visible floats.
    # The producer's ordinary float score is also checked through its trace.
    tasks=S.tasks(benchmark,seed)
    available={t["id"]:t for t in tasks}
    remaining=BUDGET; selected=[]
    while True:
        eligible=[t for t in available.values() if t["cost"]<=remaining]
        if not eligible:break
        def rank(t):
            # Match declared ranking, but compute separately from producer.
            value=0.0
            for i in range(3):value+=w[i]*t["features"][i]
            return (-value,t["id"])
        t=sorted(eligible,key=rank)[0]
        selected.append(t);del available[t["id"]];remaining-=t["cost"]
    gained=sum(t["reward"] for t in selected);spent=BUDGET-remaining
    coverage=len({t["group"] for t in selected})
    # Fixed objective equal to the earlier strategy pool example:
    # (3*gain/24 + groups/4 + gain/spent)/5.
    score=(3*F(gained,24)+F(coverage,4)+(F(gained,spent) if spent else 0))/5
    return dict(benchmark=benchmark,seed=seed,ids=[t["id"] for t in selected],
                gained=gained,spent=spent,groups=coverage,score=[score.numerator,score.denominator])

def check_trial(w,benchmark,seed,producer):
    expected=evaluate(w,benchmark,seed)
    tasks={t["id"]:t for t in S.tasks(benchmark,seed)}
    if (producer["benchmark"]!=benchmark or producer["seed"]!=seed or
        producer["trace"]!=[tasks[i] for i in expected["ids"]] or
        producer["gained"]!=expected["gained"] or producer["spent"]!=expected["spent"]):
        raise ValueError("Producer trace disagrees with independent replay")
    return expected

def panel(w,seeds,produce=False):
    rows=[]
    for b in BENCHMARKS:
        for seed in seeds:
            rows.append(check_trial(w,b,seed,S.trial(w,b,seed,BUDGET)) if produce else evaluate(w,b,seed))
    return rows

def mean(rows):
    return sum((F(*r["score"]) for r in rows),F(0))/len(rows)

def acceptance(parent,child):
    if [(r["benchmark"],r["seed"]) for r in parent]!=[(r["benchmark"],r["seed"]) for r in child]:
        raise ValueError("Unmatched acceptance panel")
    delta=mean(child)-mean(parent)
    by={b:mean([r for r in child if r["benchmark"]==b])-mean([r for r in parent if r["benchmark"]==b]) for b in BENCHMARKS}
    # Fixed beforehand: minimum 0.005 mean gain, no profile declines by >0.01.
    return dict(accepted=delta>=F(1,200) and min(by.values())>=-F(1,100),
        delta=[delta.numerator,delta.denominator],
        per_benchmark={b:[x.numerator,x.denominator] for b,x in by.items()})
