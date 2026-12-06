"""Run the reviewed local test plan, then bounded physical research. No network."""
import argparse
import hashlib
import itertools
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from research import box_ladder as lab
from research import balanced_hierarchy as hierarchy

ROOT=lab.ROOT


def pin():
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=ROOT)
    if git("status","--porcelain","--untracked-files=no").strip():
        raise RuntimeError("Tracked files changed. Use a clean checkout; do not update an active run.")
    paths=git("ls-files","-z").decode().split("\0")
    sources={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
             for p in paths if p and Path(p).suffix in (".py",".pl",".json",".cmd",".toml",".txt")}
    return dict(revision=git("rev-parse","HEAD").decode().strip(),sources=sources)


def grid(profile):
    if profile=="smoke": return [(0,.85,"fixed8")],2
    if profile=="days": return list(itertools.product((0,1,2),(.6,.85),("fixed8","native2"))),8
    raise ValueError("unknown profile")


def suites(profile):
    py=sys.executable
    if profile=="smoke":
        return {"new-reference-tests":[py,"-B","-m","unittest",
                "research.test_balanced_hierarchy","research.test_adapter_contract","research.test_operator_run","-v"]}
    result={"combined":[py,"-B","run_all_tests.py","--require-prolog","--golden"]}
    for directory in ("tests","workbench","modal","research","research/euler_atlas","tools",
                      "compiler","compiler/collective","supervisor"):
        result[directory.replace("/","-")]=[py,"-B","-m","unittest","discover","-s",directory,"-p","test_*.py","-v"]
    for directory in ("modal","workbench","compiler","compiler/collective","supervisor"):
        for path in sorted((ROOT/directory).glob("test_*.pl")):
            result[directory.replace("/","-")+"-"+path.stem]=["swipl","-q","-g","run_tests","-t","halt",str(path)]
    for name in ("http_smoke","lifecycle_smoke"):
        result[name]=[py,"-B","-m","workbench."+name]
    return result


def run_suite(folder,name,argv,timeout=7200,invoke=subprocess.run):
    marker=folder/(name+"-passed.json")
    if marker.exists():
        saved=json.loads(marker.read_bytes())
        log=folder/saved["log"]
        if saved["argv"]!=argv or saved["exit_code"]!=0 or hashlib.sha256(log.read_bytes()).hexdigest()!=saved["sha256"]:
            raise ValueError("changed test receipt: "+name)
        return saved
    index=1
    while (folder/f"{name}-attempt{index:03d}.log").exists(): index+=1
    log=folder/f"{name}-attempt{index:03d}.log"
    print("TEST",name,"(see log for details)",flush=True)
    with log.open("xb") as stream:
        try:
            code=invoke(argv,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout).returncode
            detail=None
        except (OSError,subprocess.TimeoutExpired) as exc:
            code=-1
            detail=f"{type(exc).__name__}: {exc}"
            stream.write((detail+"\n").encode())
    result=dict(argv=argv,exit_code=code,detail=detail,log=log.name,
                sha256=hashlib.sha256(log.read_bytes()).hexdigest())
    lab.freeze(folder/f"{name}-attempt{index:03d}.json",result)
    if code==0: lab.freeze(marker,result)
    return result


def run(folder,profile,hours):
    import numpy
    import torch
    from experiments.experiment_batch import lock
    for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k]="1"
    os.environ["PYTHONDONTWRITEBYTECODE"]="1"
    torch.set_num_threads(1)
    folder=folder.resolve()
    if folder==ROOT or ROOT in folder.parents: raise ValueError("Choose a run folder outside the checkout.")
    folder.mkdir(parents=True,exist_ok=True)
    deadline=time.monotonic()+hours*3600
    contexts,max_width=grid(profile)
    manifest=dict(schema="nsr.operator_run/1",profile=profile,contexts=contexts,max_width=max_width,
                  python=platform.python_version(),executable=sys.executable,platform=platform.platform(),
                  numpy=numpy.__version__,torch=str(torch.__version__),swipl=shutil.which("swipl"),
                  suites=suites(profile),**pin())
    with lock(folder):
        if not (folder/"manifest.json").exists() and any(p.name!="batch.lock" for p in folder.iterdir()):
            raise ValueError("Choose an empty run folder")
        lab.freeze(folder/"manifest.json",manifest)
        outcomes={}
        tests={}
        active_context=None
        def update(status):
            lab.atomic(folder/"operator-status.json",lab.encoded(dict(status=status,tests=tests,
                contexts=outcomes,active_context=active_context,planned_contexts=len(contexts),physical_promotion=False)))
            lab.archive(folder)
        try:
            update("testing")
            for name,argv in manifest["suites"].items():
                if time.monotonic()>=deadline:
                    update("paused"); return 0
                tests[name]=run_suite(folder,name,argv,timeout=max(1,min(7200,deadline-time.monotonic())))
                update("testing")
            if any(v["exit_code"]!=0 for v in tests.values()):
                update("software_failure")
                print("Some software tests need attention. No new physical experiments were started.",flush=True)
                return 1
            for seed,amp,mode in contexts:
                if time.monotonic()>=deadline:
                    update("paused"); return 0
                if pin()!={k:manifest[k] for k in ("revision","sources")}:
                    raise RuntimeError("Source drift. Stop and keep this run.")
                key=f"s{seed}-a{amp}-{mode}"
                active_context=key
                update("experimenting")
                outcome=hierarchy.context(folder,seed,amp,mode,max_width=max_width,
                                          stop=lambda:time.monotonic()>=deadline)
                outcomes[key]=outcome
                update("experimenting")
                if outcome["status"]=="paused":
                    update("paused"); return 0
            active_context=None
            update("complete")
            print("Finished the frozen grid. Counterexamples are useful results, not software failures.",flush=True)
            return 0
        except KeyboardInterrupt:
            update("paused")
            return 130
        except Exception as exc:
            lab.atomic(folder/"operator-error.json",lab.encoded(dict(kind=type(exc).__name__,detail=str(exc))))
            update("software_failure")
            raise
        finally:
            print("Return a COPY of:",folder/"return.zip",flush=True)


def verify(path):
    """Check transport integrity and recompute completed decisions without Torch."""
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        if sum(i.file_size for i in z.infolist())>512*1024*1024:
            raise ValueError("archive exceeds verification limit")
        hashes=json.loads(z.read("sha256.json"))
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(hashes)|{"sha256.json"}:
            raise ValueError("archive inventory differs")
        for name,digest in hashes.items():
            if Path(name).name!=name or "/" in name or "\\" in name or Path(name).suffix not in (".json",".log"):
                raise ValueError("invalid artifact path")
            raw=z.read(name)
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError("artifact changed: "+name)
            (folder/name).write_bytes(raw)
        m=json.loads((folder/"manifest.json").read_bytes())
        if m["schema"]!="nsr.operator_run/1": raise ValueError("unsupported manifest")
        contexts,max_width=grid(m["profile"])
        if m["contexts"]!=[list(x) for x in contexts] or m["max_width"]!=max_width:
            raise ValueError("unknown or altered campaign grid")
        status=json.loads((folder/"operator-status.json").read_bytes())
        keys={f"s{seed}-a{amp}-{mode}" for seed,amp,mode in contexts}
        if set(status["contexts"])-keys or set(status["tests"])-set(m["suites"]):
            raise ValueError("unknown context or test group")
        if status["planned_contexts"]!=len(contexts) or status["physical_promotion"] is not False:
            raise ValueError("invalid status scope")
        def forbidden(*args): raise ValueError("missing completed physical checkpoint")
        decisions={}
        for seed,amp,mode in m["contexts"]:
            key=f"s{seed}-a{amp}-{mode}"
            saved=status["contexts"].get(key)
            if saved and saved["status"]!="paused":
                width=saved["width"]
                if width not in hierarchy.WIDTHS or width>max_width:
                    raise ValueError("invalid completed width")
                for w in hierarchy.WIDTHS:
                    if w>width: break
                    stem=f"balanced-s{seed}-a{amp}-{mode}-{w}in"
                    if any(stem+suffix not in hashes for suffix in ("-prediction.json","-decision.json","-replay.json")):
                        raise ValueError("missing stage artifact: "+stem)
                rebuilt=hierarchy.context(folder,seed,amp,mode,max_width=m["max_width"],
                                           factory=forbidden,checkpoint=lambda _:None)
                if rebuilt!=saved: raise ValueError("decision differs: "+key)
                decisions[key]=rebuilt
        for name,record in status["tests"].items():
            if record["log"] not in hashes or not record["log"].endswith(".log"):
                raise ValueError("test log not in archive: "+name)
            if hashlib.sha256((folder/record["log"]).read_bytes()).hexdigest()!=record["sha256"]:
                raise ValueError("test log differs: "+name)
        if status["status"]=="complete" and (len(decisions)!=len(contexts) or set(status["tests"])!=set(m["suites"]) or any(v["exit_code"]!=0 for v in status["tests"].values())):
            raise ValueError("claimed complete campaign is incomplete")
        return dict(status=status["status"],verified_contexts=len(decisions),
                    planned_contexts=len(m["contexts"]),tests={k:v["exit_code"] for k,v in status["tests"].items()},
                    physical_promotion=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--profile",choices=("smoke","days"),default="days")
    p.add_argument("--hours",type=float,default=72)
    p.add_argument("--verify",action="store_true")
    a=p.parse_args()
    if a.verify:
        print(json.dumps(verify(a.folder),indent=2)); return 0
    if not 0<a.hours<=168: p.error("hours must be greater than zero and at most 168")
    return run(a.folder,a.profile,a.hours)


if __name__=="__main__":
    raise SystemExit(main())
