"""V3 matched tempo comparison. Historical V1/V2 harnesses remain untouched.
Fixed arms share active nodes, drive, discrete update, data, and readout policy.
Trained arms share initial tensors and training-only validation, not gradients.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from symplectic_rf import CASTE_CON
from experiments import tempo_readout_only as R
from experiments import tempo_reference_baselines as B
from experiments.trial_state import independent_probe
from experiments.trained_specialist_gate import DampedOscillatorNet

PROTOCOL = "matched_tempo_v3"


def tensor_hash(tensors):
    h = hashlib.sha256()
    for name, t in sorted(tensors.items()):
        t = t.detach().cpu().contiguous()
        h.update(str((name, str(t.dtype), tuple(t.shape))).encode())
        h.update(t.numpy().tobytes())
    return h.hexdigest()


def dataset(seed, snr, window, n):
    # Preserve the V2 expected-power Gaussian stimulus and RNG draw order.
    gen = torch.Generator().manual_seed(seed * 100000 + int(-snr)*10 + 900 + window)
    t = torch.arange(window, dtype=torch.float32) / B.FS_HZ
    y = torch.randint(0, len(B.CLASSES_HZ), (n,), generator=gen)
    freq = torch.tensor(B.CLASSES_HZ, dtype=torch.float32)[y]
    phase = 2*math.pi*torch.rand(n, generator=gen)
    tone = torch.sin(2*math.pi*freq[:,None]*t[None,:] + phase[:,None])
    noise_std = tone.square().mean(dim=1, keepdim=True).sqrt() * 10**(-snr/20.)
    noise = noise_std * torch.randn(n, window, generator=gen)
    x = tone + noise
    sp, np = tone.double().square().mean(1), noise.double().square().mean(1)
    actual = 10*torch.log10(sp/np)
    if not torch.isfinite(x).all() or not torch.isfinite(actual).all():
        raise ValueError("invalid stimulus or realised SNR")
    return x, y, actual, sp, np


def data_record(x, y, actual, sp, np, n_train):
    return dict(data_sha256=tensor_hash(dict(x=x,y=y)),
                train_sha256=tensor_hash(dict(x=x[:n_train],y=y[:n_train])),
                test_sha256=tensor_hash(dict(x=x[n_train:],y=y[n_train:])),
                train_realised_snr_db=float(10*torch.log10(sp[:n_train].sum()/np[:n_train].sum())),
                test_realised_snr_db=float(10*torch.log10(sp[n_train:].sum()/np[n_train:].sum())),
                realised_snr_db=actual.tolist(), labels=y.tolist(), n_train=n_train)


def active_nodes(s):
    live = (s.caste == CASTE_CON) & (s.alpha > .1)
    if not live.any():
        raise ValueError("no live CON nodes")
    # V3 is a fixed fresh reservoir experiment, not an aged topology probe.
    if not torch.equal(live, s.caste == CASTE_CON):
        raise ValueError("inactive CON nodes outside fixed-reservoir protocol")
    return live


def linear_poles(s):
    live = active_nodes(s)
    w = s.omega[live].double()
    a = 1 + (s.b_damp[live]*s.dt).double()
    m = torch.stack((a-w*w, -w*a, w, a), dim=-1).reshape(-1,2,2)
    eig = torch.linalg.eigvals(m)
    radius = eig.abs().amax(dim=1)
    if not torch.isfinite(radius).all() or (radius >= 1).any():
        raise ValueError("unstable or non-finite uncoupled linear recurrence")
    return dict(max_radius=float(radius.max()),
                discrete_hz=(eig[:,0].angle().abs()/(2*math.pi*s.dt)).tolist())


@torch.no_grad()
def linear_trajectory(s, signals, drive):
    """Same split recurrence and drive insertion as step_oscillators.
    Remove coupling, spike-reset, clamp and policing. Start at zero.
    """
    live = active_nodes(s)
    w, p = s.omega[live], s.b_damp[live]*s.dt
    route = (s.sensory_mask[live] if s.input_routing == "anchors" else torch.ones_like(w)).float()
    x = torch.zeros(signals.shape[0], len(w), dtype=w.dtype)
    y = torch.zeros_like(x)
    current = (signals.double()*drive).float()
    xs = []
    for t in range(signals.shape[1]):
        yn = y + (p*y + w*x + current[:,t:t+1]*route)
        x = x + (p*x - w*yn)
        y = yn
        xs.append(x)
    return torch.stack(xs, dim=1)


@torch.no_grad()
def native_trajectory(s, signals, drive, arm):
    if arm not in ("native", "uncoupled_spiking", "linear_engine_check"):
        raise ValueError(arm)
    live = active_nodes(s)
    xs, diagnostics = [], []
    for signal in signals:
        trial = independent_probe(s)
        if arm != "native":
            trial.W.zero_(); trial.G.zero_(); trial.elig.zero_()
        if arm == "linear_engine_check":
            trial.thresh.fill_(float("inf")); trial.state_clamp = float("inf")
        path = []
        spikes = clamps = 0
        for sample in signal:
            fired = trial.step_oscillators(drive*float(sample))
            path.append(trial.x[live].clone())
            spikes += int(fired[live].sum())
            clamps += int(((trial.x[live].abs() >= .9*trial.state_clamp) |
                           (trial.y[live].abs() >= .9*trial.state_clamp)).sum())
        xs.append(torch.stack(path))
        diagnostics.append(dict(spikes=spikes, near_clamp_node_ticks=clamps))
    return torch.stack(xs), diagnostics


def quadrature_features(traj):
    t = torch.arange(traj.shape[1], dtype=traj.dtype)/B.FS_HZ
    angle = 2*math.pi*t[:,None]*torch.tensor(B.CLASSES_HZ,dtype=traj.dtype)[None,:]
    c = torch.einsum("btn,tf->bnf",traj,angle.cos())
    s = torch.einsum("btn,tf->bnf",traj,angle.sin())
    return ((c.square()+s.square())*(2./traj.shape[1])**2).flatten(1)


def projection_scores(signals):
    """Finite-window least-squares energy in each sin/cos span."""
    t = torch.arange(signals.shape[1],dtype=torch.float64)/B.FS_HZ
    x = signals.double()
    scores = []
    for f in B.CLASSES_HZ:
        a = torch.stack(((2*math.pi*f*t).cos(),(2*math.pi*f*t).sin()),dim=1)
        fitted = (x @ torch.linalg.pinv(a).T) @ a.T
        scores.append(fitted.square().sum(1))
    return torch.stack(scores,dim=1)


def ridge_predict(x, y, other, lam):
    x, other = x.double(), other.double()
    mu, sd = x.mean(0), x.std(0,unbiased=False)
    sd = torch.where(sd>1e-9,sd,torch.ones_like(sd))
    x, other = (x-mu)/sd, (other-mu)/sd
    target = F.one_hot(y,len(B.CLASSES_HZ)).double()
    prior = target.mean(0)
    w = torch.linalg.solve(x.T@x+lam*torch.eye(x.shape[1],dtype=x.dtype),x.T@(target-prior))
    return (other@w+prior).argmax(1)


def fitted_readout(x, y, n_train):
    if not torch.isfinite(x).all():
        raise FloatingPointError("non-finite readout features")
    perm = torch.randperm(n_train,generator=torch.Generator().manual_seed(0))
    folds = torch.tensor_split(perm,5)
    def score(lam):
        k = 0
        for i,val in enumerate(folds):
            tr = torch.cat([f for j,f in enumerate(folds) if j!=i])
            k += int((ridge_predict(x[tr],y[tr],x[val],lam)==y[val]).sum())
        return k
    scores = {lam:score(lam) for lam in R.LAMBDAS}
    best = max(scores,key=lambda lam:(scores[lam],-lam))
    return ridge_predict(x[:n_train],y[:n_train],x[n_train:],best), best


def outcome(pred, truth, **extra):
    k, n = int((pred==truth).sum()),len(truth)
    return dict(predictions=pred.tolist(),correct=k,trials=n,accuracy=k/n,
                wilson95=list(B.wilson(k,n)),**extra)


def fixed_run(seed,snr,window,n_train,n_test,drive):
    x,y,actual,sp,np = dataset(seed,snr,window,n_train+n_test)
    rec = data_record(x,y,actual,sp,np,n_train)
    with torch.random.fork_rng(devices=[]):
        s = R.build_reservoir(seed)
    if s.dt != 1/B.FS_HZ:
        raise ValueError("sample rate does not match substrate dt")
    live = active_nodes(s)
    rec.update(mode="fixed",seed=seed,snr_db=snr,window_ms=window,drive_amplitude=drive,
               config=s.cfg,live_nodes=live.nonzero().flatten().tolist(),
               reservoir_sha256=tensor_hash(dict(W=s.W,G=s.G,elig=s.elig,alpha=s.alpha,
                    omega=s.omega,b_damp=s.b_damp,thresh=s.thresh,caste=s.caste,
                    sensory_mask=s.sensory_mask,node_delay=s.node_delay)),poles=linear_poles(s))
    # Verify the reference recurrence against the actual engine on one identical signal.
    reference = linear_trajectory(s,x[:1],drive)
    engine,_ = native_trajectory(s,x[:1],drive,"linear_engine_check")
    torch.testing.assert_close(reference,engine,rtol=1e-5,atol=1e-6)
    rec["linear_engine_max_abs_error"] = float((reference-engine).abs().max())
    results = {}
    for arm in ("linear", "uncoupled_spiking", "native"):
        if arm == "linear":
            traj,diag = linear_trajectory(s,x,drive),None
        else:
            traj,diag = native_trajectory(s,x,drive,arm)
        f = quadrature_features(traj)
        pred,lam = fitted_readout(f,y,n_train)
        results[arm] = outcome(pred,y[n_train:],features=f.shape[1],ridge_lambda=lam,diagnostics=diag)
    for name,f in (("raw_fourier",B.goertzel_scores(x)),("raw_projection",projection_scores(x))):
        results[name] = outcome(f[n_train:].argmax(1),y[n_train:])
        pred,lam = fitted_readout(f,y,n_train)
        results[name+"_ridge"] = outcome(pred,y[n_train:],features=f.shape[1],ridge_lambda=lam)
    rec["results"] = results
    return rec


def paired_model(seed,n_osc):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed*17+1)
        template = DampedOscillatorNet(n_osc=n_osc,nonlinear=True)
    return {k:v.detach().clone() for k,v in template.state_dict().items()}


def new_model(state,n_osc,nonlinear):
    with torch.random.fork_rng(devices=[]):
        model = DampedOscillatorNet(n_osc=n_osc,nonlinear=nonlinear)
    model.load_state_dict(state)
    return model


def train_model(state,n_osc,nonlinear,x,y,epochs,lr):
    m = new_model(state,n_osc,nonlinear)
    opt = torch.optim.Adam(m.parameters(),lr=lr)
    losses = []
    for _ in range(epochs):
        opt.zero_grad()
        loss = F.cross_entropy(m(x),y)
        if not torch.isfinite(loss):
            raise FloatingPointError("non-finite training loss")
        loss.backward()
        if not all(p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters()):
            raise FloatingPointError("non-finite gradient")
        opt.step()
        if not all(torch.isfinite(p).all() for p in m.parameters()):
            raise FloatingPointError("non-finite parameters")
        losses.append(float(loss.detach()))
    return m.eval(),losses


@torch.no_grad()
def predict(m,x):
    logits = m(x)
    if not torch.isfinite(logits).all():
        raise FloatingPointError("non-finite logits")
    return logits.argmax(1)


@torch.no_grad()
def local_pole_radius(m):
    # One-step Jacobian at x=y=input=0; not necessarily an equilibrium,
    # not a global nonlinear stability guarantee.
    w2 = m.omega.double().square()
    gain = 1-m.bias.double().tanh().square() if m.nonlinear else torch.ones_like(w2)
    n = len(w2); eye = torch.eye(n,dtype=torch.float64)
    c = m.dt*(w2[:,None]*(gain[:,None]*m.W.double()-eye))
    d = torch.diag(1-m.dt*m.gamma().double())
    jac = torch.cat((torch.cat((eye+m.dt*c,m.dt*d),1),torch.cat((c,d),1)),0)
    return float(torch.linalg.eigvals(jac).abs().max())


def trained_run(seed,snr,window,n_train,n_test,n_osc,epochs,lr_grid):
    x,y,actual,sp,np = dataset(seed,snr,window,n_train+n_test)
    rec = data_record(x,y,actual,sp,np,n_train)
    state = paired_model(seed,n_osc)
    n_val = n_train//4
    rec.update(mode="trained",seed=seed,snr_db=snr,window_ms=window,n_osc=n_osc,epochs=epochs,
               lr_grid=list(lr_grid),validation_indices=list(range(n_val)),initial_sha256=tensor_hash(state))
    results = {}
    for name,nonlinear in (("trained_linear",False),("trained_tanh",True)):
        scores = {}
        for lr in lr_grid:
            m,_ = train_model(state,n_osc,nonlinear,x[n_val:n_train],y[n_val:n_train],epochs,lr)
            scores[lr] = int((predict(m,x[:n_val])==y[:n_val]).sum())
        best = max(scores,key=lambda lr:(scores[lr],-lr))
        m,losses = train_model(state,n_osc,nonlinear,x[:n_train],y[:n_train],epochs,best)
        results[name] = outcome(predict(m,x[n_train:]),y[n_train:],initial_sha256=tensor_hash(state),
               selected_lr=best,validation_correct={str(k):v for k,v in scores.items()},
               validation_n=n_val,train_accuracy=float((predict(m,x[:n_train])==y[:n_train]).float().mean()),
               first_loss=losses[0],last_loss=losses[-1],local_pole_radius=local_pole_radius(m),
               final_sha256=tensor_hash(m.state_dict()))
    results["raw_projection"] = outcome(projection_scores(x[n_train:]).argmax(1),y[n_train:])
    rec["results"] = results
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode",choices=("fixed","trained"),required=True)
    p.add_argument("--seeds",type=int,nargs="+",default=[0,1,2])
    p.add_argument("--snrs",type=float,nargs="+",default=[0.,-10.])
    p.add_argument("--window-ms",type=int,default=333)
    p.add_argument("--n-train",type=int,default=200)
    p.add_argument("--n-test",type=int,default=100)
    p.add_argument("--drive-amplitude",type=float,default=.05)
    p.add_argument("--n-osc",type=int,default=64)
    p.add_argument("--epochs",type=int,default=150)
    p.add_argument("--lr-grid",type=float,nargs="+",default=[.003,.01])
    p.add_argument("--output",type=Path,required=True)
    a = p.parse_args()
    if a.output.exists(): p.error("choose a new output path")
    if len(set(a.seeds))!=len(a.seeds) or len(set(a.snrs))!=len(a.snrs): p.error("duplicate factors")
    if min(a.seeds)<0 or not all(math.isfinite(v) for v in a.snrs): p.error("invalid factors")
    if a.window_ms<2 or a.n_train<8 or a.n_test<1: p.error("invalid trial counts/window")
    if not math.isfinite(a.drive_amplitude) or a.drive_amplitude<=0: p.error("invalid drive")
    if a.n_osc<1 or a.epochs<1 or len(set(a.lr_grid))!=len(a.lr_grid) or not all(math.isfinite(v) and v>0 for v in a.lr_grid): p.error("invalid training settings")
    torch.set_num_threads(1)
    rows = []
    for seed in a.seeds:
        for snr in a.snrs:
            if a.mode=="fixed": row=fixed_run(seed,snr,a.window_ms,a.n_train,a.n_test,a.drive_amplitude)
            else: row=trained_run(seed,snr,a.window_ms,a.n_train,a.n_test,a.n_osc,a.epochs,a.lr_grid)
            rows.append(row)
            print(seed,snr,{k:v["accuracy"] for k,v in row["results"].items()},flush=True)
    try: revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError): revision=None
    paths = (Path(__file__).resolve(),ROOT/"symplectic_rf.py",ROOT/"experiments/trial_state.py",ROOT/"experiments/tempo_readout_only.py",ROOT/"experiments/tempo_reference_baselines.py",ROOT/"experiments/trained_specialist_gate.py",ROOT/"test_substrate_fixes.py")
    artifact = dict(schema=PROTOCOL,revision=revision,source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                    python=platform.python_version(),torch=str(torch.__version__),platform=platform.platform(),threads=torch.get_num_threads(),records=rows)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f: json.dump(artifact,f,indent=2,allow_nan=False)


if __name__=="__main__": main()
