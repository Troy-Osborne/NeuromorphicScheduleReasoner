"""Opt-in standalone trace producer for the existing frozen RF specialist."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--candidate',choices=['c03','c04','c06'],default='c03')
    p.add_argument('--seed',type=int,default=9)
    p.add_argument('--ticks',type=int,default=2400)
    p.add_argument('--stride',type=int,default=20)
    a=p.parse_args()
    if not 1<=a.ticks<=24000 or not 1<=a.stride<=1000 or (a.ticks+a.stride-1)//a.stride>12000:
        p.error('bounded ticks/stride required')
    if a.output.exists(): p.error('output exists')
    import torch
    from experiments.functional_discovery_v0 import build_snapshot,CANDIDATES
    from experiments import functional_discovery_v0 as producer
    import symplectic_rf
    torch.set_num_threads(1)
    snap=build_snapshot(CANDIDATES[a.candidate],a.seed)
    frames=[]
    with snap.branch() as s, torch.no_grad():
        for t in range(a.ticks):
            amp=(.3,.6,1.)[(t//800)%3]
            carrier=amp*math.sin(2*math.pi*45*t*s.dt)
            spikes=s.step_oscillators(torch.tensor([carrier,0.,0.]))
            if t%a.stride==0:
                frames.append(dict(tick=t,time_s=(t+1)*s.dt,values=[*s.x.tolist(),*s.y.tolist(),*[int(x) for x in spikes.tolist()],amp]))
    payload=dict(schema='nsr.instrument.frames/1',scope='substrate_simulation',
                 channels=['x0','x1','x2','y0','y1','y2','spike0','spike1','spike2','amplitude'],
                 frames=frames,provenance=dict(candidate=a.candidate,seed=a.seed,ticks=a.ticks,stride=a.stride,
                 initial_state_sha256=snap.state_sha256,source_sha256={Path(m.__file__).name:hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest() for m in (producer,symplectic_rf)}))
    encoded=json.dumps(payload,allow_nan=False,indent=2)
    with a.output.open('x',encoding='utf-8') as f: f.write(encoded)
    print('Wrote',a.output,len(frames),'sampled frames; not a scientific campaign')


if __name__=='__main__': main()
