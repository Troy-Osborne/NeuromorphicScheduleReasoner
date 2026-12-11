"""Follow up #9 with the existing full carrier panels, then gated growth.

Uses original producers without changing their source pins or engine defaults.
Recorded evidence is independently checked; no automatic threshold installation.
"""
from __future__ import annotations
import argparse
from collections import Counter
from functools import partial
import itertools
import json
import math
from pathlib import Path

from experiments import experiment_batch as B
from experiments import projection_audit as I
from experiments import calibrated_projection_gate_v2 as A
from experiments import synaptic_projection_calibration_v1 as S
from experiments import fork_gate_diagnostic as F

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="nsr.role_gate_followup/1"
SEEDS=(7,11)
ARMS=("single_projection","role_specific")
CONDITION="anchors_projection_input_fan"
SOURCES=tuple(sorted(set(I.SOURCES+("experiments/role_gate_followup.py",
    "experiments/fork_gate_diagnostic.py","test_substrate_fixes.py","experiments/run_environment.py",
    "experiments/experiment_batch.py"))))

def pins():return {p:B.sha(ROOT/p) for p in SOURCES}
def require(ok,why):
    if not ok:raise ValueError(why)

def anchor(a):
    require(a["schema"]=="nsr.calibrated_projection_gate/2" and a["window_ms"]==100,"Anchor identity")
    require(a["source_sha256"] and all(p in pins() and pins()[p]==h for p,h in a["source_sha256"].items()),"Anchor pins")
    dev=a["development"];ev=a["evaluation"]
    key="input_current_projection_ratio"
    for rows,seeds in ((dev,range(12)),(ev,range(100,112))):
        require([(r["seed"],r["carrier_hz"],r["stimulus"]) for r in rows]==list(itertools.product(seeds,A.CARRIERS_HZ,A.PREDECLARED_STIMULI)),"Anchor grid")
        for r in rows:
            require(r["expects_on_band"] is (r["stimulus"] in A.TARGETS) and type(r[key]) in (int,float) and 0<=r[key]<=100,"Anchor class/score")
    lo=max(r[key] for r in dev if not r["expects_on_band"])
    hi=min(r[key] for r in dev if r["expects_on_band"])
    threshold=(lo+hi)/2 if lo<hi else None
    require(a["calibration"]==dict(largest_development_negative=lo,smallest_development_positive=hi,threshold=threshold),"Anchor threshold")
    counts={}
    for r in ev:
        accept=r[key]>threshold if threshold is not None else None
        require(r["accepted"] is accept,"Anchor decision")
        c=counts.setdefault(r["stimulus"],dict(trials=0,accepted=0,correct=0))
        c["trials"]+=1;c["accepted"]+=int(accept is True);c["correct"]+=int(accept is r["expects_on_band"])
    passed=threshold is not None and all(c["correct"]==c["trials"] for c in counts.values())
    require(a["evaluation_counts"]==counts and a["passes_declared_context"] is passed,"Anchor summary")
    return dict(threshold=threshold,passed=passed,development=len(dev),evaluation=len(ev),counts=counts)

def synapse(a):
    require(a["schema"]=="nsr.synaptic_projection_calibration/1" and [w["window_ms"] for w in a["windows"]]==list(S.WINDOWS),"Synapse identity")
    require(a["source_sha256"] and all(p in pins() and pins()[p]==h for p,h in a["source_sha256"].items()),"Synapse pins")
    out=[]
    for w in a["windows"]:
        dev=w["development"];ev=w["evaluation"];width=w["window_ms"]
        for rows,seeds in ((dev,range(8)),(ev,range(100,108))):
            require([(r["seed"],r["carrier_hz"],r["stimulus"]) for r in rows]==list(itertools.product(seeds,A.CARRIERS_HZ,S.STIMULI)),"Synapse grid")
            for r in rows:
                samples=r["downstream_current"];h=r["carrier_hz"]
                require(len(samples)==width and all(type(x) in (int,float) and math.isfinite(x) for x in samples),"Current trace")
                scores=[I.reference(samples,I.f32(I.f32(f)*I.f32(math.tau/1000))) for f in (h,h-3,h+3)]
                require(r["expected_on_band"] is (r["stimulus"]=="target"),"Synapse class")
                require(abs(scores[0]-r["target_projection"])<=I.TOL and abs(scores[0]-max(scores[1:])-r["local_contrast"])<=I.TOL,"Projection replay")
        metrics={}
        for name in ("target_projection","local_contrast"):
            lo=max(r[name] for r in dev if not r["expected_on_band"])
            hi=min(r[name] for r in dev if r["expected_on_band"])
            threshold=(lo+hi)/2
            strata={}
            for k in S.STIMULI:
                rs=[r for r in ev if r["stimulus"]==k]
                strata[k]=dict(trials=len(rs),accepted=sum(r[name]>threshold for r in rs))
            expected=dict(largest_development_negative=lo,smallest_development_positive=hi,
                separated_in_development=lo<hi,candidate_threshold=threshold,evaluation=strata)
            require(w["metrics"][name]==expected,"Synapse summary")
            passed=lo<hi and all(c["accepted"]==(c["trials"] if k=="target" else 0) for k,c in strata.items())
            metrics[name]=dict(threshold=threshold,passed=passed,evaluation=strata,development_separated=lo<hi)
        out.append(dict(window_ms=width,development=len(dev),evaluation=len(ev),metrics=metrics))
    return out

def check_growth(arm,seed,summary,rows,threshold):
    require(summary["seed"]==seed and summary["condition"]==CONDITION and summary["pre_ticks"]==35
        and summary["post_ticks"]==40 and summary["phase_policy"]=="continuous"
        and summary["snr_threshold"]==threshold,"Growth context")
    require(len(rows)==summary["node_tick_rows"] and len(summary["lifecycle"])==75,"Growth counts")
    funnel=(("alive","NOT_ALIVE"),("refractory_ok","REFRACTORY"),("frequency_cap_pass","FORK_FREQUENCY_CAP"),
        ("shape_ok","ONSET_OR_SHAPE"),("snr_pass","SNR"),("sensory_plv_pass","SENSORY_PLV"),
        ("previous_activity_pass","PREVIOUS_ACTIVITY"),("confidence_trend_pass","CONFIDENCE_TREND"),
        ("age_pass","AGE_WARMUP"),("energy_pass","ENERGY"))
    failures=Counter();by_tick={};seen=set();children=set();parent_events=0;offspring=0
    for r in rows:
        require(r["seed"]==seed and r["condition"]==CONDITION and r["snr_threshold"]==threshold,"Trace identity")
        k=(r["developmental_tick"],r["node"])
        require(k not in seen,"Duplicate node tick");seen.add(k)
        require(all(type(r[f]) is bool for f,_ in funnel),"Gate field")
        fail=next((name for f,name in funnel if not r[f]),None)
        require(fail==r["first_failed_gate"] and r["fork_candidate"] is (fail is None),"Gate funnel")
        failures[fail or "ALL_GATES_PASSED"]+=1
        events=r["fork_events"];require(r["offspring_count"]==len(events) and (not events or fail is None),"Offspring source")
        for event in events:
            child=event["child_lineage_id"]
            require(child not in children and event["parent_lineage_id"]==r["lineage_id"] and event["source"]==r["node"],"Lineage identity")
            children.add(child);by_tick.setdefault(k[0],[]).append(B.canonical(event))
        parent_events+=bool(events);offspring+=len(events)
    ticks=[v["developmental_tick"] for v in summary["lifecycle"]]
    require(len(set(ticks))==75 and all(t in ticks for t,_ in seen),"Tick grid")
    for life in summary["lifecycle"]:
        require(sorted(by_tick.get(life["developmental_tick"],[]))==sorted(B.canonical(v) for v in life["forks"]),"Lifecycle events")
    require(dict(failures)==summary["first_failed_gate_counts"] and parent_events==summary["parent_events"]
        and offspring==summary["total_forks_created"],"Growth totals")
    return dict(arm=arm,seed=seed,offspring=offspring,parent_events=parent_events,
        first_failure=dict(failures),node_tick_rows=len(rows),
        gate_pass_node_ticks=summary["total_gate_pass_node_ticks"])

def verify(folder):
    m=B.read(folder/"manifest.json")
    require(m==dict(schema=SCHEMA,scope="development_only",sources=pins(),seeds=list(SEEDS),arms=list(ARMS),
                   physical_status="unknown",execution_authority="none"),"Manifest mismatch")
    a=anchor(B.read(folder/"anchor.json"));s=synapse(B.read(folder/"synapse.json"))
    contrast=s[0]["metrics"]["local_contrast"]
    gate=a["passed"] and contrast["passed"]
    results=[]
    for seed,arm in itertools.product(SEEDS,ARMS):
        p=folder/f"growth-{seed}-{arm}.json"
        if not gate:
            require(not p.exists(),"Growth despite blocked calibration");continue
        obj=B.read(p);require(obj["arm"]==arm and obj["seed"]==seed,"Growth artifact identity")
        require(obj["sha256"]==B.digest(dict(summary=obj["summary"],rows=obj["rows"])),"Growth digest")
        results.append(check_growth(arm,seed,obj["summary"],obj["rows"],a["threshold"] if arm==ARMS[0] else 0.))
    return dict(schema=SCHEMA,scope="development_only",anchor=a,synapse=s,
        calibration_gate_passed=gate,state="matched_growth_replayed" if gate else "calibration_blocked",
        growth=results,threshold_installed=False,physical_status="unknown",execution_authority="none",
        verification="independent projection arithmetic and trace consistency; not independent execution or task-quality evidence")

def run(folder):
    folder.mkdir(parents=True,exist_ok=False)
    B.write(folder/"manifest.json",dict(schema=SCHEMA,scope="development_only",sources=pins(),seeds=list(SEEDS),arms=list(ARMS),physical_status="unknown",execution_authority="none"))
    raw=A.experiment(False);B.write(folder/"anchor.json",raw);a=anchor(raw)
    raw=S.experiment();B.write(folder/"synapse.json",raw);s=synapse(raw)
    contrast=s[0]["metrics"]["local_contrast"]
    if a["passed"] and contrast["passed"]:
        factory=partial(S.RoleCalibratedSubstrate,anchor_threshold=a["threshold"],synaptic_threshold=contrast["threshold"])
        for seed,arm in itertools.product(SEEDS,ARMS):
            options={} if arm==ARMS[0] else dict(substrate_factory=factory)
            threshold=a["threshold"] if arm==ARMS[0] else 0.
            summary,rows=F.run_condition(CONDITION,seed,35,40,.5,1,snr_threshold=threshold,**options)
            check_growth(arm,seed,summary,rows,threshold)
            B.write(folder/f"growth-{seed}-{arm}.json",dict(seed=seed,arm=arm,summary=summary,rows=rows,sha256=B.digest(dict(summary=summary,rows=rows))))
    result=verify(folder)
    B.write(folder/"summary.json",result)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("run","verify"));p.add_argument("folder",type=Path)
    a=p.parse_args();result=run(a.folder) if a.action=="run" else verify(a.folder)
    if a.action=="verify":require(result==B.read(a.folder/"summary.json"),"Summary changed")
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=="__main__":main()
