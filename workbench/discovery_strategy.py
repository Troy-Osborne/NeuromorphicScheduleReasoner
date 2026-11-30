"""Evidence-aware G1 scheduling and retrospective policy benchmark.

All decisions are over a reviewed finite job set. No native parameter change,
holdout, or automatic physical promotion. Scores are heuristic, not probabilities.
"""
from __future__ import annotations
import itertools
import math
from statistics import median
from experiments.functional_discovery_evidence import CANDIDATES, INPUTS, ARMS

POLICIES=("fixed","diversity","adaptive")
TABLES=tuple(itertools.product((0,1),repeat=4))


def require(ok,message):
    if not ok:raise ValueError(message)


def hypothesis(rows):
    known={}
    for row in rows:
        a,b,y=(row[k] for k in ("a","b","y"))
        require(all(type(x) is int and x in (0,1) for x in (a,b,y)),"Invalid stable row")
        i=2*a+b
        require(i not in known,"Duplicate stable row")
        known[i]=y
    tables=[list(t) for t in TABLES if all(t[i]==v for i,v in known.items())]
    tests=[]
    for a,b in INPUTS:
        i=2*a+b
        if i in known:continue
        zero=sum(t[i]==0 for t in tables);one=len(tables)-zero
        if zero and one:
            p=zero/len(tables)
            tests.append(dict(a=a,b=b,partition=[zero,one],
                              uniform_prior_entropy_bits=-p*math.log2(p)-(1-p)*math.log2(1-p)))
    return dict(stable_rows=len(known),consistent_tables=tables,
                unresolved_bits=math.log2(len(tables)),
                next_discriminators=sorted(tests,key=lambda t:(-t["uniform_prior_entropy_bits"],t["a"],t["b"])))


def evidence(event):
    d=event["details"]
    obs=d["observations"]
    require(d["scope"]=="development_observation" and len(obs)==1,"Only G1 development evidence")
    o=obs[0];cid=o["id"];require(cid in CANDIDATES,"Unknown candidate")
    h=hypothesis(o["stable_rows"])
    cuts=o["intervention_changes"]
    require(set(cuts)==set(ARMS[1:]),"Missing cut observations")
    for x in cuts.values():
        require(x["n"]==24 and x["unpaired"]==0 and type(x["changed_bits"]) is int
                and 0<=x["changed_bits"]<=24,"Expected complete matched G1 cut grid")
    expected=("unresolved" if h["unresolved_bits"] else "constant" if len(set(h["consistent_tables"][0]))==1 else "nonconstant_candidate")
    require(d["classification"]==expected,"Classification disagrees with stable rows")
    return dict(candidate=cid,artifact_sha256=d["sha256"],**h,
                classification=expected,intervention_changes=cuts,
                physical_status="unknown")


def completed_evidence(planned,done):
    out=[]
    for u in planned:
        if u["kind"]!="discovery" or u["id"] not in done:continue
        e=done[u["id"]]
        h=evidence(e)
        require(h["candidate"]==u["candidate"],"Mismatched candidate evidence")
        out.append(h)
    return out


def distance(a,b):
    # L1 distance over the two fixed design weights, scaled by maximum possible.
    return sum(abs(x-y) for x,y in zip(CANDIDATES[a],CANDIDATES[b]))/6


def recommend(planned,done,policy="fixed"):
    require(policy in POLICIES,"Unknown native policy")
    pending=[u for u in planned if u["id"] not in done]
    if not pending:return None,[]
    if policy=="fixed" or pending[0]["kind"]!="discovery":
        return pending[0],[dict(unit=pending[0]["id"],reason="fixed_order_or_prerequisite")]
    # All prerequisite jobs must be completed independently of policy.
    require(all(u["id"] in done for u in planned if u["kind"]!="discovery"),"Prerequisite incomplete")
    obs=completed_evidence(planned,done)
    ranking=[]
    for u in pending:
        cid=u["candidate"]
        novelty=min((distance(cid,h["candidate"]) for h in obs),default=0)
        # Unresolved neighbours motivate contrasting nearby designs. This is
        # not evidence that nearby weights implement similar functions.
        diagnostic=max(((1-distance(cid,h["candidate"]))*h["unresolved_bits"]/4
                        for h in obs),default=0)
        score=novelty if policy=="diversity" else .65*novelty+.35*diagnostic
        ranking.append(dict(unit=u["id"],candidate=cid,score=score,design_novelty=novelty,
                            unresolved_neighbour=diagnostic,reason="heuristic_not_expected_gain"))
    ranking.sort(key=lambda x:(-x["score"],next(i for i,u in enumerate(planned) if u["id"]==x["unit"])))
    return next(u for u in pending if u["id"]==ranking[0]["unit"]),ranking


def followups(planned,done):
    results=[]
    for h in completed_evidence(planned,done):
        if h["unresolved_bits"]:
            reason="Investigate encoding/readout stability; unresolved rows are not learned bits."
            next_step="design_replicated_row_diagnostic"
        elif h["classification"]=="constant":
            reason="Constant table is useful negative evidence; inspect input separation and null-arm behaviour."
            next_step="design_input_separation_diagnostic"
        else:
            reason="Freeze observed table and design fresh amplitude, phase, noise and history contexts with matched cuts."
            next_step="design_fresh_context_grid"
        results.append(dict(**h,next_step=next_step,reason=reason,execution_status="design_only",
                            prerequisite="human_review_and_new_frozen_development_plan"))
    return results


def measures(planned,done):
    obs=completed_evidence(planned,done)
    tables={tuple(h["consistent_tables"][0]) for h in obs
            if len(h["consistent_tables"])==1 and h["classification"]=="nonconstant_candidate"}
    return dict(resolved_bits=sum(4-h["unresolved_bits"] for h in obs),
                distinct_nonconstant_tables=len(tables),
                stable_rows=sum(h["stable_rows"] for h in obs),
                cut_changed_pairs=sum(x["changed_bits"] for h in obs for x in h["intervention_changes"].values()))


def compare(planned,done):
    """Replay observed outcomes, not simulator executions; every policy sees the
    same full-grid library and only selected outcomes are revealed at each step."""
    require(all(u["id"] in done for u in planned),"Complete verified G1 grid required")
    discovery=[u for u in planned if u["kind"]=="discovery"]
    require(len(discovery)==7 and {u["candidate"] for u in discovery}==set(CANDIDATES),"Expected full G1 grid")
    base={u["id"]:done[u["id"]] for u in planned if u["kind"]!="discovery"}
    arms=[]
    for policy in POLICIES:
        seen=dict(base);history=[]
        for _ in discovery:
            u,rank=recommend(planned,seen,policy)
            seen[u["id"]]=done[u["id"]]
            history.append(dict(candidate=u["candidate"],budget_jobs=len(history)+1,
                                metrics=measures(planned,seen),ranking=rank))
        arms.append(dict(policy=policy,history=history))
    # Equal prefix budgets; all policies converge at full coverage.
    pairs=[]
    for arm in arms[1:]:
        pairs.append(dict(policy=arm["policy"],baseline="fixed",prefixes=[
            dict(budget_jobs=x["budget_jobs"],delta={k:x["metrics"][k]-y["metrics"][k] for k in x["metrics"]})
            for x,y in zip(arm["history"],arms[0]["history"])]))
    return dict(schema="nsr.discovery_policy_replay/1",scope="retrospective_single_development_grid",
                arms=arms,paired=pairs,physical_status="unknown",
                warning="Not independent validation, optimisation, or new native runs. Job budgets are matched; runtime is not. Cut changes are descriptive, not proof of a usable gate.")


def duration_estimate(planned,done):
    # Descriptive only; native admission still uses the full declared timeout.
    values=[done[u["id"]].get("elapsed_seconds",0) for u in planned
            if u["kind"]=="discovery" and u["id"] in done]
    values=[x for x in values if type(x) in (int,float) and math.isfinite(x) and x>0]
    return dict(n=len(values),median_seconds=median(values) if values else None,
                basis="completed_discovery_wrapper_times_not_timeout_reduction")
