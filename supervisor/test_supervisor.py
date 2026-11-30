import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from supervisor import neural_bridge as N, review_projection as R

HERE=Path(__file__).parent
SWI=shutil.which("swipl")


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.s,self.c,self.f=[N.read(HERE/"examples"/(x+".json")) for x in ("session","codebook","frame")]

    def test_decode_and_abstain(self):
        d=N.decode(self.s,self.c,self.f)
        self.assertEqual(d["request"]["tokens"],["ask","supports","alpha"])
        for w in ([12,12,0,0,0,0],[2,0,0,0,0,0]):
            f=copy.deepcopy(self.f);f["windows"][1]=w
            self.assertEqual(N.decode(self.s,self.c,f)["status"],"abstain")
        f=copy.deepcopy(self.f);f["manifest_sha256"]="c"*64
        with self.assertRaises(ValueError):N.decode(self.s,self.c,f)
        with self.assertRaises(ValueError):N.decode(dict(self.s,revision="next"),self.c,self.f)
        with self.assertRaises(ValueError):N.decode(self.s,dict(self.c,min_gap=3),self.f)

    def test_review_projection_exact_context(self):
        a={"amplitudes":[.4,.85],"seeds":[0,1],"candidates":[{"id":"c03","weights":[1,1],"trials":[
            dict(a=i//2,b=i%2,seed=s,amplitude=amp,arm="live",y=int(i==3) if amp==.4 else int(i>0))
            for amp in (.4,.85) for s in (0,1) for i in range(4)]}]}
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"a.json";p.write_text(json.dumps(a),encoding="utf-8")
            sha=hashlib.sha256(p.read_bytes()).hexdigest()
            review=dict(schema="nsr.scoped_observation_review/1",artifact_sha256=sha,candidate="c03",
                        amplitude=.4,table=[0,0,0,1],review_id="fixture",reason="Synthetic unit fixture")
            report=dict(artifact_sha256=sha,context={"amplitudes":[.4,.85]},sources={})
            # Mock only the existing pinned verifier boundary: not a real artifact audit.
            with patch.object(R.D,"import_artifact",return_value=report) as imp:
                m=R.project(p,review);imp.assert_called_once_with(p)
                self.assertEqual([x["literal"]["sign"] for x in m["facts"]],["neg","neg","neg","pos"])
                self.assertEqual(json.loads(m["context"])["selected_amplitude"],.4)
                self.assertEqual(m["rules"],[])
                with self.assertRaises(ValueError):R.project(p,dict(review,amplitude=.85))
                other=R.project(p,dict(review,amplitude=.85,table=[0,1,1,1]))
                self.assertNotEqual(m["revision"],other["revision"])
                with self.assertRaises(ValueError):R.project(p,dict(review,artifact_sha256="f"*64))


@unittest.skipUnless(SWI,"SWI-Prolog required for cross-language tests")
class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.m=N.read(HERE/"examples/model.json");self.s=N.read(HERE/"examples/session.json")
        self.c=N.read(HERE/"examples/codebook.json");self.f=N.read(HERE/"examples/frame.json")
        self.r=N.decode(self.s,self.c,self.f)["request"]

    def run_request(self,tokens=None,changes=None,model=None,session=None):
        req=copy.deepcopy(self.r)
        if tokens is not None:req["tokens"]=tokens
        if changes:req.update(changes)
        with tempfile.TemporaryDirectory() as t:
            m=Path(t)/"m.json";s=Path(t)/"s.json"
            m.write_text(json.dumps(model or self.m),encoding="utf-8")
            s.write_text(json.dumps(session or self.s),encoding="utf-8")
            result=subprocess.run([SWI,"-q","-s",str(HERE/"protocol.pl"),"--",str(m),str(s)],
                                  input=json.dumps(req),capture_output=True,text=True,timeout=15,check=True)
            reply=json.loads(result.stdout)
            if result.stderr:reply["_test_stderr"]=result.stderr
            return reply

    def test_four_values_and_unseeded_cycle(self):
        for tok,truth in [
            (["ask","supports","alpha"],"supported"),(["ask","ready","beta"],"refuted"),
            (["ask","blocked","alpha"],"both"),(["ask","supports","beta"],"unknown"),
            (["ask","cycle_a"],"unknown")]:
            with self.subTest(tokens=tok):
                r=self.run_request(tok);self.assertEqual(r["status"],"ok",r)
                self.assertEqual(r["result"]["truth"],truth)
        r=self.run_request(["ask","supports","beta"])
        self.assertEqual(r["result"]["hypotheses"][0]["id"],"h1")
        r=self.run_request()
        self.assertTrue(any(x["reason"]["id"]=="r1" for x in r["result"]["support_graph"]))

    def test_describe_signal_propose_only(self):
        r=self.run_request(["describe"])
        self.assertEqual(r["result"]["grammar"],"demo_v1")
        self.assertEqual(self.run_request(["signal","Need a better model"])["result"]["status"],"draft_only")
        for kind in ("grammar","domain","model","definition","action","organism_change","protocol","peer_link"):
            r=self.run_request(["propose",kind,"next","Test first"])
            self.assertEqual(r["result"]["execution_status"],"blocked")

    def test_bad_binding_and_queries(self):
        for tok in (["ask","unknown"],["ask","supports","gamma"],["ask","supports"],
                    ["assertz","ready"],["propose","execute","x","y"],["describe","extra"]):
            self.assertEqual(self.run_request(tok)["status"],"rejected")
        for key in ("revision","organism","manifest_sha256","grammar","domain"):
            self.assertEqual(self.run_request(changes={key:"stale"})["status"],"rejected")
        m=copy.deepcopy(self.m);m["rules"][0]["body"]=[]
        self.assertEqual(self.run_request(model=m)["status"],"rejected")
        m=copy.deepcopy(self.m);m["facts"][0]["review"]=""
        self.assertEqual(self.run_request(model=m)["status"],"rejected")

    def test_declarative_alternate_grammar(self):
        s=dict(self.s,grammar="alternate_v1")
        r=self.run_request(["inspect","supports","alpha"],{"grammar":"alternate_v1"},session=s)
        self.assertEqual(r["status"],"ok",r)
        self.assertEqual(r["result"]["truth"],"supported")
        self.assertEqual(self.run_request(["ask","supports","alpha"],{"grammar":"alternate_v1"},session=s)["status"],"rejected")


if __name__=="__main__":unittest.main()
