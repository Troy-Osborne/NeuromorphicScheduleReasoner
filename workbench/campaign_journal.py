"""Single-writer, hash-linked, atomically published campaign event records.

The hashes detect accidental alteration, not malicious rewriting of the ledger.
The directory lock is local OS advisory locking; use a local disk.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import tempfile
from datetime import datetime, timezone
from experiments import experiment_batch as B


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")


def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()


def atomic(path,value,replace=False):
    path=Path(path)
    fd,name=tempfile.mkstemp(prefix=".pending-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(canonical(value)+b"\n");f.flush();os.fsync(f.fileno())
        if path.exists() and not replace:
            raise FileExistsError(path)
        os.replace(name,path)
        if os.name!="nt":
            d=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(d)
            finally:os.close(d)
    finally:
        if os.path.exists(name):os.unlink(name)


class Journal:
    """Caller must hold B.lock on the campaign root for read/write operations."""
    def __init__(self,root):
        self.root=Path(root)
        self.folder=self.root/"events"
        self.folder.mkdir(exist_ok=True)
        self.records=[]
        prev="0"*64
        for i,p in enumerate(sorted(self.folder.glob("*.json")),1):
            if p.name!=f"{i:08d}.json" or p.is_symlink():
                raise ValueError("Missing, unexpected or unsafe event")
            row=B.read(p)
            body={k:v for k,v in row.items() if k!="sha256"}
            if (set(row)!={"seq","prev","utc","event","sha256"} or row["seq"]!=i
                    or row["prev"]!=prev or row["sha256"]!=digest(body)):
                raise ValueError("Campaign event chain invalid")
            self.records.append(row);prev=row["sha256"]

    def add(self,event):
        row=dict(seq=len(self.records)+1,prev=self.records[-1]["sha256"] if self.records else "0"*64,
                 utc=datetime.now(timezone.utc).isoformat(),event=event)
        row["sha256"]=digest(row)
        atomic(self.folder/f"{row['seq']:08d}.json",row)
        self.records.append(row)
        return row["seq"]

    def events(self):
        return [r["event"] for r in self.records]

    def export(self):
        # Derived, replaceable view; authoritative events are immutable files.
        path=self.root/"ledger.jsonl"
        fd,name=tempfile.mkstemp(prefix=".pending-",dir=self.root)
        try:
            with os.fdopen(fd,"wb") as f:
                for row in self.records:f.write(canonical(row)+b"\n")
                f.flush();os.fsync(f.fileno())
            os.replace(name,path)
        finally:
            if os.path.exists(name):os.unlink(name)
