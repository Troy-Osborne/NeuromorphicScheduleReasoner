"""Resumable, contained native development campaign. No holdouts or auto-retry."""
from __future__ import annotations
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import sys
import time
import zipfile
from collections import Counter

from experiments import experiment_batch as B
from workbench import campaign_journal as J, campaign_process as C
from workbench import overnight_research as O, strategy_runner as S, discovery_strategy as D

SCHEMA="nsr.overnight_session/2"
ORDER=("c00","c02","c03","c04","c05","c01","c06")


def require(ok,why):
    if not ok:raise ValueError(why)


def fingerprint(plans):
    return dict(schema=SCHEMA,revision=S.checkout(),environment=B.environment(),
                packages=sorted([d.metadata.get('Name') or '',d.version or ''] for d in metadata.distributions()),
                source_sha256=B.sources(),plans={k:J.digest(v[0]) for k,v in plans.items()},
                policy_sha256=B.sha(S.ROOT/"workbench/research_strategy.pl"),
                session_sha256=B.sha(Path(__file__)),
                process_sha256=B.sha(Path(C.__file__)),journal_sha256=B.sha(Path(J.__file__)),
                discovery_strategy_sha256=B.sha(Path(D.__file__)))


def units(plans):
    rows=[]
    for name,args,timeout in O.PREFLIGHT:
        argv=[sys.executable,*args] if args else [
            "swipl","-q","-s","workbench/test_research_strategy.pl","-g","run_tests","-t","halt"]
        rows.append(dict(id="preflight-"+name,kind="preflight",argv=argv,timeout=timeout))
    for job in plans["smoke"][1]:
        rows.append(dict(id="smoke-"+job["id"],kind="smoke",job=job,timeout=job["timeout_seconds"]+45))
    for name in ORDER:
        job=next(x for x in plans["discovery"][1] if x["params"]["candidates"]==[name])
        rows.append(dict(id="discovery-"+name,kind="discovery",candidate=name,job=job,
                         timeout=job["timeout_seconds"]+45))
    return rows


def safe_root(path):
    p=Path(path).resolve()
    require(p!=S.ROOT and S.ROOT not in p.parents,"Use a campaign folder outside the checkout")
    return p


def native_manifest(kind,plans):
    plan,jobs=plans[kind]
    return dict(schema=B.SCHEMA,plan=plan,jobs=jobs,sources=B.sources(),environment=B.environment())


def receipt_state(root,u,plans):
    folder=root/u["kind"];job=u["job"];mp=folder/"manifest.json"
    if not folder.exists():return "missing",None
    with B.lock(folder):
        if not mp.exists():
            require(not (folder/job["id"]).exists(),"Native attempt without manifest")
            return "missing",None
        manifest=native_manifest(u["kind"],plans)
        require(B.read(mp)==manifest,"Native manifest or environment drift")
        complete=B.completed(folder,job,manifest)
        attempts=list((folder/job["id"]).glob("attempt-*"))
        if complete:
            require(all(not (p/'receipt.json').exists() or B.read(p/'receipt.json')['status'] in ('complete','interrupted') for p in attempts),
                    'A recorded failure precedes a complete receipt; review manually')
            rows=[p for p in attempts if (p/"receipt.json").is_file() and
                  B.read(p/"receipt.json")["status"]=="complete"]
            require(len(rows)==1,"Expected one complete native receipt")
            p=rows[0];result=p/"result.json"
            details=dict(artifact=result.relative_to(root).as_posix(),sha256=B.sha(result),
                         receipt_sha256=B.sha(p/"receipt.json"),scope="execution_only" if u["kind"]=="smoke" else "development_observation")
            if u["kind"]=="discovery":
                from experiments.functional_discovery_evidence import validated_observations
                obs=validated_observations(B.read(result),require_replay=True)
                require(len(obs)==1 and obs[0]["id"]==u["candidate"],"Candidate mismatch")
                stable=obs[0]["stable_rows"]
                details.update(observations=obs,classification=("unresolved" if len(stable)!=4 else
                    "constant" if len({x["y"] for x in stable})==1 else "nonconstant_candidate"))
            return "complete",details
        for attempt in attempts:
            p=attempt/"receipt.json"
            if p.exists():
                receipt=B.read(p)
                if receipt["status"] not in ("interrupted",):
                    return "failed",None
        return ("interrupted" if attempts else "missing"),None


def native_child(directory,kind,job_id):
    # Never accepts arbitrary plan paths or commands.
    plans=O.load_plans();plan,jobs=plans[kind]
    matches=[j for j in jobs if j["id"]==job_id]
    require(len(matches)==1,"Unknown pinned native job")
    result=O.native_job(kind,matches[0],plan,jobs,directory/kind)
    return 0 if result is not None else 1


def replay(journal,planned):
    """Only legal, matching outcomes count. Incomplete intent stays unknown."""
    done={};pending=None;failed=None;started=False;policy="fixed"
    for event in journal.events():
        kind=event["event"]
        if kind=="freeze":
            require(not started and not done and pending is None,"Duplicate freeze");started=True
            policy=event.get("policy","fixed");require(policy in D.POLICIES,"Unknown frozen policy")
        elif kind=="intent":
            require(started and failed is None and pending is None,"Invalid intent order")
            selected,ranking=D.recommend(planned,done,policy)
            require(selected is not None and event["unit"]==selected["id"],"Unexpected unit")
            if policy!="fixed":require(J.digest(event.get("ranking"))==J.digest(ranking),"Policy ranking changed")
            pending=event
        elif kind in ("outcome","abandon"):
            require(pending is not None and event["intent"]==pending["id"] and event["unit"]==pending["unit"],
                    "Outcome has no matching intent")
            if kind=="outcome":
                if event["status"]=="complete":done[event["unit"]]=event
                else:failed=event
            pending=None
        elif kind not in ("segment_start","segment_stop","error"):
            raise ValueError("Unknown journal event")
    return done,pending,failed


def verify_done(root,planned,done,plans):
    for u in planned:
        if u["id"] not in done:continue
        e=done[u["id"]]
        if u["kind"]=="preflight":
            path=root/"logs"/e["log"]
            require(path.parent==root/"logs" and path.is_file() and not path.is_symlink()
                    and B.sha(path)==e["log_sha256"] and e["exit"]==0,"Preflight receipt changed")
        else:
            status,details=receipt_state(root,u,plans)
            require(status=="complete" and J.digest(details)==J.digest(e["details"]),
                    "Native receipt changed or missing")


def summary(root,journal,planned,reason):
    done,pending,failed=replay(journal,planned)
    classes=Counter(e.get("details",{}).get("classification") for e in done.values()
                    if e.get("details",{}).get("classification"))
    policy=journal.events()[0].get("policy","fixed")
    next_unit,ranking=(None,[]) if failed or pending else D.recommend(planned,done,policy)
    result=dict(schema="nsr.overnight_summary/2",reason=reason,completed=len(done),total=len(planned),
                policy=policy,next_unit=next_unit["id"] if next_unit else None,next_ranking=ranking,
                incomplete_intent=pending,failed=failed,classification_counts=dict(classes),
                observed_elapsed_seconds=sum(e.get("elapsed_seconds",0) for e in done.values()),
                completed_units=[dict(unit=k,elapsed_seconds=e.get("elapsed_seconds"),details=e.get("details"))
                                 for k,e in done.items()],
                remaining_timeout_seconds=sum(u["timeout"] for u in planned if u["id"] not in done),
                observed_duration_estimate=D.duration_estimate(planned,done),
                followup_proposals=D.followups(planned,done),
                physical_status="unknown",scope="execution_and_development_only")
    J.atomic(root/"summary.json",result,replace=True);journal.export()
    return result


def execute(root,hours,resume=False,confirm_interrupted=False,policy=None,until="discovery"):
    require(until in ("preflight","smoke","discovery"),"Invalid stopping stage")
    require(policy is None or policy in D.POLICIES,"Invalid policy")
    require(type(hours) in (int,float) and 0.1<=hours<=24,"Budget must be 0.1–24 hours")
    root=safe_root(root);plans=O.load_plans();planned=units(plans)
    frozen=fingerprint(plans)
    if not resume:root.mkdir(parents=True,exist_ok=False)
    require(root.is_dir(),"Campaign does not exist")
    with B.lock(root):
        journal=J.Journal(root)
        if not resume:
            require(not journal.records,"Campaign already exists")
            policy=policy or "fixed"
            freeze=dict(event="freeze",fingerprint=frozen,units=planned)
            if policy!="fixed":freeze["policy"]=policy
            journal.add(freeze)
        else:
            recorded=journal.events()[0] if journal.records else {}
            require(policy is None or policy==recorded.get("policy","fixed"),"Cannot change frozen policy on resume")
            policy=recorded.get("policy","fixed")
            expected=dict(event="freeze",fingerprint=frozen,units=planned)
            if policy!="fixed":expected["policy"]=policy
            require(recorded==expected,
                    "Campaign source, environment or frozen plan changed; use a new directory")
        done,pending,failed=replay(journal,planned)
        verify_done(root,planned,done,plans)
        if failed:return summary(root,journal,planned,"review_failed_job")
        deadline=time.monotonic()+hours*3600
        journal.add(dict(event="segment_start",budget_seconds=hours*3600,resume=resume,until=until))
        reason="review_discovery"
        try:
            if pending:
                u=next(x for x in planned if x["id"]==pending["unit"])
                state,details=("missing",None) if u["kind"]=="preflight" else receipt_state(root,u,plans)
                if state=="complete":
                    journal.add(dict(event="outcome",unit=u["id"],intent=pending["id"],status="complete",
                                     recovered=True,details=details,elapsed_seconds=0))
                elif state=="failed":
                    journal.add(dict(event="outcome",unit=u["id"],intent=pending["id"],status="failed",
                                     recovered=True,details=None,elapsed_seconds=0))
                    reason="review_failed_job"
                    return summary(root,journal,planned,reason)
                elif not confirm_interrupted:
                    reason="confirm_interrupted"
                    return summary(root,journal,planned,reason)
                else:
                    journal.add(dict(event="abandon",unit=u["id"],intent=pending["id"],
                                     reason="operator_confirmed_previous_process_stopped"))
            done,_,_=replay(journal,planned)
            (root/"logs").mkdir(exist_ok=True)
            (root/"isolated-workbench").mkdir(exist_ok=True)
            env=dict(S.ENV,NSR_DATA_ROOT=str(root/"isolated-workbench"),OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
            env.pop("NSR_WORKBENCH_DB",None)
            while len(done)<len(planned):
                u,ranking=D.recommend(planned,done,policy)
                if ("preflight","smoke","discovery").index(u["kind"])>("preflight","smoke","discovery").index(until):
                    reason=until+"_complete";break
                if not O.admit(deadline-time.monotonic(),u["timeout"]):
                    reason="budget_stop";break
                require(S.checkout()==frozen["revision"],"Checkout changed")
                # Independent sequence gate: full preflight and smoke must precede discovery.
                require(u["id"] not in done and (u["kind"]!="discovery" or all(x["id"] in done for x in planned if x["kind"]!="discovery")),"Prerequisite or duplicate violation")
                if u["kind"]!="preflight":
                    state,_=receipt_state(root,u,plans)
                    require(state=="missing" or (state=="interrupted" and confirm_interrupted),
                            "Unexpected prior native attempt; review")
                intent=J.digest(dict(unit=u["id"],seq=len(journal.records)+1))
                journal.add(dict(event="intent",unit=u["id"],id=intent,predicted="verified_completion",
                                 timeout=u["timeout"],ranking=ranking,remaining_seconds=max(0,deadline-time.monotonic())))
                log=f"{len(journal.records):08d}-{u['id']}.log"
                argv=u["argv"] if u["kind"]=="preflight" else [sys.executable,"-m","workbench.overnight_session",
                      "_native",str(root),u["kind"],u["job"]["id"]]
                execution=C.run(argv,S.ROOT,root/"logs"/log,u["timeout"],env)
                status=execution["status"];details={}
                if u["kind"]!="preflight":
                    state,details=receipt_state(root,u,plans)
                    if state=="complete":status="complete"
                    elif state=="failed":status="failed"
                    elif status=="complete":status="failed"
                event=dict(event="outcome",unit=u["id"],intent=intent,status=status,
                           log=log,log_sha256=B.sha(root/"logs"/log),exit=execution["exit"],
                           elapsed_seconds=execution["elapsed_seconds"],details=details)
                journal.add(event)
                if status!="complete":
                    reason="review_failed_job";break
                done[u["id"]]=event
        except (Exception,KeyboardInterrupt) as exc:
            reason="interrupted" if isinstance(exc,KeyboardInterrupt) else "error"
            journal.add(dict(event="error",detail=str(exc),reason=reason));raise
        finally:
            journal.add(dict(event="segment_stop",reason=reason,remaining_seconds=max(0,deadline-time.monotonic())))
            summary(root,journal,planned,reason)
        return summary(root,journal,planned,reason)


def inspect(root):
    root=safe_root(root)
    with B.lock(root):
        journal=J.Journal(root)
        require(journal.records and journal.events()[0]["event"]=="freeze","Missing campaign freeze")
        # Read-only status is not verification of current native artifacts.
        planned=journal.events()[0]["units"]
        done,pending,failed=replay(journal,planned)
        return dict(completed=len(done),total=len(planned),pending=pending,failed=failed,
                    scope="journal_status_only",last_event=journal.events()[-1])


def export(root,target):
    """Archive evidence, including incomplete attempts; never imply verification."""
    root=safe_root(root);target=Path(target).resolve()
    require(target!=root and root not in target.parents,"Export outside campaign")
    with B.lock(root):
        journal=J.Journal(root)
        require(journal.records and journal.events()[0]["event"]=="freeze","Missing campaign freeze")
        journal.export()
        paths=[]
        for name in ("events","logs","smoke","discovery"):
            folder=root/name
            if folder.exists():
                require(not folder.is_symlink(),"Unsafe archive folder")
                for path in folder.rglob("*"):
                    require(not path.is_symlink(),"Unsafe archive path")
                    if path.is_file() and path.name!="batch.lock" and not path.name.startswith(".pending-"):
                        paths.append(path)
        paths += [root/n for n in ("ledger.jsonl","summary.json","policy-replay.json") if (root/n).is_file()]
        require(all(not p.is_symlink() and p.resolve()==p for p in paths),"Unsafe archive path")
        manifest=dict(schema="nsr.overnight_export/1",scope="recorded_evidence_not_certification",
                      files={p.relative_to(root).as_posix():B.sha(p) for p in sorted(paths)},
                      last_event_sha256=journal.records[-1]["sha256"])
        with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("export-manifest.json",J.canonical(manifest))
            for p in sorted(paths):z.write(p,p.relative_to(root).as_posix())
    return manifest


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for name in ("start","resume"):
        q=sub.add_parser(name);q.add_argument("directory",type=Path)
        q.add_argument("--hours",type=float,required=True)
        q.add_argument("--until",choices=["preflight","smoke","discovery"],default="discovery")
        if name=="start":q.add_argument("--policy",choices=D.POLICIES,default="fixed")
        if name=="resume":q.add_argument("--confirm-interrupted",action="store_true")
    for name in ("status","verify","compare"):
        q=sub.add_parser(name);q.add_argument("directory",type=Path)
    q=sub.choices["verify"];q.add_argument("--require-stage",choices=["preflight","smoke","discovery"])
    q=sub.add_parser("export");q.add_argument("directory",type=Path);q.add_argument("target",type=Path)
    q=sub.add_parser("_native");q.add_argument("directory",type=Path);q.add_argument("kind",choices=["smoke","discovery"]);q.add_argument("job")
    a=p.parse_args(argv)
    if a.action=="_native":return native_child(a.directory,a.kind,a.job)
    if a.action=="export":
        print(json.dumps(export(a.directory,a.target),indent=2));return 0
    if a.action=="status":
        print(json.dumps(inspect(a.directory),indent=2));return 0
    if a.action in ("verify","compare"):
        root=safe_root(a.directory);plans=O.load_plans();planned=units(plans)
        with B.lock(root):
            journal=J.Journal(root)
            expected=dict(event="freeze",fingerprint=fingerprint(plans),units=planned)
            if journal.records and journal.events()[0].get("policy","fixed")!="fixed":expected["policy"]=journal.events()[0]["policy"]
            require(journal.records and journal.events()[0]==expected,"Campaign changed")
            done,pending,failed=replay(journal,planned);verify_done(root,planned,done,plans)
            if a.action=="compare":
                require(not pending and not failed,"Resolve incomplete or failed work before comparison")
                result=D.compare(planned,done)
                if (root/"policy-replay.json").exists():require(J.digest(B.read(root/"policy-replay.json"))==J.digest(result),"Replay report changed")
                else:J.atomic(root/"policy-replay.json",result)
                print(json.dumps(result,indent=2))
            else:print(json.dumps(dict(verified_completed=len(done),total=len(planned),pending=pending,failed=failed,physical_status="unknown"),indent=2))
        required=getattr(a,"require_stage",None)
        stage_ok=required is None or all(u["id"] in done for u in planned if ("preflight","smoke","discovery").index(u["kind"])<=("preflight","smoke","discovery").index(required))
        if not stage_ok:print("Required stage incomplete",file=sys.stderr)
        return 0 if not pending and not failed and stage_ok else 1
    result=execute(a.directory,a.hours,a.action=="resume",getattr(a,"confirm_interrupted",False),getattr(a,"policy",None),a.until)
    print(json.dumps(result,indent=2))
    return 0 if result["reason"] in ("budget_stop","review_discovery","preflight_complete","smoke_complete") else 1


if __name__=="__main__":raise SystemExit(main())
