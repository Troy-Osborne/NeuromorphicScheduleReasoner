import copy
import shutil
import unittest
from supervisor import extension_review as X, reciprocal_exchange as E, neural_bridge as N

class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.m,self.s=[N.read(E.HERE/"examples"/(x+".json")) for x in ("model","session")]
        self.g=dict(id="new",query_prefix=["seek"],describe_prefix=["catalogue"],
                    signal_prefix=["note"],proposal_prefix=["draft"],queryable=["supports"])
    def test_parent_unchanged(self):
        old=copy.deepcopy(self.m)
        p=X.proposal(self.m,self.g,"v2","author","Test")
        self.assertEqual(old,self.m)
        self.assertEqual(p["candidate"]["grammars"][:-1],self.m["grammars"])
        self.assertEqual(p["execution_status"],"blocked")
    def test_invalid_descriptors(self):
        for g in (dict(self.g,id="demo_v1"),dict(self.g,queryable=["invented"]),
                  dict(self.g,signal_prefix=["seek"]),dict(self.g,code="assertz(x)")):
            with self.assertRaises(ValueError):X.proposal(self.m,g,"v2","author","Test")
    def test_tampered_child(self):
        p=X.proposal(self.m,self.g,"v2","author","Test")
        p["candidate"]["facts"]=[]
        p["id"]=E.digest({k:v for k,v in p.items() if k!="id"})
        with self.assertRaises(ValueError):X.validate(self.m,p,self.s)
    @unittest.skipUnless(shutil.which("swipl"),"SWI-Prolog required")
    def test_real_validation_and_review(self):
        p=X.proposal(self.m,self.g,"v2","author","Test")
        v=X.validate(self.m,p,self.s)
        self.assertEqual(len(v["checks"]),2)
        r=X.review(self.m,p,v,self.s,"fixture-reviewer","retain","Descriptor only")
        self.assertEqual(r["activation"],"not_performed")
        v["checks"].pop()
        with self.assertRaises(ValueError):X.review(self.m,p,v,self.s,"fixture-reviewer","retain","Test")
if __name__=="__main__":unittest.main()
