"""Opt-in, static, allowlisted fleet observation export. No service or control API."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime,timezone
import json
import math
from pathlib import Path
import time

SCHEMA="nsr.public_research_snapshot/1"
STATES={"working","idle","paused","disk_space_low","stopped"}
COUNTS=("queued","running","verified","failed")
TERMINALS=("entailed","contradicted","unknown")
MAX_INPUT=128*1024

def require(ok,why):
    if not ok:raise ValueError(why)

def project(view,now):
    require(type(view) is dict and view.get("schema")=="nsr.vps_fleet/1" and view.get("scope")=="synthetic_development_only" and view.get("physical_status")=="unknown","Unsupported fleet checkpoint")
    ts=view["updated_at"]
    require(type(ts) in (int,float) and math.isfinite(ts) and type(now) in (int,float) and math.isfinite(now) and 0<=now<=4102444800,"Invalid checkpoint clock")
    state=view["state"];require(type(state) is str and state in STATES,"Unknown coordinator state")
    fresh=0<=now-ts<=15
    counts=view["counts"]
    require(type(counts) is dict and all(type(counts.get(k)) is int and 0<=counts[k]<=10**9 for k in COUNTS),"Invalid aggregate counts")
    recent=view["recent_jobs"]
    require(type(recent) is list and len(recent)<=16,"Recent inventory exceeds bound")
    outcomes=Counter();seen=set()
    for row in recent:
        require(type(row) is dict and row.get("state") in COUNTS,"Unknown job state")
        ident=row.get("id")
        require(type(ident) is int and ident>0 and ident not in seen,"Invalid or duplicate job")
        seen.add(ident)
        if row["state"]=="verified":
            require(row.get("terminal") in TERMINALS,"Unknown verified conclusion")
            outcomes[row["terminal"]]+=1
    require(sum(outcomes.values())<=counts["verified"],"Recent outcomes exceed verified total")
    # No pass-through fields. Deliberately omit identifiers, hashes, seed,
    # policies, paths, commands, raw logs, revisions, names and worker details.
    return dict(schema=SCHEMA,scope="synthetic_development_only",
        exported_utc=datetime.fromtimestamp(now-now%60,timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        freshness_at_export="fresh" if fresh else "stale_or_clock_skew",
        activity_at_export=state if fresh else "unknown",
        counts={k:counts[k] for k in COUNTS},
        recent_verified_outcomes={k:outcomes[k] for k in TERMINALS},
        physical_status="unknown",execution_authority="none")

def render(snapshot):
    # Render only a validated projection shape. No input HTML, SVG, XML,
    # URLs or arbitrary labels. Local static document; no requests or scripts.
    require(set(snapshot)=={"schema","scope","exported_utc","freshness_at_export","activity_at_export","counts","recent_verified_outcomes","physical_status","execution_authority"},"Unexpected public fields")
    import re
    require(snapshot["schema"]==SCHEMA and snapshot["scope"]=="synthetic_development_only" and
        snapshot["physical_status"]=="unknown" and snapshot["execution_authority"]=="none" and
        re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} UTC",snapshot["exported_utc"]) and
        snapshot["freshness_at_export"] in ("fresh","stale_or_clock_skew") and
        snapshot["activity_at_export"] in STATES|{"unknown"},"Invalid public labels")
    def table(data,keys):
        require(set(data)==set(keys) and all(type(data[k]) is int and 0<=data[k]<=10**9 for k in keys),"Invalid public counts")
        return "<table><thead><tr><th>Category</th><th>Count</th></tr></thead><tbody>"+ "".join(f"<tr><th>{k}</th><td>{data[k]}</td></tr>" for k in keys)+"</tbody></table>"
    counts=table(snapshot["counts"],COUNTS)
    recent=table(snapshot["recent_verified_outcomes"],TERMINALS)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>NSR research snapshot</title>
<style>body{{max-width:46rem;margin:2rem auto;padding:0 1rem;font:17px system-ui;color:#172634;background:#f5f8fa}}h1{{font-size:2rem}}table{{border-collapse:collapse;width:100%;background:white}}td,th{{text-align:left;padding:.6rem;border-bottom:1px solid #ccd5df}}td{{font-variant-numeric:tabular-nums}}small{{color:#455a6a}}</style>
<main><h1>NSR research snapshot</h1><p>Static export, not a live connection. No login or contribution required.</p>
<p>Exported {snapshot['exported_utc']} · {snapshot['freshness_at_export']} at export · activity: {snapshot['activity_at_export']}</p>
<h2>Work queue</h2>{counts}<h2>Recent verified synthetic outcomes (up to 16 recent jobs)</h2>{recent}
<p><small>Verified means recorded synthetic research receipts, not neural or hardware certification. Unknown outcomes are retained. No control endpoint, sensor collection or external requests.</small></p></main></html>
"""

def export(source,folder,consent):
    require(consent is True,"Explicit --allow-public-export is required")
    with source.open("rb") as f:raw=f.read(MAX_INPUT+1)
    require(len(raw)<=MAX_INPUT,"Private checkpoint too large")
    def unique(pairs):
        d=dict(pairs);require(len(d)==len(pairs),"Duplicate private keys");return d
    snapshot=project(json.loads(raw,object_pairs_hook=unique),time.time())
    page=render(snapshot)
    # Create a fresh directory only; never publish or overwrite a live site.
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"status.json").write_text(json.dumps(snapshot,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (folder/"index.html").write_text(page,encoding="utf8")
    return snapshot

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("private_status",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--allow-public-export",action="store_true")
    a=p.parse_args()
    print(json.dumps(export(a.private_status,a.output,a.allow_public_export),indent=2))

if __name__=="__main__":main()
