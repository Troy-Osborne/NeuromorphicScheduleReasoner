"""Bounded equational search; certificates checked separately from search."""
from collections import deque
from atlas import LAWS, variables, X,Y,Z

AXIOMS = {**LAWS, 'left_identity': (('e',X),X), 'right_identity': ((X,'e'),X)}
# Only x,y,z,w are schematic. e is a designated constant.
SCHEMATIC = frozenset('xyzw')

def match(pattern, term, env):
    if isinstance(pattern,str):
        if pattern not in SCHEMATIC: return pattern==term
        return env.setdefault(pattern,term)==term
    return isinstance(term,tuple) and all(match(p,t,env) for p,t in zip(pattern,term))

def instantiate(pattern,env):
    if isinstance(pattern,str):
        return env[pattern] if pattern in SCHEMATIC else pattern
    return tuple(instantiate(t,env) for t in pattern)

def positions(term,path=()):
    yield path,term
    if isinstance(term,tuple):
        for i,child in enumerate(term): yield from positions(child,path+(i,))

def replace(term,path,value):
    if not path: return value
    index,*rest=path
    if not isinstance(term,tuple) or index not in (0,1): raise ValueError('invalid position')
    children=list(term)
    children[index]=replace(children[index],rest,value)
    return tuple(children)

def step(term,axiom,reverse,path):
    if type(reverse) is not bool: raise ValueError('invalid direction')
    left,right=AXIOMS[axiom][::(-1 if reverse else 1)]
    subterm=term
    for index in path:
        if not isinstance(subterm,tuple) or index not in (0,1): raise ValueError('invalid position')
        subterm=subterm[index]
    env={}
    if not match(left,subterm,env): raise ValueError('axiom does not match')
    return replace(term,path,instantiate(right,env))

def check(premises,equation,certificate):
    term,target=equation
    try:
        for axiom,reverse,path in certificate:
            if axiom not in premises: return False
            term=step(term,axiom,reverse,path)
        return term==target
    except (KeyError,ValueError,TypeError): return False

def search(premises,equation,depth=5,max_nodes=15,max_states=10000):
    start,target=equation
    queue=deque([(start,[])])
    seen={start}
    while queue:
        term,proof=queue.popleft()
        if term==target: return proof
        if len(proof)>=depth: continue
        for path,_ in positions(term):
            for axiom in sorted(premises):
                for reverse in (False,True):
                    try: result=step(term,axiom,reverse,path)
                    except (ValueError,KeyError): continue
                    if result in seen or sum(1 for _ in positions(result))>max_nodes: continue
                    if len(seen)>=max_states: return None
                    seen.add(result)
                    queue.append((result,proof+[(axiom,reverse,path)]))
    return None

if __name__=='__main__':
    cases=[({'associative'},LAWS['flexible']),({'left_identity','right_distributive'},((Z,Z),Z))]
    for premises,goal in cases:
        proof=search(premises,goal)
        assert proof is not None and check(premises,goal,proof)
        print(sorted(premises),goal,proof)
