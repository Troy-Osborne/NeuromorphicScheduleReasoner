"""Physical RF pilot: fixed small candidate circuits plus explicit interventions.

No claim that a given weight pattern computes a named gate. Readout and stimulus
are fixed before execution. The exact reference model is a separate control.
Growth/fork/kill are forced operations here, not autonomous development.
"""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import itertools
import json
import math
import platform
import subprocess
import sys
from pathlib import Path
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from symplectic_rf import MorphogeneticSubstrate
from experiments.trial_state import independent_probe

A,B,BIAS,OUT,CHILD=range(5)
CONFIG=dict(max_nodes=5,seed_nodes=4,phasor_dim=32,resonant_band_hz=(45,45),
            input_routing="anchors",n_anchors=3,damping_mode="bandwidth",
            resonance_bw_hz=3.0,telemetry_mode="lazy_provenance",fork_wiring="inherit")
# W[post,pre]. Bias is a constant active carrier channel, not a DC offset.
CANDIDATES={"null":(0.,0.,0.),"a":(2.,0.,0.),"sum_low":(0.5,0.5,0.),
            "sum_high":(2.,2.,0.),"inhibit":(-2.,0.,2.),"biased_sum":(2.,2.,-1.)}
ARMS=("live","remove_a","remove_b","fork","fork_then_prune","insert_relay")
INPUTS=tuple(itertools.product((0,1),repeat=2))
SETTLE=200
MEASURE=300
RATE_THRESHOLD=.02


def build(weights,seed):
    torch.manual_seed(seed)
    s=MorphogeneticSubstrate(CONFIG,device="cpu")
    for i in range(4):
        s._init_con_node(i,45.)
    s.sensory_mask[:3]=True
    s.W[OUT,:3]=torch.tensor(weights)
    s.G[s.W!=0]=.5
    return s


def state_hash(s):
    h=hashlib.sha256()
    for k,v in sorted(vars(s).items()):
        if torch.is_tensor(v):
            h.update(k.encode())
            h.update(str(v.dtype).encode())
            h.update(str(tuple(v.shape)).encode())
            h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def intervene(s,arm):
    if arm in ("remove_a","remove_b"):
        pre=A if arm=="remove_a" else B
        s.W[OUT,pre]=s.G[OUT,pre]=0
    elif arm in ("fork","fork_then_prune"):
        # Fork at same carrier to study duplication without a frequency shift.
        # Actual engine gives child alpha .6 and splits parent energy.
        with contextlib.redirect_stdout(None):
            s._fork_node(OUT,CHILD,shift_hz=0.)
        if arm=="fork_then_prune":
            s._kill_node(CHILD)
    elif arm=="insert_relay":
        # Insert a computational stage into the A->OUT line, when it exists.
        old=float(s.W[OUT,A])
        if old:
            s._init_con_node(CHILD,45.)
            s.W[OUT,A]=s.G[OUT,A]=0.
            s.W[CHILD,A]=2.
            s.W[OUT,CHILD]=old
            s.G[CHILD,A]=s.G[OUT,CHILD]=.5
    elif arm!="live":
        raise ValueError(arm)


@torch.no_grad()
def execute(baseline,seed,arm,a,b,amplitude,phase):
    s=independent_probe(baseline)
    initial=state_hash(s)
    # Fork consumes RNG, so isolate its seed and restore process RNG afterwards.
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed+100000)
        intervene(s,arm)
    intervention=state_hash(s)
    counts=torch.zeros(5,dtype=torch.int64)
    energy=torch.zeros(5)
    for t in range(SETTLE+MEASURE):
        carrier=amplitude*math.sin(2*math.pi*45*t*s.dt+phase)
        spike=s.step_oscillators(torch.tensor([a*carrier,b*carrier,carrier,0.,0.]))
        if t>=SETTLE:
            counts+=spike.long()
            energy+=s.x.square()+s.y.square()
    rate=float(counts[OUT])/MEASURE
    return dict(seed=seed,arm=arm,a=a,b=b,amplitude=amplitude,phase=phase,
                initial_sha256=initial,intervened_sha256=intervention,
                spike_counts=counts.tolist(),rms=(energy/MEASURE).sqrt().tolist(),
                output=int(rate>=RATE_THRESHOLD),rate=rate,
                live_nodes=int((s.alpha>.1).sum()),edge_count=int((s.W!=0).sum()))


def summarize(rows):
    tables={}
    for arm in ARMS:
        table=[]
        for a,b in INPUTS:
            values={r["output"] for r in rows if (r["arm"],r["a"],r["b"])==(arm,a,b)}
            table.append(next(iter(values)) if len(values)==1 else None)
        tables[arm]=table
    keyed={(r["seed"],r["a"],r["b"],r["amplitude"],r["phase"]):r
           for r in rows if r["arm"]=="live"}
    comparisons={}
    for arm in ARMS[1:]:
        pairs=[(keyed[(r["seed"],r["a"],r["b"],r["amplitude"],r["phase"])],r)
               for r in rows if r["arm"]==arm]
        if not all(a["initial_sha256"]==b["initial_sha256"] for a,b in pairs):
            raise AssertionError("unmatched initial states")
        comparisons[arm]={"n":len(pairs),"changed_bits":sum(a["output"]!=b["output"] for a,b in pairs),
                          "mean_abs_rate_delta":sum(abs(a["rate"]-b["rate"]) for a,b in pairs)/len(pairs)}
    return dict(tables=tables,paired_interventions=comparisons)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--seeds",type=int,nargs="+",default=[0,1,2])
    p.add_argument("--candidates",choices=tuple(CANDIDATES),nargs="+",default=list(CANDIDATES))
    a=p.parse_args()
    if len(set(a.seeds))!=len(a.seeds) or len(set(a.candidates))!=len(a.candidates):
        p.error("duplicate seed or candidate")
    torch.set_num_threads(1)
    results=[]
    for cid in a.candidates:
        rows=[]
        for seed in a.seeds:
            baseline=build(CANDIDATES[cid],seed)
            for (x,y),amp,phase,arm in itertools.product(INPUTS,(.4,.85),(0.,math.pi/2),ARMS):
                rows.append(execute(baseline,seed,arm,x,y,amp,phase))
            # Driven replay, not just silence.
            row=next(r for r in rows if r["seed"]==seed and r["arm"]=="live" and (r["a"],r["b"])==(1,1))
            replay=execute(baseline,seed,"live",1,1,row["amplitude"],row["phase"])
            if replay!=row:
                raise AssertionError("driven replay mismatch")
        summary=summarize(rows)
        results.append(dict(id=cid,weights=CANDIDATES[cid],summary=summary,trials=rows))
        print(cid,summary,flush=True)
    try:
        revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):
        revision=None
    out=dict(schema="microcircuit_substrate_screen_v0",revision=revision,
             source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                            for f in (Path(__file__).resolve(),ROOT/"symplectic_rf.py",ROOT/"experiments/trial_state.py")},
             config=CONFIG,seeds=a.seeds,settle=SETTLE,measure=MEASURE,rate_threshold=RATE_THRESHOLD,
             amplitudes=[.4,.85],phases=[0.,math.pi/2],torch=str(torch.__version__),
             python=platform.python_version(),results=results)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(out,f,indent=2,allow_nan=False)


if __name__=="__main__":
    main()
