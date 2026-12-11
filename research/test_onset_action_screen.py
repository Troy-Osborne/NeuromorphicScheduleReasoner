import unittest
from experiments import onset_action_screen as S
from experiments import fork_gate_diagnostic as F
class Tests(unittest.TestCase):
    def test_frozen_sources(self):
        self.assertIn("symplectic_rf.py",S.pins())
    def test_joint_is_not_first_failure(self):
        rows=[]
        for t in range(1,S.PRE+S.POST+1):
            r={k:True for k,_ in F.GATE_FUNNEL}
            r.update(developmental_tick=t,node=1,anchor=True,local_error=0.,snr=1.,
                     onset_z=0.,snr_threshold=0.,shape_ok=False,first_failed_gate="ONSET_OR_SHAPE",
                     fork_candidate=False,fork_events=[],offspring_count=0)
            rows.append(r)
        result=S.trace_summary(rows)
        self.assertEqual(result["post_anchor"]["snr"],S.POST)
        self.assertEqual(result["post_anchor"]["joint"],0)
        rows[0]["snr_pass"]=False
        with self.assertRaises(ValueError):S.trace_summary(rows)
    def test_no_action(self):
        counts={k:0 for k in ("N","E","S","W")}
        probes=[dict(target_action=x["action"],target_hz=x["carrier_hz"],phase_offset_rad=p,
            pool_rms=counts,predicted_action="no_action",correct=False,tie=False,no_action=True)
            for x in S.G.POOL_ACTIONS for p in S.G.PROBE_PHASES_RAD]
        report=dict(probes=probes,correct_probes=0,probe_count=8,balanced_accuracy=0.,tie_count=0,no_action_count=8)
        self.assertFalse(S.action_summary(dict(pool_node_counts=counts,all_four_pools_reached=False),report)["passes_declared_readout"])
        probes[0]["correct"]=True
        with self.assertRaises(ValueError):S.action_summary(dict(pool_node_counts=counts,all_four_pools_reached=False),report)
if __name__=="__main__":unittest.main()
