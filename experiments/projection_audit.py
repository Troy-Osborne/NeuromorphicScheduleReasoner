"""Independent carrier projection audit and bounded measured synapse calibration.

Does not modify historical RF engine or its source-pinned producers. Reference
uses centered, pivoted Gram-Schmidt instead of torch.linalg.pinv. Only finite
registered development contexts; no automatic threshold installation.
"""
from __future__ import annotations
import argparse
import itertools
import json
import math
from pathlib import Path
import random
import struct
import sys

from experiments import experiment_batch as B

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="nsr.projection_audit/1"
WINDOWS=(100,333)
CARRIERS=(45.,60.)
STIMULI=("target","adjacent_low","adjacent_high","matched_rate_random","silent")
SOURCES=("experiments/projection_audit.py","experiments/synaptic_projection_calibration_v1.py",
    "experiments/calibrated_projection_gate_v2.py","experiments/rapid_substrate_checks.py","symplectic_rf.py")
TOL=2e-4

def pins():
    return {p:B.sha(ROOT/p) for p in SOURCES}

def f32(x):
    return struct.unpack("f",struct.pack("f",x))[0]

def dot(a,b):
    return math.fsum(x*y for x,y in zip(a,b))

def centered(a):
    m=math.fsum(a)/len(a)
    return [x-m for x in a]

def reference(samples,omega,dt=.001):
    if not samples or not all(math.isfinite(x) for x in samples) or not math.isfinite(omega) or not math.isfinite(dt) or dt<=0:
        raise ValueError("Invalid projection domain")
    x=centered(samples)
    cols=[centered([fn(omega*(i*(dt*1000))) for i in range(len(x))]) for fn in (math.cos,math.sin)]
    cols.sort(key=lambda c:dot(c,c),reverse=True)
    scale=math.sqrt(dot(cols[0],cols[0]))
    tol=scale*max(2,len(x))*sys.float_info.epsilon
    q=[]
    for col in cols:
        v=list(col)
        for _ in range(2):
            for u in q:
                z=dot(v,u);v=[a-z*b for a,b in zip(v,u)]
        norm=math.sqrt(dot(v,v))
        if norm>tol:q.append([a/norm for a in v])
    coefficients=[dot(x,u) for u in q]
    fitted=[math.fsum(c*u[i] for c,u in zip(coefficients,q)) for i in range(len(x))]
    total=dot(x,x)
    if total<=1e-20:return 0.
    residual=math.fsum((a-b)**2 for a,b in zip(x,fitted))
    projected=dot(fitted,fitted)
    return min(100.,max(0.,projected/max(residual,total*1e-8,1e-30)))

def synthetic():
    import torch
    from symplectic_rf import carrier_projection_ratio
    torch.set_num_threads(1)
    rng=random.Random(20261211)
    records=[]
    for n in (1,2,4,17,100,333):
        for hz in (0.,45.,60.):
            omega=math.tau*hz/1000
            for kind in ("silent","constant","target","adjacent","off_band","noise"):
                samples=([0.]*n if kind=="silent" else [3.]*n if kind=="constant" else
                    [rng.gauss(0,1) for _ in range(n)] if kind=="noise" else
                    [math.sin(math.tau*(hz+3 if kind=="adjacent" else 85 if kind=="off_band" else hz)*i/1000+.37) for i in range(n)])
                actual=float(carrier_projection_ratio(torch.tensor([samples],dtype=torch.float64),
                    torch.tensor([omega],dtype=torch.float64),.001)[0])
                expected=reference(samples,omega)
                records.append(dict(window=n,carrier_hz=hz,kind=kind,observed=actual,reference=expected,
                    abs_error=abs(actual-expected),samples=samples))
    return records

def keys(profile):
    n=2 if profile=="smoke" else 4 if profile=="full" else 0
    if not n:raise ValueError("Unknown profile")
    return list(itertools.product(WINDOWS,tuple(range(n))+tuple(range(100,100+n)),CARRIERS,STIMULI))

def evaluate(rows,profile):
    expected=keys(profile)
    if [(r["window_ms"],r["seed"],r["carrier_hz"],r["stimulus"]) for r in rows]!=expected:
        raise ValueError("Measured grid mismatch")
    for row in rows:
        samples=row["downstream_current"]
        if len(samples)!=row["window_ms"] or not all(type(x) in (int,float) and math.isfinite(x) for x in samples):
            raise ValueError("Invalid current trace")
        h=row["carrier_hz"]
        scores=[reference(samples,f32(f32(f)*f32(math.tau/1000))) for f in (h,h-3,h+3)]
        for k,v in (("target_projection",scores[0]),("local_contrast",scores[0]-max(scores[1:]))):
            if not math.isfinite(row[k]) or abs(row[k]-v)>TOL:
                raise ValueError("Independent numerical replay disagrees: "+k)
        if row["expected_on_band"] is not (row["stimulus"]=="target"):
            raise ValueError("Invalid target class")
    results=[]
    for window in WINDOWS:
        dev=[r for r in rows if r["window_ms"]==window and r["seed"]<100]
        test=[r for r in rows if r["window_ms"]==window and r["seed"]>=100]
        metrics={}
        for metric in ("target_projection","local_contrast"):
            lo=max(r[metric] for r in dev if not r["expected_on_band"])
            hi=min(r[metric] for r in dev if r["expected_on_band"])
            threshold=(lo+hi)/2 if lo<hi else None
            strata={}
            for label in STIMULI:
                subset=[r for r in test if r["stimulus"]==label]
                strata[label]=dict(trials=len(subset),accepted=None if threshold is None else sum(r[metric]>threshold for r in subset))
            passes=threshold is not None and all(v["accepted"]==(v["trials"] if k=="target" else 0) for k,v in strata.items())
            metrics[metric]=dict(largest_negative=lo,smallest_positive=hi,threshold=threshold,
                separated=lo<hi,evaluation=strata,passes_declared_panel=passes)
        results.append(dict(window_ms=window,metrics=metrics))
    return results

def verify(a):
    if a["schema"]!=SCHEMA or a["scope"]!="registered_synaptic_development_only" or a["source_sha256"]!=pins() or a["physical_status"]!="unknown" or a["execution_authority"]!="none":
        raise ValueError("Audit identity/scope mismatch")
    syn=a["synthetic"]
    expected=list(itertools.product((1,2,4,17,100,333),(0.,45.,60.),("silent","constant","target","adjacent","off_band","noise")))
    if [(r["window"],r["carrier_hz"],r["kind"]) for r in syn]!=expected:
        raise ValueError("Synthetic grid mismatch")
    for row in syn:
        if len(row["samples"])!=row["window"]:raise ValueError("Synthetic window mismatch")
        v=reference(row["samples"],math.tau*row["carrier_hz"]/1000)
        if not math.isfinite(row["observed"]) or not math.isclose(v,row["reference"],rel_tol=0,abs_tol=1e-10) or not math.isclose(abs(v-row["observed"]),row["abs_error"],rel_tol=0,abs_tol=1e-10) or row["abs_error"]>TOL:
            raise ValueError("Synthetic numerical mismatch")
    results=evaluate(a["measured"],a["profile"])
    if B.digest(results)!=B.digest(a["results"]):raise ValueError("Calibration summary changed")
    return dict(schema=SCHEMA,scope=a["scope"],synthetic_cases=len(syn),measured_cases=len(a["measured"]),
        max_synthetic_error=max(r["abs_error"] for r in syn),windows=results,
        physical_status="unknown",execution_authority="none",threshold_installed=False,
        verification="independent projection arithmetic and recorded calibration replay, not independent simulator execution")

def run(output,profile):
    if output.exists():raise FileExistsError(output)
    import torch
    from experiments.synaptic_projection_calibration_v1 import measure
    from experiments.run_environment import environment_fingerprint
    torch.set_num_threads(1)
    rows=[]
    for w,s,h,k in keys(profile):
        rows.append(dict(window_ms=w,**measure(s,h,w,k)))
    artifact=dict(schema=SCHEMA,scope="registered_synaptic_development_only",profile=profile,
        environment=environment_fingerprint(),source_sha256=pins(),synthetic=synthetic(),measured=rows,
        results=evaluate(rows,profile),physical_status="unknown",execution_authority="none")
    result=verify(artifact)
    B.write(output,artifact)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["run","verify"]);p.add_argument("file",type=Path)
    p.add_argument("--profile",choices=["smoke","full"],default="smoke")
    a=p.parse_args()
    print(json.dumps(run(a.file,a.profile) if a.action=="run" else verify(B.read(a.file)),indent=2,allow_nan=False))

if __name__=="__main__":main()
