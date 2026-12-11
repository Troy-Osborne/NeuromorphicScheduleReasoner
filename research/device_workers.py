"""Opt-in private device pool, loopback HTTP over SSH.

Fixed partial-knowledge jobs, fenced leases and independent replay. No
arbitrary executable dispatch, auto-update, sensors or public listener.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import itertools
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from research import adaptive_partial_campaign as A, verified_partial as V

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="nsr.private_device_workers/1"
MAX_BODY=128*1024
LEASE=120
ATTEMPTS=3
MAX_PENDING=144
MAX_TOTAL=4096
MAX_DEVICES=128
MAX_SLOTS=4
NAME=re.compile(r"[A-Za-z0-9_-]{1,40}\Z")
TOKEN=re.compile(r"[0-9a-f]{64}\Z")
FILES=("research/device_workers.py","research/adaptive_partial_campaign.py","research/verified_partial.py",
       "modal/composite_contract.py","modal/partial_composite.py")
FIELDS=set("seed size policy budget target_rows initial_model final_model events terminal stop_reason goal_matches_oracle remaining_unknown unresolved_targets cpu_seconds".split())

def require(ok,msg):
    if not ok:raise ValueError(msg)

def pins():
    return {p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in FILES}

def encode(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)
def hash_token(t):return hashlib.sha256(t.encode("ascii")).hexdigest()

def parse(raw,limit=MAX_BODY):
    require(len(raw)<=limit,"Message too large")
    def unique(pairs):
        d=dict(pairs);require(len(d)==len(pairs),"Duplicate fields");return d
    def invalid(x):raise ValueError("Nonfinite JSON")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)

@contextmanager
def db(state,create=False):
    if create:state.mkdir(parents=True,exist_ok=True)
    path=state/"devices.sqlite"
    if not create:require(path.is_file(),"Initialize state first")
    with closing(sqlite3.connect(path,timeout=5)) as c:
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA synchronous=FULL")
        if create:
            c.executescript("""
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS devices(name TEXT PRIMARY KEY,secret_hash TEXT NOT NULL,enabled INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
 id INTEGER PRIMARY KEY,seed INTEGER NOT NULL,size INTEGER NOT NULL,policy TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'queued',attempt INTEGER NOT NULL DEFAULT 0,
 device TEXT REFERENCES devices(name),slot INTEGER,fence TEXT,expires REAL,result TEXT,receipt TEXT,
 UNIQUE(seed,size,policy));
CREATE UNIQUE INDEX IF NOT EXISTS active_slot ON jobs(device,slot) WHERE state='leased';
""")
            c.execute("INSERT OR IGNORE INTO meta VALUES('manifest',?)",(encode(dict(schema=SCHEMA,sources=pins())),))
            c.commit()
        require(c.execute("SELECT v FROM meta WHERE k='manifest'").fetchone()[0]==encode(dict(schema=SCHEMA,sources=pins())),
                "Source pins differ; use original checkout or new state")
        with c:
            c.execute("BEGIN IMMEDIATE")
            yield c

def init(state):
    with db(state,True):pass

def enroll(state,name,path):
    require(type(name) is str and NAME.fullmatch(name),"Invalid device label")
    token=secrets.token_hex(32)
    with db(state) as c:
        require(c.execute("SELECT count(*) FROM devices").fetchone()[0]<MAX_DEVICES,"Device limit")
        require(c.execute("SELECT 1 FROM devices WHERE name=?",(name,)).fetchone() is None,"Label already exists")
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="utf8") as f:f.write(encode(dict(name=name,token=token))+"\n")
        c.execute("INSERT INTO devices VALUES(?,?,1)",(name,hash_token(token)))

def auth(c,name,token):
    require(type(name) is str and NAME.fullmatch(name) and type(token) is str and TOKEN.fullmatch(token),"Unauthorized")
    row=c.execute("SELECT * FROM devices WHERE name=?",(name,)).fetchone()
    require(row is not None and row["enabled"] and secrets.compare_digest(row["secret_hash"],hash_token(token)),"Unauthorized")

def expire(c,now):
    c.execute("""UPDATE jobs SET state=CASE WHEN attempt>=? THEN 'failed' ELSE 'queued' END,
        device=NULL,slot=NULL,fence=NULL,expires=NULL WHERE state='leased' AND expires<=?""",(ATTEMPTS,now))

def revoke(state,name):
    with db(state) as c:
        require(c.execute("UPDATE devices SET enabled=0 WHERE name=?",(name,)).rowcount==1,"Unknown device")
        c.execute("""UPDATE jobs SET state=CASE WHEN attempt>=? THEN 'failed' ELSE 'queued' END,
            device=NULL,slot=NULL,fence=NULL,expires=NULL WHERE state='leased' AND device=?""",(ATTEMPTS,name))

def submit(state,first,count):
    require(type(first) is int and 2000<=first<=99999 and type(count) is int and 1<=count<=16 and first+count<=100000,"Choose 1–16 seeds, 2000..99999")
    grid=list(itertools.product(range(first,first+count),A.SIZES,A.POLICIES))
    with db(state) as c:
        expire(c,time.time())
        existing=sum(c.execute("SELECT 1 FROM jobs WHERE seed=? AND size=? AND policy=?",g).fetchone() is not None for g in grid)
        if existing==len(grid):return dict(added=0,existing=existing)
        require(existing==0,"Overlapping batch; choose unused seeds")
        require(c.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','leased')").fetchone()[0]+len(grid)<=MAX_PENDING,"Pending limit")
        require(c.execute("SELECT count(*) FROM jobs").fetchone()[0]+len(grid)<=MAX_TOTAL,"Ledger limit")
        c.executemany("INSERT INTO jobs(seed,size,policy) VALUES(?,?,?)",grid)
    return dict(added=len(grid),existing=0)

def lease(c,name,slot,now):
    expire(c,now)
    row=c.execute("SELECT * FROM jobs WHERE state='leased' AND device=? AND slot=?",(name,slot)).fetchone()
    if row is None:
        row=c.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY id LIMIT 1").fetchone()
        if row is None:return None
        c.execute("UPDATE jobs SET state='leased',device=?,slot=?,fence=?,expires=?,attempt=attempt+1 WHERE id=?",
                  (name,slot,secrets.token_hex(32),now+LEASE,row["id"]))
        row=c.execute("SELECT * FROM jobs WHERE id=?",(row["id"],)).fetchone()
    return {k:row[k] for k in ("id","seed","size","policy","attempt","slot","fence","expires")}

def commit(c,name,slot,body,now):
    require(type(body) is dict and set(body)=={"id","fence","result"},"Invalid submission")
    require(type(body["id"]) is int and type(body["fence"]) is str and TOKEN.fullmatch(body["fence"]),"Invalid fence")
    row=c.execute("SELECT * FROM jobs WHERE id=?",(body["id"],)).fetchone()
    require(row is not None and row["device"]==name and row["slot"]==slot and row["fence"]==body["fence"],"Stale or foreign lease")
    result=body["result"]
    require(type(result) is dict and set(result)==FIELDS,"Unexpected result fields")
    payload=encode(result)
    if row["state"]=="verified":
        require(row["result"]==payload,"Conflicting duplicate")
        return dict(state="verified",receipt=json.loads(row["receipt"]),duplicate=True)
    require(row["state"]=="leased" and row["expires"]>now,"Expired lease")
    require((result["seed"],result["size"],result["policy"],result["budget"])==(row["seed"],row["size"],row["policy"],A.BUDGET),"Task mismatch")
    receipt=V.verify(result)
    c.execute("UPDATE jobs SET state='verified',result=?,receipt=?,expires=NULL WHERE id=?",
              (payload,encode(receipt),row["id"]))
    return dict(state="verified",receipt=receipt,duplicate=False)

def status(state):
    with db(state) as c:
        expire(c,time.time())
        counts={k:0 for k in ("queued","leased","verified","failed")}
        counts.update(dict(c.execute("SELECT state,count(*) FROM jobs GROUP BY state")))
        outcomes=[dict(r) for r in c.execute("""SELECT policy,json_extract(result,'$.terminal') AS terminal,count(*) AS n
          FROM jobs WHERE state='verified' GROUP BY policy,terminal ORDER BY policy,terminal""")]
        devices=[dict(r) for r in c.execute("""SELECT d.name,d.enabled,
          (SELECT count(*) FROM jobs j WHERE j.device=d.name AND j.state='verified') AS verified,
          (SELECT count(*) FROM jobs j WHERE j.device=d.name AND j.state='leased') AS leased
          FROM devices d ORDER BY name""")]
        return dict(schema=SCHEMA,scope="synthetic_development_only",counts=counts,outcomes=outcomes,
                    devices=devices,physical_status="unknown",execution_authority="none")

def evidence(state,job):
    with db(state) as c:
        row=c.execute("SELECT result,receipt FROM jobs WHERE id=? AND state='verified'",(job,)).fetchone()
        require(row is not None,"No verified job")
        result=json.loads(row["result"]);receipt=json.loads(row["receipt"])
        require(V.verify(result)==receipt,"Replay mismatch")
        return dict(result=result,receipt=receipt)

def dispatch(state,path,name,token,data,now):
    with db(state) as c:
        auth(c,name,token)
        require(type(data) is dict and data.get("sources")==pins(),"Worker source mismatch")
        slot=data.get("slot")
        require(type(slot) is int and 1<=slot<=MAX_SLOTS,"Invalid slot")
        if path=="/lease":
            require(set(data)=={"sources","slot"},"Unexpected request fields")
            if (state/"PAUSE").exists() or shutil.disk_usage(state).free<128*1024**2:return dict(job=None)
            return dict(job=lease(c,name,slot,now))
        require(path=="/result" and set(data)=={"sources","slot","submission"},"Unknown request")
        require(shutil.disk_usage(state).free>=128*1024**2,"Low disk")
        return commit(c,name,slot,data["submission"],now)

def package():
    # A minimal source-only release. Never include private repository files,
    # tokens, results, .git, arbitrary local binaries or user data.
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        hashes=pins()
        for p in FILES:
            raw=(ROOT/p).read_bytes()
            require(hashlib.sha256(raw).hexdigest()==hashes[p],"Source changed")
            z.writestr(p,raw)
        z.writestr("MANIFEST.json",encode(dict(schema=SCHEMA,sources=hashes)))
        z.writestr("start-worker.cmd",'@echo off\r\ncd /d "%~dp0"\r\npython -B -m research.device_workers worker "%~1" --workers %2\r\n')
        z.writestr("start-worker.sh",'#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexec python3 -B -m research.device_workers worker "$1" --workers "$2"\n')
        z.writestr("README.txt","Review source and MANIFEST.json before running. Python 3.10+. Use unique credential outside this directory. Connect owner SSH tunnel to 127.0.0.1:8093. Run python -m research.device_workers worker CREDENTIAL --workers 1. Ctrl+C or create the STOP file to stop new work. No auto-start or update.\n")
    return b.getvalue()

class Server(HTTPServer):
    def get_request(self):
        sock,addr=super().get_request();sock.settimeout(5);return sock,addr

def serve(state,port):
    require(1024<=port<=65535,"Invalid port")
    with db(state):pass
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def credentials(self):
            a=self.headers.get("Authorization","").split(" ")
            require(len(a)==2 and a[0]=="Bearer","Unauthorized")
            return self.headers.get("X-NSR-Device"),a[1]
        def reply(self,raw,code=200,kind="application/json"):
            try:
                self.send_response(code);self.send_header("Content-Type",kind)
                self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(raw)))
                self.end_headers();self.wfile.write(raw)
            except OSError:pass
        def reject(self):self.reply(b'{"error":"request_rejected"}',400)
        def do_GET(self):
            try:
                require(self.path=="/package","Unknown resource")
                with db(state) as c:auth(c,*self.credentials())
                self.reply(package(),kind="application/zip")
            except (ValueError,KeyError,TypeError,sqlite3.Error,OSError):self.reject()
        def do_POST(self):
            try:
                require(self.path in ("/lease","/result"),"Unknown request")
                require(self.headers.get("Transfer-Encoding") is None,"Unsupported transfer encoding")
                n=int(self.headers.get("Content-Length","-1"))
                require(0<n<=MAX_BODY,"Message size")
                data=parse(self.rfile.read(n))
                self.reply(encode(dispatch(state,self.path,*self.credentials(),data,time.time())).encode())
            except (ValueError,KeyError,TypeError,OverflowError,RecursionError,AssertionError,IndexError,sqlite3.Error):self.reject()
            except OSError:pass
    with Server(("127.0.0.1",port),Handler) as http:
        print(f"Private device coordinator at 127.0.0.1:{port}",flush=True)
        http.serve_forever()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def client(credential,port):
    require(1024<=port<=65535,"Invalid port")
    cred=parse(credential.read_bytes())
    require(type(cred) is dict and set(cred)=={"name","token"} and NAME.fullmatch(cred["name"]) and TOKEN.fullmatch(cred["token"]),"Invalid credential")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(path,data=None,limit=MAX_BODY):
        headers={"Authorization":"Bearer "+cred["token"],"X-NSR-Device":cred["name"],"Content-Type":"application/json"}
        req=urllib.request.Request(f"http://127.0.0.1:{port}"+path,
            data=None if data is None else encode(data).encode(),headers=headers)
        with opener.open(req,timeout=15) as response:
            raw=response.read(limit+1);require(len(raw)<=limit,"Response too large");return raw
    return request

def worker(credential,port,workers,jobs,cooldown,idle,stopfile):
    require(1<=workers<=MAX_SLOTS and 1<=jobs<=144 and 1<=cooldown<=300 and 0<=idle<=3600,"Invalid worker limits")
    require(not stopfile.exists(),"Remove local STOP marker to opt in again")
    sources=pins();stop=threading.Event()
    def slot(n):
        request=client(credential,port);done=0;last=time.monotonic()
        while done<jobs and not stop.is_set() and not stopfile.exists():
            require(pins()==sources,"Source changed")
            job=parse(request("/lease",dict(sources=sources,slot=n)))["job"]
            if job is None:
                if time.monotonic()-last>=idle:break
                stop.wait(max(2,cooldown));continue
            require(job["slot"]==n and type(job["seed"]) is int and 2000<=job["seed"]<=99999 and job["size"] in A.SIZES and job["policy"] in A.POLICIES,"Unsupported task")
            proc=subprocess.run([sys.executable,"-B","-m","research.device_workers","episode",str(job["seed"]),str(job["size"]),job["policy"]],
                cwd=ROOT,stdin=subprocess.DEVNULL,capture_output=True,timeout=60,check=True)
            result=parse(proc.stdout)
            require(pins()==sources,"Source changed")
            body=dict(sources=sources,slot=n,submission=dict(id=job["id"],fence=job["fence"],result=result))
            try:reply=parse(request("/result",body))
            except (TimeoutError,urllib.error.URLError) as exc:
                if isinstance(exc,urllib.error.HTTPError):raise
                reply=parse(request("/result",body))
            require(reply["state"]=="verified","Result not accepted")
            done+=1;last=time.monotonic()
            print(f"Slot {n}: verified task {job['id']} ({result['terminal']})",flush=True)
            stop.wait(cooldown)
        return done
    pool=ThreadPoolExecutor(max_workers=workers)
    futures=[pool.submit(slot,n) for n in range(1,workers+1)]
    try:return dict(verified=sum(f.result() for f in futures),slots=workers)
    except BaseException:
        stop.set();raise
    finally:pool.shutdown(wait=True,cancel_futures=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for name in ("init","serve","enroll","revoke","submit","status","evidence","pause","resume"):
        sub.add_parser(name).add_argument("state",type=Path)
    sub.choices["serve"].add_argument("--port",type=int,default=8093)
    q=sub.choices["enroll"];q.add_argument("name");q.add_argument("credential",type=Path)
    sub.choices["revoke"].add_argument("name")
    q=sub.choices["submit"];q.add_argument("--first-seed",type=int,required=True);q.add_argument("--seeds",type=int,default=4)
    sub.choices["evidence"].add_argument("job",type=int)
    q=sub.add_parser("worker");q.add_argument("credential",type=Path);q.add_argument("--port",type=int,default=8093)
    q.add_argument("--workers",type=int,default=1);q.add_argument("--jobs",type=int,default=12,help="maximum jobs per slot")
    q.add_argument("--cooldown",type=int,default=2);q.add_argument("--idle-seconds",type=int,default=60)
    q.add_argument("--stop-file",type=Path,default=Path("STOP"))
    q=sub.add_parser("episode");q.add_argument("seed",type=int);q.add_argument("size",type=int,choices=A.SIZES);q.add_argument("policy",choices=A.POLICIES)
    q=sub.add_parser("package");q.add_argument("output",type=Path)
    q=sub.add_parser("download");q.add_argument("credential",type=Path);q.add_argument("output",type=Path);q.add_argument("--port",type=int,default=8093)
    a=p.parse_args()
    if a.action=="episode":result=A.episode(a.seed,a.size,a.policy)
    elif a.action=="worker":result=worker(a.credential,a.port,a.workers,a.jobs,a.cooldown,a.idle_seconds,a.stop_file)
    elif a.action in ("package","download"):
        raw=package() if a.action=="package" else client(a.credential,a.port)("/package",limit=1024**2)
        with a.output.open("xb") as f:f.write(raw)
        result=dict(path=str(a.output),sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
    else:
        state=a.state.resolve()
        if a.action=="init":init(state);result=dict(initialized=True)
        elif a.action=="serve":serve(state,a.port);return
        elif a.action=="enroll":enroll(state,a.name,a.credential);result=dict(enrolled=a.name,credential_file=str(a.credential))
        elif a.action=="revoke":revoke(state,a.name);result=dict(revoked=a.name)
        elif a.action=="submit":result=submit(state,a.first_seed,a.seeds)
        elif a.action=="status":result=status(state)
        elif a.action=="evidence":result=evidence(state,a.job)
        else:
            with db(state):
                if a.action=="pause":(state/"PAUSE").touch()
                else:(state/"PAUSE").unlink(missing_ok=True)
            result=dict(paused=a.action=="pause")
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":
    os.umask(0o077)
    try:main()
    except KeyboardInterrupt:pass
    except (ValueError,OSError,sqlite3.Error,subprocess.SubprocessError) as e:
        print("Operation failed: "+type(e).__name__,file=sys.stderr);sys.exit(1)
