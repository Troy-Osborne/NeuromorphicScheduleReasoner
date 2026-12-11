"""Issue #9: matched longer-horizon onset/role-gate and action-pool screen.

Reuse the frozen calibration from completed CI 48862862644. Do not refit it,
change historical engine defaults, or bypass gates to manufacture growth.
"""
from __future__ import annotations
import argparse
from collections import Counter
import contextlib
import hashlib
import itertools
import json
import math
from pathlib import Path
import torch
import test_substrate_fixes as T
from experiments import experiment_batch as B
from experiments import fork_gate_diagnostic as F
from experiments import g_action_feasibility as G
from experiments.synaptic_projection_calibration_v1 import RoleCalibratedSubstrate
from experiments.run_environment import environment_fingerprint

ROOT=Path(__file__).resolve().parents[1]
SCHEMA="nsr.onset_action_screen/1"
ANCHOR=6.240781784057617
CONTRAST=0.010621856898069382
SEEDS=(7,11)
MODES=("zgate","cusum")
STIMULI=("stationary","shift")
PRE=35
POST=110
FROZEN={
    "symplectic_rf.py":"11777875a9e01c9093733e474e156162ca971a9c",
    "test_substrate_fixes.py":"e39b5e3427da4026b84f0b1e44fd1f9d207e6034",
    "experiments/calibrated_projection_gate_v2.py":"f51d664fbd61b17e07791f41ff4f94b253ee6572",
    "experiments/fork_gate_diagnostic.py":"81c61936f379c7a389199caa2fb399807ebc1c70",
    "experiments/g_action_feasibility.py":"f44e09914deb06987ff37d3f1048a25f6323e031",
    "experiments/projection_audit.py":"77347b2330a17293c0660479d9396eb565f1c66a",
    "experiments/rapid_substrate_checks.py":"8f0825616d89ce7a2b1d1d9826e89a08ecd9d5a3",
    "experiments/role_gate_followup.py":"f310e374a021d5d109bd8f72631d484ee0f4caac",
    "experiments/synaptic_projection_calibration_v1.py":"a674e88528fee1fb470982f581f11810b76c9a83",
    "experiments/trial_state.py":"e83cb67ace28acffa1a12fc088bffce3f4a2db69",
}
def require(ok,msg):
    if not ok:raise ValueError(msg)

def pins():
    for p,d in FROZEN.items():
        # Git blob identity, newline-normalised for standard Windows checkout.
        raw=(ROOT/p).read_bytes().replace(b"\r\n",b"\n")
        require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==d,
                "Frozen calibration/engine source mismatch: "+p)
    return {p:B.sha(ROOT/p) for p in (*FROZEN,"experiments/onset_action_screen.py","experiments/run_environment.py","experiments/experiment_batch.py")}

def config():
    return dict(schema=SCHEMA,scope="registered_development_only",source_sha256=pins(),
        calibration_run="48862862644",anchor_threshold=ANCHOR,synaptic_contrast_threshold=CONTRAST,
        seeds=list(SEEDS),modes=list(MODES),stimuli=list(STIMULI),pre_ticks=PRE,post_ticks=POST,
        physical_status="unknown",execution_authority="none")

def trace_summary(rows):
    """Independent aggregation of actual recorded conjuncts, not a simulated rerun."""
    groups={}
    seen=set();child_ids=set()
    for r in rows:
        tick,node=r["developmental_tick"],r["node"]
        require(type(tick) is int and 1<=tick<=PRE+POST and type(node) is int and node>=0,"Node tick domain")
        require((tick,node) not in seen,"Duplicate node tick");seen.add((tick,node))
        flags=tuple(r[k] for k,_ in F.GATE_FUNNEL)
        require(all(type(x) is bool for x in flags),"Nonboolean gate")
        fail=next((name for (_,name),v in zip(F.GATE_FUNNEL,flags) if not v),None)
        require(r["first_failed_gate"]==fail and r["fork_candidate"] is (fail is None),"Gate funnel")
        require(type(r["anchor"]) is bool and math.isfinite(r["local_error"]) and math.isfinite(r["snr"]) and math.isfinite(r["onset_z"]),"Trace numbers")
        require(r["snr_threshold"]==0 and r["snr_pass"] is (r["snr"]>0),"Role margin threshold")
        key=("pre" if tick<=PRE else "post")+("_anchor" if r["anchor"] else "_internal")
        c=groups.setdefault(key,dict(rows=0,onset=0,snr=0,joint=0,plv=0,onset_snr_plv=0,
            candidates=0,offspring=0,first_failures={}))
        shape,snr,plv=r["shape_ok"],r["snr_pass"],r["sensory_plv_pass"]
        c["rows"]+=1;c["onset"]+=int(shape);c["snr"]+=int(snr);c["joint"]+=int(shape and snr)
        c["plv"]+=int(plv);c["onset_snr_plv"]+=int(shape and snr and plv)
        c["candidates"]+=int(fail is None)
        events=r["fork_events"]
        require(r["offspring_count"]==len(events) and (not events or fail is None),"Fork without candidate")
        for event in events:
            child=event["child_lineage_id"]
            require(child not in child_ids and event["source"]==node and event["parent_lineage_id"]==r["lineage_id"],"Lineage")
            child_ids.add(child)
        c["offspring"]+=len(events)
        k=fail or "ALL_GATES_PASSED";c["first_failures"][k]=c["first_failures"].get(k,0)+1
    require({tick for tick,_ in seen}==set(range(1,PRE+POST+1)),"Incomplete tick history")
    return groups

def action_summary(inventory,readout):
    names=("N","E","S","W")
    counts=inventory["pool_node_counts"]
    require(set(counts)==set(names) and all(type(v) is int and v>=0 for v in counts.values()),"Pool inventory")
    reached=all(counts.values())
    require(inventory["all_four_pools_reached"] is reached,"Pool reachability")
    probes=readout["probes"]
    require([(p["target_action"],p["target_hz"],p["phase_offset_rad"]) for p in probes]==
        [(item["action"],item["carrier_hz"],phase) for item in G.POOL_ACTIONS for phase in G.PROBE_PHASES_RAD],"Probe grid")
    correct=0;ties=0;no_action=0
    for p in probes:
        scores=p["pool_rms"]
        require(set(scores)==set(names) and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in scores.values()),"Probe scores")
        require(all(counts[k] or scores[k]==0 for k in names),"Empty pool score")
        best=max(scores.values())
        if best<1e-3:pred="no_action";tie=False
        else:
            ts=[k for k in names if abs(scores[k]-best)<=1e-9]
            pred=ts[0];tie=len(ts)>1
        ok=pred==p["target_action"]
        require(pred==p["predicted_action"] and p["correct"] is ok and p["tie"] is tie and p["no_action"] is (pred=="no_action"),"Probe decode")
        correct+=int(ok);ties+=int(tie);no_action+=int(pred=="no_action")
    require(readout["correct_probes"]==correct and readout["probe_count"]==8 and readout["balanced_accuracy"]==correct/8,"Probe summary")
    require(readout["tie_count"]==ties and readout["no_action_count"]==no_action,"Probe outcomes")
    return dict(pools=counts,all_four_pools=reached,correct=correct,probes=8,ties=ties,no_action=no_action,
        passes_declared_readout=reached and correct==8 and ties==0)

def produce(seed,mode,stimulus):
    torch.manual_seed(seed);torch.set_num_threads(1)
    cfg=dict(T.CFG,onset_mode=mode,input_routing="anchors",snr_mode="projection_input",
        growth_snr_threshold=0.,fork_offsets_hz=(3.,6.,9.),max_forks_per_tick=4,onset_inherit_baseline=False)
    s=RoleCalibratedSubstrate(cfg,anchor_threshold=ANCHOR,synaptic_threshold=CONTRAST)
    with contextlib.redirect_stdout(None):s.instantiate_macro_clones(3,8)
    F.instrument_fork_gate(s)
    phase=0.;rows=[];forks=0;passes=0
    for tick in range(PRE+POST):
        frequency=54. if stimulus=="shift" and tick>=PRE else 45.
        for _ in range(s.steps_per_dev_tick):
            s.step_oscillators(.85*math.sin(phase))
            phase=(phase+math.tau*frequency*s.dt)%math.tau
        error=s._err_accum/max(1,s._err_count)
        anchors=s.sensory_mask.detach().clone()
        with contextlib.redirect_stdout(None):
            _,gp,nf=s.step_metabolism_and_rewrites(error,reward_rebate=.5)
        s._err_accum.zero_();s._err_count=0;forks+=int(nf);passes+=int(gp)
        for row in s.fork_gate_rows:
            idx=row["node"]
            rows.append(dict(row,anchor=bool(anchors[idx]),local_error=float(error[idx])))
    inventory=G._carrier_inventory(s,1.49)
    readout=G._run_probes(s,probe_ms=100,probe_window_ms=50,drive_amplitude=.85,
        pool_half_width_hz=1.49,no_action_floor=1e-3,probe_protocol="v1")
    result=dict(seed=seed,mode=mode,stimulus=stimulus,rows=rows,inventory=inventory,readout=readout,
        engine_forks=forks,engine_gate_pass_node_ticks=passes)
    return result

def review(record,seed,mode,stimulus):
    require((record["seed"],record["mode"],record["stimulus"])==(seed,mode,stimulus),"Experiment identity")
    rows=record["rows"];require(all(r["onset_mode"]==mode for r in rows),"Detector identity")
    groups=trace_summary(rows);forks=sum(c["offspring"] for c in groups.values())
    require(forks==record["engine_forks"],"Engine fork total")
    # gate_pass is a pre-candidate engine count over all slots, not a task count.
    require(record["engine_gate_pass_node_ticks"]>=sum(bool(r["gate_pass"]) for r in rows),"Gate count")
    return dict(seed=seed,mode=mode,stimulus=stimulus,groups=groups,offspring=forks,
        gate_pass_node_ticks=record["engine_gate_pass_node_ticks"],
        action=action_summary(record["inventory"],record["readout"]))

def verify(folder):
    m=B.read(folder/"manifest.json")
    require(m["config"]==config(),"Manifest/source mismatch")
    results=[]
    for seed,mode,stimulus in itertools.product(SEEDS,MODES,STIMULI):
        p=folder/f"{seed}-{mode}-{stimulus}.json";obj=B.read(p)
        require(obj["sha256"]==B.digest(obj["record"]),"Receipt digest")
        results.append(review(obj["record"],seed,mode,stimulus))
    # Strict, declared first screen: no stationary forks, and both shifted
    # seeds reach all pools with correct unconditioned readout. Not maze proof.
    passes={mode:all(r["offspring"]==0 if r["stimulus"]=="stationary" else r["action"]["passes_declared_readout"]
                     for r in results if r["mode"]==mode) for mode in MODES}
    return dict(schema=SCHEMA,scope="registered_development_only",cases=results,
        detector_readout_screen=passes,maze_ready=any(passes.values()),threshold_installed=False,
        physical_status="unknown",execution_authority="none",
        verification="recorded gate/lineage consistency and independent readout decode, not independent engine execution")

def run(folder):
    folder.mkdir(parents=True,exist_ok=False)
    B.write(folder/"manifest.json",dict(config=config(),environment=environment_fingerprint()))
    for seed,mode,stimulus in itertools.product(SEEDS,MODES,STIMULI):
        r=produce(seed,mode,stimulus);summary=review(r,seed,mode,stimulus)
        B.write(folder/f"{seed}-{mode}-{stimulus}.json",dict(record=r,sha256=B.digest(r)))
        print(json.dumps(summary,allow_nan=False),flush=True)
    result=verify(folder);B.write(folder/"summary.json",result);return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("run","verify"));p.add_argument("folder",type=Path)
    a=p.parse_args();result=run(a.folder) if a.action=="run" else verify(a.folder)
    if a.action=="verify":require(result==B.read(a.folder/"summary.json"),"Summary changed")
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=="__main__":main()
