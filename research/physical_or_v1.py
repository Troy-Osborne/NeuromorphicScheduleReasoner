"""Restricted symbolic OR-DAG compiler and matched physical cut screen."""
import argparse
import copy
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
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'modal'))
import composite_contract as C
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
from shadow_state import ShadowSnapshot

SETTLE, MEASURE, MIN_SPIKES = 200, 300, 6
MODES = {'native2': (2., None), 'fixed8': (8., .5)}
CONTEXTS = {'smoke': [(0, [.85]*4, [0.]*4)],
            'dev': [(0, [.4,.85,.6,.4], [0.,0.,0.,0.]),
                    (1, [.85,.4,.6,.85], [0.,math.pi/2,math.pi,0.])]}


def compile_graph(q, cut):
    reg = C.validate(q)
    C.require(C.execute(q)['prediction_matches'], 'incorrect symbolic premise')
    C.require(1 <= len(q['nodes']) <= 6 and 'out' in q['output'], 'unsupported graph size/output')
    slots = {p: i for i,p in enumerate(C.PORTS)}
    edges = []
    for node in q['nodes']:
        C.require(reg[node['key']]['table'] == [0,1,1,1], 'only OR2 candidates supported')
        C.require(node['id'] not in slots, 'ambiguous physical handle')
        post = len(slots)
        for j,w in enumerate(node['args']):
            C.require('const' not in w, 'literal constants unsupported')
            pre = slots[next(iter(w.values()))]
            C.require(not any(a == pre and b == post for a,b,_,_ in edges), 'duplicate physical edge')
            edges.append((pre,post,node['id'],j))
        slots[node['id']] = post
    matches = [e for e in edges if e[2:] == cut]
    C.require(len(matches)==1 and matches[0][0]>=4, 'cut must identify an internal binding')
    return slots, edges, matches[0]


def build(slots, edges, mode, seed):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    n = len(slots)
    cfg = dict(max_nodes=n,seed_nodes=n,phasor_dim=32,resonant_band_hz=(45,45),
               n_anchors=4,input_routing='anchors',damping_mode='bandwidth',
               resonance_bw_hz=3.,telemetry_mode='lazy_provenance',max_axonal_delay_ms=0)
    s = MorphogeneticSubstrate(cfg,device='cpu')
    for i in range(n): s._init_con_node(i,45.)
    s.sensory_mask.zero_(); s.sensory_mask[:4]=True
    s.W.zero_();s.G.zero_();s.elig.zero_()
    weight,gain = MODES[mode]
    for pre,post,_,_ in edges:
        s.W[post,pre] = 2. if pre<4 else weight
        s.G[post,pre] = .5
    assert bool((s.caste==CASTE_CON).all())
    return s,gain


@torch.no_grad()
def measure(s, row, amps, phases, edges, gain):
    counts=torch.zeros(s.N,dtype=torch.int64)
    recovery=counts.clone(); clamp=counts.clone()
    w=s.W.clone(); drive=torch.zeros(s.N)
    for t in range(2*(SETTLE+MEASURE)):
        drive[:4]=torch.tensor([bit*amp*math.sin(2*math.pi*45*t*s.dt+phase)
                               if t<SETTLE+MEASURE else 0.
                               for bit,amp,phase in zip(row,amps,phases)])
        if gain is not None:
            for pre,post,_,_ in edges:
                if pre>=4 and s.W[post,pre]!=0: s.G[post,pre]=gain
        spikes=s.step_oscillators(drive)
        if SETTLE<=t<SETTLE+MEASURE: counts+=spikes.long()
        if t>=2*SETTLE+MEASURE: recovery+=spikes.long()
        clamp+=((s.x.abs()>=.9*s.state_clamp)|(s.y.abs()>=.9*s.state_clamp)).long()
    if not torch.equal(w,s.W): raise RuntimeError('weights changed')
    return dict(counts=counts.tolist(), recovery=recovery.tolist(),clamp_ticks=clamp.tolist())


def screen(q, cut, modes, split):
    slots,edges,removed=compile_graph(q,cut)
    C.require(modes and len(set(modes))==len(modes) and all(m in MODES for m in modes), 'invalid modes')
    output=slots[q['output']['out']]
    altered=copy.deepcopy(q)
    next(n for n in altered['nodes'] if n['id']==cut[0])['args'][cut[1]]={'const':0}
    live=C.execute(q)['observed_table']; cut_table=C.execute(altered)['observed_table']
    rows=[];replays=[]
    for mode,(seed,amps,phases) in itertools.product(modes,CONTEXTS[split]):
        s,gain=build(slots,edges,mode,seed);snap=ShadowSnapshot(s)
        pre,post,_,_=removed
        def intervention(t):
            t.W[post,pre]=0.;t.G[post,pre]=0.;t.elig[post,pre]=0.
        def trial(i,arm):
            m,receipt=snap.execute(intervention if arm=='cut' else lambda t:None,
                lambda t:measure(t,C.DOMAIN[i],amps,phases,edges,gain))
            expected=(cut_table if arm=='cut' else live)[i]
            bit=int(m['counts'][output]>=MIN_SPIKES)
            return dict(mode=mode,seed=seed,amplitudes=amps,phases=phases,row=i,arm=arm,
                        expected=expected,observed=bit,passed=bit==expected,**m,state=receipt)
        batch=[trial(i,arm) for i in range(16) for arm in ('live','cut')]
        # Re-execute driven row in reverse arm order, retain receipts.
        i=next(i for i,v in enumerate(live) if v==1)
        for arm in ('cut','live'):
            again=trial(i,arm)
            if again!=batch[2*i+int(arm=='cut')]: raise RuntimeError('replay mismatch')
            replays.append(again)
        rows.extend(batch)
    return dict(schema='nsr.physical_or_screen/1',scope='exploratory_simulation',graph=q,
                cut=list(cut),slots=slots,edges=edges,split=split,modes=modes,
                settle=SETTLE,measure=MEASURE,min_spikes=MIN_SPIKES,trials=rows,replays=replays,
                torch=str(torch.__version__),python=platform.python_version(),
                source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (Path(__file__).resolve(),ROOT/'symplectic_rf.py',ROOT/'research/shadow_state.py',Path(C.__file__).resolve())})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('graph',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--cut-target',required=True);p.add_argument('--cut-port',type=int,required=True)
    p.add_argument('--split',choices=CONTEXTS,default='smoke');p.add_argument('--modes',nargs='+',choices=MODES,default=list(MODES))
    a=p.parse_args()
    if a.output.exists(): raise FileExistsError(a.output)
    torch.set_num_threads(1)
    result=screen(C.read(a.graph),(a.cut_target,a.cut_port),a.modes,a.split)
    with a.output.open('x',encoding='utf8') as f: json.dump(result,f,indent=2,allow_nan=False)
    for mode in a.modes:
        for arm in ('live','cut'):
            r=[v for v in result['trials'] if v['mode']==mode and v['arm']==arm]
            print(mode,arm,sum(v['passed'] for v in r),len(r))


if __name__=='__main__': main()
