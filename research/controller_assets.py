"""Reusable, content-addressed scalar controller development assets.

Imports only public synthetic data; no automatic actuation or authority.
"""
import argparse
import json
from pathlib import Path
from research import adapter_contract as A

CAMPAIGN = "nsr-scalar-controller-v1"
SCENARIOS = ((-12,0),(8,2),(15,-3),(-5,4),(-16,3),(11,-4),(4,5),(-9,-2))
SCHEMA = "nsr.skill_asset/1"


def action(policy, x, v):
    p,d = policy
    numerator = -p*x-d*v
    u = (abs(numerator)//4) * (-1 if numerator < 0 else 1)
    return max(-6,min(6,u))


def evaluate(id):
    A.require(A.integer(id,0,63),"invalid policy ID")
    scores=[]
    for x,v in SCENARIOS:
        loss=0
        for _ in range(40):
            u=action(divmod(id,8),x,v)
            v=max(-16,min(16,v+u))
            x+=v
            loss+=4*abs(x)+abs(v)+abs(u)
        scores.append(loss)
    return scores


def build_asset(export):
    A.fields(export,"campaign scope results")
    A.require(export["campaign"]==CAMPAIGN and export["scope"]=="synthetic scalar control only","wrong campaign")
    A.require(type(export["results"]) is list and len(export["results"])==64,"complete panel required")
    rows={}
    for record in export["results"]:
        A.fields(record,"id scores")
        i=record["id"]
        A.require(A.integer(i,0,63) and i not in rows,"invalid or duplicate policy")
        scores=record["scores"]
        A.require(type(scores) is list and len(scores)==8 and all(type(s) is int for s in scores)
                  and scores==evaluate(i),"independent replay failed")
        rows[i]=scores
    # Select only on first four scenarios. Last four evaluate frozen selection.
    i=min(rows,key=lambda k:(sum(rows[k][:4]),k))
    scores=rows[i]
    baseline=rows[0]
    return dict(schema=SCHEMA,kind="fixed_point_pd",scope="synthetic_scalar_only",
                policy=list(divmod(i,8)),selection="minimum train loss then ID",
                evidence_sha256=A.content_id([dict(id=k,scores=rows[k]) for k in sorted(rows)]),
                training_scores=scores[:4],evaluation_scores=scores[4:],
                baseline_evaluation_scores=baseline[4:],physical_status="unknown",
                execution_authority="none",source_campaign=CAMPAIGN,
                interface=dict(inputs=["position_error","velocity"],output="bounded_action",
                               encoding="int",unit="synthetic_tick",action_bounds=[-6,6]))


def store(folder, asset):
    folder.mkdir(parents=True,exist_ok=True)
    digest=A.content_id(asset)
    path=folder/(digest+".json")
    raw=A.canonical(asset)
    try:
        with path.open("xb") as f:
            f.write(raw)
    except FileExistsError:
        A.require(path.read_bytes()==raw,"asset content differs")
    return path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("export",type=Path)
    p.add_argument("library",type=Path)
    a=p.parse_args()
    asset=build_asset(A.read(a.export))
    print(json.dumps(dict(path=str(store(a.library,asset)),asset=asset),indent=2))


if __name__=="__main__":
    main()
