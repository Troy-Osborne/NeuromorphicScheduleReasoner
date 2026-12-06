"""Strict, non-executing validation for the draft offline project adapter v1."""
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

MANIFEST="nsr.adapter_manifest/1"
REQUEST="nsr.adapter_request/1"
RESULT="nsr.adapter_result/1"
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
SHA=re.compile(r"[0-9a-f]{64}\Z")
MAX_JSON=1024*1024


def require(ok,why):
    if not ok: raise ValueError(why)


def fields(d, names):
    require(type(d) is dict and set(d)==set(names.split()),"incorrect fields")


def identifier(x):
    return type(x) is str and ID.fullmatch(x) is not None


def digest(x):
    return type(x) is str and SHA.fullmatch(x) is not None


def integer(x,lo,hi):
    return type(x) is int and lo<=x<=hi


def text(x):
    return type(x) is str and 0<len(x)<=1024


def artifact_path(x):
    if not text(x) or "\\" in x or ":" in x or any(ord(c)<32 for c in x): return False
    p=PurePosixPath(x)
    return not p.is_absolute() and p.as_posix()==x and all(part not in (".","..") for part in p.parts) and bool(p.parts)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf8")


def content_id(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read(path):
    def unique(pairs):
        d=dict(pairs); require(len(d)==len(pairs),"duplicate JSON key"); return d
    with Path(path).open("rb") as f:
        raw=f.read(MAX_JSON+1)
    require(len(raw)<=MAX_JSON,"JSON too large")
    value=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    canonical(value)
    return value


def manifest(m):
    fields(m,"schema project revision capabilities ports")
    require(m["schema"]==MANIFEST and identifier(m["project"]) and text(m["revision"]),"invalid manifest identity")
    require(type(m["capabilities"]) is list and 0<len(m["capabilities"])<=32,"invalid capabilities")
    caps={}
    for c in m["capabilities"]:
        fields(c,"id description max_seconds max_memory_mib max_artifact_bytes")
        require(identifier(c["id"]) and c["id"] not in caps and text(c["description"]),"invalid capability")
        require(integer(c["max_seconds"],1,604800) and integer(c["max_memory_mib"],1,65536)
                and integer(c["max_artifact_bytes"],1,1024**3),"invalid limits")
        caps[c["id"]]=c
    require(type(m["ports"]) is list and len(m["ports"])<=256,"invalid ports")
    names=set()
    for p in m["ports"]:
        fields(p,"id direction encoding shape unit clock missing")
        require(identifier(p["id"]) and p["id"] not in names,"invalid port identity")
        names.add(p["id"])
        require(p["direction"] in ("input","output") and p["encoding"] in ("bool","int","float","bytes","json","spikes"),"invalid port type")
        require(type(p["shape"]) is list and len(p["shape"])<=4 and all(integer(x,1,65536) for x in p["shape"]),"invalid shape")
        require(text(p["unit"]) and p["clock"] in ("simulation_tick","monotonic_ns","event_sequence")
                and p["missing"] in ("reject","explicit_null"),"invalid port semantics")
    return caps


def request(m,q):
    caps=manifest(m)
    fields(q,"schema request_id manifest_sha256 capability seed parameters limits")
    require(q["schema"]==REQUEST and identifier(q["request_id"]) and q["manifest_sha256"]==content_id(m),"invalid request identity")
    require(identifier(q["capability"]) and q["capability"] in caps,"unadvertised capability")
    require(integer(q["seed"],0,2**32-1) and type(q["parameters"]) is dict,"invalid seed/parameters")
    # Parameters are data only; a project-specific handler must separately
    # validate its exact parameter schema before any execution.
    require(len(canonical(q))<=MAX_JSON,"request too large")
    fields(q["limits"],"seconds memory_mib artifact_bytes")
    c=caps[q["capability"]]
    for k in ("seconds","memory_mib","artifact_bytes"):
        require(integer(q["limits"][k],1,c["max_"+k]),"requested budget exceeds capability")
    return q


def result(m,q,r):
    request(m,q)
    fields(r,"schema request_id request_sha256 status scientific_status artifacts detail")
    require(r["schema"]==RESULT and r["request_id"]==q["request_id"] and r["request_sha256"]==content_id(q),"result identity differs")
    require(r["status"] in ("complete","failed","paused","blocked") and
            r["scientific_status"] in ("not_evaluated","observed","counterexample","inconclusive"),"invalid status")
    require(r["status"]=="complete" or r["scientific_status"]=="not_evaluated","incomplete execution cannot certify a result")
    require(r["detail"] is None or text(r["detail"]),"invalid detail")
    require(type(r["artifacts"]) is list and len(r["artifacts"])<=256,"invalid artifacts")
    paths=set(); size=0
    for a in r["artifacts"]:
        fields(a,"path sha256 bytes media_type")
        require(artifact_path(a["path"]) and a["path"] not in paths and digest(a["sha256"])
                and integer(a["bytes"],0,q["limits"]["artifact_bytes"]) and text(a["media_type"]),"invalid artifact")
        paths.add(a["path"]); size+=a["bytes"]
    require(size<=q["limits"]["artifact_bytes"],"artifact budget exceeded")
    require(len(canonical(r))<=MAX_JSON,"result too large")
    return r
