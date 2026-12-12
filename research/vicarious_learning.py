"""Offline Prolog vicarious learning workbench. No server or controller mutation."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from research import circuit_lab as C

ROOT=Path(__file__).resolve().parents[1]
MAX=4*1024*1024
HEX=re.compile(r"[0-9a-f]{64}\Z")

def need(ok,msg):
    if not ok:raise ValueError(msg)

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)

def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()

def read(path):
    with path.open("rb") as f:raw=f.read(MAX+1)
    need(0<len(raw)<=MAX,"Input exceeds workbench limit")
    def unique(pairs):
        d=dict(pairs);need(len(d)==len(pairs),"Duplicate JSON keys");return d
    def invalid(_):raise ValueError("Non-finite JSON number")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)

def write(path,obj):
    with path.open("x",encoding="utf8") as f:json.dump(obj,f,indent=2,allow_nan=False);f.write("\n")

def analyze(bundle):
    raw=canonical(bundle).encode()
    need(len(raw)<=MAX,"Bundle exceeds limit")
    p=subprocess.run(["swipl","-q","-s","research/vicarious_learning.pl",
                      "-g","vicarious_learning:cli","-t","halt"],
                     cwd=ROOT,input=raw,capture_output=True,timeout=15,check=True)
    return json.loads(p.stdout)

def observation(scope,channel,phase,inputs,bit,source):
    need(type(bit) is int and bit in (0,1),"Non-binary outcome")
    return dict(scope_id=scope,channel=channel,phase=phase,input=list(inputs),bit=bit,id=source)

def ledger_bundle(snapshot,artifact,anchor):
    """Select one exact artifact and scope (except input); retain original trial IDs.
    Upstream evidence_ledger must have performed ingestion. Snapshot is a local
    report, not independently attested or reverified by this projection.
    """
    need(snapshot["schema"]=="nsr.candidate_evidence_ledger/1","Wrong ledger schema")
    need(HEX.fullmatch(artifact) and HEX.fullmatch(anchor),"Invalid SHA-256")
    cells=snapshot["cells"];need(isinstance(cells,list) and len(cells)<=4096,"Ledger cell limit")
    matches=[c for c in cells if c["artifact_sha256"]==artifact and c["cell_id"]==anchor]
    need(len(matches)==1,"Select exactly one existing anchor cell")
    def context(c):return {k:v for k,v in c["scope"].items() if k!="input"}
    chosen=context(matches[0])
    scope=digest({"artifact":artifact,"context":chosen})
    observations=[]
    for c in cells:
        if c["artifact_sha256"]!=artifact or context(c)!=chosen:continue
        inp=c["scope"]["input"]
        need(isinstance(inp,list) and len(inp)==2 and all(type(b) is int and b in (0,1) for b in inp),"Invalid input")
        need(c["execution_authority"]=="none" and c["physical_status"]=="unknown","Unexpected evidence authority")
        for w in c["witnesses"]:
            need(isinstance(w["trial_sha256"],str) and HEX.fullmatch(w["trial_sha256"]),"Invalid trial fingerprint")
            observations.append(observation(scope,"vicarious","train",inp,w["bit"],w["trial_sha256"]))
    need(0<len(observations)<=256,"Observation limit")
    need(len({o["id"] for o in observations})==len(observations),"Repeated trial IDs; refusing double-count")
    return {"schema":"nsr.vicarious_observations/1","scope_id":scope,"observations":observations,
            "provenance":{"kind":"existing_nsr_ledger_projection","artifact_sha256":artifact,
                          "context":chosen,"verification":"upstream reported, not replayed here"}}

def demo():
    # Actual NSR exact discrete circuit lab, not physical or RF trials.
    # Fix n=e=0. Borrow two entries from the reference table. Direct
    # interventions invoke a fresh DAG instance on the chosen input.
    receipt=C.evaluate("inhibit")
    domain=[(a,b) for a in (0,1) for b in (0,1)]
    scope=digest({"task":"inhibit","n":0,"e":0,"source":digest(receipt),
                  "scope":"exact_synthetic_reference"})
    def borrowed(inp):
        a,b=inp;bit=receipt["table"][a*8+b*4]
        return observation(scope,"vicarious","train",inp,bit,digest({"receipt":digest(receipt),"input":inp}))
    def direct(inp,phase="train"):
        bit=C.circuit("inhibit").evaluate((*inp,0,0))
        return observation(scope,"direct",phase,inp,bit,digest({"direct_fixture":inp,"phase":phase,"scope":scope}))
    initial=[direct((0,0))]
    checks=[direct(inp,"check") for inp in domain]
    def arm(use_teacher):
        obs=initial+([borrowed((0,1)),borrowed((1,0))] if use_teacher else [])+checks
        bundle={"schema":"nsr.vicarious_observations/1","scope_id":scope,"observations":obs}
        history=[]
        for _ in range(4):
            report=analyze(bundle)["combined"]
            history.append(report)
            nxt=report["next_experiment"]
            if nxt["kind"]!="discriminate":break
            obs.append(direct(tuple(nxt["input"])))
        return {"direct_training_trials":sum(o["channel"]=="direct" and o["phase"]=="train" for o in obs),
                "borrowed_training_trials":sum(o["channel"]=="vicarious" for o in obs),
                "trace":history,"bundle":bundle}
    own=arm(False);teacher=arm(True)
    return {"schema":"nsr.vicarious_demo/1","scope":"exact synthetic circuit reference",
            "scope_id":scope,"source_receipt":receipt,"direct_only":own,"vicarious":teacher,
            "saved_direct_trials":own["direct_training_trials"]-teacher["direct_training_trials"],
            "limitations":["Same deterministic reference circuit, not blind or independent validation.",
                           "Borrowed observations do not prove physical transfer.",
                           "Check labels are never used to select hypotheses or experiments."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="cmd",required=True)
    q=s.add_parser("demo");q.add_argument("output",type=Path)
    q=s.add_parser("analyze");q.add_argument("bundle",type=Path);q.add_argument("output",type=Path)
    q=s.add_parser("from-ledger");q.add_argument("snapshot",type=Path);q.add_argument("artifact");q.add_argument("anchor");q.add_argument("output",type=Path)
    a=p.parse_args()
    if a.cmd=="demo":
        result=demo();summary={"direct_only":result["direct_only"]["direct_training_trials"],
                               "vicarious":result["vicarious"]["direct_training_trials"],
                               "saved":result["saved_direct_trials"]}
    elif a.cmd=="analyze":
        result=analyze(read(a.bundle));summary={k:result[k]["candidate_count"] for k in ("direct_only","combined")}
    else:
        result=ledger_bundle(read(a.snapshot),a.artifact,a.anchor);summary={"observations":len(result["observations"])}
    write(a.output,result);print(json.dumps(summary,indent=2))
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:
        print("Workbench rejected request:",type(e).__name__,str(e),file=sys.stderr);sys.exit(1)
