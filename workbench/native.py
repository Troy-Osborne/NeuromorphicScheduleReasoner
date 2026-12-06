"""Durable native NSR batch queue; the existing runner remains authoritative."""
import hashlib
from workbench.paths import data_root
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import uuid

from workbench import auto_work, symbolic_queue as Q


def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS wb_plans(id TEXT PRIMARY KEY, name TEXT NOT NULL,
      body TEXT NOT NULL, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS wb_runs(id TEXT PRIMARY KEY, plan_id TEXT NOT NULL,
      priority INTEGER NOT NULL, status TEXT NOT NULL, created REAL NOT NULL,
      started REAL, finished REAL, exit_code INTEGER, message TEXT, attempt INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS wb_run_events(id INTEGER PRIMARY KEY, run_id TEXT NOT NULL,
      status TEXT NOT NULL, detail TEXT NOT NULL, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS wb_patterns(id TEXT PRIMARY KEY, body TEXT NOT NULL, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS wb_views(name TEXT NOT NULL, revision INTEGER NOT NULL,
      body TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(name,revision));
    ''')
    from workbench import queue_pack, studio_layout
    queue_pack.initialize(db); studio_layout.initialize(db)
    auto_work.initialize(db)


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)


def validate(root, plan):
    # Compile the exact native grammar, not a second approximation of its rules.
    from experiments.experiment_batch import compile_plan
    if not isinstance(plan, dict) or plan.get('schema') != 'nsr.batch/1':
        raise ValueError('Expected nsr.batch/1 plan')
    return compile_plan(plan)


def existing(root):
    p = root.resolve()/'experiments'/'plans'
    return [f.name for f in sorted(p.glob('*.json')) if f.is_file() and not f.is_symlink() and f.resolve() == f]


def load(root, name):
    if name not in existing(root):
        raise ValueError('Select an existing repository plan')
    return json.loads((root/'experiments'/'plans'/name).read_text(encoding='utf-8'))


def save(db, root, plan):
    jobs = validate(root, plan)
    body = canonical(plan)
    key = hashlib.sha256(body.encode()).hexdigest()
    db.execute('INSERT OR IGNORE INTO wb_plans VALUES(?,?,?,?)', (key,plan['name'],body,time.time()))
    return {'plan_id':key,'jobs':len(jobs),'plan':plan}


def event(db,key,status,detail=''):
    db.execute('INSERT INTO wb_run_events(run_id,status,detail,created) VALUES(?,?,?,?)',(key,status,detail,time.time()))


def enqueue(db,key,priority=0):
    if type(priority) is not int or not -100 <= priority <= 100:
        raise ValueError('Priority must be an integer from -100 to 100')
    with Q.transaction(db):
        if not db.execute('SELECT 1 FROM wb_plans WHERE id=?',(key,)).fetchone():
            raise ValueError('Unknown plan version')
        run=uuid.uuid4().hex
        db.execute('INSERT INTO wb_runs(id,plan_id,priority,status,created) VALUES(?,?,?,?,?)',(run,key,priority,'queued',time.time()))
        event(db,run,'queued')
    return {'run_id':run}


def change(db,key,action,priority=0):
    with Q.transaction(db):
        row=db.execute('SELECT status FROM wb_runs WHERE id=?',(key,)).fetchone()
        if not row: raise ValueError('Unknown run')
        old=row[0]
        if action=='cancel' and old=='queued': new='cancelled'
        elif action=='retry' and old in ('failed','interrupted','cancelled'): new='queued'
        elif action=='priority' and old=='queued' and type(priority) is int and -100<=priority<=100:
            db.execute('UPDATE wb_runs SET priority=? WHERE id=?',(priority,key)); event(db,key,'queued',f'priority={priority}'); return {'ok':True}
        else: raise ValueError('Invalid transition for run state')
        db.execute('UPDATE wb_runs SET status=?,finished=NULL,exit_code=NULL,message=NULL WHERE id=?',(new,key)); event(db,key,new)
    return {'ok':True}


def claim(db):
    with Q.transaction(db):
        if db.execute('SELECT paused FROM operator').fetchone()[0] or db.execute("SELECT 1 FROM wb_runs WHERE status='running'").fetchone(): return None
        if auto_work.waiting(db):
            return None
        from workbench.queue_pack import CLAIM_GUARD
        row=db.execute("SELECT id,plan_id,attempt FROM wb_runs WHERE status='queued' "+CLAIM_GUARD+" ORDER BY priority DESC,created,id LIMIT 1").fetchone()
        if not row: return None
        key,plan,attempt=row
        db.execute("UPDATE wb_runs SET status='running',started=?,attempt=attempt+1 WHERE id=?",(time.time(),key)); event(db,key,'running')
        return key,plan,attempt+1


def finish(db,key,code,message='',status=None,attempt=None):
    status=status or ('completed' if code==0 else 'failed')
    with Q.transaction(db):
        updated=db.execute("UPDATE wb_runs SET status=?,finished=?,exit_code=?,message=? WHERE id=? AND status='running' AND (? IS NULL OR attempt=?)",(status,time.time(),code,message,key,attempt,attempt))
        if updated.rowcount: event(db,key,status,message)


class Worker:
    """One native child at a time. No shell; native outputs never rewritten."""
    def __init__(self,db,root):
        self.db,self.root=db,root.resolve()
        self.process=None
        self.run=None
        self.attempt=None
    def tick(self):
        if self.process is not None:
            code=self.process.poll()
            if code is None: return
            finish(self.db,self.run,code,'Native runner exited; inspect native receipts and log',attempt=self.attempt)
            self.process=None;self.run=None
        item=claim(self.db)
        if not item:return
        key,plan,attempt=item
        self.run=key
        self.attempt=attempt
        try:
            body=self.db.execute('SELECT body FROM wb_plans WHERE id=?',(plan,)).fetchone()[0]
            folder=data_root(self.root)/'batches'/('workbench-'+key)
            control=data_root(self.root)/'.nsr'/'runs'/key
            for path in (folder,control):
                if path.resolve()!=path: raise ValueError('Symlinked execution directory')
            control.mkdir(parents=True,exist_ok=True)
            source=control/'plan.json'
            if source.exists():
                if source.read_text(encoding='utf-8')!=body: raise ValueError('Stored plan changed')
            else:
                with source.open('x',encoding='utf-8') as out:out.write(body)
            with (control/f'attempt-{attempt:04}.log').open('xb') as log:
                self.process=subprocess.Popen([sys.executable,'experiments/experiment_batch.py','run',str(source),str(folder)],cwd=self.root,stdout=log,stderr=subprocess.STDOUT)
        except (OSError,ValueError) as exc:
            finish(self.db,key,None,str(exc),attempt=attempt); self.run=None
    def close(self):
        # Let native process finish on ordinary launcher shutdown. On restart,
        # an orphaned running entry requires explicit recovery (never auto-replay).
        if self.process is not None and self.process.poll() is not None:
            finish(self.db,self.run,self.process.returncode,'Native runner exited',attempt=self.attempt)


def inspect_attempts(db, root, key):
    """Summarize durable files for the most recent attempt of each native job."""
    import re
    if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{32}",key):
        raise ValueError("Invalid run ID")
    if not db.execute("SELECT 1 FROM wb_runs WHERE id=?", (key,)).fetchone():
        raise ValueError("Unknown native run")
    folder=data_root(root)/"batches"/("workbench-"+key)
    if folder.resolve()!=folder:
        raise ValueError("Batch folder path changed")
    rows=[]
    for job in sorted(folder.glob("*")):
        if job.resolve()!=job or not job.is_dir():
            continue
        attempts=sorted(p for p in job.glob("attempt-*") if p.is_dir() and p.resolve()==p and
                        re.fullmatch(r"attempt-[0-9]+",p.name))
        if not attempts:
            continue
        latest=max(attempts,key=lambda p:int(p.name.split("-")[1]))
        receipt=latest/"receipt.json"
        state="No completion receipt"
        if receipt.is_file() and receipt.resolve()==receipt:
            try:
                with receipt.open("rb") as handle:
                    raw=handle.read(65537)
                record=json.loads(raw) if len(raw)<=65536 else {}
                state="Receipt: "+str(record["status"]) if record["job_id"]==job.name else "Receipt job ID mismatch"
            except (OSError, ValueError, TypeError, KeyError):
                state="Receipt unreadable"
        rows.append(dict(job=job.name, attempt=latest.name, state=state))
    return dict(folder=str(folder),jobs=rows)


def recover(db,key,confirmed):
    if confirmed is not True: raise ValueError('Confirm the original native runner has exited')
    with Q.transaction(db):
        if db.execute("UPDATE wb_runs SET status='interrupted',finished=?,message='Operator confirmed runner stopped' WHERE id=? AND status='running'",(time.time(),key)).rowcount!=1: raise ValueError('Run not marked running')
        event(db,key,'interrupted','Operator confirmed runner stopped')
    return {'ok':True}


CONDITIONS=('always','queue_empty','queue_waiting','has_failure','has_completed')
VIEW_ACTIONS=('native_load','native_make','native_queue','native_preview','native_list','native_change','scan_repository','test','new_campaign','structure','class')


def save_view(db,data):
    name=data['name']; title=data['title']; condition=data['condition']; actions=data['actions']
    import re
    if not isinstance(name,str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}',name) or not isinstance(title,str) or not title.strip() or len(title)>80 or condition not in CONDITIONS or not isinstance(actions,list) or not actions or len(actions)!=len(set(actions)) or any(a not in VIEW_ACTIONS for a in actions): raise ValueError('Invalid declarative view')
    body=canonical(dict(name=name,title=title,condition=condition,actions=actions,enabled=data.get('enabled',True) is True))
    with Q.transaction(db):
        revision=db.execute('SELECT COALESCE(MAX(revision),0)+1 FROM wb_views WHERE name=?',(name,)).fetchone()[0]
        db.execute('INSERT INTO wb_views VALUES(?,?,?,?)',(name,revision,body,time.time()))
    return {'revision':revision}


def save_pattern(db, data):
    body=canonical(data['pattern'])
    if len(body)>65536: raise ValueError('Pattern exceeds 64 KiB')
    key=hashlib.sha256(body.encode()).hexdigest()
    db.execute('INSERT OR IGNORE INTO wb_patterns VALUES(?,?,?)',(key,body,time.time()))
    return {'pattern_id':key}


def snapshot(db,root):
    root = root.resolve()
    plans=[dict(id=k,name=n,created=t) for k,n,t in db.execute('SELECT id,name,created FROM wb_plans ORDER BY created DESC')]
    cols='id plan_id priority status created started finished exit_code message attempt'.split()
    runs=[dict(zip(cols,r)) for r in db.execute('SELECT '+','.join(cols)+' FROM wb_runs ORDER BY created DESC')]
    for r in runs:
        r['events']=[dict(status=s,detail=d,created=t) for s,d,t in db.execute('SELECT status,detail,created FROM wb_run_events WHERE run_id=? ORDER BY id',(r['id'],))]
        path=data_root(root)/'.nsr'/'runs'/r['id']/f"attempt-{r['attempt']:04}.log"
        r['log_tail']=''
        if path.is_file() and path.resolve()==path:
            with path.open('rb') as f:
                f.seek(max(0,path.stat().st_size-4000));r['log_tail']=f.read(4000).decode(errors='replace')
    views=[dict(json.loads(b),revision=v) for b,v in db.execute('SELECT body,revision FROM wb_views x WHERE revision=(SELECT MAX(revision) FROM wb_views WHERE name=x.name) ORDER BY name')]
    patterns=[dict(id=k,pattern=json.loads(b),created=t) for k,b,t in db.execute("SELECT id,body,created FROM wb_patterns ORDER BY created DESC")]
    return dict(plans=plans,runs=runs,existing=existing(root),views=views,conditions=CONDITIONS,view_actions=VIEW_ACTIONS,patterns=patterns)
