import copy
import unittest
from unittest.mock import patch

from modal import composite_contract as C, discovery_registry as D
from workbench import measured_components as M


class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.pins = {p: "a"*64 for p in D.PRODUCER_SOURCES}
        self.artifact = dict(protocol="held_carrier_v0", config={}, seeds=[0,1],
                             amplitudes=[.4,.85], settle_ticks=400, measure_ticks=400,
                             threshold=.02, python="test", torch="test", platform="test")
        self.request = dict(schema=C.SCHEMA, id="or", context="symbolic",
                            registry=[dict(key="or", arity=2, table=[0,1,1,1])],
                            nodes=[dict(id="s1",key="or",args=[{"input":"a"},{"input":"b"}])],
                            output={"out":"s1"}, expected_table=[int(i>=4) for i in range(16)],
                            physical_obligations=[])
        self.good = self.report([0,1,1,1])

    def report(self, values, sha="b", candidate="c06", artifact=None, indices=None):
        if indices is None:
            indices = range(len(values))
        rows = [dict(a=i//2,b=i%2,y=v) for i,v in zip(indices,values)]
        return D.project(artifact or self.artifact,
                         [dict(id=candidate,stable_rows=rows,intervention_changes={})],
                         sha*64,self.pins)

    def assess(self, reports, scoped=True):
        with patch.object(D,"import_artifact",side_effect=reports) as importer:
            result = M.assess_request(self.request, [f"raw{i}.json" for i in range(len(reports))],
                                      self.good["context"] if scoped else None,
                                      self.pins if scoped else None)
            self.assertEqual(importer.call_count,len(reports))
            return result

    def test_exact_scope_match_stays_nonexecutable(self):
        result = self.assess([self.good])
        self.assertEqual(result["instances"][0]["status"],"scoped_table_match")
        self.assertEqual(result["execution_status"],"blocked")
        self.assertEqual(result["physical_status"],"unknown")
        self.assertEqual(result["binding_status"],"unmeasured")
        self.assertEqual(result["id"],M.digest({k:v for k,v in result.items() if k!="id"}))

    def test_no_scope_and_different_scope(self):
        self.assertEqual(self.assess([self.good],False)["instances"][0]["status"],"other_scope_candidates")
        changed = dict(self.artifact,seeds=[2,3])
        report = self.report([0,1,1,1],sha="c",artifact=changed)
        self.assertEqual(self.assess([report])["instances"][0]["status"],"other_scope_candidates")

    def test_conflicts_retained_not_matched(self):
        bad = self.report([0,1,1,0],sha="c")
        result = self.assess([self.good,bad])
        self.assertEqual(result["evidence"]["entries"][0]["status"],"conflicting_observations")
        self.assertEqual(result["instances"][0]["status"],"measurement_needed")
        self.assertEqual(len(result["evidence"]["entries"][0]["observations"]),2)

    def test_partial_tables_never_stitched_or_ignored(self):
        a = self.report([0,1],sha="c",indices=[0,1])
        b = self.report([1,1],sha="d",indices=[2,3])
        result = self.assess([a,b])
        self.assertEqual(result["evidence"]["entries"][0]["consistent_tables"],[[0,1,1,1]])
        self.assertEqual(result["evidence"]["entries"][0]["status"],"unresolved")
        self.assertEqual(result["instances"][0]["status"],"measurement_needed")
        mixed = self.assess([self.good,a])
        self.assertEqual(mixed["evidence"]["entries"][0]["status"],"mixed_complete_and_unresolved")
        self.assertEqual(mixed["instances"][0]["status"],"measurement_needed")

    def test_distinct_candidates_and_duplicate_artifacts(self):
        other = self.report([0,1,1,0],sha="c",candidate="c05")
        result = self.assess([self.good,other,copy.deepcopy(self.good)])
        self.assertEqual(len(result["evidence"]["entries"]),2)
        self.assertEqual(len(result["evidence"]["artifact_sha256"]),2)
        self.assertEqual(len(result["instances"][0]["scoped_candidates"]),1)
        self.assertEqual(result,self.assess([other,self.good]))

    def test_source_scope_and_arity_not_relaxed(self):
        report = copy.deepcopy(self.good)
        report["sources"]["symplectic_rf.py"]="c"*64
        self.assertEqual(self.assess([report])["instances"][0]["status"],"other_scope_candidates")
        self.request["registry"][0].update(arity=1,table=[0,1])
        self.request["nodes"][0]["args"]=[{"input":"a"}]
        self.assertEqual(self.assess([self.good])["instances"][0]["status"],"measurement_needed")

    def test_bad_artifact_fails_closed(self):
        with patch.object(D,"import_artifact",side_effect=ValueError("bad replay")):
            with self.assertRaisesRegex(ValueError,"bad replay"):
                M.assess_request(self.request,["raw.json"])
        with self.assertRaises(ValueError):
            M.assess_request(self.request,[],required_context={})


if __name__ == "__main__":
    unittest.main()
