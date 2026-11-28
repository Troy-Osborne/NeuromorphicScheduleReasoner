"""Declarative, resumable local experiment batches (NSR batch/1)."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import math
import os
import platform
import re
import subprocess
import sys
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SCHEMA = 'nsr.batch/1'
# No arbitrary commands, expressions, paths or script names from a plan.
SPECS = {
    'cascade': ('physical_cascade_v1.py', {'split':str,'depths':list,'candidates':list}),
    'discovery': ('functional_discovery_v0.py', {'seeds':list,'amplitudes':list,'candidates':list}),
    'tempo_fixed': ('matched_tempo_v3.py', {'seeds':list,'snrs':list,'window_ms':int,'n_train':int,'n_test':int,'drive_amplitude':float}),
    'tempo_trained': ('matched_tempo_v3.py', {'seeds':list,'snrs':list,'window_ms':int,'n_train':int,'n_test':int,'n_osc':int,'epochs':int,'lr_grid':list}),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    def pairs(items):
        d = dict(items)
        require(len(d)==len(items), 'duplicate JSON key')
        return d
    obj = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs)
    canonical(obj)  # rejects NaN, Infinity and overflowing exponents
    return obj


def write(path, value):
    # Exclusive creation. Partial receipts are never considered complete.
    with path.open('x', encoding='utf-8') as f:
        f.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n')
        f.flush(); os.fsync(f.fileno())


def sources():
    files = [*ROOT.glob('*.py'), *ROOT.glob('*.pl'), *ROOT.glob('experiments/*.py')]
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}


def environment():
    import torch
    return dict(python=platform.python_version(), executable=sys.executable,
                torch=str(torch.__version__), cuda=torch.version.cuda,
                platform=platform.platform(), machine=platform.machine(), threads=1)


def number(v):
    return type(v) in (int,float) and math.isfinite(v)


def seq(v, test, name):
    require(type(v) is list and 0<len(v)<=128 and all(test(x) for x in v), 'invalid '+name)
    require(len({canonical(x) for x in v})==len(v) and len(set(v))==len(v), 'duplicate '+name)


def validate_params(kind, p):
    _, fields = SPECS[kind]
    require(set(p)==set(fields), 'parameter keys must match '+kind)
    for k,t in fields.items():
        require(number(p[k]) if t is float else type(p[k]) is t, 'wrong type: '+k)
    if kind=='cascade':
        require(p['split'] in ('smoke','dev','holdout'), 'invalid split')
        seq(p['depths'],lambda x:type(x) is int and x in (1,2,4,8),'depths')
        seq(p['candidates'],lambda x:x in ('native2','native4','native8','fixed4','fixed8'),'candidates')
        require(p['split']!='holdout' or len(p['candidates'])==1,'holdout requires one frozen candidate')
    else:
        seq(p['seeds'],lambda x:type(x) is int and 0<=x<=1000000,'seeds')
        if kind=='discovery':
            seq(p['amplitudes'],lambda x:number(x) and 0<x<=10,'amplitudes')
            seq(p['candidates'],lambda x:type(x) is str and x in [f'c{i:02}' for i in range(7)],'candidates')
        else:
            seq(p['snrs'],lambda x:number(x) and -40<=x<=40 and int(x)==x,'snrs')
            require(4<=p['window_ms']<=2000 and 8<=p['n_train']<=2000 and 1<=p['n_test']<=1000,'invalid tempo size')
            if kind=='tempo_fixed': require(0<p['drive_amplitude']<=10,'invalid drive')
            else:
                require(1<=p['n_osc']<=128 and 1<=p['epochs']<=1000,'invalid training budget')
                seq(p['lr_grid'],lambda x:number(x) and 0<x<=1,'lr_grid')


def compile_plan(plan):
    require(type(plan) is dict and set(plan)=={'schema','name','purpose','required_sources','max_jobs','groups'},'invalid plan fields')
    require(plan['schema']==SCHEMA and type(plan['name']) is str and re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',plan['name']), 'invalid plan identity')
    require(type(plan['purpose']) is str and 0<len(plan['purpose'])<=4000,'invalid purpose')
    require(type(plan['max_jobs']) is int and 1<=plan['max_jobs']<=256,'invalid job budget')
    require(type(plan['required_sources']) is dict and all(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) for v in plan['required_sources'].values()),'invalid source pins')
    require(type(plan['groups']) is list and 0<len(plan['groups'])<=256,'invalid groups')
    jobs=[]; names=set(); seen=set(); held=set()
    for g in plan['groups']:
        require(type(g) is dict and set(g)=={'id','protocol','params','matrix','timeout_seconds','claim'},'invalid group fields')
        name,kind=g['id'],g['protocol']
        require(type(name) is str and re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',name) and name not in names,'invalid or duplicate group')
        names.add(name)
        require(kind in SPECS and type(g['claim']) is str and len(g['claim'])<=1000,'unknown protocol or invalid claim')
        require(type(g['timeout_seconds']) is int and 1<=g['timeout_seconds']<=86400,'invalid timeout')
        fixed,matrix=g['params'],g['matrix']
        require(type(fixed) is dict and type(matrix) is dict and not set(fixed)&set(matrix),'overlapping params/matrix')
        keys=sorted(matrix)
        require(all(type(matrix[k]) is list and 0<len(matrix[k])<=128 for k in keys),'invalid matrix')
        require(len(jobs)+math.prod(len(matrix[k]) for k in keys)<=plan['max_jobs'],'job budget exceeded')
        for values in itertools.product(*(matrix[k] for k in keys)):
            p=dict(fixed,**dict(zip(keys,values))); validate_params(kind,p)
            # Reject overlap in atomic trial blocks, not just duplicate job JSON.
            if kind=='cascade':
                cells=itertools.product([p['split']],p['depths'],p['candidates'])
                if p['split']=='holdout': held.update(p['candidates'])
            elif kind=='discovery': cells=itertools.product(p['seeds'],p['amplitudes'],p['candidates'])
            else: cells=itertools.product(p['seeds'],p['snrs'],[p['window_ms']])
            for cell in cells:
                key=(kind,*cell); require(key not in seen,'overlapping trial block'); seen.add(key)
            job=dict(group=name,protocol=kind,params=p,timeout_seconds=g['timeout_seconds'],claim=g['claim'])
            job['id']=f'{name}-{digest(job)[:16]}'; jobs.append(job)
    require(len(held)<=1,'multiple holdout candidates across batch')
    return jobs


def command(job, output):
    kind=job['protocol']; script,_=SPECS[kind]
    args=[sys.executable,str(ROOT/'experiments'/script)]
    if kind.startswith('tempo_'): args+=['--mode',kind.split('_')[1]]
    for k,v in sorted(job['params'].items()):
        args+=['--'+k.replace('_','-'), *map(str,v if type(v) is list else [v])]
    return args+['--output',str(output)]


def exact_grid(actual, expected):
    require(len(actual)==len(set(actual)) and set(actual)==set(expected),'missing, unexpected or duplicate trial keys')


def verify_output(job, path, pinned_sources):
    a=read(path); p=job['params']; kind=job['protocol']
    expected_schema={'cascade':'physical_cascade_v1','discovery':'functional_discovery_v0','tempo_fixed':'matched_tempo_v3','tempo_trained':'matched_tempo_v3'}[kind]
    require(a.get('schema')==expected_schema,'artifact schema mismatch')
    hashes=a.get('source_sha256',{})
    script='experiments/'+SPECS[kind][0]
    require(script in {k.replace('\\','/') for k in hashes} and 'symplectic_rf.py' in hashes,'missing source fingerprint')
    for k,v in hashes.items(): require(pinned_sources.get(k.replace('\\','/'))==v,'artifact source mismatch: '+k)
    if kind=='cascade':
        from experiments import physical_cascade_v1 as C
        seeds,amps,phases=C.CONTEXTS[p['split']]
        require(a['split']==p['split'] and a['depths']==p['depths'] and set(a['candidates'])==set(p['candidates']),'cascade factors mismatch')
        require(a['seeds']==list(seeds) and a['amplitudes']==list(amps) and a['phases']==list(phases),'cascade contexts mismatch')
        require(a['min_spikes']==C.MIN_SPIKES and a['measure']==C.MEASURE and a['settle']==C.SETTLE,'cascade measurement mismatch')
        rows=a['trials']; key=lambda r:(r['depth'],r['candidate'],r['seed'],r['amplitude'],r['phase'],r['arm'])
        exact_grid([key(r) for r in rows],itertools.product(p['depths'],p['candidates'],seeds,amps,phases,C.ARMS))
        for r in rows:
            require(r['path']==list(C.path_nodes(r['depth'])) and r['edges']==[list(e) for e in C.edges(r['depth'],r['arm'])],'cascade topology mismatch')
            require(set(r['counts'])=={'quiet','on','recovery'} and all(len(v)==C.N and all(type(x) is int and 0<=x<=C.MEASURE for x in v) for v in r['counts'].values()),'invalid spike counts')
            counts={k:v[C.OUT] for k,v in r['counts'].items()}; table,passed=C.classify(counts,r['arm'])
            require(r['output_counts']==counts and r['table']==table and r['passed'] is passed,'cascade outcome mismatch')
        require(a['summary']==C.summarize(rows),'cascade summary mismatch')
        return dict(trials=len(rows),scientific_passes=sum(r['passed'] for r in rows))
    if kind=='discovery':
        from experiments import functional_discovery_v0 as F
        require(a['seeds']==p['seeds'] and a['amplitudes']==p['amplitudes'] and a['artifact_version']==2,'discovery factors mismatch')
        exact_grid([c['id'] for c in a['candidates']],p['candidates'])
        require(a['measure_ticks']==F.MEASURE and a['threshold']==F.THRESHOLD,'discovery measurement mismatch')
        require(not F.verify_artifact(a),'discovery verifier rejected artifact')
        for c in a['candidates']:
            require(c['weights']==list(F.CANDIDATES[c['id']]),'candidate weight mismatch')
            exact_grid([(r['seed'],r['amplitude'],r['arm'],r['a'],r['b']) for r in c['trials']],F.expected_trials(p['seeds'],p['amplitudes']))
            for r in c['trials']:
                require(len(r['spike_counts'])==3 and all(type(x) is int and 0<=x<=F.MEASURE for x in r['spike_counts']),'invalid discovery counts')
                rate=r['spike_counts'][F.OUT]/F.MEASURE
                require(r['output_rate']==rate and r['y']==int(rate>=F.THRESHOLD),'discovery outcome mismatch')
            exact_grid([(r['seed'],r['amplitude'],r['arm'],r['a'],r['b']) for r in c['replay_checks']],F.replay_plan(p['seeds'],p['amplitudes']))
            require(c['replay_identical'] is True and all(r['identical'] is True for r in c['replay_checks']),'discovery replay mismatch')
        return dict(trials=sum(len(c['trials']) for c in a['candidates']))
    rows=a['records']; exact_grid([(r['seed'],r['snr_db']) for r in rows],itertools.product(p['seeds'],p['snrs']))
    arms={'linear','uncoupled_spiking','native','raw_fourier','raw_projection','raw_fourier_ridge','raw_projection_ridge'} if kind=='tempo_fixed' else {'trained_linear','trained_tanh','raw_projection'}
    for r in rows:
        require(r['mode']==kind.split('_')[1] and r['window_ms']==p['window_ms'] and r['n_train']==p['n_train'],'tempo factors mismatch')
        if kind=='tempo_fixed': require(r['drive_amplitude']==p['drive_amplitude'],'tempo drive mismatch')
        else:
            require(all(r[k]==p[k] for k in ('n_osc','epochs','lr_grid')),'training settings mismatch')
            require(all(r['results'][k]['initial_sha256']==r['initial_sha256'] for k in ('trained_linear','trained_tanh')),'training initial state mismatch')
        labels=r['labels']; truth=labels[p['n_train']:]
        require(len(labels)==p['n_train']+p['n_test'] and all(type(x) is int and 0<=x<4 for x in labels),'invalid labels')
        require(len(r['realised_snr_db'])==len(labels) and set(r['results'])==arms,'tempo coverage mismatch')
        for v in r['results'].values():
            pred=v['predictions']; require(len(pred)==len(truth) and all(type(x) is int and 0<=x<4 for x in pred),'invalid predictions')
            correct=sum(x==y for x,y in zip(pred,truth)); require(v['correct']==correct and v['trials']==len(truth) and v['accuracy']==correct/len(truth),'tempo accuracy mismatch')
    return dict(conditions=len(rows),test_observations=len(rows)*p['n_test'])


@contextmanager
def lock(folder):
    # Local OS advisory lock; released automatically on process termination.
    with (folder/'batch.lock').open('a+b') as f:
        if os.name=='nt':
            import msvcrt
            if f.tell()==0: f.write(b'0'); f.flush()
            f.seek(0); msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        try: yield
        finally:
            if os.name=='nt': f.seek(0); msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def completed(folder, job, manifest):
    base=folder/job['id']; found=[]
    if not base.exists(): return False
    for attempt in sorted(base.glob('attempt-*')):
        receipt=attempt/'receipt.json'
        if not receipt.exists(): continue
        r=read(receipt)
        require(r['job_id']==job['id'] and r['manifest_sha256']==digest(manifest),'receipt identity mismatch')
        if r['status']!='complete': continue
        actual={x.name:sha(x) for x in attempt.iterdir() if x.is_file() and x!=receipt}
        require(actual==r['files'],'completed artifact changed')
        require(verify_output(job,attempt/'result.json',manifest['sources'])==r['verification'],'receipt verification mismatch')
        found.append(attempt)
    require(len(found)<=1,'multiple complete attempts')
    return bool(found)


def run_job(folder, job, manifest):
    if completed(folder,job,manifest): print('SKIP',job['id'],flush=True); return True
    base=folder/job['id']; base.mkdir(exist_ok=True)
    n=max([int(x.name.split('-')[1]) for x in base.glob('attempt-*')]+[0])+1
    attempt=base/f'attempt-{n:04d}'; attempt.mkdir()
    output=attempt/'result.json'; args=command(job,output)
    started=time.time(); write(attempt/'intent.json',dict(job=job,argv=args,started_unix=started,manifest_sha256=digest(manifest)))
    print('RUN',job['id'],'attempt',n,flush=True)
    status='failed'; detail=None; verification=None
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONHASHSEED='0')
    try:
        with (attempt/'stdout.log').open('xb') as log:
            proc=subprocess.run(args,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=job['timeout_seconds'])
        require(proc.returncode==0,f'exit code {proc.returncode}')
        require(sources()==manifest['sources'],'source drift during run')
        verification=verify_output(job,output,manifest['sources']); status='complete'
    except (Exception,KeyboardInterrupt) as exc:
        detail=f'{type(exc).__name__}: {exc}'
        if isinstance(exc,KeyboardInterrupt): status='interrupted'
    files={x.name:sha(x) for x in attempt.iterdir() if x.is_file()}
    write(attempt/'receipt.json',dict(job_id=job['id'],manifest_sha256=digest(manifest),status=status,detail=detail,verification=verification,files=files,elapsed_seconds=time.time()-started))
    print(status.upper(),job['id'],detail or verification,flush=True)
    if status=='interrupted': raise KeyboardInterrupt
    return status=='complete'


def main():
    ap=argparse.ArgumentParser(description=__doc__); sub=ap.add_subparsers(dest='action',required=True)
    for action in ('preview','run','status','pack'):
        p=sub.add_parser(action)
        if action in ('preview','run'): p.add_argument('plan',type=Path)
        if action!='preview': p.add_argument('folder',type=Path)
        if action=='pack': p.add_argument('zip',type=Path)
    a=ap.parse_args()
    if a.action in ('preview','run'):
        plan=read(a.plan); jobs=compile_plan(plan)
        if a.action=='preview': print(json.dumps(jobs,indent=2)); return 0
    folder=a.folder.resolve()
    if a.action=='run': folder.mkdir(parents=True,exist_ok=True)
    with lock(folder):
        mp=folder/'manifest.json'
        if a.action=='run':
            actual=sources(); require(all(actual.get(k)==v for k,v in plan['required_sources'].items()),'plan source pins mismatch')
            manifest=dict(schema=SCHEMA,plan=plan,jobs=jobs,sources=actual,environment=environment())
            if mp.exists(): require(read(mp)==manifest,'resume manifest or environment differs; use new folder')
            else: write(mp,manifest)
            for job in jobs: run_job(folder,job,manifest)
        else: manifest=read(mp); jobs=compile_plan(manifest['plan']); require(jobs==manifest['jobs'],'manifest job mismatch')
        require(sources()==manifest['sources'],'source drift: use original repository to verify')
        done=[job['id'] for job in jobs if completed(folder,job,manifest)]
        print(f'{len(done)}/{len(jobs)} integrity-checked jobs complete; scientific failures are retained',flush=True)
        if a.action=='pack':
            z=a.zip.resolve(); require(folder not in z.parents,'pack outside batch directory')
            with zipfile.ZipFile(z,'x',compression=zipfile.ZIP_DEFLATED) as out:
                for f in sorted(folder.rglob('*')):
                    if f.is_file() and f.name!='batch.lock': out.write(f,f.relative_to(folder).as_posix())
        return 0 if len(done)==len(jobs) else 1


if __name__=='__main__': sys.exit(main())
