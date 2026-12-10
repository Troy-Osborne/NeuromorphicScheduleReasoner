"""Bounded teacher-guided RF specialist fitting, with frozen validation.

Fit two incoming weights of a three-node RF simulator to a pretrained
signed-rate teacher's four endpoint classes. No gradient transfer or
automatic admission to a symbolic/physical capability registry.
"""
from __future__ import annotations
import argparse
import itertools
import json
from pathlib import Path
import platform
import shutil
import sys

from compiler.overnight_compile import atomic
from experiments import experiment_batch as B
from experiments import functional_discovery_evidence as E
from research import pretrained_network as P, adapter_contract as A, controller_assets as S

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="nsr.rf_teacher_transfer/1"
# Frozen small weight search, not a claim of complete RF expressiveness.
WEIGHTS=tuple(dict.fromkeys(tuple(w) for w in E.CANDIDATES.values()))+((-1.,1.),(2.,-2.),(-2.,2.),(1.5,1.5))
TRAIN=((1920,.6),)
CHECK=((1921,.6),(1922,1.0))
RECONSTRUCT=((1923,.6),(1924,1.0))
INPUTS=tuple(E.INPUTS)
SOURCES=("research/rf_teacher_transfer.py","research/pretrained_network.py",
    "research/adapter_contract.py","research/controller_assets.py",
    "experiments/functional_discovery_v0.py","experiments/functional_discovery_evidence.py",
    "research/shadow_state.py","symplectic_rf.py","compiler/overnight_compile.py","experiments/experiment_batch.py")

def pins():
    return {p:B.sha(ROOT/p) for p in SOURCES}

def environment():
    import torch,numpy
    return dict(python=platform.python_version(),torch=str(torch.__version__),
                numpy=numpy.__version__,platform=platform.platform(),threads=1)

def config(skill,profile):
    if profile not in ("smoke","full"):raise ValueError("Unknown profile")
    teacher=P.probe(skill["network"])
    return dict(schema=SCHEMA,scope="exploratory_rf_simulation_teacher_endpoints",
        teacher_skill_sha256=A.content_id(skill),teacher=teacher,
        weights=[list(w) for w in (WEIGHTS[:2]+(WEIGHTS[6],) if profile=="smoke" else WEIGHTS)],
        training=[list(x) for x in TRAIN],confirmation=[list(x) for x in (CHECK[:1] if profile=="smoke" else CHECK)],
        profile=profile,source_sha256=pins(),environment=environment(),
        physical_status="unknown",execution_authority="none")

def measure_panel(weights,contexts,arms):
    import torch
    from experiments.functional_discovery_v0 import build_snapshot,execute
    torch.set_num_threads(1)
    rows=[];replay=[]
    for seed,amp in contexts:
        snapshot=build_snapshot(tuple(weights),seed)
        for arm,(a,b) in itertools.product(arms,INPUTS):
            rows.append(execute(snapshot,seed,arm,a,b,amp))
        # One replay per arm, chosen in advance, not extra evidence.
        for arm in reversed(arms):
            replay.append(execute(snapshot,seed,arm,1,1,amp))
    return dict(trials=rows,replay=replay)

def verify_panel(panel,weights,contexts,arms):
    A.fields(panel,"trials replay")
    expected=[(seed,amp,arm,a,b) for seed,amp in contexts for arm in arms for a,b in INPUTS]
    rows=panel["trials"]
    A.require([E.trial_key(r) for r in rows]==expected,"Trial grid differs")
    for row in rows:E.check_trial(row)
    E.check_matched_receipts(rows,weights)
    replay=[next(r for r in rows if E.trial_key(r)==(seed,amp,arm,1,1))
            for seed,amp in contexts for arm in reversed(arms)]
    A.require(B.digest(replay)==B.digest(panel["replay"]),"Replay differs")
    return rows

def expected(table,arm,a,b):
    if arm in ("remove_a","disconnect"):a=0
    if arm in ("remove_b","disconnect"):b=0
    return table[2*a+b]

def report(rows,table):
    totals={}
    for arm in sorted({r["arm"] for r in rows}):
        selected=[r for r in rows if r["arm"]==arm]
        margins=[r["spike_counts"][2]-7.5 if expected(table,arm,r["a"],r["b"]) else 7.5-r["spike_counts"][2] for r in selected]
        totals[arm]=dict(correct=sum(r["y"]==expected(table,arm,r["a"],r["b"]) for r in selected),
            trials=len(selected),minimum_margin_spikes=min(margins))
    return totals

def training_receipt(cfg,index,panel):
    w=cfg["weights"][index];rows=verify_panel(panel,w,cfg["training"],["live"])
    return dict(index=index,weights=w,panel=panel,
        scores=report(rows,cfg["teacher"]["registry_entry"]["table"]),
        manifest_sha256=B.digest(cfg))

def select(records):
    return min(records,key=lambda r:(-r["scores"]["live"]["correct"],
        -r["scores"]["live"]["minimum_margin_spikes"],sum(abs(w) for w in r["weights"]),r["index"]))

def confirmation_receipt(cfg,chosen,panel):
    table=cfg["teacher"]["registry_entry"]["table"]
    rows=verify_panel(panel,chosen["weights"],cfg["confirmation"],list(E.ARMS))
    totals=report(rows,table)
    # A constant teacher is not evidence for a nontrivial functional specialist.
    # A disagreement between ANN and rate teacher must remain visible.
    agrees=all(r["ann"]==r["snn"] for r in cfg["teacher"]["rows"])
    all_correct=all(x["correct"]==x["trials"] for x in totals.values())
    train_perfect=chosen["scores"]["live"]["correct"]==chosen["scores"]["live"]["trials"]
    accepted=(cfg["profile"]=="full" and len(set(table))==2 and agrees and train_perfect and all_correct)
    return dict(manifest_sha256=B.digest(cfg),selected_index=chosen["index"],weights=chosen["weights"],
        panel=panel,scores=totals,ann_spike_endpoint_agreement=agrees,nonconstant_teacher=len(set(table))==2,
        training_perfect=train_perfect,all_confirmation_and_cut_rows_correct=all_correct,
        scoped_recipe_eligible=accepted,
        physical_status="unknown",execution_authority="none")

def restore(folder,cfg):
    records=[]
    for i in range(len(cfg["weights"])):
        p=folder/f"fit-{i:02}.json"
        if not p.exists():break
        r=B.read(p)
        A.require(B.digest(r)==B.digest(training_receipt(cfg,i,r["panel"])),"Training receipt changed")
        records.append(r)
    A.require(len(list(folder.glob("fit-*.json")))==len(records),"Noncontiguous fit receipts")
    return records

def status(folder,cfg,records,confirmation,state):
    result=dict(schema=SCHEMA,scope=cfg["scope"],state=state,completed=len(records),planned=len(cfg["weights"]),
        teacher_table=cfg["teacher"]["registry_entry"]["table"],selected_weights=None,confirmation=None,
        physical_status="unknown",execution_authority="none")
    if confirmation is not None:
        result.update(selected_weights=confirmation["weights"],
            confirmation={k:v for k,v in confirmation.items() if k!="panel"})
    atomic(folder/"status.json",result)
    return result

def run(skill_path,folder,profile):
    skill=P.read_skill(skill_path);cfg=config(skill,profile)
    folder.mkdir(parents=True,exist_ok=True)
    with B.lock(folder):
        mp=folder/"manifest.json"
        if mp.exists():A.require(B.digest(B.read(mp))==B.digest(cfg),"Manifest/source/environment drift")
        else:
            A.require(all(p.name=="batch.lock" for p in folder.iterdir()),"Uninitialized output folder")
            atomic(mp,cfg)
        records=restore(folder,cfg)
        for i,w in enumerate(cfg["weights"][len(records):],len(records)):
            if (folder/"STOP").exists():return status(folder,cfg,records,None,"operator_stop")
            if shutil.disk_usage(folder).free<128*1024**2:return status(folder,cfg,records,None,"low_disk")
            receipt=training_receipt(cfg,i,measure_panel(w,cfg["training"],["live"]))
            A.require(pins()==cfg["source_sha256"],"Source changed")
            atomic(folder/f"fit-{i:02}.json",receipt);records.append(receipt)
            print(f"Fit {len(records)}/{len(cfg['weights'])}: {receipt['scores']['live']['correct']}/4",flush=True)
            status(folder,cfg,records,None,"checkpoint")
        chosen=select(records);path=folder/"confirmation.json"
        if path.exists():
            c=B.read(path)
            A.require(B.digest(c)==B.digest(confirmation_receipt(cfg,chosen,c["panel"])),"Confirmation receipt changed")
        else:
            if (folder/"STOP").exists():return status(folder,cfg,records,None,"operator_stop")
            c=confirmation_receipt(cfg,chosen,measure_panel(chosen["weights"],cfg["confirmation"],list(E.ARMS)))
            A.require(pins()==cfg["source_sha256"],"Source changed")
            atomic(path,c)
        return status(folder,cfg,records,c,"complete")

def verify_run(skill_path,folder):
    skill=P.read_skill(skill_path);cfg=B.read(folder/"manifest.json")
    A.require(B.digest(cfg)==B.digest(config(skill,cfg["profile"])),"Run identity mismatch")
    records=restore(folder,cfg)
    A.require(len(records)==len(cfg["weights"]),"Incomplete fit")
    c=B.read(folder/"confirmation.json")
    A.require(B.digest(c)==B.digest(confirmation_receipt(cfg,select(records),c["panel"])),"Confirmation changed")
    return cfg,records,c

def retain(skill_path,folder,library):
    with B.lock(folder):
        cfg,records,c=verify_run(skill_path,folder)
        A.require(c["scoped_recipe_eligible"],"No eligible full-profile transfer; retain counterexamples instead")
        asset=dict(schema="nsr.skill_asset/1",kind="rf_three_node_endpoint_recipe",
            scope=cfg["scope"],teacher_skill_sha256=cfg["teacher_skill_sha256"],
            table=cfg["teacher"]["registry_entry"]["table"],weights=c["weights"],
            training_contexts=cfg["training"],confirmation_contexts=cfg["confirmation"],
            manifest_sha256=B.digest(cfg),confirmation_sha256=B.digest(c),
            source_sha256=cfg["source_sha256"],environment=cfg["environment"],
            interface=dict(inputs=["a","b"],encoding="held_binary_carrier",frequency_hz=45,
                settle_ticks=E.SETTLE,measure_ticks=E.MEASURE,threshold=E.THRESHOLD),
            physical_status="unknown",execution_authority="none",review_status="unreviewed")
        return S.store(library,asset)

def reconstruct(skill_path,folder,output):
    # Build a fresh instance from the retained weight recipe, on predeclared new
    # seeds. Requires original evidence; does not accept arbitrary asset JSON.
    if output.exists():raise FileExistsError(output)
    with B.lock(folder):
        cfg,records,c=verify_run(skill_path,folder)
        A.require(c["scoped_recipe_eligible"],"Full-profile transfer did not qualify")
        panel=measure_panel(c["weights"],RECONSTRUCT,list(E.ARMS))
        rows=verify_panel(panel,c["weights"],RECONSTRUCT,list(E.ARMS))
        result=dict(schema="nsr.rf_teacher_reconstruction/1",scope=cfg["scope"],
            manifest_sha256=B.digest(cfg),confirmation_sha256=B.digest(c),weights=c["weights"],
            contexts=[list(x) for x in RECONSTRUCT],panel=panel,
            scores=report(rows,cfg["teacher"]["registry_entry"]["table"]),
            physical_status="unknown",execution_authority="none")
        B.write(output,result)
        return {k:v for k,v in result.items() if k!="panel"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True)
    for name in ("run","verify","retain","reconstruct"):
        q=s.add_parser(name);q.add_argument("skill",type=Path);q.add_argument("folder",type=Path)
        if name=="run":q.add_argument("--profile",choices=["smoke","full"],default="full")
        if name=="retain":q.add_argument("library",type=Path)
        if name=="reconstruct":q.add_argument("output",type=Path)
    a=p.parse_args()
    if a.action=="run":result=run(a.skill,a.folder,a.profile)
    elif a.action=="retain":result=dict(path=str(retain(a.skill,a.folder,a.library)))
    elif a.action=="reconstruct":result=reconstruct(a.skill,a.folder,a.output)
    else:
        with B.lock(a.folder):
            cfg,records,c=verify_run(a.skill,a.folder)
            result=dict(verified=len(records),confirmation={k:v for k,v in c.items() if k!="panel"},
                note="Raw counts, matched receipts and recorded replay checked; no independent simulation rerun.")
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
