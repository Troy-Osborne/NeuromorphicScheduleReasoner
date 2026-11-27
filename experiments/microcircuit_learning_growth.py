"""Controlled physical learning, growth and metabolic pruning experiments.

This is exploratory, with predeclared rules, not an autonomous discovery claim.
Weights are learned in training only; held contexts receive no dopamine.
Development arms differ only in the named intervention. Record failed growth
and failed learning rather than tuning until an arm succeeds.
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
from experiments.microcircuit_substrate_screen import (
    A,B,BIAS,OUT,CHILD,INPUTS,CONFIG,build,execute,state_hash,summarize)
from experiments.trial_state import independent_probe
from symplectic_rf import MorphogeneticSubstrate

TRAIN_AMPLITUDE=.6
TRAIN_PHASE=0.
TEST_CONTEXTS=((.4,math.pi/2),(.85,math.pi/2),(.4,math.pi/4),(.85,math.pi/4))
EPOCHS=8
WINDOW=300
TARGETS={"and":(0,0,0,1),"or":(0,1,1,1),"xor":(0,1,1,0)}
RULES=("no_reward","signed_error","positive_correct")


def drive(s,a,b,t,amplitude,phase,frequency=45.):
    c=amplitude*math.sin(2*math.pi*frequency*t*s.dt+phase)
    return torch.tensor([a*c,b*c,c,0.,0.])


def bits(rows):
    return [next(iter(v)) if len(v)==1 else None for v in
            ({r["output"] for r in rows if (r["a"],r["b"])==(a,b)} for a,b in INPUTS)]


@torch.no_grad()
def train(seed,task,rule):
    # Same starting topology and weights for every rule. No test-context access.
    baseline=build((1.,1.,-.5),seed)
    initial=state_hash(baseline)
    training=[]
    for epoch in range(EPOCHS):
        for idx,(a,b) in enumerate(INPUTS):
            y=TARGETS[task][idx]
            s=independent_probe(baseline)
            count=0
            for t in range(WINDOW):
                spikes=s.step_oscillators(drive(s,a,b,t,TRAIN_AMPLITUDE,TRAIN_PHASE))
                count+=int(spikes[OUT])
            predicted=int(count/WINDOW>=.02)
            d=0. if rule=="no_reward" else (
                float(y-predicted) if rule=="signed_error" else float(y==predicted and y==1))
            dopamine=torch.zeros(5)
            dopamine[OUT]=d
            before=s.W.clone()
            for t in range(WINDOW,2*WINDOW):
                s.step_oscillators(drive(s,a,b,t,TRAIN_AMPLITUDE,TRAIN_PHASE),dopamine=dopamine)
                # Same finite weight bounds for all arms. No new edges.
                s.W.clamp_(-4.,4.)
            delta=float((s.W-before).abs().sum())
            baseline.W.copy_(s.W)
            # All subsequent samples start with canonical gains and zero
            # eligibility; only the learned weights transfer between samples.
            baseline.G.zero_()
            baseline.G[baseline.W!=0]=.5
            baseline.elig.zero_()
            training.append(dict(epoch=epoch,a=a,b=b,target=y,prediction=predicted,
                                 dopamine=d,weight_change_l1=delta,weights=baseline.W[OUT,:3].tolist()))
    return baseline,initial,training


def evaluate(baseline,seed,task):
    rows=[]
    for (a,b),(amp,phase) in itertools.product(INPUTS,TEST_CONTEXTS):
        r=execute(baseline,seed,"live",a,b,amp,phase)
        r["target"]=TARGETS[task][2*a+b]
        rows.append(r)
    return dict(accuracy=sum(r["output"]==r["target"] for r in rows)/len(rows),
                table=bits(rows),rows=rows)


def learning(seed,task):
    result=[]
    for rule in RULES:
        baseline,initial,training=train(seed,task,rule)
        result.append(dict(rule=rule,initial_sha256=initial,training=training,
                           final_weights=baseline.W[OUT,:3].tolist(),test=evaluate(baseline,seed,task)))
    assert len({r["initial_sha256"] for r in result})==1
    return dict(seed=seed,task=task,arms=result)


@torch.no_grad()
def development(seed,condition,mode):
    """Matched non-growth processes in both arms. A low-energy target is
    explicitly induced in pruning arms; the engine decides when to kill.
    """
    cfg=dict(CONFIG,onset_mode="zgate",snr_mode=mode,
             max_forks_per_tick=0 if condition!="growth_enabled" else 1,
             fork_offsets_hz=(3.,),node_warmup_ticks=10,
             initial_energy_budget=19.)
    torch.manual_seed(seed)
    s=MorphogeneticSubstrate(cfg,device="cpu")
    for i in range(4):
        s._init_con_node(i,45.)
    s.sensory_mask[:3]=True
    s.W[OUT,:3]=torch.tensor([1.,1.,-.5])
    s.G[s.W!=0]=.5
    initial=state_hash(s)
    if condition=="low_energy_prune":
        s.energy[OUT]=.01
    records=[]
    phase=0.
    for tick in range(45):
        freq=45. if tick<20 else 54.
        for k in range(s.steps_per_dev_tick):
            phase=(phase+2*math.pi*freq*s.dt)%(2*math.pi)
            c=.85*math.sin(phase)
            s.step_oscillators(torch.tensor([c,c,c,0.,0.]))
        before=s.alpha.clone()
        with contextlib.redirect_stdout(None):
            metrics,gate_count,n_forks=s.step_metabolism_and_rewrites(
                s._err_accum/max(1,s._err_count),
                reward_rebate=0. if condition in ("low_energy_prune","normal_energy_control") else .5)
        s._err_accum.zero_()
        s._err_count=0
        records.append(dict(tick=tick,frequency=freq,gate_count=gate_count,forks=n_forks,
                            newly_inactive=torch.where((before>.1)&(s.alpha<=.1))[0].tolist(),
                            alpha=s.alpha.tolist(),energy=s.energy.tolist(),
                            caste=s.caste.tolist(),carriers_hz=(s.omega*1000/(2*math.pi)).tolist(),
                            edges=int((s.W!=0).sum()),snr=metrics["snr"].tolist()))
    return dict(seed=seed,condition=condition,snr_mode=mode,initial_sha256=initial,
                total_forks=sum(r["forks"] for r in records),ticks=records)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--seeds",type=int,nargs="+",default=[0,1,2])
    p.add_argument("--tasks",nargs="+",choices=tuple(TARGETS),default=list(TARGETS))
    p.add_argument("--section",choices=("all","learning","development"),default="all")
    a=p.parse_args()
    if len(set(a.seeds))!=len(a.seeds) or len(set(a.tasks))!=len(a.tasks):
        p.error("duplicates")
    torch.set_num_threads(1)
    learn=[]
    dev=[]
    if a.section in ("all","learning"):
        for seed,task in itertools.product(a.seeds,a.tasks):
            r=learning(seed,task)
            learn.append(r)
            print(seed,task,[(q["rule"],q["test"]["accuracy"],q["test"]["table"]) for q in r["arms"]],flush=True)
    if a.section in ("all","development"):
        for seed,mode in itertools.product(a.seeds,("input","projection")):
            batch=[development(seed,condition,mode) for condition in
                   ("growth_disabled","growth_enabled","normal_energy_control","low_energy_prune")]
            assert len({r["initial_sha256"] for r in batch})==1
            dev.extend(batch)
            print(seed,mode,[(r["condition"],r["total_forks"],r["ticks"][-1]["alpha"]) for r in batch],flush=True)
    try:
        rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):
        rev=None
    out=dict(schema="microcircuit_learning_growth_v0",revision=rev,python=platform.python_version(),
             torch=str(torch.__version__),config=CONFIG,epochs=EPOCHS,window=WINDOW,
             train_context=[TRAIN_AMPLITUDE,TRAIN_PHASE],test_contexts=TEST_CONTEXTS,
             seeds=a.seeds,tasks=a.tasks,section=a.section,
             source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                 for f in (Path(__file__).resolve(),ROOT/"symplectic_rf.py",
                           ROOT/"experiments/microcircuit_substrate_screen.py",ROOT/"experiments/trial_state.py")},
             learning=learn,development=dev)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(out,f,indent=2,allow_nan=False)


if __name__=="__main__":
    main()
