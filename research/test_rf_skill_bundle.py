"""Portable bundle and compiler binding regression tests, data-only fixtures."""
import copy
import unittest
from pathlib import Path
from research import rf_skill_bundle as L,rf_teacher_transfer as R
from research import pretrained_network as P,adapter_contract as A
from research.test_pretrained_network import fixture

def teacher():
    n=fixture()
    return dict(schema="nsr.skill_asset/1",kind="pretrained_signed_rate_network",
        scope="learned_development_only",network=n,network_sha256=A.content_id(n),
        evaluation=P.verify(n),physical_status="unknown",execution_authority="none",
        interface=dict(inputs=["x","y"],input_range=[-1,1],output="class_probability_or_rate",
                       output_range=[0,1],encoding="float",clock="event_sequence"))

class Tests(unittest.TestCase):
    def test_teacher(self):
        s=teacher();self.assertEqual(L.teacher_check(s)["registry_entry"]["table"],[0,0,1,1])
        s["execution_authority"]="live"
        with self.assertRaises(ValueError):L.teacher_check(s)
    def test_bundle_scope(self):
        with self.assertRaises(ValueError):L.verify(dict(schema=L.SCHEMA))
    def test_manifest_environment(self):
        s=teacher()
        cfg=dict(schema=R.SCHEMA,scope=L.SCOPE,teacher_skill_sha256=A.content_id(s),
            teacher=P.probe(s["network"]),weights=[list(w) for w in R.WEIGHTS],
            training=[list(x) for x in R.TRAIN],confirmation=[list(x) for x in R.CHECK],
            profile="full",source_sha256=R.pins(),environment=dict(python="test",torch="test",numpy="test",platform="test",threads=1),
            physical_status="unknown",execution_authority="none")
        L.checked_config(cfg,s)
        cfg["confirmation"]=cfg["training"]
        with self.assertRaises(ValueError):L.checked_config(cfg,s)
if __name__=="__main__":unittest.main()
