"""Challenge the induced finite theory; never equate a timeout with refutation."""
import json
from itertools import product
from random import Random
from time import perf_counter
from atlas import LAWS,NAMES,checker,models,basis,subset,names
from proofs import search,check


def profile(table,n,checks):
    mask=sum(1<<i for i,test in enumerate(checks) if test(table))
    for i,identity in enumerate((lambda e,x:table[n*e+x],lambda e,x:table[n*x+e]),len(LAWS)):
        if any(all(identity(e,x)==x for x in range(n)) for e in range(n)): mask |= 1<<i
    return mask


def sample(n,per_family,seed):
    """Stratified random samples, not exhaustive enumeration."""
    rng=Random(seed)
    for comm,idempotent,left_unit,right_unit in product((False,True),repeat=4):
        for _ in range(per_family):
            table=[rng.randrange(n) for _ in range(n*n)]
            if comm:
                for x in range(n):
                    for y in range(x): table[n*x+y]=table[n*y+x]
            if idempotent:
                for x in range(n): table[n*x+x]=x
            if left_unit or (comm and right_unit):
                for x in range(n): table[x]=x
            if right_unit or (comm and left_unit):
                for x in range(n): table[n*x]=x
            yield tuple(table)


def campaign(per_family=250,seed=20261202):
    started=perf_counter()
    small,_=models(2); large,_=models(3)
    rules=basis(small+large)
    checks=[checker(eq,4) for eq in LAWS.values()]
    tables=set(sample(4,per_family,seed))
    witnesses={}
    for table in sorted(tables): witnesses.setdefault(profile(table,4,checks),table)
    results=[]
    for premise,conclusion,support in rules:
        assumptions=names(premise)
        for name in names(conclusion & ~premise):
            row=dict(assumptions=assumptions,consequence=name,finite_support=support)
            target=1<<NAMES.index(name)
            counter=next((table for mask,table in witnesses.items() if subset(premise,mask) and not subset(target,mask)),None)
            if counter is not None:
                row.update(status='refuted',countermodel=counter,carrier=4)
            elif name in LAWS:
                certificate=search(assumptions,LAWS[name],depth=4,max_nodes=11,max_states=1500)
                if certificate is not None and check(assumptions,LAWS[name],certificate):
                    row.update(status='proved_equational',certificate=certificate)
                else: row.update(status='unresolved')
            else: row.update(status='unresolved')
            results.append(row)
    return dict(seed=seed,sample_size=len(tables),profiles=len(witnesses),results=results,seconds=perf_counter()-started)

if __name__=='__main__':
    print(json.dumps(campaign(),indent=2))
