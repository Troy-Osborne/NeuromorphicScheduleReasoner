"""Close a bounded native evidence loop using the existing ledger, Prolog and batch runner.

No new scientific evaluator, no automatic promotion and no edits to historical
source-pinned experiments. One operator-approved frozen development round.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3
import subprocess
import sys

from experiments import experiment_batch as B
from supervisor import evidence_ledger as E

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "nsr.native_followthrough/1"
SEED_START = 600000
MAX_JOBS = 4
SEEDS_PER_JOB = 2
PROLOG = ROOT / "supervisor/evidence_obligations.pl"
REVIEWED = ROOT / "experiments/plans/discovery_dev_v3.json"


def snapshot(database):
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        return E.snapshot(db)


def obligation_order(s):
    result = subprocess.run(["swipl","-q","-s",str(PROLOG),"-g","evidence_obligations:cli","-t","halt"],
        input=E.canonical(s), text=True, capture_output=True, check=True, timeout=20)
    report=json.loads(result.stdout)
    if (report["schema"]!="nsr.evidence_obligations/1" or report["execution_authority"]!="none"
        or report["physical_status"]!="unknown"):
        raise ValueError("Unexpected obligation authority")
    return report["obligations"]


def pins():
    return {str(p.relative_to(ROOT)):B.sha(p) for p in
            (Path(__file__).resolve(),PROLOG,Path(E.__file__).resolve(),REVIEWED)}


def build(s,limit):
    if type(limit) is not int or not 1<=limit<=MAX_JOBS:
        raise ValueError("Choose 1–4 jobs")
    if s["schema"]!=E.SCHEMA or s["review_status"]!="unreviewed" or s["physical_status"]!="unknown":
        raise ValueError("Expected an unreviewed discovery snapshot")
    cells={(c["artifact_sha256"],c["cell_id"]):c for c in s["cells"]}
    if len(cells)!=len(s["cells"]): raise ValueError("Duplicate evidence cell")
    used={seed for c in cells.values() for seed in c["scope"]["context"]["seeds"]}
    # Reuse existing Prolog priorities; one full matched grid satisfies several
    # row-level obligations. Keep artifact-specific sources separate.
    groups=defaultdict(list)
    for o in obligation_order(s):
        k=(o["artifact_sha256"],o["cell_id"])
        c=cells[k]; scope=c["scope"]
        if o["execution_authority"]!="none" or scope["context"]["artifact_version"]!=3:
            continue
        candidate=scope["candidate"]; amp=scope["amplitude"]
        if (candidate not in tuple("c%02d"%i for i in range(7)) or
            type(amp) not in (int,float) or not math.isfinite(amp) or not 0<amp<=10):
            raise ValueError("Unsupported discovery factors")
        groups[(candidate,float(amp))].append(dict(artifact_sha256=k[0],cell_id=k[1],
            status=c["status"],arm=scope["arm"],input=scope["input"],kind=o["kind"]))
    selected=[]; plan_groups=[]; seed=SEED_START
    for (candidate,amp), obligations in list(groups.items())[:limit]:
        seeds=[]
        while len(seeds)<SEEDS_PER_JOB:
            if seed>1000000: raise ValueError("Development seed namespace exhausted")
            if seed not in used: seeds.append(seed);used.add(seed)
            seed+=1
        name=f"follow-{len(selected)+1:02d}"
        selected.append(dict(group=name,candidate=candidate,amplitude=amp,seeds=seeds,obligations=obligations))
        plan_groups.append(dict(id=name,protocol="discovery",
            params=dict(seeds=seeds,amplitudes=[amp],candidates=[candidate]),matrix={},
            timeout_seconds=180,claim="Exploratory repeat of scoped recorded discovery observations; no holdout or promotion"))
    if not selected: raise ValueError("No supported discovery obligations")
    plan=dict(schema="nsr.batch/1",name="native_followthrough_v1",
        purpose="Prolog-prioritized development replication using fresh-to-ledger seeds; matched live and cut trials",
        required_sources=B.read(REVIEWED)["required_sources"],max_jobs=limit,groups=plan_groups)
    jobs=B.compile_plan(plan)
    return dict(schema=SCHEMA,scope="exploratory_simulation",physical_status="unknown",
        execution_authority="operator_approved_batch_only",snapshot_sha256=E.digest(s),
        source_sha256=pins(),limit=limit,selected=selected,plan=plan,jobs=jobs)


def prepare(database,folder,limit):
    s=snapshot(database); p=build(s,limit)
    folder.mkdir(parents=True,exist_ok=False)
    B.write(folder/"source-snapshot.json",s)
    B.write(folder/"proposal.json",p)
    B.write(folder/"plan.json",p["plan"])
    return p


def load(folder):
    s=B.read(folder/"source-snapshot.json"); p=B.read(folder/"proposal.json")
    if p!=build(s,p["limit"]) or B.read(folder/"plan.json")!=p["plan"]:
        raise ValueError("Frozen proposal or source drift")
    return s,p


def compare(original,new_cells):
    indexed={(c["scope"]["arm"],tuple(c["scope"]["input"])):c for c in new_cells}
    results=[]
    for o in original:
        c=indexed[(o["arm"],tuple(o["input"]))]
        old=o["status"]; new=c["status"]
        if old=="mixed": outcome="mixed_recurs" if new=="mixed" else "mixed_not_reproduced"
        else: outcome="agrees" if old==new else "counterexample"
        results.append(dict(**o,new_cell_id=c["cell_id"],new_status=new,outcome=outcome,
                            new_counts=c["counts"]))
    return results


def collect(database,folder):
    source,p=load(folder); batch=folder/"batch"
    # Refuse accidentally pointing at another ledger, and preserve original facts.
    current=snapshot(database)
    current_cells={(c["artifact_sha256"],c["cell_id"]):c for c in current["cells"]}
    if any(current_cells.get((c["artifact_sha256"],c["cell_id"]))!=c for c in source["cells"]):
        raise ValueError("Source evidence missing or changed in destination ledger")
    m=B.read(batch/"manifest.json")
    if (m["plan"]!=p["plan"] or m["jobs"]!=p["jobs"] or m["sources"]!=B.sources()
        or any(m["sources"].get(k)!=v for k,v in p["plan"]["required_sources"].items())):
        raise ValueError("Batch manifest mismatch")
    # Check all jobs before making any ledger changes.
    receipts=[]
    with B.lock(batch):
        for j,selected in zip(p["jobs"],p["selected"]):
            if not B.completed(batch,j,m):
                raise ValueError("Incomplete batch: run/resume before collecting")
            complete=[]
            for attempt in sorted((batch/j["id"]).glob("attempt-*")):
                rp=attempt/"receipt.json"
                if rp.exists() and B.read(rp)["status"]=="complete": complete.append(attempt/"result.json")
            if len(complete)!=1: raise ValueError("Ambiguous completed attempt")
            result=complete[0]
            report=E.D.import_artifact(result,include_trials=True)
            cells=E.project(report)
            receipts.append((result,dict(job=j["id"],artifact_sha256=report["artifact_sha256"],
                trials=len(report["trials"]),comparisons=compare(selected["obligations"],cells))))
        # Existing ledger handles exact-content idempotence and transactional insertion.
        with closing(E.connect(database)) as db:
            for path,record in receipts:
                ingested=E.ingest(db,path)
                if ingested["artifact_sha256"]!=record["artifact_sha256"]:
                    raise ValueError("Result changed during import")
    report=dict(schema=SCHEMA,scope="exploratory_simulation",physical_status="unknown",
        review_status="unreviewed",execution_authority="none",proposal_sha256=E.digest(p),
        jobs=[record for _,record in receipts])
    output=folder/"followthrough.json"
    if output.exists():
        if B.read(output)!=report: raise ValueError("Conflicting follow-through receipt")
    else: B.write(output,report)
    return report


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",choices=("prepare","run","collect"))
    ap.add_argument("database",type=Path); ap.add_argument("folder",type=Path)
    ap.add_argument("--jobs",type=int,default=1)
    a=ap.parse_args(); folder=a.folder.resolve()
    if a.action=="prepare":
        result=prepare(a.database,folder,a.jobs)
    elif a.action=="run":
        load(folder)
        subprocess.run([sys.executable,"-m","experiments.experiment_batch","run",
                        str(folder/"plan.json"),str(folder/"batch")],cwd=ROOT,check=True)
        result=collect(a.database,folder)
    else: result=collect(a.database,folder)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__": main()
