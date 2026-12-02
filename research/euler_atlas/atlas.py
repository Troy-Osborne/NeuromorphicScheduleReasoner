"""Finite equational theory exploration; no universal theorem promotion."""
from itertools import product
from collections import Counter
from time import perf_counter
import json

# Variables are strings; a pair is the single binary operation.
X,Y,Z,W = 'x','y','z','w'
LAWS = {
    'commutative': ((X,Y),(Y,X)),
    'associative': (((X,Y),Z),(X,(Y,Z))),
    'idempotent': ((X,X),X),
    'left_distributive': ((X,(Y,Z)),((X,Y),(X,Z))),
    'right_distributive': (((X,Y),Z),((X,Z),(Y,Z))),
    'medial': (((X,Y),(Z,W)),((X,Z),(Y,W))),
    'flexible': (((X,Y),X),(X,(Y,X))),
    'left_alternative': (((X,X),Y),(X,(X,Y))),
    'right_alternative': (((X,Y),Y),(X,(Y,Y))),
}
NAMES = (*LAWS, 'left_identity', 'right_identity')
FULL = (1 << len(NAMES))-1

def variables(term):
    return {term} if isinstance(term,str) else variables(term[0]) | variables(term[1])

def compile_term(term, names, n):
    if isinstance(term,str):
        index = names.index(term)
        return lambda table, row: row[index]
    left,right = (compile_term(t,names,n) for t in term)
    return lambda table,row: table[n*left(table,row)+right(table,row)]

def checker(equation,n):
    names = sorted(variables(equation[0]) | variables(equation[1]))
    rows = tuple(product(range(n), repeat=len(names)))
    left,right = (compile_term(t,names,n) for t in equation)
    return lambda table: all(left(table,row)==right(table,row) for row in rows)

def models(n):
    if n not in (1,2,3):
        raise ValueError('exhaustive enumeration restricted to 1..3')
    checks = [checker(eq,n) for eq in LAWS.values()]
    counts, witnesses = Counter(), {}
    for table in product(range(n), repeat=n*n):
        mask = sum(1<<i for i,check in enumerate(checks) if check(table))
        for i,identity in enumerate((lambda e,x: table[n*e+x],lambda e,x: table[n*x+e]), len(LAWS)):
            if any(all(identity(e,x)==x for x in range(n)) for e in range(n)):
                mask |= 1<<i
        counts[mask] += 1
        witnesses.setdefault(mask,table)
    return counts,witnesses

def subset(a,b): return a & b == a

def closure(premise,counts):
    result,support = FULL,0
    for mask,count in counts.items():
        if subset(premise,mask):
            result &= mask
            support += count
    return result,support

def basis(counts):
    """Duquenne–Guigues basis of the finite model/property context."""
    rules=[]
    for premise in sorted(range(FULL+1),key=lambda m:(m.bit_count(),m)):
        conclusion,support=closure(premise,counts)
        if conclusion!=premise and all(not subset(p,premise) or subset(c,premise) for p,c,_ in rules):
            rules.append((premise,conclusion,support))
    return rules

def derive(premise,rules):
    while True:
        expanded=premise
        for left,right,_ in rules:
            if subset(left,premise): expanded |= right
        if expanded==premise: return expanded
        premise=expanded

def names(mask): return [name for i,name in enumerate(NAMES) if mask & (1<<i)]

def experiment():
    start=perf_counter()
    train,_=models(2)
    test,witnesses=models(3)
    pooled=train+test
    rules=basis(pooled)
    assert all(derive(p,rules)==closure(p,pooled)[0] for p in range(FULL+1))
    failures=[]
    for premise,conclusion,support in basis(train):
        for mask,table in witnesses.items():
            if subset(premise,mask) and not subset(conclusion,mask):
                failures.append(dict(premise=names(premise),consequence=names(conclusion & ~premise),countermodel=table,violated=names(conclusion & ~mask),training_support=support))
                break
    return dict(scope=[2,3],models=sum(pooled.values()),property_profiles=len(pooled),properties=list(NAMES),verified_closures=FULL+1,training_basis_size=len(basis(train)),basis_size=len(rules),nonvacuous_basis_size=sum(s>0 for _,_,s in rules),holdout_refutations=failures,basis=[dict(premise=names(p),consequence=names(c & ~p),support=s) for p,c,s in rules],seconds=perf_counter()-start)

if __name__=='__main__':
    print(json.dumps(experiment(),indent=2))
