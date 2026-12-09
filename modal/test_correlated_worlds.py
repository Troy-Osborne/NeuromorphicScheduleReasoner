import copy
import itertools
import unittest

from modal import composite_contract as C
from modal import partial_composite as P
from modal import correlated_worlds as W
from research import adaptive_partial_campaign as A


def conflict():
    return dict(schema=C.SCHEMA,id="shared-world-conflict",context="synthetic",
        physical_obligations=[], expected_table=[0]*16,
        registry=[dict(key="x",arity=0,table=[None]),
                  dict(key="xor",arity=2,table=[0,1,1,0])],
        nodes=[dict(id="x",key="x",args=[]),
               dict(id="y",key="xor",args=[{"out":"x"},{"input":"a"}])],
        output={"out":"y"})


class WorldsTests(unittest.TestCase):
    def test_joint_conflict(self):
        r=conflict()
        self.assertEqual(P.assess(r,[0,8],rank=False)["verdict"],"unknown")
        result=W.assess(r,[0,8])
        self.assertEqual(result["verdict"],"impossible")
        self.assertIsNone(result["witnesses"]["satisfying"])
        self.assertIsNotNone(result["witnesses"]["violating"])
        self.assertTrue(all(x["possible"]==[0,1] for x in result["rows"]))

    def test_contingent_probe(self):
        result=W.assess(conflict(),[0])
        self.assertEqual(result["verdict"],"contingent")
        self.assertEqual(result["probes"][0]["branches"],["guaranteed","impossible"])
        self.assertIsNotNone(result["witnesses"]["satisfying"])
        self.assertIsNotNone(result["witnesses"]["violating"])

    def test_shared_correlation_above_old_limit(self):
        r=conflict()
        r["registry"][0]=dict(key="x",arity=4,table=[None]*16)
        r["nodes"][0]["args"]=[{"input":p} for p in C.PORTS]
        r["nodes"][1]["args"]=[{"out":"x"},{"out":"x"}]
        self.assertEqual(P.assess(r,rank=False)["verdict"],"unknown")
        result=W.assess(r)
        self.assertEqual(result["verdict"],"guaranteed")
        self.assertEqual(result["relevant_entries"],16)
        self.assertEqual(result["support_entries"],0)

    def test_budget_is_not_proof(self):
        r=W.assess(conflict(),[0,8],node_budget=2)
        self.assertEqual(r["method"],"conservative_fallback")
        self.assertEqual(r["verdict"],"unknown")
        self.assertIsNone(r["witnesses"])
        self.assertEqual(W.assess(conflict(),[0,8],step_budget=1)["verdict"],"unknown")

    def test_independent_exhaustive_completions(self):
        for seed in range(8):
            _,r,rows=A.fixture(seed,6)
            unknown=sorted(P.validate(r))
            outcomes=set()
            possibilities={i:set() for i in rows}
            for bits in itertools.product((0,1),repeat=len(unknown)):
                model=copy.deepcopy(r)
                entries={e["key"]:e for e in model["registry"]}
                for (key,row),bit in zip(unknown,bits):
                    entries[key]["table"][row]=bit
                table=C.execute(model)["observed_table"]
                outcomes.add(int(all(table[i]==r["expected_table"][i] for i in rows)))
                for i in rows:
                    possibilities[i].add(table[i])
            result=W.assess(r,rows)
            self.assertEqual(result["method"],"exact_correlated_bdd")
            self.assertEqual(result["verdict"],W.label(sorted(outcomes)))
            self.assertEqual({x["row"]:set(x["possible"]) for x in result["rows"]},possibilities)
            self.assertEqual(result["physical_status"],"unknown")
            self.assertEqual(result["execution_authority"],"none")

    def test_validation(self):
        for kwargs in (dict(target_rows=[0,0]),dict(target_rows=[True]),dict(node_budget=1)):
            with self.assertRaises(ValueError):
                W.assess(conflict(),**kwargs)


if __name__ == "__main__":
    unittest.main()
