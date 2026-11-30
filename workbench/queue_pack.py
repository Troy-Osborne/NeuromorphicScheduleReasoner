"""Bounded, atomic NSR queue packs. The native runner remains authoritative."""
from __future__ import annotations
import argparse
from contextlib import nullcontext
import hashlib
from workbench.paths import data_root
import json
from pathlib import Path
import re
import time
import uuid
import zipfile

from workbench import native as N, symbolic_queue as Q

SCHEMA = 'nsr.queue_pack/1'
CORE_PINS = frozenset(('symplectic_rf.py', 'experiments/physical_cascade_v1.py',
    'experiments/functional_discovery_v0.py', 'experiments/functional_discovery_evidence.py',
    'research/shadow_state.py', 'experiments/matched_tempo_v3.py',
    'experiments/experiment_batch.py', 'experiments/trial_state.py',
    'experiments/evidence_validation.py', 'experiments/run_environment.py',
    'experiments/tempo_readout_only.py', 'experiments/tempo_reference_baselines.py',
    'experiments/trained_specialist_gate.py', 'test_substrate_fixes.py', 'functional_discovery.pl'))
TERMINAL = ('completed', 'failed', 'interrupted', 'cancelled')


def require(ok, why):
    if not ok: raise ValueError(why)


def initialize(db):
    db.executescript('''
      CREATE TABLE IF NOT EXISTS wb_packs(id TEXT PRIMARY KEY, body TEXT NOT NULL,
        created REAL NOT NULL, jobs INTEGER NOT NULL, timeout_seconds INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS wb_pack_items(pack_id TEXT NOT NULL REFERENCES wb_packs(id),
        ordinal INTEGER NOT NULL, stage TEXT NOT NULL, run_id TEXT NOT NULL UNIQUE REFERENCES wb_runs(id),
        jobs INTEGER NOT NULL, timeout_seconds INTEGER NOT NULL, PRIMARY KEY(pack_id,ordinal));
      CREATE INDEX IF NOT EXISTS wb_pack_order ON wb_pack_items(pack_id,ordinal);
    ''')


def decode(raw):
    def unique(items):
        d = dict(items); require(len(d) == len(items), 'duplicate JSON key'); return d
    require(len(raw) <= 1024*1024, 'queue pack exceeds 1 MiB')
    d = json.loads(raw, object_pairs_hook=unique)
    N.canonical(d)
    return d


def read(path): return decode(path.read_bytes())


def git_blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def identifier(s): return type(s) is str and re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', s) is not None


def prepare(root, pack):
    from experiments import experiment_batch as B
    require(type(pack) is dict and set(pack) == {'schema','name','purpose','max_jobs','max_timeout_seconds','stages'}, 'invalid queue pack fields')
    require(pack['schema'] == SCHEMA and identifier(pack['name']), 'invalid queue pack identity')
    require(type(pack['purpose']) is str and 0 < len(pack['purpose']) <= 4000, 'invalid purpose')
    require(type(pack['max_jobs']) is int and 1 <= pack['max_jobs'] <= 256, 'invalid job budget')
    require(type(pack['max_timeout_seconds']) is int and 1 <= pack['max_timeout_seconds'] <= 72*3600, 'invalid time budget')
    stages = pack['stages']; require(type(stages) is list and 1 <= len(stages) <= 64, 'invalid stages')
    require(len(N.canonical(pack).encode()) <= 1024*1024, 'queue pack exceeds 1 MiB')
    root = Path(root).resolve(); actual = B.sources()
    resolved=[]; ids=set(); plans=set(); count=seconds=0
    for stage in stages:
        require(type(stage) is dict and identifier(stage.get('id')) and stage['id'] not in ids, 'duplicate or invalid stage ID')
        ids.add(stage['id']); p=stage.get('plan')
        if type(p) is str:
            require(set(stage)=={'id','plan','git_blob'} and p in N.existing(root), 'unknown repository plan reference')
            raw=(root/'experiments'/'plans'/p).read_bytes()
            require(git_blob(raw)==stage['git_blob'], 'plan blob differs: '+p)
            p=decode(raw)
        else:
            require(set(stage)=={'id','plan'} and type(p) is dict, 'invalid inline plan')
        jobs=N.validate(root,p)
        pins=p['required_sources']
        require(CORE_PINS <= set(pins), 'incomplete core source pins')
        require(all(actual.get(k)==v for k,v in pins.items()), 'plan source pins mismatch: '+stage['id'])
        key=hashlib.sha256(N.canonical(p).encode()).hexdigest()
        require(key not in plans, 'duplicate plan within pack'); plans.add(key)
        n=len(jobs); t=sum(j['timeout_seconds'] for j in jobs); count+=n; seconds+=t
        require(count<=pack['max_jobs'] and seconds<=pack['max_timeout_seconds'], 'pack budget exceeded')
        resolved.append(dict(stage=stage['id'], plan=p, plan_id=key, jobs=n, timeout_seconds=t))
    return dict(pack_id=hashlib.sha256(N.canonical(pack).encode()).hexdigest(), name=pack['name'],
        jobs=count, timeout_seconds=seconds, stages=resolved)


def preview(root, pack):
    p=prepare(root,pack)
    p['stages']=[dict(stage=x['stage'],name=x['plan']['name'],plan_id=x['plan_id'],jobs=x['jobs'],timeout_seconds=x['timeout_seconds']) for x in p['stages']]
    return p


def enqueue(db,root,pack,priority=0):
    require(type(priority) is int and -100<=priority<=100, 'priority must be -100..100')
    p=prepare(root,pack); key=p['pack_id']
    with Q.transaction(db):
        old=db.execute('SELECT 1 FROM wb_packs WHERE id=?',(key,)).fetchone()
        if not old:
            now=time.time()
            db.execute('INSERT INTO wb_packs VALUES(?,?,?,?,?)',(key,N.canonical(pack),now,p['jobs'],p['timeout_seconds']))
            for ordinal,x in enumerate(p['stages']):
                plan=x['plan']; pid=x['plan_id']; run=uuid.uuid4().hex
                db.execute('INSERT OR IGNORE INTO wb_plans VALUES(?,?,?,?)',(pid,plan['name'],N.canonical(plan),now))
                require(db.execute('SELECT body FROM wb_plans WHERE id=?',(pid,)).fetchone()[0]==N.canonical(plan),'stored plan mismatch')
                db.execute('INSERT INTO wb_runs(id,plan_id,priority,status,created) VALUES(?,?,?,?,?)',(run,pid,priority,'queued',now))
                N.event(db,run,'queued','pack '+key+' stage '+x['stage'])
                db.execute('INSERT INTO wb_pack_items VALUES(?,?,?,?,?,?)',(key,ordinal,x['stage'],run,x['jobs'],x['timeout_seconds']))
    return dict(pack_id=key,already_imported=bool(old),jobs=p['jobs'],timeout_seconds=p['timeout_seconds'])


# Insert into native.claim's SELECT, before priority ordering. Only predecessor
# execution completion unlocks a stage; scientific claims are NOT certified.
CLAIM_GUARD = '''AND NOT EXISTS (SELECT 1 FROM wb_pack_items i JOIN wb_pack_items prev
  ON prev.pack_id=i.pack_id AND prev.ordinal<i.ordinal JOIN wb_runs prior ON prior.id=prev.run_id
  WHERE i.run_id=wb_runs.id AND prior.status!='completed')'''


def snapshot(db):
    out=[]
    for key,body,created,jobs,seconds in db.execute('SELECT * FROM wb_packs ORDER BY created DESC LIMIT 100'):
        stages=[]; blocked=False
        for ordinal,stage,run,n,t,status,attempt,exit_code,message in db.execute('''SELECT i.ordinal,i.stage,i.run_id,i.jobs,i.timeout_seconds,r.status,r.attempt,r.exit_code,r.message
          FROM wb_pack_items i JOIN wb_runs r ON r.id=i.run_id WHERE i.pack_id=? ORDER BY i.ordinal''',(key,)):
            stages.append(dict(ordinal=ordinal,stage=stage,run_id=run,jobs=n,timeout_seconds=t,status=status,
                               blocked_by_predecessor=blocked and status=='queued',attempt=attempt,exit_code=exit_code,message=message))
            if status!='completed': blocked=True
        out.append(dict(pack_id=key,name=json.loads(body)['name'],created=created,jobs=jobs,timeout_seconds=seconds,stages=stages))
    return out


def report(db,key):
    row=db.execute('SELECT body,created,jobs,timeout_seconds FROM wb_packs WHERE id=?',(key,)).fetchone()
    require(row is not None,'unknown queue pack')
    body,created,jobs,seconds=row; stages=[]; prior=True
    for ordinal,stage,run,n,t,status,attempt,exit_code,message,pbody in db.execute('''SELECT i.ordinal,i.stage,i.run_id,i.jobs,i.timeout_seconds,r.status,r.attempt,r.exit_code,r.message,p.body
        FROM wb_pack_items i JOIN wb_runs r ON r.id=i.run_id JOIN wb_plans p ON p.id=r.plan_id
        WHERE i.pack_id=? ORDER BY i.ordinal''',(key,)):
        events=[dict(status=s,detail=d,created=c) for s,d,c in db.execute('SELECT status,detail,created FROM wb_run_events WHERE run_id=? ORDER BY id',(run,))]
        stages.append(dict(ordinal=ordinal,stage=stage,run_id=run,jobs=n,timeout_seconds=t,status=status,attempt=attempt,
            exit_code=exit_code,message=message,blocked_by_predecessor=not prior and status=='queued',plan=json.loads(pbody),events=events))
        prior=prior and status=='completed'
    return dict(schema='nsr.queue_pack_report/1',pack_id=key,pack=json.loads(body),created=created,observed=time.time(),
        jobs=jobs,timeout_seconds=seconds,stages=stages,scope='execution_ledger_not_scientific_validation')


def consistent_report(db,key):
    db.execute('BEGIN')
    try: return report(db,key)
    finally: db.rollback()


def export(db,root,key,target):
    """Export observed terminal stages only. Lock native batch folders during copy."""
    from experiments import experiment_batch as B
    root=data_root(root); target=Path(target).resolve()
    require(not any((root/x)==target or (root/x) in target.parents for x in ('batches','.nsr')), 'export outside execution directories')
    r=consistent_report(db,key); files=[]; skipped=[]
    stream=target.open('xb')
    try:
        with stream, zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,allowZip64=True) as z:
            def add(path,arc):
                require(path.resolve()==path and path.is_file(),'unsafe artifact path')
                h=hashlib.sha256(); size=0
                with path.open('rb') as f,z.open(arc,'w',force_zip64=True) as o:
                    for block in iter(lambda:f.read(1024*1024),b''):
                        h.update(block); size+=len(block); o.write(block)
                files.append(dict(path=arc,sha256=h.hexdigest(),bytes=size))
            for s in r['stages']:
                if s['status'] not in TERMINAL:
                    skipped.append(s['stage']); continue
                run=s['run_id']; require(re.fullmatch('[0-9a-f]{32}',run),'invalid run ID')
                folder=root/'batches'/('workbench-'+run); control=root/'.nsr'/'runs'/run
                require(folder.resolve()==folder and control.resolve()==control,'symlinked execution directory')
                with (B.lock(folder) if folder.is_dir() else nullcontext()):
                    # A retry may have happened after the snapshot. Refuse mixed attempts.
                    row=db.execute('SELECT status,attempt FROM wb_runs WHERE id=?',(run,)).fetchone()
                    require(row==(s['status'],s['attempt']),'run changed during export; retry export')
                    prefix=s['stage']+'-'+run
                    if folder.is_dir():
                        for p in sorted(folder.rglob('*')):
                            if p.is_file() and p.name!='batch.lock': add(p,prefix+'/batch/'+p.relative_to(folder).as_posix())
                    plan=control/'plan.json'
                    if plan.is_file(): add(plan,prefix+'/control/plan.json')
                    for i in range(1,s['attempt']+1):
                        p=control/f'attempt-{i:04}.log'
                        if p.is_file(): add(p,prefix+'/control/'+p.name)
            r.update(files=files,skipped_nonterminal_stages=skipped)
            z.writestr('queue_report.json',json.dumps(r,indent=2,allow_nan=False))
    except BaseException:
        target.unlink(missing_ok=True); raise
    return r


def main():
    from workbench import apparatus as A
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
    for action in ('preview','import','report','export'):
        q=sub.add_parser(action); q.add_argument('value')
        if action=='import': q.add_argument('--priority',type=int,default=0)
        if action=='export': q.add_argument('output',type=Path)
    a=p.parse_args()
    if a.action=='preview': result=preview(A.ROOT,read(Path(a.value)))
    else:
        db=A.open_db()
        try:
            if a.action=='import': result=enqueue(db,A.ROOT,read(Path(a.value)),a.priority)
            elif a.action=='report': result=consistent_report(db,a.value)
            else: result=export(db,A.ROOT,a.value,a.output)
        finally: db.close()
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__': main()
