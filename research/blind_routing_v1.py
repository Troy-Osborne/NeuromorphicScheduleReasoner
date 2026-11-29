"""Fixed-route versus label-conditioned diagnostic on a controlled carrier graph."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import math
import platform
import random
import sys
from pathlib import Path
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
from research.shadow_state import ShadowSnapshot

FREQS=(54.,57.,60.,63.)
ROUTES=('anchors','fixed_union','broadcast','oracle_target')


def masks(s):
    live=(s.caste==CASTE_CON)&(s.alpha>.1)
    hz=s.omega*1000/(2*math.pi)
    return live,[(live&((hz-f).abs()<1.49)) for f in FREQS]


def blind_route(s, policy):
    """No stimulus label or target frequency argument; fixed before probing."""
    live,pools=masks(s); anchors=s.sensory_mask&live
    if policy=='anchors': return anchors
    if policy=='broadcast': return live
    if policy=='fixed_union':
        union=torch.stack(pools).any(0)
        return (anchors|(s.W[union]!=0).any(0))&live
    raise ValueError('not a blind routing policy')


def oracle_route(s, label):
    live,pools=masks(s)
    return (s.sensory_mask|(s.W[pools[label]]!=0).any(0))&live


def inventory(s, route):
    """Structural reachability, not a guarantee of spikes or nonzero gain."""
    live,pools=masks(s); reached=route&live
    for _ in range(s.N):
        expanded=reached|((s.W[:,reached]!=0).any(1)&live)
        if torch.equal(expanded,reached): break
        reached=expanded
    return [{'present':int(p.sum()),'reachable':int((p&reached).sum())} for p in pools]


def build(seed):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    s=MorphogeneticSubstrate(dict(max_nodes=9,seed_nodes=9,phasor_dim=32,n_anchors=1,
        resonant_band_hz=(45,63),input_routing='anchors',damping_mode='bandwidth',
        resonance_bw_hz=3.,max_axonal_delay_ms=0),device='cpu')
    for i in range(9): s._init_con_node(i,45. if i<5 else FREQS[i-5])
    s.sensory_mask.zero_();s.sensory_mask[0]=True
    s.W.zero_();s.G.zero_();s.elig.zero_()
    # One reachable pool, three initially unreachable pools; each has a distinct presynaptic node.
    s.W[1,0]=2.
    for i in range(4): s.W[5+i,1+i]=2.
    s.G[s.W!=0]=.5
    return s


@torch.no_grad()
def probe(s, signal, route):
    _,pools=masks(s); acc=torch.zeros(s.N);counts=torch.zeros(s.N,dtype=torch.int64);clamp=0
    for i,v in enumerate(signal):
        spikes=s.step_oscillators(float(v),drive_mask=route)
        if i>=len(signal)//2: acc+=s.x.square()+s.y.square();counts+=spikes.long()
        clamp+=int(((s.x.abs()>=.9*s.state_clamp)|(s.y.abs()>=.9*s.state_clamp)).sum())
    rms=(acc/(len(signal)-len(signal)//2)).sqrt()
    scores=[float(rms[p].mean()) if bool(p.any()) else None for p in pools]
    present=[(v,i) for i,v in enumerate(scores) if v is not None]
    best=max((v for v,i in present),default=0.)
    ties=[i for v,i in present if abs(v-best)<=1e-9]
    prediction=ties[0] if best>=.001 and len(ties)==1 else None
    return dict(scores=scores,prediction=prediction,counts=counts.tolist(),clamp_node_ticks=clamp)


def run():
    torch.set_num_threads(1);rows=[]
    for seed in (0,1):
        s=build(seed);snap=ShadowSnapshot(s)
        fixed={p:blind_route(s,p) for p in ROUTES if p!='oracle_target'}
        for label,amp,phase in itertools.product(range(4),(.05,.85),(0.,math.pi/2)):
            signal=amp*torch.sin(2*math.pi*FREQS[label]*torch.arange(333)/1000+phase)
            for policy in ROUTES:
                route=oracle_route(s,label) if policy=='oracle_target' else fixed[policy]
                m,receipt=snap.execute(lambda t:None,lambda t:probe(t,signal,route))
                rows.append(dict(seed=seed,label=label,amplitude=amp,phase=phase,policy=policy,
                    route=route.tolist(),inventory=inventory(s,route),correct=m['prediction']==label,state=receipt,**m))
    return dict(schema='nsr.blind_routing/1',scope='seeded_topology_development_only',
        python=platform.python_version(),torch=str(torch.__version__),
        source_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in
                       ('research/blind_routing_v1.py','research/shadow_state.py','symplectic_rf.py')},rows=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args()
    if a.output.exists(): raise FileExistsError(a.output)
    d=run()
    with a.output.open('x',encoding='utf8') as f: json.dump(d,f,allow_nan=False,indent=2)
    for policy in ROUTES:
        rows=[r for r in d['rows'] if r['policy']==policy]
        print(policy,sum(r['correct'] for r in rows),len(rows),'abstain',sum(r['prediction'] is None for r in rows),'clamp',sum(r['clamp_node_ticks'] for r in rows))
