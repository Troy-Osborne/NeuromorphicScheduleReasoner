import sqlite3
import unittest
from workbench import design_worlds as D


class DesignWorlds(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:",isolation_level=None)
        self.addCleanup(self.db.close)
        D.initialize(self.db)
        self.goal=D.declare(self.db,"Carry",[int(i.bit_count() >= 2) for i in [v>>1 for v in range(16)]])["id"]

    def route(self,part,parent=None):
        return D.propose(self.db,self.goal,parent,part,"Compare output to carry",
                         [dict(part=part,inputs=["a","b","n"])])["id"]

    def test_alternatives_and_idempotent_checks(self):
        a=self.route("full_adder_carry")
        b=self.route("full_adder_sum",a)
        self.assertIsNone(D.inspect(self.db,self.goal)["discriminator"])
        for world in [a,b]:
            self.assertEqual(D.check(self.db,world),D.check(self.db,world))
        report=D.inspect(self.db,self.goal)
        self.assertEqual(self.db.execute("SELECT count(*) FROM wb_design_checks").fetchone()[0],2)
        self.assertEqual(report["worlds"][0]["evidence"]["result"]["mismatch_indices"],[])
        self.assertEqual(report["worlds"][1]["parent"],a)
        self.assertEqual(report["discriminator"]["outputs"],[[a],[b]])
        foreign=D.declare(self.db,"Other",[0]*16)["id"]
        with self.assertRaises(ValueError):
            D.propose(self.db,foreign,a,"foreign","no cross-object edges",[])

    def test_future_reference_rejected(self):
        with self.assertRaises(ValueError):
            D.propose(self.db,self.goal,None,"cycle","bad",[dict(part="not",inputs=["s1"])])

    def test_multiple_inputs_equivalent_routes_and_unchecked_route(self):
        keys={}
        for part in ("and","xor","half_adder_sum","equal","nand"):
            key=D.propose(self.db,self.goal,None,part,"Compare alternatives",
                          [dict(part=part,inputs=["a","b"])])["id"]
            keys[part]=key
            if part!="nand":
                D.check(self.db,key)
        result=D.inspect(self.db,self.goal)
        panel=result["comparison_panel"]
        self.assertEqual(result["discriminator"],panel["steps"][0])
        self.assertGreater(len(panel["steps"]),1)
        self.assertEqual(sum(s["pairs"] for s in panel["steps"]),5)
        self.assertIn([keys["xor"],keys["half_adder_sum"]],panel["groups"])
        self.assertEqual(panel["excluded"][0]["reason"],"awaiting_test")
        self.assertEqual(panel,D.inspect(self.db,self.goal)["comparison_panel"])
