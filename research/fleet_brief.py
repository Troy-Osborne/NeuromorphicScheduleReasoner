"""Read-only, LLM-independent fleet catch-up report with optional bounded replay."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import time

SCHEMA="nsr.fleet_brief/1"
STATES={"working","idle","paused","disk_space_low","stopped"}
GOALS={"off","balanced","size-6","size-16","size-32"}
SHA=re.compile(r"[0-9a-f]{64}\\Z")


def summarize(view,now):
    if view.get("schema")!="nsr.vps_fleet/1" or view.get("scope")!="synthetic_development_only":
        raise ValueError("Unrecognized fleet snapshot")
    stamp=view["updated_at"]
    if type(stamp) not in (int,float) or not math.isfinite(stamp) or not math.isfinite(now):
        raise ValueError("Invalid checkpoint clock")
    age=now-stamp
    fresh=0<=age<=15
    state=view["state"];goal=view["practice_goal"]
    if state not in STATES or goal not in GOALS: raise ValueError("Invalid fleet state or goal")
    counts=view["counts"]
    if any(type(counts.get(k)) is not int or counts[k]<0 for k in ("queued","running","verified","failed")):
        raise ValueError("Invalid queue counts")
    recent=view["recent_jobs"]
    if type(recent) is not list or len(recent)>16: raise ValueError("Invalid recent inventory")
    records=[];seen=set()
    for row in recent:
        if row["state"]!="verified": continue
        i=row["id"];terminal=row["terminal"];digest=row["result_sha256"]
        if (type(i) is not int or i<=0 or i in seen or terminal not in ("entailed","contradicted","unknown")
            or not isinstance(digest,str) or not SHA.fullmatch(digest)):
            raise ValueError("Invalid verified record")
        seen.add(i)
        records.append(dict(job=i,size=row["size"],seed=row["seed"],terminal=terminal,result_sha256=digest))
    if not fresh: action="check_service_and_clock"
    elif state=="stopped": action="inspect_stopped_coordinator"
    elif state=="disk_space_low": action="inspect_disk_before_resuming"
    elif state=="paused": action="review_pause"
    elif counts["running"] or counts["queued"]: action="observe_pending_work"
    elif goal=="off": action="idle_manual_only"
    else: action="inspect_practice_admission_or_exhaustion"
    return dict(schema=SCHEMA,scope="synthetic_development_only",checkpoint_age_seconds=round(age,2),
        heartbeat="fresh" if fresh else "stale_or_clock_skew",checkpoint_state=state,
        current_activity="unknown" if not fresh else state,practice_goal=goal,
        revision=view["revision"],manifest_sha256=view["manifest_sha256"],counts=counts,
        recent_verified=records,recent_outcomes=dict(Counter(r["terminal"] for r in records)),
        next_action=action,physical_status="unknown",execution_authority="none",
        independent_replay="not_requested")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("state",type=Path)
    p.add_argument("--replay",type=int,choices=range(0,4),default=0)
    a=p.parse_args()
    from research import vps_fleet as fleet
    report=summarize(fleet.read_json(a.state/"status.json",fleet.MAX_RESULT),time.time())
    if a.replay:
        report["independent_replay"]=[]
        for r in report["recent_verified"][:a.replay]:
            try:
                record=fleet.evidence(a.state,r["job"])
                fleet.verify_evidence(record)
                if record["job"]["receipt"]["result_sha256"]!=r["result_sha256"]:
                    raise ValueError("snapshot receipt differs")
                result="verified"
            except Exception as exc:
                result="not_verified: "+type(exc).__name__
            report["independent_replay"].append(dict(job=r["job"],result=result))
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__": main()
