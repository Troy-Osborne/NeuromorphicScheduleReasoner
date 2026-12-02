"""Immutable grammar-extension proposals and explicit reviews; no activation."""
from copy import deepcopy
import argparse
import json
from pathlib import Path
from supervisor import reciprocal_exchange as E, neural_bridge as N

GRAMMAR_FIELDS={"id","query_prefix","describe_prefix","signal_prefix","proposal_prefix","queryable"}

def proposal(model, grammar, revision, author, reason):
    N.require(N.text(author) and N.text(reason,512) and N.text(revision)
              and revision!=model["revision"],"New revision and attribution required")
    N.require(N.keys(grammar,GRAMMAR_FIELDS) and N.text(grammar["id"])
              and all(g["id"]!=grammar["id"] for g in model["grammars"])
              and len(model["grammars"])<16,"New grammar ID required")
    prefixes=[grammar[a+"_prefix"] for a in E.ACTIONS]
    N.require(all(type(p) is list and 1<=len(p)<=4 and all(N.text(x) for x in p)
                  for p in prefixes) and len({p[0] for p in prefixes})==4,
              "Invalid or overlapping command prefixes")
    q=grammar["queryable"]
    N.require(type(q) is list and len(q)<=64 and all(N.text(x) for x in q)
              and len(set(q))==len(q)
              and set(q)<={p["name"] for p in model["predicates"]},"Unknown or duplicate predicate")
    child=deepcopy(model)
    child["revision"]=revision
    child["grammars"].append(deepcopy(grammar))
    record=dict(schema="nsr.grammar_extension/1",parent_sha256=E.digest(model),
                candidate=child,candidate_sha256=E.digest(child),grammar=grammar["id"],
                author=author,reason=reason,scope="grammar_descriptor_only",
                execution_status="blocked")
    return dict(id=E.digest(record),**record)

def validate(parent,record,session):
    N.require(record["id"]==E.digest({k:v for k,v in record.items() if k!="id"})
              and record["parent_sha256"]==E.digest(parent),"Proposal or parent changed")
    child=record["candidate"]
    expected=proposal(parent,child["grammars"][-1],child["revision"],
                      record["author"],record["reason"])
    N.require(expected==record,"Not an isolated grammar addition")
    # The real model validator is invoked by a read-only describe on both snapshots.
    outputs=[]
    for m,gid in ((parent,session["grammar"]),(child,record["grammar"])):
        s=dict(session,domain=m["domain"],model=m["model"],revision=m["revision"],grammar=gid)
        grammar=next(g for g in m["grammars"] if g["id"]==gid)
        request=dict(schema="nsr.supervisor_request/1",request_id="extension-validation",
                     **{k:s[k] for k in N.BINDINGS},tokens=grammar["describe_prefix"])
        reply=E.dispatch(m,s,request)
        N.require(E.reply_status(reply,request,"describe")=="described","Model rejected")
        outputs.append(dict(model_sha256=E.digest(m),reply=reply))
    result=dict(schema="nsr.extension_validation/1",proposal=record["id"],
                checks=outputs,scope="descriptor_validation_only",execution_status="blocked")
    return dict(id=E.digest(result),**result)

def review(parent,record,validation,session,reviewer,decision,reason):
    N.require(N.text(reviewer) and decision in ("retain","reject","revise")
              and N.text(reason,512),"Explicit review required")
    # Recompute with the unchanged interpreter; do not trust a supplied pass flag.
    N.require(validation==validate(parent,record,session),"Validation receipt mismatch")
    result=dict(schema="nsr.extension_review/1",proposal=record["id"],
                validation=validation["id"],reviewer=reviewer,decision=decision,
                reason=reason,activation="not_performed",execution_status="blocked")
    return dict(id=E.digest(result),**result)

def demo():
    model,session=[N.read(E.HERE/"examples"/(x+".json")) for x in ("model","session")]
    grammar=dict(id="research_v2",query_prefix=["investigate"],describe_prefix=["catalogue"],
                 signal_prefix=["note"],proposal_prefix=["draft"],queryable=["supports","ready"])
    p=proposal(model,grammar,"demo2","synthetic_author","Demonstrate grammar extension without activation.")
    v=validate(model,p,session)
    return dict(schema="nsr.extension_demo/1",parent=model,proposal=p,validation=v,
                review=None,scope="synthetic_reference_only")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.output and a.output.exists(): p.error("Output exists")
    d=json.dumps(demo(),indent=2,allow_nan=False)
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:f.write(d+"\n")
    else:print(d)

if __name__=="__main__":main()
