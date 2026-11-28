"""Data-only verification of the physical OR screen; not execution attestation."""
from __future__ import annotations
import argparse
import copy
import hashlib
import itertools
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'modal'))
import composite_contract as C

SOURCES = {'research/physical_or_v1.py','symplectic_rf.py','research/shadow_state.py','modal/composite_contract.py'}
CONTEXTS = {'smoke': [(0,[.85]*4,[0.]*4)],
            'dev': [(0,[.4,.85,.6,.4],[0.]*4),
                    (1,[.85,.4,.6,.85],[0.,math.pi/2,math.pi,0.])]}
MODES = ('native2','fixed8')
ARMS = ('live','cut')
HASH_FIELDS = {'initial_state','initial_rng','intervention_state','intervention_rng','final_state','final_rng'}


def require(ok, why):
    if not ok: raise ValueError(why)


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def sha(x): return type(x) is str and re.fullmatch('[0-9a-f]{64}',x) is not None


def verify(d, root=ROOT):
    require(d['schema']=='nsr.physical_or_screen/1' and d['scope']=='exploratory_simulation','schema/scope')
    require(d['settle']==200 and d['measure']==300 and d['min_spikes']==6,'measurement settings')
    require(set(d['source_sha256'])==SOURCES,'source coverage')
    require(all(sha(v) and digest(root/k)==v for k,v in d['source_sha256'].items()),'source pin mismatch')
    modes=d['modes']; require(type(modes) is list and modes and len(set(modes))==len(modes) and all(m in MODES for m in modes),'modes')
    contexts={s:(a,p) for s,a,p in CONTEXTS[d['split']]}
    q=d['graph']; reg=C.validate(q); live=C.execute(q)
    require(live['prediction_matches'] and 1<=len(q['nodes'])<=6 and 'out' in q['output'],'baseline')
    slots={p:i for i,p in enumerate(C.PORTS)}; edges=[]
    for n in q['nodes']:
        require(reg[n['key']]['table']==[0,1,1,1] and n['id'] not in slots,'unsupported node')
        post=len(slots)
        for j,w in enumerate(n['args']):
            require('const' not in w,'constant binding')
            pre=slots[next(iter(w.values()))]
            require(not any(e[:2]==[pre,post] for e in edges),'duplicate edge')
            edges.append([pre,post,n['id'],j])
        slots[n['id']]=post
    require(d['slots']==slots and d['edges']==edges,'physical topology mismatch')
    cut=d['cut']; require(type(cut) is list and len(cut)==2 and type(cut[1]) is int,'cut descriptor')
    removed=[e for e in edges if e[2:]==cut]
    require(len(removed)==1 and removed[0][0]>=4,'internal cut required')
    altered=copy.deepcopy(q)
    next(n for n in altered['nodes'] if n['id']==cut[0])['args'][cut[1]]={'const':0}
    tables={'live':live['observed_table'],'cut':C.execute(altered)['observed_table']}
    out=slots[q['output']['out']]; size=len(slots)
    affected={removed[0][1]}
    for pre,post,_,_ in edges:
        if pre in affected: affected.add(post)
    expected=set(itertools.product(modes,contexts,range(16),ARMS)); keyed={}
    require(type(d['trials']) is list,'trials')
    for t in d['trials']:
        key=(t['mode'],t['seed'],t['row'],t['arm'])
        require(type(t['seed']) is int and type(t['row']) is int and key in expected and key not in keyed,'invalid/duplicate trial key')
        mode,seed,row,arm=key
        amps,phases=contexts[seed]
        require(t['amplitudes']==amps and t['phases']==phases,'stimulus mismatch')
        for field,limit in [('counts',300),('recovery',300),('clamp_ticks',1000)]:
            x=t[field]; require(type(x) is list and len(x)==size and all(type(v) is int and 0<=v<=limit for v in x),'invalid '+field)
        bit=int(t['counts'][out]>=6); target=tables[arm][row]
        require(type(t['observed']) is int and t['observed']==bit and type(t['expected']) is int and t['expected']==target and t['passed'] is (bit==target),'prediction mismatch')
        state=t['state']; require(set(state)==HASH_FIELDS and all(sha(v) for v in state.values()),'state receipt')
        require(state['initial_rng']==state['intervention_rng'],'unexpected intervention RNG change')
        require((state['initial_state']==state['intervention_state'])==(arm=='live'),'action state mismatch')
        keyed[key]=t
    require(set(keyed)==expected,'incomplete trial grid')
    stable_pairs=0; upstream_differences=0
    for mode,seed in itertools.product(modes,contexts):
        ref=keyed[(mode,seed,0,'live')]['state']
        for arm in ARMS:
            action=keyed[(mode,seed,0,arm)]['state']['intervention_state']
            for row in range(16):
                s=keyed[(mode,seed,row,arm)]['state']
                require(s['initial_state']==ref['initial_state'] and s['initial_rng']==ref['initial_rng'] and s['intervention_state']==action,'unmatched state')
        for row in range(16):
            a,b=(keyed[(mode,seed,row,arm)] for arm in ARMS)
            stable_pairs+=1
            upstream_differences+=int(any(a[k][i]!=b[k][i] for k in ('counts','recovery') for i in range(size) if i not in affected))
    row=next(i for i,v in enumerate(tables['live']) if v==1)
    replay=[keyed[(m,s,row,a)] for m,s in itertools.product(modes,contexts) for a in ('cut','live')]
    require(d['replays']==replay,'missing or changed replay')
    summary={}
    for mode,seed,arm in itertools.product(modes,contexts,ARMS):
        batch=[keyed[(mode,seed,i,arm)] for i in range(16)]
        pos=[t['counts'][out] for t in batch if t['expected']]; neg=[t['counts'][out] for t in batch if not t['expected']]
        summary[f'{mode}:{seed}:{arm}']=dict(n=len(batch),passed=sum(t['passed'] for t in batch),positive_min=min(pos,default=None),negative_max=max(neg,default=None),recovery_max=max(max(t['recovery']) for t in batch),clamp_max=max(max(t['clamp_ticks']) for t in batch))
    return dict(schema='nsr.physical_or_verified/1',trials=len(keyed),matched_pairs=stable_pairs,replays=len(replay),unaffected_count_difference_pairs=upstream_differences,summary=summary,physical_status='provisional_development_only')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('artifact',type=Path);a=p.parse_args()
    raw=a.artifact.read_bytes();d=C.read(a.artifact)
    result=verify(d);result['artifact_sha256']=hashlib.sha256(raw).hexdigest()
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__': main()
