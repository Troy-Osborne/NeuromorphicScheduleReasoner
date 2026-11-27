"""Synthetic carrier/residual metric calibration, not a developmental gate claim."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
import torch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from symplectic_rf import carrier_projection_ratio


def screen(seed, n, window, carrier):
    if n < 2 or window < 4 or not 0 < carrier < 500:
        raise ValueError('invalid calibration domain')
    g = torch.Generator().manual_seed(seed)
    t = torch.arange(window, dtype=torch.float64) / 1000
    w = torch.full((n,), 2*math.pi*carrier/1000, dtype=t.dtype)
    phase = 2*math.pi*torch.rand((n,1),generator=g,dtype=t.dtype)
    noise = torch.randn((n,window),generator=g,dtype=t.dtype)
    colored = noise.clone()
    for i in range(1,window):
        colored[:,i] = .9*colored[:,i-1] + noise[:,i]
    def tone(f):
        return torch.sin(2*math.pi*f*t+phase)
    target = tone(carrier)
    rows = {'white_noise':noise,'colored_noise':colored,'silence':torch.zeros_like(noise),
            'pure_target':target,'adjacent_minus3':tone(carrier-3),'adjacent_plus3':tone(carrier+3),
            'target_0db':target+noise*target.square().mean(1,keepdim=True).sqrt(),
            'target_10db':target+noise*target.square().mean(1,keepdim=True).sqrt()*10**(-.5)}
    return {k:carrier_projection_ratio(x,w,.001) for k,x in rows.items()}


def summarize(rows, threshold):
    return {k:dict(n=len(x),minimum=float(x.min()),median=float(x.median()),maximum=float(x.max()),
                   pass_count=int((x>threshold).sum()),scores=x.tolist()) for k,x in rows.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trials',type=int,default=256)
    p.add_argument('--windows',nargs='+',type=int,default=[100,333])
    p.add_argument('--carrier',type=float,default=54.)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists() or len(set(a.windows))!=len(a.windows): p.error('fresh output and unique windows required')
    if not 3 < a.carrier < 497 or a.trials < 2 or min(a.windows)<4: p.error('invalid factors')
    torch.set_num_threads(1)
    result=[]
    for window in a.windows:
        dev=screen(17,a.trials,window,a.carrier)
        held=screen(37,a.trials,window,a.carrier)
        # Exploratory 99th percentile of a named synthetic noise mixture only.
        # Adjacent tones are evaluated separately, not assumed to be noise.
        threshold=float(torch.quantile(torch.cat([dev['white_noise'],dev['colored_noise']]),.99))
        result.append(dict(window_ms=window,threshold=threshold,development=summarize(dev,threshold),
                           holdout=summarize(held,threshold),historical_threshold_holdout=summarize(held,3.)))
    artifact=dict(schema='spectral_calibration_v1',carrier_hz=a.carrier,dt=.001,development_seed=17,holdout_seed=37,
                  threshold_policy='synthetic_white_colored_noise_p99',torch=str(torch.__version__),
                  source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                 (Path(__file__).resolve(),ROOT/'symplectic_rf.py')},records=result)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8') as f: json.dump(artifact,f,indent=2,allow_nan=False)
    for r in result:
        print(r['window_ms'],r['threshold'],{k:v['pass_count'] for k,v in r['holdout'].items()},flush=True)


if __name__=='__main__': main()
