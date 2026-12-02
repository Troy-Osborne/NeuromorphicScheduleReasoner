import copy
import shutil
import unittest
from unittest.mock import patch
from supervisor import reciprocal_exchange as E, neural_bridge as N


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.m,self.s,self.b,self.f=[N.read(E.HERE/"examples"/(x+".json"))
                                  for x in ("model","session","codebook","frame")]
        self.p=dict(schema="nsr.exchange_policy/1",revision="test",grants=[])
        self.g=dict(id="g1",binding={k:self.s[k] for k in N.BINDINGS},
                    context="lab",action="query",decision="allow",reason="Fixture")

    def test_unknown_does_not_dispatch(self):
        with patch.object(E,"dispatch") as call:
            result=E.exchange(self.m,self.s,self.b,self.f,self.p,"lab")
            self.assertEqual(result["received_code"],"unresolved")
            call.assert_not_called()

    def test_deny_overrides_allow(self):
        self.p["grants"]=[self.g,dict(self.g,id="g2",decision="deny")]
        with patch.object(E,"dispatch") as call:
            result=E.exchange(self.m,self.s,self.b,self.f,self.p,"lab")
            self.assertEqual(result["received_code"],"denied")
            self.assertEqual(len(result["authority"]["witnesses"]),2)
            call.assert_not_called()

    def test_ambiguous_abstains(self):
        self.f["windows"][0][1]=12
        with patch.object(E,"dispatch") as call:
            result=E.exchange(self.m,self.s,self.b,self.f,self.p,"lab")
            self.assertEqual(result["received_code"],"abstain")
            call.assert_not_called()

    def test_binding_and_ambiguity(self):
        for code in E.CHANNELS:
            encoded=E.encode_reply(self.s,"r",code)
            self.assertEqual(E.decode_reply(encoded,self.s,"r"),code)
            with self.assertRaises(ValueError): E.decode_reply(encoded,self.s,"other")
        encoded=E.encode_reply(self.s,"r","both")
        encoded["counts"][0]=12
        self.assertEqual(E.decode_reply(encoded,self.s,"r"),"abstain")

    def test_mismatched_reply_rejected(self):
        self.p["grants"]=[self.g]
        with patch.object(E,"dispatch",return_value={"status":"ok","result":{"truth":"supported"}}):
            with self.assertRaises(ValueError):
                E.exchange(self.m,self.s,self.b,self.f,self.p,"lab")

    def test_reinterpret_parent_and_identity(self):
        parent=E.exchange(self.m,self.s,self.b,self.f,self.p,"lab")
        new=E.reinterpret(parent,self.s,self.b,"new")
        self.assertEqual(new["windows"],self.f["windows"])
        with self.assertRaises(ValueError):
            E.reinterpret(parent,dict(self.s,organism="other"),self.b,"new")
        modified=copy.deepcopy(parent);modified["context"]="changed"
        with self.assertRaises(ValueError):
            E.reinterpret(modified,self.s,self.b,"new")

    @unittest.skipUnless(shutil.which("swipl"),"SWI-Prolog required")
    def test_actual_round_trip(self):
        d=E.demo()
        self.assertEqual([r["received_code"] for r in d["records"]],
                         ["supported","denied","unresolved","abstain","unknown"])
        a,b=d["records"][0],d["records"][-1]
        self.assertEqual(a["raw_windows_sha256"],b["raw_windows_sha256"])
        self.assertNotEqual(a["interpretation"],b["interpretation"])
        self.assertEqual(b["reply"]["result"]["hypotheses"][0]["id"],"h1")
        self.assertTrue(all(r["execution_status"]=="not_authorized" for r in d["records"]))


if __name__=="__main__": unittest.main()
