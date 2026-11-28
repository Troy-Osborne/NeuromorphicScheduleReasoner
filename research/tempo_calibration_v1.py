"""Versioned, paired classical reference and noise calibration (issue #11)."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path
import torch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments import matched_tempo_v3 as M
from experiments import tempo_reference_baselines as B

SEEDS = (0, 1, 2)
SNRS = (0., -10., -20., -30.)
WINDOWS = (100, 200, 333, 1000)
N_TRAIN, N_TEST = 200, 400
SOURCES = ('research/tempo_calibration_v1.py', 'experiments/matched_tempo_v3.py',
           'experiments/tempo_reference_baselines.py', 'experiments/tempo_readout_only.py',
           'experiments/trained_specialist_gate.py', 'experiments/trial_state.py',
           'symplectic_rf.py', 'test_substrate_fixes.py')


def majority(y):
    return int(torch.bincount(y, minlength=len(B.CLASSES_HZ)).argmax())


def condition(seed, snr, window, n_train=N_TRAIN, n_test=N_TEST):
    x,y,actual,sp,np = M.dataset(seed,snr,window,n_train+n_test)
    old_x,old_y = B.make_signals(len(y),snr,window,
        torch.Generator().manual_seed(seed*100000+int(-snr)*10+900+window))
    if not torch.equal(x,old_x) or not torch.equal(y,old_y):
        raise ValueError('reference and matched stimulus generators disagree')
    r = M.data_record(x,y,actual,sp,np,n_train)
    train,test = y[:n_train],y[n_train:]
    label = majority(train)
    preds = {'majority_train':torch.full_like(test,label),
             'goertzel':B.goertzel_scores(x[n_train:]).argmax(1),
             'resonator':B.resonator_scores(x[n_train:]).argmax(1),
             'finite_projection':M.projection_scores(x[n_train:]).argmax(1)}
    r.update(seed=seed,nominal_snr_db=snr,window_ms=window,n_test=n_test,
             tone_power=sp.tolist(),noise_power=np.tolist(),majority_label=label,
             train_counts=torch.bincount(train,minlength=4).tolist(),
             methods={k:dict(predictions=p.tolist(),correct=int((p==test).sum())) for k,p in preds.items()})
    return r


def run():
    torch.set_num_threads(1)
    return dict(schema='nsr.tempo_calibration/1',python=platform.python_version(),
                torch=str(torch.__version__),threads=torch.get_num_threads(),
                source_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCES},
                rows=[condition(s,z,w) for s in SEEDS for z in SNRS for w in WINDOWS])


def verify(d, root=ROOT):
    """Verify declared coverage, powers, split metrics and predictions; not execution attestation."""
    def require(ok,why):
        if not ok: raise ValueError(why)
    require(d['schema']=='nsr.tempo_calibration/1','schema')
    require(set(d['source_sha256'])==set(SOURCES) and all(hashlib.sha256((root/p).read_bytes()).hexdigest()==v for p,v in d['source_sha256'].items()),'source pins')
    expected={(s,z,w) for s in SEEDS for z in SNRS for w in WINDOWS}; seen=set(); summary=[]
    for r in d['rows']:
        key=(r['seed'],r['nominal_snr_db'],r['window_ms'])
        require(key in expected and key not in seen,'trial key');seen.add(key)
        require(r['n_train']==N_TRAIN and r['n_test']==N_TEST,'split')
        y=r['labels'];sp=r['tone_power'];np=r['noise_power'];a=r['realised_snr_db']
        require(len(y)==len(sp)==len(np)==len(a)==N_TRAIN+N_TEST,'coverage')
        require(all(type(v) is int and 0<=v<4 for v in y),'labels')
        require(all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in sp+np),'powers')
        require(all(math.isclose(v,10*math.log10(s/n),abs_tol=1e-10) for s,n,v in zip(sp,np,a)),'realised SNR')
        for tag,sl in [('train',slice(0,N_TRAIN)),('test',slice(N_TRAIN,None))]:
            actual=10*math.log10(sum(sp[sl])/sum(np[sl]))
            require(math.isclose(actual,r[tag+'_realised_snr_db'],abs_tol=1e-10),'aggregate SNR')
        counts=[y[:N_TRAIN].count(i) for i in range(4)];label=counts.index(max(counts))
        require(r['train_counts']==counts and r['majority_label']==label,'majority label')
        require(set(r['methods'])=={'majority_train','goertzel','resonator','finite_projection'},'method coverage')
        for name,m in r['methods'].items():
            p=m['predictions'];require(len(p)==N_TEST and all(type(v) is int and 0<=v<4 for v in p),'predictions')
            require(m['correct']==sum(a==b for a,b in zip(p,y[N_TRAIN:])),'accuracy')
            if name=='majority_train': require(p==[label]*N_TEST,'test label leakage')
        summary.append(dict(seed=key[0],snr=key[1],window=key[2],realised=r['test_realised_snr_db'],correct={k:v['correct'] for k,v in r['methods'].items()}))
    require(seen==expected,'missing conditions')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);args=p.parse_args()
    if args.output.exists(): raise FileExistsError(args.output)
    data=run(); rows=verify(data)
    with args.output.open('x',encoding='utf-8') as f: json.dump(data,f,allow_nan=False,separators=(',',':'))
    print('verified conditions:',len(rows),'max absolute test SNR error:',max(abs(r['realised']-r['snr']) for r in rows))
