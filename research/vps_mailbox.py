"""Opt-in private GitHub issue mailbox; fixed research jobs, never a remote shell."""
from __future__ import annotations
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = "Troy-Osborne/NeuromorphicScheduleReasoner"
ISSUE = 87
JOBS = {"partial-benchmark": 300, "context-smoke": 3600, "context-dev": 21600,
        "status": 0, "adaptive-partial": 300}

def command(comment, allowed):
    if comment.get("user", {}).get("login") not in allowed:
        return None
    match = re.fullmatch(r"NSR JOB ([a-z-]+)", comment.get("body") or "")
    return match.group(1) if match and match.group(1) in JOBS else None

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class API:
    def __init__(self, token):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())
    def request(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request("https://api.github.com/repos/"+REPO+
                                     "/issues/"+str(ISSUE)+"/comments"+path,
                                     data=data, headers={
            "Authorization":"Bearer "+self.token, "Accept":"application/vnd.github+json",
            "User-Agent":"NSR-research-mailbox/1", "Content-Type":"application/json"})
        with self.opener.open(req, timeout=30) as response:
            raw=response.read(16*1024*1024+1)
            if len(raw)>16*1024*1024:
                raise RuntimeError("mailbox response too large")
            return json.loads(raw)
    def comments(self):
        result=[]
        for page in range(1,11):
            chunk=self.request("?per_page=100&page="+str(page))
            if not isinstance(chunk,list):
                raise RuntimeError("invalid mailbox response")
            result.extend(chunk)
            if len(chunk)<100:
                return sorted(result,key=lambda c:c["id"])
        raise RuntimeError("mailbox page cap reached; operator intervention required")
    def post(self, body):
        return self.request("", {"body":body})

def connect(path):
    db=sqlite3.connect(path)
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, name TEXT NOT NULL, state TEXT NOT NULL, result TEXT, delivered INTEGER NOT NULL DEFAULT 0)")
    db.commit()
    return db

def initialize(db, comments):
    if db.execute("SELECT 1 FROM meta WHERE key='minimum_id'").fetchone():
        return False
    with db:
        db.execute("INSERT INTO meta VALUES ('minimum_id',?)",
                   (str(max((c["id"] for c in comments),default=0)),))
        db.execute("INSERT INTO jobs VALUES (0,'startup','complete',?,0)",
                   (json.dumps({"message":"Ready. Earlier comments ignored. Submit a fresh NSR JOB command."}),))
    return True

def claim(db, cid, name):
    minimum=int(db.execute("SELECT value FROM meta WHERE key='minimum_id'").fetchone()[0])
    if type(cid) is not int or cid<=minimum or name not in JOBS:
        return False
    with db:
        cursor=db.execute("INSERT OR IGNORE INTO jobs(id,name,state) VALUES (?,?,'running')",(cid,name))
    return cursor.rowcount==1

def finish(db, cid, state, result):
    with db:
        db.execute("UPDATE jobs SET state=?,result=? WHERE id=? AND state='running'",
                   (state,json.dumps(result,allow_nan=False),cid))

def recover(db):
    with db:
        db.execute("UPDATE jobs SET state='interrupted',result=? WHERE state='running'",
                   (json.dumps({"message":"Interrupted. No automatic replay; inspect local evidence."}),))

def revision():
    p=ROOT/"DEPLOYED_REVISION"
    value=p.read_text().strip() if p.is_file() else "unrecorded"
    return value if re.fullmatch(r"[0-9a-f]{40}",value) else "unrecorded"

def run_child(args, log, timeout):
    # No credentials or caller-provided command line are inherited.
    env={"PATH":os.defpath,"HOME":str(log.parent),"LANG":"C.UTF-8",
         "OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1",
         "PYTHONDONTWRITEBYTECODE":"1"}
    with log.open("xb") as out:
        proc=subprocess.Popen([sys.executable,"-B","-m",*args],cwd=ROOT,env=env,
                              stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
                              start_new_session=True)
        try:
            return proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            proc.wait()
            return 124

def execute(db, state, cid, name):
    if name=="status":
        counts=dict(db.execute("SELECT state,COUNT(*) FROM jobs WHERE id>0 AND id!=? GROUP BY state",(cid,)).fetchall())
        return "complete",{"counts":counts,"revision":revision(),"supported_jobs":sorted(JOBS)}
    folder=state/"jobs"/str(cid)
    folder.mkdir(parents=True,exist_ok=False)
    if name=="partial-benchmark":
        output=folder/"benchmark.json"
        code=run_child(["research.partial_probe_benchmark",str(output),"--count","12"],
                       folder/"run.log",JOBS[name])
        if code:
            return "failed",{"exit_code":code}
        result=json.loads(output.read_text())
        return "complete",{"scope":result["scope"],"totals":result["totals"],
                           "non_entailed_runs":result["false_entailments"],"revision":revision()}
    if name=="adaptive-partial":
        output=folder/"campaign"
        code=run_child(["research.adaptive_partial_campaign",str(output)],folder/"run.log",JOBS[name])
        if code:
            return "failed",{"exit_code":code}
        result=json.loads((output/"summary.json").read_text())
        return "complete",{"scope":result["scope"],"totals":result["totals"],
                           "complete":result["complete"],"manifest_sha256":result["manifest_sha256"],
                           "revision":revision(),"physical_status":"unknown"}
    split="smoke" if name=="context-smoke" else "dev"
    campaign=folder/"campaign"
    code=run_child(["research.context_switch_v1","run",str(campaign),"--split",split],
                   folder/"run.log",JOBS[name])
    if code:
        return "failed",{"exit_code":code,"scope":"development_not_holdout"}
    output=folder/"return.zip"
    code=run_child(["research.context_switch_v1","pack",str(campaign),"--split",split,"--zip",str(output)],
                   folder/"pack.log",600)
    if code:
        return "failed",{"pack_exit_code":code}
    with zipfile.ZipFile(output) as z:
        summaries=json.loads(z.read("verified_summary.json"))
    return "complete",{"scope":"development_not_holdout","revision":revision(),
        "shards":[{"candidate":x["candidate"],"seed":x["seed"],
                   "endpoint_matches":x["verification"]["endpoint_matches"],
                   "sha256":x["sha256"]} for x in summaries],
        "raw_artifacts":"retained locally; not automatically transferred"}

def deliver(db, api):
    for cid,name,state,result in db.execute("SELECT id,name,state,result FROM jobs WHERE result IS NOT NULL AND delivered=0 ORDER BY id").fetchall():
        api.post("NSR RESULT "+str(cid)+" "+name+" "+state+"\n\n```json\n"+result+"\n```")
        with db:
            db.execute("UPDATE jobs SET delivered=1 WHERE id=?",(cid,))

def poll(db, api, state, allowed):
    comments=api.comments()
    initialize(db,comments)
    deliver(db,api)
    for c in comments:
        name=command(c,allowed)
        if name is None or not claim(db,c["id"],name):
            continue
        try:
            status,result=execute(db,state,c["id"],name)
        except Exception as exc:
            # Raw exception and logs stay local; never echo credentials.
            print("job failed:",type(exc).__name__,flush=True)
            status,result="failed",{"error_type":type(exc).__name__}
        finish(db,c["id"],status,result)
        deliver(db,api)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state",type=Path,required=True)
    a=p.parse_args()
    if os.name!="posix" or os.geteuid()==0:
        p.error("requires non-root POSIX service account")
    token=os.environ.pop("NSR_MAILBOX_TOKEN","")
    allowed={x.strip() for x in os.environ.pop("NSR_MAILBOX_ALLOWED","").split(",") if x.strip()}
    if not token or not allowed:
        p.error("configure token and allowed GitHub logins")
    state=a.state.resolve()
    state.mkdir(parents=True,exist_ok=True)
    (state/"jobs").mkdir(exist_ok=True)
    # Local exclusive worker lock; no second service may recover active claims.
    import fcntl
    with (state/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db=connect(state/"mailbox.sqlite")
        recover(db)
        api=API(token)
        while True:
            try:
                poll(db,api,state,allowed)
            except Exception as exc:
                print("mailbox poll failed:",type(exc).__name__,flush=True)
            time.sleep(60)

if __name__=="__main__":
    main()
