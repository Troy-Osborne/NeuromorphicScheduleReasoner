"""Frozen alternative OR4 constructions, using the existing physical screen and verifier."""
import argparse
import itertools
import json
import os
import subprocess
import sys
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments.experiment_batch import read, write, sha, lock, environment, require
from research import physical_or_evidence as V


def jobs():
    def inp(x): return {'input': x}
    def out(x): return {'out': x}
    def node(i, a, b): return {'id': i, 'key': 'or_v1', 'args': [a,b]}
    shapes = {
        'chain': [node('g0',inp('a'),inp('b')),node('g1',out('g0'),inp('n')),node('g2',out('g1'),inp('e'))],
        'balanced': [node('g0',inp('a'),inp('b')),node('g1',inp('n'),inp('e')),node('g2',out('g0'),out('g1'))],
        'crossed': [node('g0',inp('a'),inp('n')),node('g1',inp('b'),inp('e')),node('g2',out('g0'),out('g1'))],
    }
    for shape, nodes in shapes.items():
        q = dict(schema='nsr.composite_contract/1',id=shape,registry=[dict(key='or_v1',arity=2,table=[0,1,1,1])],nodes=nodes,output=out('g2'),expected_table=[int(any(row)) for row in itertools.product((0,1),repeat=4)],context='frozen_exploratory_or4',physical_obligations=[])
        require(V.C.execute(q)['prediction_matches'],'invalid OR4 construction')
        for n in nodes:
            for i,w in enumerate(n['args']):
                if 'out' in w:
                    yield dict(id=f"{shape}-{n['id']}-{i}",graph=q,cut=[n['id'],i])


def pins():
    paths=V.SOURCES | {'research/physical_or_evidence.py','research/repertoire_campaign_v1.py','experiments/experiment_batch.py'}
    return {p:sha(ROOT/p) for p in sorted(paths)}


def validate(job, path, manifest):
    require(pins()==manifest['sources'],'source drift')
    d=read(path)
    require(d['graph']==job['graph'] and d['cut']==job['cut'] and d['split']==manifest['split'] and d['modes']==['native2','fixed8'],'campaign mismatch')
    return V.verify(d)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['preview','run','pack'])
    ap.add_argument('folder',type=Path,nargs='?')
    ap.add_argument('--split',choices=['smoke','dev'],default='dev')
    ap.add_argument('--limit',type=int,default=6,help='max jobs to attempt this invocation')
    ap.add_argument('--zip',type=Path)
    a=ap.parse_args(); j=list(jobs())
    if a.action=='preview':
        print(json.dumps(j,indent=2)); return 0
    require(a.folder is not None and 1<=a.limit<=6,'folder and valid limit required')
    folder=a.folder.resolve()
    if a.action=='run': folder.mkdir(parents=True,exist_ok=True)
    with lock(folder):
        mp=folder/'manifest.json'
        manifest=dict(schema='nsr.or4_campaign/1',scope='exploratory_simulation',split=a.split,jobs=j,sources=pins(),environment=environment(),timeout_seconds=7200)
        if mp.exists(): require(read(mp)==manifest,'manifest, environment or sources changed')
        else:
            require(a.action=='run','missing manifest'); write(mp,manifest)
        done=[]; attempted=0
        for job in j:
            final=folder/(job['id']+'.json')
            if not final.exists() and a.action=='run' and attempted<a.limit:
                attempted+=1
                attempt=folder/'attempts'/job['id']/uuid.uuid4().hex
                attempt.mkdir(parents=True)
                graph=attempt/'graph.json'; raw=attempt/'raw.json'
                write(graph,job['graph'])
                args=[sys.executable,str(ROOT/'research/physical_or_v1.py'),str(graph),str(raw),'--cut-target',job['cut'][0],'--cut-port',str(job['cut'][1]),'--split',a.split]
                write(attempt/'intent.json',dict(argv=args,job=job))
                print('RUN',job['id'],flush=True)
                try:
                    with (attempt/'stdout.log').open('xb') as log:
                        subprocess.run(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=manifest['timeout_seconds'],env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONHASHSEED='0'))
                    validate(job,raw,manifest)
                    os.replace(raw,final)
                except (Exception,KeyboardInterrupt) as exc:
                    write(attempt/'failure.json',dict(error=type(exc).__name__,detail=str(exc)))
                    raise
            if final.exists():
                result=validate(job,final,manifest)
                done.append(dict(id=job['id'],sha256=sha(final),verification=result))
                print('VERIFIED',job['id'],result['trials'],flush=True)
        print(f'{len(done)}/{len(j)} verified jobs; scientific mismatches retained',flush=True)
        if a.action=='pack':
            require(a.zip is not None and folder not in a.zip.resolve().parents,'zip must be outside run directory')
            require(len(done)==len(j),'incomplete campaign')
            with zipfile.ZipFile(a.zip,'x',compression=zipfile.ZIP_DEFLATED) as z:
                for f in sorted(folder.rglob('*')):
                    if f.is_file() and f.name!='batch.lock': z.write(f,f.relative_to(folder).as_posix())
                z.writestr('verified_summary.json',json.dumps(done,indent=2,allow_nan=False))
        return 0 if len(done)==len(j) else 1


if __name__=='__main__': sys.exit(main())
