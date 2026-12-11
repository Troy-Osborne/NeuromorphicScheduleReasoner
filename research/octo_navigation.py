"""Offline closed-loop octonion navigation; reference signed-rate controller.
No physical RF calibration or multiplayer authority. Operator supplies pinned checkout.
"""
from __future__ import annotations
import argparse
import json
import math
import queue
import re
import subprocess
import threading
from pathlib import Path
from research import adapter_contract as A
from supervisor import neural_bridge as B

ACTIONS = ("coast", "thrust", "brake") + tuple(
    f"turn-{i}{s}" for i in range(1, 8) for s in ("+", "-"))
DEV = (11, 23, 41, 59)
EVAL = (101, 103, 107)
SCHEMA = "octo.nav.observation/1"

def validate(o, step):
    expected = {"schema", "step", "local_delta", "distance", "turn_alignment",
                "speed", "done", "success"} | ({"reward"} if step else set())
    A.require(type(o) is dict and set(o)==expected and o["schema"]==SCHEMA
              and type(o["step"]) is int and o["step"]==step, "invalid observation")
    def finite(x):
        return type(x) in (int,float) and math.isfinite(x)
    A.require(type(o["local_delta"]) is list and len(o["local_delta"])==8
              and type(o["turn_alignment"]) is list and len(o["turn_alignment"])==7
              and all(finite(x) for x in o["local_delta"]+o["turn_alignment"])
              and all(abs(x)<=1.000001 for x in o["turn_alignment"]), "bad sensor")
    A.require(finite(o["distance"]) and 0<=o["distance"]<=65 and
              finite(o["speed"]) and 0<=o["speed"]<=3.000001 and
              type(o["done"]) is bool and type(o["success"]) is bool and
              (not step or finite(o["reward"])), "bad flight state")
    A.require(abs(math.hypot(*o["local_delta"])-o["distance"])<1e-5,
              "frame/distance disagree")
    A.require(o["success"] == (o["distance"]<=.15 and o["speed"]<=.2)
              and (not o["success"] or o["done"]), "bad terminal state")
    return o

def check_checkout(root, revision):
    root = Path(root).resolve(strict=True)
    A.require(re.fullmatch(r"[0-9a-f]{40}", revision) is not None, "pin full revision")
    def git(*args):
        return subprocess.run(["git","-C",str(root),*args],check=True,
                              capture_output=True,text=True,timeout=5).stdout.strip()
    A.require(git("rev-parse","HEAD")==revision, "checkout revision mismatch")
    A.require(not git("status","--porcelain","--untracked-files=no"),
              "tracked checkout is modified")
    return root

class Lab:
    def __init__(self, root):
        self.root = root
    def __enter__(self):
        self.p = subprocess.Popen(["node","dedicated/navigation-lab.cjs"],
            cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", bufsize=1)
        self.q = queue.Queue(maxsize=2)
        self.stop = threading.Event()
        def read():
            try:
                while not self.stop.is_set():
                    line=self.p.stdout.readline(8193)
                    if not line or len(line)>8192 or not line.endswith("\n"):
                        self.q.put_nowait(None)
                        return
                    self.q.put_nowait(line)
            except (OSError,ValueError,queue.Full):
                return
        self.reader=threading.Thread(target=read,daemon=True)
        self.reader.start()
        return self
    def __exit__(self,*exc):
        self.stop.set()
        self.p.kill()
        self.p.wait(timeout=5)
        self.p.stdin.close()
        self.reader.join(timeout=2)
        self.p.stdout.close()
    def call(self, msg, step):
        self.p.stdin.write(json.dumps(msg,separators=(",",":"))+"\n")
        self.p.stdin.flush()
        try: line=self.q.get(timeout=5)
        except queue.Empty as exc: raise RuntimeError("navigation response timeout") from exc
        if line is None: raise RuntimeError("navigation process ended")
        return validate(json.loads(line),step)

def encode(o):
    """Nine scalar sensor channels and seven action tangent sensors; signed rates."""
    d=max(o["distance"],1e-12)
    values=[o["local_delta"][0]/d, *o["turn_alignment"], o["speed"]/3,
            min(1,o["distance"]/8), min(1,max(-1,(o["distance"]-.15)*4)),
            min(1,max(-1,(o["distance"]-.1-o["speed"]**2/8-.2*o["speed"])*4))]
    return tuple(round(max(-1,min(1,x))*32)/32 for x in values)+(1.,)

def teacher(o):
    d,v=o["distance"],o["speed"]
    if d<=.15 or v>0 and d<.1+v*v/8+.2*v:
        return "brake"
    if o["local_delta"][0]/max(d,1e-12)<.985:
        if v>.05:return "brake"
        t=o["turn_alignment"]
        i=max(range(7),key=lambda k:abs(t[k]))
        return f"turn-{i+1}{'+' if t[i]>=0 else '-'}"
    return "thrust" if v<2.8 else "coast"

def train(rows, epochs=8):
    # Multiclass linear ANN, then quantized rate outputs; deterministic order.
    w=[[0.]*13 for _ in ACTIONS]
    for _ in range(epochs):
        for x,y in rows:
            predicted=max(range(len(ACTIONS)),key=lambda i:sum(a*b for a,b in zip(w[i],x)))
            correct=ACTIONS.index(y)
            if predicted!=correct:
                for j,v in enumerate(x):
                    w[correct][j]+=v*.1
                    w[predicted][j]-=v*.1
    return w

def network_counts(weights, x):
    scores=[sum(a*b for a,b in zip(w,x)) for w in weights]
    e=[math.exp(max(-60,s-max(scores))) for s in scores]
    return [round(64*v/sum(e)) for v in e]

def decoder(revision):
    manifest={"schema":"octo.nav/1","revision":revision,"actions":list(ACTIONS),
              "input":"ship-frame direction, native turn alignment, speed, range, brake margin"}
    session=dict(schema="nsr.supervisor_session/1",organism="octo-navigation-reference",
        manifest_sha256=A.content_id(manifest),domain="octonion",model="rate-linear",
        revision=revision,grammar="octo.nav/1")
    book=dict(schema="nsr.token_codebook/1",id="octo-nav-v1",grammar=session["grammar"],
        channels=list(ACTIONS),min_count=2,min_gap=1)
    def decode(counts,step):
        frame={k:v for k,v in session.items() if k!="schema"}
        frame.update(schema="nsr.neural_frame/1",request_id=f"step-{step}",
                     codebook=book["id"],codebook_sha256=B.codebook_digest(book),windows=[counts])
        r=B.decode(session,book,frame)
        return ("brake",True) if r["status"]=="abstain" else (r["request"]["tokens"][0],False)
    return decode

def episode(root, seed, policy, limit=256):
    rows=[];total=0.
    with Lab(root) as lab:
        o=lab.call(dict(op="reset",seed=seed,limit=limit),0)
        for tick in range(limit):
            action,counts,abstain=policy(o)
            next_o=lab.call(dict(op="step",action=action),tick+1)
            rows.append(dict(observation=o,action=action,counts=counts,abstain=abstain,
                             next_observation=next_o))
            total+=next_o["reward"]
            o=next_o
            if o["done"]:break
    return dict(seed=seed,success=o["success"],distance=o["distance"],
                steps=len(rows),reward=total,trace=rows)

def run(root, revision, limit=256):
    root=check_checkout(root,revision)
    demo=lambda o:(teacher(o),None,False)
    dev=[episode(root,s,demo,limit) for s in DEV]
    w=train([(encode(r["observation"]),r["action"]) for e in dev for r in e["trace"]])
    decode=decoder(revision)
    def neural(o):
        counts=network_counts(w,encode(o))
        action,abstain=decode(counts,o["step"])
        return action,counts,abstain
    # Public, disjoint evaluation seeds; no adjustment from outcomes.
    return dict(schema="nsr.octo_navigation_evidence/1",revision=revision,
        scope="synthetic_signed_rate_controller_not_native_RF",
        weights=w,development=dev,teacher_evaluation=[episode(root,s,demo,limit) for s in EVAL],
        network_evaluation=[episode(root,s,neural,limit) for s in EVAL],
        neutral_evaluation=[episode(root,s,lambda o:("coast",None,False),limit) for s in EVAL])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--octonion",required=True,type=Path)
    p.add_argument("--revision",required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--limit",type=int,default=256,choices=range(1,257),metavar="1..256")
    a=p.parse_args()
    if a.output.exists():p.error("output exists")
    result=run(a.octonion,a.revision,a.limit)
    with a.output.open("x",encoding="utf8") as f:json.dump(result,f,allow_nan=False,separators=(",",":"))
    for name in ("teacher_evaluation","network_evaluation","neutral_evaluation"):
        print(name,[(r["seed"],r["success"],round(r["distance"],3)) for r in result[name]])

if __name__=="__main__":main()
