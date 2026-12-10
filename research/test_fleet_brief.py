import copy
import unittest
from research.fleet_brief import summarize

def snapshot():
    return dict(schema="nsr.vps_fleet/1",scope="synthetic_development_only",updated_at=100,
        state="idle",practice_goal="balanced",revision="example",manifest_sha256="a"*64,
        counts=dict(queued=0,running=0,verified=1,failed=0),
        recent_jobs=[dict(id=1,size=6,seed=50000,state="verified",terminal="unknown",result_sha256="b"*64)])

class BriefTests(unittest.TestCase):
    def test_fresh(self):
        r=summarize(snapshot(),105)
        self.assertEqual(r["heartbeat"],"fresh")
        self.assertEqual(r["recent_outcomes"],{"unknown":1})
        self.assertEqual(r["next_action"],"inspect_practice_admission_or_exhaustion")
    def test_stale(self):
        for now in (99,116):
            r=summarize(snapshot(),now)
            self.assertEqual(r["current_activity"],"unknown")
            self.assertEqual(r["next_action"],"check_service_and_clock")
    def test_states(self):
        for state,action in (("paused","review_pause"),("stopped","inspect_stopped_coordinator"),("disk_space_low","inspect_disk_before_resuming")):
            s=snapshot();s["state"]=state
            self.assertEqual(summarize(s,105)["next_action"],action)
    def test_receipt(self):
        s=snapshot();s["recent_jobs"].append(copy.deepcopy(s["recent_jobs"][0]))
        with self.assertRaises(ValueError):summarize(s,105)
