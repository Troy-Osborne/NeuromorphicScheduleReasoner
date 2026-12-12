import unittest
from research import vicarious_learning as V
S="a"*64
def obs(i,inp,bit,channel="direct",phase="train"):
    return V.observation(S,channel,phase,inp,bit,format(i,"064x"))
def bundle(*rows):
    return dict(schema="nsr.vicarious_observations/1",scope_id=S,observations=list(rows))
class LearningTests(unittest.TestCase):
    def test_partial_and_holdout(self):
        r=V.analyze(bundle(obs(1,[0,0],0),obs(2,[0,1],0,"vicarious"),
                           obs(3,[1,0],1,"vicarious"),obs(4,[1,1],0,"direct","check")))
        self.assertEqual(r["direct_only"]["candidate_count"],8)
        self.assertEqual(r["combined"]["candidate_count"],2)
        self.assertEqual(r["combined"]["next_experiment"]["input"],[1,1])
        self.assertEqual(r["combined"]["reference_checks"]["abstain"],1)
    def test_mixed(self):
        r=V.analyze(bundle(obs(1,[0,0],0),obs(2,[0,0],1,"vicarious")))
        self.assertEqual(r["combined"]["candidate_count"],0)
        self.assertEqual(r["combined"]["next_experiment"]["kind"],"repeat_conflicting_context")
        self.assertEqual(r["direct_only"]["candidate_count"],8)
    def test_duplicate(self):
        import subprocess
        with self.assertRaises(subprocess.CalledProcessError):
            V.analyze(bundle(obs(1,[0,0],0),obs(1,[0,0],0)))
    def test_demo(self):
        r=V.demo()
        self.assertEqual(r["saved_direct_trials"],2)
        self.assertEqual(r["direct_only"]["direct_training_trials"],4)
        self.assertEqual(r["vicarious"]["direct_training_trials"],2)
        for name in ("direct_only","vicarious"):
            final=r[name]["trace"][-1]
            self.assertEqual(final["candidates"],[[0,0,1,0]])
            self.assertEqual(final["reference_checks"]["correct"],4)
    def test_ledger_scope(self):
        a="b"*64;anchor="c"*64
        def cell(key,amp,inp,trial):
            return dict(artifact_sha256=a,cell_id=key,scope=dict(candidate="x",amplitude=amp,input=inp),
                        execution_authority="none",physical_status="unknown",
                        witnesses=[dict(trial_sha256=trial,bit=1)])
        s=dict(schema="nsr.candidate_evidence_ledger/1",cells=[
            cell(anchor,1,[0,0],"d"*64),cell("e"*64,1,[0,1],"f"*64),
            cell("1"*64,2,[1,0],"2"*64)])
        b=V.ledger_bundle(s,a,anchor)
        self.assertEqual(len(b["observations"]),2)
        self.assertEqual(V.analyze(b)["combined"]["candidate_count"],4)
if __name__=="__main__":unittest.main()
