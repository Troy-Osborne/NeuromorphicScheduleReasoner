"""Reuse locally verified campaign evidence across staged sessions.

Campaign identity excludes wall-clock budgets and unrelated Git revisions.
This is a trusted local checkoff, not a new scientific verifier or cross-host
ledger. Original campaign verifiers remain authoritative.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

MAX_JSON=16*1024*1024
MAX_RECEIPT=16*1024*1024

def read(path):
    with path.open("rb") as f:raw=f.read(MAX_JSON+1)
    if len(raw)>MAX_JSON:raise ValueError("Oversized history record")
    return json.loads(raw)

def configuration(module,options):
    if module=="research.generational_research":
        from research import generational_research as G
        return G.config(int(options[options.index("--generations")+1]),int(options[options.index("--seed")+1]))
    if module=="compiler.overnight_compile":
        from compiler import overnight_compile as C
        return C.config(options[options.index("--profile")+1],None)
    raise ValueError("Unknown campaign")

def identity(cfg):
    if cfg["schema"]=="nsr.generational_research/1":
        return (cfg["schema"],cfg["seed"],cfg["generations"])
    if cfg["schema"]=="nsr.compiler_night/1":
        return (cfg["schema"],cfg["profile"],json.dumps(cfg["cases"],sort_keys=True))
    raise ValueError("Unknown campaign identity")

def receipt_files(folder,cfg):
    if cfg["schema"]=="nsr.generational_research/1":
        n=cfg["generations"]
        expected=[f"generation-{i:03}.json" for i in range(n)]
        extra=["final-evaluation.json"]
        pattern="generation-*.json"
    else:
        n=len(cfg["cases"])
        expected=[f"case-{i:04d}.json" for i in range(n)]
        extra=[]
        pattern="case-*.json"
    if set(expected)!={p.name for p in folder.glob(pattern)}:
        raise ValueError("Receipt inventory incomplete or unexpected")
    return ["manifest.json",*expected,*extra]

def fingerprint(folder,cfg):
    h=hashlib.sha256()
    for name in receipt_files(folder,cfg):
        p=folder/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>MAX_RECEIPT:
            raise ValueError("Missing or invalid receipt file: "+name)
        h.update(name.encode()+b"\0")
        with p.open("rb") as f:
            digest=hashlib.sha256()
            for chunk in iter(lambda:f.read(65536),b""):digest.update(chunk)
        h.update(digest.digest())
    return h.hexdigest()

def verification_log(log,cfg):
    v=read(log)
    if cfg["schema"]=="nsr.generational_research/1":
        n=cfg["generations"]
        ok=v.get("state")=="complete" and v.get("completed")==n and v.get("planned")==n
    else:
        n=len(cfg["cases"])
        ok=v.get("verified")==n and v.get("planned")==n
    if not ok:raise ValueError("Verifier did not confirm complete inventory")
    return n

def prior(parent,current,cfg,job_name):
    """Find matching sessions. Never execute commands stored in history."""
    reviews=[];verified=[]
    for session in sorted(parent.iterdir()):
        if session==current or session.is_symlink() or not session.is_dir():continue
        target=session/"runs"/job_name
        if not target.exists():continue
        if target.is_symlink() or not target.is_dir():
            reviews.append(dict(path=str(target),reason="Unexpected prior campaign path"));continue
        try:
            old=read(target/"manifest.json")
            if identity(old)!=identity(cfg):continue
            status=read(session/"status.json")
            row=status["jobs"][job_name]
            if old!=cfg:
                raise ValueError("Same campaign with different source/configuration; review before repeating")
            if row["state"]!="verified" or row.get("verification_exit_code")!=0:
                raise ValueError("Prior campaign not checked off; resume or verify original evidence")
            n=verification_log(session/"logs"/(job_name+"-verify.log"),cfg)
            digest=fingerprint(target,cfg)
            if row.get("evidence_sha256") is not None and row["evidence_sha256"]!=digest:
                raise ValueError("Prior receipt fingerprint changed")
            verified.append(dict(path=str(target),session=str(session),completed=n,
                evidence_sha256=digest,legacy_checkoff="evidence_sha256" not in row))
        except (OSError,ValueError,KeyError,TypeError) as e:
            reviews.append(dict(path=str(target),reason=str(e)))
    # Do not hide a possible orphan/changed receipt behind a different success.
    if reviews:return dict(state="review_required",prior=reviews)
    if verified:return dict(state="already_verified",prior=verified[-1])
    return dict(state="queued")
