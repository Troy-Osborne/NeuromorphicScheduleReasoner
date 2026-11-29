"""Independent finite arithmetic audit of numeric Workbench campaign handoffs.

No execution, database writes, or physical promotion. The historical evaluator
pin selects the arithmetic convention and case enumeration, not an attestation.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from math import isqrt
from pathlib import Path
import random

WIDTH = {'real':1, 'complex':2, 'quaternion':4, 'octonion':8, 'sedenion':16}
OPS = ('add','minus','difference','multiply','negate','inverse','square')
PIN = '18caa1dcadbae20bbcfe1b82fb272dc9130501161b7fcbc2325b5bf9bb2d1292'
SELECTORS = set(WIDTH) | {f'{k}.{op}' for k in WIDTH for op in OPS}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',',':'), allow_nan=False)


def equal(a,b):
    return canonical(a)==canonical(b)


def unique(items):
    d=dict(items); require(len(d)==len(items),'duplicate JSON key'); return d


def decode(raw):
    require(len(raw)<=64*1024*1024,'handoff exceeds 64 MiB')
    d=json.loads(raw,object_pairs_hook=unique);canonical(d);return d


@lru_cache(maxsize=341)
def basis(n,i,j):
    """Signed basis product, independently expanded from the CD convention."""
    if n==1: return 1,0
    h=n//2
    if i<h and j<h: return basis(h,i,j)
    if i<h:
        sign,k=basis(h,j-h,i);return sign,k+h
    if j<h:
        sign,k=basis(h,i-h,j);return sign*(1 if j==0 else -1),k+h
    sign,k=basis(h,j-h,i-h)
    return sign*(-1 if j==h else 1),k


def product(x,y):
    out=[0]*len(x)
    for i,a in enumerate(x):
        for j,b in enumerate(y):
            if a and b:
                sign,k=basis(len(x),i,j);out[k]+=sign*a*b
    return out


def evaluate(op,x,y):
    if op=='multiply': return product(x,y)
    if op=='square': return product(x,x)
    if op=='add': return [a+b for a,b in zip(x,y)]
    if op in ('minus','difference'): return [a-b for a,b in zip(x,y)]
    if op=='negate': return [-a for a in x]
    if op=='inverse':
        norm=sum(a*a for a in x)
        return [Fraction(a if i==0 else -a,norm) for i,a in enumerate(x)] if norm else None
    raise ValueError('unsupported operation')


def pair(code):
    row=(isqrt(8*code+1)-1)//2
    right=code-row*(row+1)//2
    return row-right,right


def coeff(code,n):
    if n==1: return [-(code//2+1) if code%2 else code//2]
    a,b=pair(code);return coeff(a,n//2)+coeff(b,n//2)


def expected(kind,case):
    block,op=divmod(case,len(OPS));op=OPS[op];n=WIDTH[kind]
    if block==0:
        x,y=([2],[3]) if n==1 else ([int(i==1) for i in range(n)],[int(i==(2 if n>2 else 0)) for i in range(n)])
    else:
        a,b=pair(block-1);x,y=coeff(a,n),coeff(b,n)
    def output(a,b):
        v=evaluate(op,a,b);return None if v is None else [str(z) for z in v]
    a,b=output(x,y),output(y,x)
    facts={'reference':None if a is None else True,'variant':None if a is None or b is None else a==b}
    values=list(facts.values())
    return dict(scope='exact_symbolic',task=kind,case=case,operation=op,inputs=[x,y],intervention='swap_inputs',
        world_values={'reference':a,'variant':b},edges=[['root','compare','reference'],['root','compare','variant']],
        closed=[['root','compare']],equals_reference=facts,
        box=False if False in values else None if None in values else True,
        diamond=True if True in values else None if None in values else False)


def verify(d):
    require(type(d) is dict and d.get('schema')=='nsr.campaign_handoff/1','unsupported handoff schema')
    require(d.get('source_sha256')==PIN,'unsupported evaluator source pin')
    p=d['plan'];require(type(p) is dict and set(p)=={'schema','question','selectors','rounds','shuffle_seed'} and p['schema']=='nsr.workbench.mix/1','unsupported plan')
    selectors=p['selectors']; rounds=p['rounds']; seed=p['shuffle_seed']
    require(type(selectors) is list and selectors and all(type(s) is str and s in SELECTORS for s in selectors),'numeric selectors only')
    require(type(rounds) is int and rounds>=1 and rounds*len(selectors)<=10000 and type(seed) is int and type(p['question']) is str and p['question'].strip(),'invalid plan parameters')
    require(hashlib.sha256(canonical(p).encode()).hexdigest()==d['plan_id'],'plan digest mismatch')
    n=rounds*len(selectors);cases=d['cases'];require(type(cases) is list and len(cases)==n and type(d['budget']) is int and d['budget']==n,'case budget mismatch')
    rng=random.Random(seed);schedule=[]
    for _ in range(rounds):
        block=selectors.copy();rng.shuffle(block);schedule.extend(block)
    counts=defaultdict(Counter);groups=defaultdict(Counter);seen=set();ids=set();last={};complete=0;zero=0;counterexamples={};unique_cases=set();pending=False
    for ordinal,(selector,c) in enumerate(zip(schedule,cases),1):
        require(type(c) is dict and set(c)=={'ordinal','selector','result_id','evidence'} and type(c['ordinal']) is int and c['ordinal']==ordinal and c['selector']==selector,'case schedule mismatch')
        e=c['evidence'];rid=c['result_id']
        if e is None:
            require(rid is None,'pending result ID');counts[selector]['pending']+=1;pending=True;continue
        require(not pending,'non-prefix completion')
        require(type(rid) is int and rid>0 and rid not in ids,'duplicate or invalid result ID');ids.add(rid)
        require(type(e) is dict and type(e.get('case')) is int and 0<=e['case']<=2**63-1,'invalid case identity')
        k,_,op=selector.partition('.');case=e['case'];require(e.get('task')==k and (not op or OPS[case%len(OPS)]==op),'selector mismatch')
        require(case>last.get(selector,-1),'repeated or out-of-order selector case');last[selector]=case
        require(equal(e,expected(k,case)),'arithmetic or modal mismatch at ordinal '+str(ordinal))
        complete+=1;status={True:'true',False:'false',None:'unknown'}[e['box']];counts[selector][status]+=1
        key=(k,case);unique_cases.add(key)
        if key in seen: continue
        seen.add(key);g=k+'.'+e['operation'];groups[g][status]+=1
        if any(not any(x) for x in e['inputs']): zero+=1;groups[g]['zero_operand']+=1
        if status=='false' and g not in counterexamples: counterexamples[g]=dict(case=case,inputs=e['inputs'],world_values=e['world_values'])
    require(type(d['completed']) is int and d['completed']==complete,'completion mismatch')
    require(equal(d['outcomes_by_selector'],{k:dict(v) for k,v in counts.items()}),'reported outcome counts mismatch')
    return dict(schema='nsr.numeric_handoff_audit/1',plan_id=d['plan_id'],source_sha256=PIN,budget=n,completed=complete,pending=n-complete,
        unique_cases=len(unique_cases),duplicate_case_records=complete-len(unique_cases),unique_zero_operand_cases=zero,
        outcomes_by_selector={k:dict(v) for k,v in counts.items()},outcomes_by_operation={k:dict(v) for k,v in groups.items()},
        sampled_counterexamples=counterexamples,scope='finite_exact_symbolic_recalculation_only',physical_status='unknown',
        note='True box is restricted to the two compared worlds for one case; not universal commutativity. Case assignments depend on stream history.')


def audit(path):
    raw=path.read_bytes();r=verify(decode(raw));r['artifact_sha256']=hashlib.sha256(raw).hexdigest();return r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('handoff',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    r=audit(a.handoff);text=json.dumps(r,indent=2,allow_nan=False)+'\n'
    if a.output:
        with a.output.open('x',encoding='utf8') as f: f.write(text)
    else: print(text,end='')


if __name__=='__main__': main()
