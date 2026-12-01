"""Project an explicitly reviewed, pinned discovery artifact into scoped facts.

Operator-only input. Review metadata is a decision record, not authentication.
The existing raw verifier is authoritative for artifact integrity. Projection
retains one exact amplitude context; it never infers mode transitions, causal
necessity, reusable physical interfaces, or general logical laws.
"""
import argparse
import hashlib
import json
from pathlib import Path
from modal import discovery_registry as D
from supervisor.neural_bridge import read, require, text


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def project(path,review):
    require(type(review) is dict and set(review)=={"schema","artifact_sha256","candidate","amplitude",
                                                  "table","review_id","reason"}
            and review["schema"]=="nsr.scoped_observation_review/1"
            and text(review["review_id"]) and text(review["reason"],512)
            and text(review["candidate"]),"Invalid review")
    raw=Path(path).read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    require(review["artifact_sha256"]==sha,"Review refers to another artifact")
    report=D.import_artifact(Path(path))
    require(report["artifact_sha256"]==sha,"Verified bytes differ from reviewed bytes")
    artifact=D.decode(raw)
    amp=review["amplitude"]
    require(type(amp) in (int,float) and amp in artifact["amplitudes"],"Unknown amplitude")
    candidates=[c for c in artifact["candidates"] if c["id"]==review["candidate"]]
    require(len(candidates)==1,"Unknown candidate")
    c=candidates[0]
    table=[]
    for a,b in ((0,0),(0,1),(1,0),(1,1)):
        values=[t["y"] for t in c["trials"] if t["arm"]=="live" and t["amplitude"]==amp
                and (t["a"],t["b"])==(a,b)]
        require(len(values)==len(artifact["seeds"]) and len(set(values))==1,"Unstable scoped row")
        table.append(values[0])
    require(type(review["table"]) is list and len(review["table"])==4
            and all(type(x) is int and x in (0,1) for x in review["table"])
            and table==review["table"],"Reviewed table disagrees with verified observations")
    context=dict(report["context"],selected_amplitude=amp,arm="live",candidate=c["id"],
                 weights=c["weights"],artifact_sha256=sha,sources=report["sources"],
                 scope="decoded_development_observation_not_physical_contract")
    facts=[]
    for i,y in enumerate(table):
        facts.append(dict(id="row"+str(i),literal=dict(sign="pos" if y else "neg",
                         predicate="decoded_one",args=[c["id"],str(i//2),str(i%2)]),
                         evidence=[sha],review=review["review_id"],reason=review["reason"]))
    model=dict(schema="nsr.supervisor_model/1",domain="held_carrier_discovery",model="decoded_rows",
               context=json.dumps(context,sort_keys=True,separators=(",",":"),allow_nan=False),
               sorts=[dict(name="candidate",values=[c["id"]]),dict(name="bit",values=["0","1"])],
               predicates=[dict(name="decoded_one",types=["candidate","bit","bit"])],
               facts=facts,rules=[],hypotheses=[],
               grammars=[dict(id="discovery_v1",query_prefix=["ask"],describe_prefix=["describe"],
                              signal_prefix=["signal"],proposal_prefix=["propose"],queryable=["decoded_one"])])
    return dict(model,revision=digest(model))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("artifact","review","output"):p.add_argument(name,type=Path)
    a=p.parse_args()
    try:
        m=project(a.artifact,read(a.review))
        with a.output.open("x",encoding="utf-8") as f:json.dump(m,f,indent=2,allow_nan=False);f.write("\n")
    except (ValueError,KeyError,TypeError,OSError,OverflowError) as e:p.exit(1,str(e)+"\n")


if __name__=="__main__":main()
