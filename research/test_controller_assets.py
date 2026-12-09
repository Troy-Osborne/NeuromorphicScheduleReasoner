import copy
import tempfile
import unittest
from pathlib import Path
from research import controller_assets as S, capability_injection as I, adapter_contract as A


def fixture():
    return dict(campaign=S.CAMPAIGN,scope="synthetic scalar control only",
                results=[dict(id=i,scores=S.evaluate(i)) for i in range(64)])


def manifest(project):
    return dict(schema=A.MANIFEST,project=project,revision="v1",ports=[],
                capabilities=[dict(id="step",description="Synthetic tick",max_seconds=1,
                    max_memory_mib=16,max_artifact_bytes=1024)])


class Assets(unittest.TestCase):
    def test_asset(self):
        data=fixture()
        asset=S.build_asset(data)
        self.assertEqual(asset["execution_authority"],"none")
        self.assertLess(sum(asset["evaluation_scores"]),sum(asset["baseline_evaluation_scores"]))
        data["results"].reverse()
        self.assertEqual(asset,S.build_asset(data))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(S.store(Path(d),asset),S.store(Path(d),asset))
    def test_reject(self):
        for edit in ("partial","forged","duplicate"):
            data=fixture()
            if edit=="partial": data["results"].pop()
            elif edit=="forged": data["results"][0]["scores"][0]+=1
            else: data["results"][1]=data["results"][0]
            with self.assertRaises(ValueError): S.build_asset(data)

    def test_injection(self):
        a,b=manifest("controller"),manifest("flight")
        x,y=(A.content_id(a),"step"),(A.content_id(b),"step")
        result=I.resolve([a,b],{x,y},y,{y:[x]})
        self.assertEqual([v["project"] for v in result["order"]],["controller","flight"])
        self.assertEqual(result["execution_authority"],"none")
        for grants,deps in (({y},{y:[x]}),({x,y},{x:[y],y:[x]})):
            with self.assertRaises(ValueError): I.resolve([a,b],grants,y,deps)
        b["revision"]="v2"
        with self.assertRaises(ValueError): I.resolve([a,b],{x,y},y,{y:[x]})

    def test_ports(self):
        src=dict(id="out",direction="output",encoding="int",shape=[],unit="ticks",
                 clock="simulation_tick",missing="reject")
        dst=dict(src,id="in",direction="input")
        self.assertEqual(I.bind_ports(src,dst)["status"],"compatible_declarations_only")
        with self.assertRaises(ValueError): I.bind_ports(src,dict(dst,unit="seconds"))


if __name__=="__main__": unittest.main()
