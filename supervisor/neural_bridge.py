"""Offline count-window codec. No physical encoder/decoder validation implied.

A host-supplied codebook maps channels to tokens. A frame must bind to its
session, manifest and codebook. Low counts or ambiguous winners abstain.
This is a proposed reference wire format, not a live substrate adapter.
"""
import argparse
import hashlib
import json
from pathlib import Path

SESSION_KEYS={"schema","organism","manifest_sha256","domain","model","revision","grammar"}
BINDINGS=SESSION_KEYS-{"schema"}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def text(x,limit=128):
    return type(x) is str and 0<len(x)<=limit


def sha(x):
    return text(x,64) and len(x)==64 and all(c in "0123456789abcdef" for c in x)


def integer(x,lo,hi):
    return type(x) is int and lo<=x<=hi


def keys(d,k):
    return type(d) is dict and set(d)==k


def read(path):
    def unique(pairs):
        d=dict(pairs)
        require(len(d)==len(pairs),"Duplicate JSON key")
        return d
    raw=Path(path).read_bytes()
    require(len(raw)<=524288,"File too large")
    x=json.loads(raw,object_pairs_hook=unique)
    json.dumps(x,allow_nan=False)
    return x


def codebook_digest(codebook):
    return hashlib.sha256(json.dumps(codebook,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()


def decode(session,codebook,frame):
    require(keys(session,SESSION_KEYS) and session["schema"]=="nsr.supervisor_session/1"
            and all(text(session[k]) for k in BINDINGS)
            and sha(session["manifest_sha256"]),"Invalid session")
    require(keys(codebook,{"schema","id","grammar","channels","min_count","min_gap"})
            and codebook["schema"]=="nsr.token_codebook/1" and text(codebook["id"])
            and codebook["grammar"]==session["grammar"],"Invalid codebook")
    channels=codebook["channels"]
    require(type(channels) is list and 2<=len(channels)<=128
            and all(text(t,512) for t in channels) and len(set(channels))==len(channels)
            and integer(codebook["min_count"],1,100000)
            and integer(codebook["min_gap"],1,100000),"Invalid channels/thresholds")
    require(keys(frame,{"schema","request_id","codebook","codebook_sha256","windows"}|BINDINGS)
            and frame["schema"]=="nsr.neural_frame/1"
            and text(frame["request_id"]) and frame["codebook"]==codebook["id"]
            and frame["codebook_sha256"]==codebook_digest(codebook)
            and all(frame[k]==session[k] for k in BINDINGS),
            "Frame binding mismatch")
    windows=frame["windows"]
    require(type(windows) is list and 1<=len(windows)<=16,"Invalid window count")
    tokens=[]; margins=[]
    for i,w in enumerate(windows):
        require(type(w) is list and len(w)==len(channels)
                and all(integer(n,0,100000) for n in w),"Invalid spike-count window")
        order=sorted(range(len(w)),key=lambda j:w[j],reverse=True)
        a,b=order[:2]; gap=w[a]-w[b]
        if w[a]<codebook["min_count"] or gap<codebook["min_gap"]:
            return {"status":"abstain","window":i,"reason":"weak_or_ambiguous_token"}
        tokens.append(channels[a]);margins.append(gap)
    request={k:session[k] for k in BINDINGS}
    request.update(schema="nsr.supervisor_request/1",request_id=frame["request_id"],tokens=tokens)
    return {"status":"decoded","request":request,"margins":margins,
            "scope":"synthetic_count_windows_not_calibrated_neural_decoding"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("session","codebook","frame"):p.add_argument(name,type=Path)
    a=p.parse_args()
    try: print(json.dumps(decode(read(a.session),read(a.codebook),read(a.frame)),indent=2))
    except (ValueError,KeyError,TypeError,OSError) as e:p.exit(1,str(e)+"\n")


if __name__=="__main__":main()
