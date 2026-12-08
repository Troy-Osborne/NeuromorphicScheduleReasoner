"""Local candidate-evidence ledger for pinned discovery artifacts.

Import is structural/raw-record verification, not independent execution
attestation or human review. No automatic assertion of supervisor facts.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
from modal import discovery_registry as D

SCHEMA="nsr.candidate_evidence_ledger/1"
MAX_BYTES=32*1024*1024

def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)

def digest(v):
    return hashlib.sha256(canonical(v).encode()).hexdigest()

def require(ok,why):
    if not ok: raise ValueError(why)

def connect(path):
    db=sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS artifacts(
        sha TEXT PRIMARY KEY, raw BLOB NOT NULL, metadata TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS cells(
        artifact_sha TEXT NOT NULL REFERENCES artifacts(sha),
        cell_id TEXT NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY(artifact_sha,cell_id));
    """)
    return db

def project(report):
    require(report["schema"]=="nsr.discovery_trials/1","expected verified trials")
    context=report["context"]
    expected=context["seeds"]
    require(type(expected) is list and expected and len(expected)==len(set(expected)),"seed coverage")
    groups={}
    for item in report["trials"]:
        t=item["trial"]
        scope=dict(context=context,sources=report["sources"],candidate=item["candidate"],
                   weights=item["weights"],amplitude=t["amplitude"],arm=t["arm"],
                   input=[t["a"],t["b"]])
        key=digest(scope)
        cell=groups.setdefault(key,dict(scope=scope,witnesses=[]))
        require(cell["scope"]==scope,"scope collision")
        require(type(t["y"]) is int and t["y"] in (0,1),"invalid bit")
        cell["witnesses"].append(dict(seed=t["seed"],bit=t["y"],trial_sha256=digest(t)))
    rows=[]
    for key,c in sorted(groups.items()):
        witnesses=sorted(c["witnesses"],key=lambda w:w["seed"])
        require([w["seed"] for w in witnesses]==sorted(expected),"incomplete/duplicate seed coverage")
        counts=[sum(w["bit"]==b for w in witnesses) for b in (0,1)]
        state="mixed" if all(counts) else "observed_one" if counts[1] else "observed_zero"
        rows.append(dict(cell_id=key,artifact_sha256=report["artifact_sha256"],scope=c["scope"],
                         witnesses=witnesses,counts=counts,status=state,
                         review_status="unreviewed",physical_status="unknown",execution_authority="none"))
    require(rows,"empty observations")
    return rows

def ingest(db,path):
    # Copy exact bytes to a private temporary file so the verifier sees the
    # same artifact committed below. Verify before opening a transaction.
    with path.open("rb") as f: raw=f.read(MAX_BYTES+1)
    require(0<len(raw)<=MAX_BYTES,"artifact size limit")
    sha=hashlib.sha256(raw).hexdigest()
    with tempfile.TemporaryDirectory() as folder:
        copy=Path(folder)/"artifact.json";copy.write_bytes(raw)
        report=D.import_artifact(copy,include_trials=True)
    require(report["artifact_sha256"]==sha,"artifact digest mismatch")
    rows=project(report)
    meta=canonical({k:report[k] for k in ("schema","context","sources","decoder","provenance")})
    with db:
        # Serialize competing writers before checking whether a receipt exists.
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT raw,metadata FROM artifacts WHERE sha=?",(sha,)).fetchone()
        if old is not None:
            require(old==(raw,meta),"artifact metadata mismatch")
            stored=db.execute("SELECT cell_id,payload FROM cells WHERE artifact_sha=? ORDER BY cell_id",(sha,)).fetchall()
            require(stored==[(c["cell_id"],canonical(c)) for c in rows],"stored cell mismatch")
            inserted=False
        else:
            db.execute("INSERT INTO artifacts VALUES(?,?,?)",(sha,raw,meta))
            db.executemany("INSERT INTO cells VALUES(?,?,?)",[(sha,c["cell_id"],canonical(c)) for c in rows])
            inserted=True
    return dict(schema=SCHEMA,artifact_sha256=sha,inserted=inserted,cells=len(rows),
                mixed=sum(c["status"]=="mixed" for c in rows),
                review_status="unreviewed",physical_status="unknown")

def snapshot(db):
    """Bounded machine-readable handoff. Separate artifacts, no pooled claims."""
    total=db.execute("SELECT COUNT(*) FROM cells").fetchone()[0]
    require(total<=4096,"snapshot limit; select a smaller ledger")
    rows=[json.loads(x[0]) for x in db.execute("SELECT payload FROM cells ORDER BY artifact_sha,cell_id")]
    artifacts=[r[0] for r in db.execute("SELECT sha FROM artifacts ORDER BY sha")]
    return dict(schema=SCHEMA,artifacts=artifacts,cells=rows,physical_status="unknown",
                review_status="unreviewed",execution_authority="none")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database",type=Path)
    s=p.add_subparsers(dest="action",required=True)
    i=s.add_parser("ingest");i.add_argument("artifact",type=Path)
    s.add_parser("snapshot")
    a=p.parse_args()
    db=connect(a.database)
    try:
        print(canonical(ingest(db,a.artifact) if a.action=="ingest" else snapshot(db)))
    finally: db.close()
if __name__=="__main__": main()
