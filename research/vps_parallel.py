"""Linux-only bounded orchestration of existing lightweight NSR campaigns.

No new scientific evaluator, remote service, Torch import or automatic update.
Use a new session directory; a killed supervisor requires manual inspection
before resuming any child campaign with its original pinned command.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from research import campaign_checkoff as H

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="nsr.vps_parallel_session/1"
MIN_DISK=1024**3
MIN_AVAILABLE=(256,400)
TERMINALS={"research.generational_research":"complete","compiler.overnight_compile":"frontier_exhausted"}

def atomic(path,data):
    with tempfile.NamedTemporaryFile("w",dir=path.parent,encoding="utf8",delete=False) as f:
        p=Path(f.name)
        try:
            json.dump(data,f,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno());f.close()
            os.replace(p,path)
        finally:p.unlink(missing_ok=True)

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def available():
    with open("/proc/meminfo",encoding="ascii") as f:
        for line in f:
            if line.startswith("MemAvailable:"):return int(line.split()[1])//1024
    raise RuntimeError("Linux MemAvailable unavailable")

def capacity(requested,mib,free):
    if free<MIN_DISK or mib<MIN_AVAILABLE[0]:return 0
    return min(requested,2 if mib>=MIN_AVAILABLE[1] else 1)

def jobs(profile,first_seed=11):
    if profile not in ("smoke","full"):raise ValueError("Unknown profile")
    if type(first_seed) is not int or not 0<=first_seed<=997:raise ValueError("First seed must be 0..997")
    gen=4 if profile=="smoke" else 64
    spec=[("compiler","compiler.overnight_compile",["--profile","smoke" if profile=="smoke" else "vps","--hours","8"]),
          (f"generation-{first_seed}","research.generational_research",["--generations",str(gen),"--seed",str(first_seed),"--hours","1"])]
    if profile=="full":
        for seed in (first_seed+1,first_seed+2):
            spec.append((f"generation-{seed}","research.generational_research",["--generations","64","--seed",str(seed),"--hours","1"]))
    return spec

def revision():
    def git(*args):
        return subprocess.check_output(["git","-C",str(ROOT),*args],text=True).strip()
    if git("status","--porcelain","--untracked-files=no"):
        raise ValueError("Tracked source changes; use a clean staged checkout")
    return git("rev-parse","HEAD")

def command(module,action,folder,options=()):
    if module not in TERMINALS:raise ValueError("Unknown campaign")
    return [sys.executable,"-B","-m",module,action,str(folder),*options]

def stop_children(active,folder):
    for name,entry in active.items():
        target=folder/"runs"/name
        # A marker before a producer initializes its manifest would make
        # its fresh-folder check fail. Retry on subsequent monitor passes.
        if entry["phase"]=="run" and (target/"manifest.json").is_file():
            (target/"STOP").touch(exist_ok=True)

def run(folder,profile,workers,hours,first_seed=11,repeat_reason=None):
    if repeat_reason is not None and not 12<=len(repeat_reason.strip())<=400:raise ValueError('Repeat reason must contain 12–400 characters')
    if sys.platform!="linux":raise ValueError("Linux VPS only")
    if workers not in (1,2) or not 0<hours<=8:raise ValueError("Workers 1–2 and hours >0 to 8")
    if not shutil.which("swipl"):raise ValueError("SWI-Prolog required")
    import fcntl
    rev=revision()
    folder=folder.resolve()
    folder.parent.mkdir(parents=True,exist_ok=True)
    # One supervisor in the chosen parent directory. Does not govern unrelated
    # services or manually started experiments.
    with (folder.parent/".nsr-parallel.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        folder.mkdir(exist_ok=False)
        (folder/"runs").mkdir();(folder/"logs").mkdir()
        table={}
        for name,module,options in jobs(profile,first_seed):
            target=folder/"runs"/name
            table[name]=dict(module=module,run_command=command(module,"run",target,options),
                verify_command=command(module,"verify",target),state="queued",exit_code=None,verification_exit_code=None)
            cfg=H.configuration(module,options)
            history=H.prior(folder.parent,folder,cfg,name)
            if history["state"]=="already_verified" and repeat_reason is not None:
                table[name].update(repeat_reason=repeat_reason,prior=history["prior"])
            else:
                table[name].update(history)
                if history["state"]=="already_verified":
                    table[name].update(completed=history["prior"]["completed"],planned=history["prior"]["completed"])
        manifest=dict(schema=SCHEMA,revision=rev,profile=profile,requested_workers=workers,hours=hours,first_seed=first_seed,repeat_reason=repeat_reason,
            scope="synthetic_and_exact_reference_only",physical_status="unknown",execution_authority="none",
            checkout=str(ROOT),jobs=table)
        atomic(folder/"manifest.json",manifest)
        start=time.monotonic();active={};reason=None;blocked_since=None
        stopping=False
        def request_stop(*_):
            nonlocal stopping
            stopping=True
        old={s:signal.signal(s,request_stop) for s in (signal.SIGINT,signal.SIGTERM)}
        env=dict(os.environ,OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",PYTHONUNBUFFERED="1")
        def launch(name,phase):
            row=table[name]
            log=folder/"logs"/(name+"-"+phase+".log")
            with log.open("ab") as f:
                p=subprocess.Popen(["nice","-n","5",*row["run_command" if phase=="run" else "verify_command"]],
                    cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
            active[name]=dict(process=p,phase=phase)
            row["state"]="running" if phase=="run" else "verifying"
            row["pid"]=p.pid
        def snapshot(state):
            result=dict(schema=SCHEMA,scope=manifest["scope"],revision=rev,state=state,
                stop_reason=reason,elapsed_seconds=round(time.monotonic()-start,2),
                available_memory_mib=available(),disk_free_mib=shutil.disk_usage(folder).free//1024**2,
                active=len(active),requested_workers=workers,jobs=table,updated_at=time.time(),
                physical_status="unknown",execution_authority="none")
            atomic(folder/"status.json",result);return result
        try:
            while True:
                if reason is None:
                    if stopping or (folder/"STOP").exists():reason="operator_stop"
                    elif time.monotonic()-start>=hours*3600:reason="session_budget_exhausted"
                    elif shutil.disk_usage(folder).free<MIN_DISK:reason="low_disk"
                    elif revision()!=rev:reason="source_changed"
                if reason is not None:stop_children(active,folder)
                for name,entry in list(active.items()):
                    rc=entry["process"].poll()
                    if rc is None:continue
                    del active[name]
                    row=table[name];row.pop("pid",None)
                    if entry["phase"]=="verify":
                        row["verification_exit_code"]=rc;row["state"]="verification_failed"
                        if rc==0:
                            try:
                                target=folder/"runs"/name;cfg=H.read(target/"manifest.json")
                                H.verification_log(folder/"logs"/(name+"-verify.log"),cfg)
                                row["evidence_sha256"]=H.fingerprint(target,cfg)
                                row["state"]="verified"
                            except (OSError,ValueError,KeyError,TypeError) as exc:
                                row["checkoff_error"]=str(exc)
                        continue
                    row["exit_code"]=rc
                    if rc!=0:row["state"]="failed";continue
                    try:
                        result=read(folder/"runs"/name/"status.json")
                        row["campaign_state"]=result["state"]
                        row["completed"]=result["completed"];row["planned"]=result["planned"]
                    except (OSError,ValueError,KeyError):
                        row["state"]="missing_status";continue
                    if result["state"]==TERMINALS[row["module"]] and row["completed"]==row["planned"]:
                        row["state"]="awaiting_verification"
                    else:row["state"]="partial"
                pending=[n for n,row in table.items() if row["state"]=="queued"]
                checking=[n for n,row in table.items() if row["state"]=="awaiting_verification"]
                if reason is None:
                    # Check memory again after each dispatch; never exceed
                    # two active child processes. Memory gates are advisory.
                    for name in checking+pending:
                        cap=capacity(workers,available(),shutil.disk_usage(folder).free)
                        if len(active)>=cap:break
                        launch(name,"verify" if name in checking else "run")
                    waiting=any(r["state"] in ("queued","awaiting_verification") for r in table.values())
                    if not active and waiting:
                        if blocked_since is None:blocked_since=time.monotonic()
                        elif time.monotonic()-blocked_since>=30:reason="resource_blocked"
                    else:blocked_since=None
                waiting=any(r["state"] in ("queued","awaiting_verification") for r in table.values())
                if not active and (reason is not None or not waiting):
                    result=snapshot("complete" if all(r["state"] in ("verified","already_verified") for r in table.values()) else "incomplete")
                    return result
                snapshot("stopping" if reason else "working")
                time.sleep(1)
        finally:
            # Unexpected coordinator failures must not silently kill children.
            # Their original commands, logs and manifests remain inspectable.
            for s,h in old.items():signal.signal(s,h)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True)
    q=s.add_parser("run");q.add_argument("folder",type=Path)
    q.add_argument("--profile",choices=["smoke","full"],default="full")
    q.add_argument("--workers",type=int,choices=[1,2],default=2)
    q.add_argument("--hours",type=float,default=8)
    q.add_argument("--first-seed",type=int,default=11)
    q.add_argument("--repeat-reason")
    for name in ("status","stop"):
        s.add_parser(name).add_argument("folder",type=Path)
    a=p.parse_args()
    if a.action=="run":result=run(a.folder,a.profile,a.workers,a.hours,a.first_seed,a.repeat_reason)
    else:
        if a.action=="stop":
            if not (a.folder/"manifest.json").is_file():p.error("No initialized session")
            (a.folder/"STOP").touch(exist_ok=True)
            result=dict(stop_requested=True,folder=str(a.folder))
        else:result=read(a.folder/"status.json")
    print(json.dumps(result,indent=2,allow_nan=False))
    if a.action=="run" and result["state"]!="complete":sys.exit(2)
if __name__=="__main__":main()
