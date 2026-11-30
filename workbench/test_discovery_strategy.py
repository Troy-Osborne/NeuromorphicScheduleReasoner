import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from workbench import discovery_strategy as D, overnight_session as N, campaign_journal as J


def fixture():
    planned=[dict(id="pre",kind="preflight",timeout=1)]
    planned += [dict(id="d"+c,kind="discovery",candidate=c,timeout=1) for c in D.CANDIDATES]
    done={"pre":dict(status="complete")}
    for u in planned[1:]:
        c=u["candidate"]
        rows=[dict(a=a,b=b,y=int(c!="c00" and a==1)) for a,b in D.INPUTS]
        if c=="c01":rows=rows[:1]
        obs=dict(id=c,stable_rows=rows,intervention_changes={k:dict(n=24,unpaired=0,changed_bits=0) for k in D.ARMS[1:]})
        done[u["id"]]=dict(details=dict(scope="development_observation",sha256=c,observations=[obs],
               classification="unresolved" if c=="c01" else "constant" if c=="c00" else "nonconstant_candidate"),elapsed_seconds=2)
    return planned,done


class DiscoveryStrategy(unittest.TestCase):
    def test_hypothesis_and_partition(self):
        h=D.hypothesis([dict(a=0,b=0,y=0)])
        self.assertEqual(len(h["consistent_tables"]),8)
        self.assertEqual(h["unresolved_bits"],3)
        self.assertEqual(h["next_discriminators"][0]["partition"],[4,4])
        with self.assertRaises(ValueError):D.hypothesis([dict(a=0,b=0,y=0)]*2)

    def test_no_prerequisite_bypass_or_duplicate(self):
        p,d=fixture()
        self.assertEqual(D.recommend(p,{},"adaptive")[0]["id"],"pre")
        selected,rank=D.recommend(p,{"pre":d["pre"],"dc00":d["dc00"]},"adaptive")
        self.assertNotEqual(selected["id"],"dc00")
        self.assertEqual(selected["candidate"],"c06")
        self.assertEqual(len(rank),6)

    def test_comparison_equal_prefix_and_no_future_observation(self):
        p,d=fixture();r=D.compare(p,d)
        for arm in r["arms"]:
            self.assertEqual([h["budget_jobs"] for h in arm["history"]],list(range(1,8)))
            self.assertEqual(len({h["candidate"] for h in arm["history"]}),7)
            self.assertEqual(arm["history"][-1]["metrics"],r["arms"][0]["history"][-1]["metrics"])
        self.assertEqual(r["physical_status"],"unknown")
        with self.assertRaises(ValueError):D.compare(p,{"pre":d["pre"]})
        seen={"pre":d["pre"],"dc00":d["dc00"]}
        self.assertEqual(D.recommend(p,seen,"adaptive"),D.recommend(p,dict(seen),"adaptive"))

    def test_replay_rejects_policy_skip(self):
        p,d=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            j=J.Journal(Path(tmp));j.add(dict(event="freeze",policy="adaptive"))
            j.add(dict(event="intent",unit="dc06",id="bad",ranking=[]))
            with self.assertRaises(ValueError):N.replay(j,p)

    def test_attended_smoke_then_adaptive_resume(self):
        p,d=fixture()
        p[0]["argv"]=["preflight"]
        p.insert(1,dict(id="smoke",kind="smoke",job={"id":"smoke"},timeout=1))
        for u in p[2:]:u["job"]={"id":u["id"]}
        d["smoke"]={"details":{"scope":"execution_only","sha256":"smoke"}}
        completed=set();calls=[]
        def command(argv,root,log,timeout,env):
            name="pre" if argv==["preflight"] else argv[-1]
            calls.append(name);completed.add(name);log.write_text("ok")
            return dict(status="complete",exit=0,elapsed_seconds=2)
        def receipt(root,u,plans):
            return ("complete",d[u["id"]]["details"]) if u["id"] in completed else ("missing",None)
        with tempfile.TemporaryDirectory() as tmp,patch.object(N.O,"load_plans",return_value={}), \
             patch.object(N,"units",return_value=p),patch.object(N,"fingerprint",return_value={"revision":"abc"}), \
             patch.object(N.S,"checkout",return_value="abc"),patch.object(N.O,"admit",return_value=True), \
             patch.object(N,"receipt_state",side_effect=receipt),patch.object(N.C,"run",side_effect=command):
            root=Path(tmp)/"night"
            a=N.execute(root,1,policy="adaptive",until="smoke")
            self.assertEqual(a["reason"],"smoke_complete")
            self.assertEqual(calls,["pre","smoke"])
            b=N.execute(root,1,resume=True)
            self.assertEqual(b["completed"],len(p))
            self.assertEqual(calls[:4],["pre","smoke","dc00","dc06"])
            self.assertEqual(len(set(calls)),len(p))
            self.assertEqual(b["policy"],"adaptive")
            self.assertEqual(len(b["followup_proposals"]),7)
            self.assertEqual(N.inspect(root)["completed"],len(p))
            with self.assertRaises(ValueError):N.execute(root,1,resume=True,policy="fixed")

    def test_followups_are_design_only(self):
        p,d=fixture();rows=D.followups(p,d)
        self.assertTrue(all(r["execution_status"]=="design_only" for r in rows))
        self.assertEqual(rows[1]["next_step"],"design_replicated_row_diagnostic")
        self.assertEqual(D.duration_estimate(p,d)["median_seconds"],2)


if __name__=="__main__":unittest.main()
