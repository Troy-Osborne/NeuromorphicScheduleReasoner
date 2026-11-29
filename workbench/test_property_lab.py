import copy
import tempfile
import unittest
from pathlib import Path

from workbench import apparatus, property_lab as lab, typed_graph


class PropertyLabTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = apparatus.open_db(Path(temp.name) / "lab.sqlite")
        self.addCleanup(self.db.close)
        self.templates = lab.catalog(self.db)["templates"]

    def test_frozen_witness_and_replay(self):
        scripts = list(self.templates.values())
        batch = lab.run_batch(self.db, scripts)
        self.assertEqual(batch, lab.run_batch(self.db, scripts))
        self.assertEqual(len(lab.catalog(self.db)["runs"]), 2)
        for script, ident in zip(scripts, batch["run_ids"]):
            run = lab.read_run(self.db, ident)
            self.assertEqual(run["script"], script)
            failed = [r for r in run["rows"] if not r["equal"]]
            if script["algebra"] == "octonion":
                self.assertEqual([(r["case"], r["property"]) for r in failed], [(0, "associativity")])
                self.assertEqual(failed[0]["left"][7], 1)
                self.assertEqual(failed[0]["right"][7], -1)
                followup = lab.followup(self.db, ident)
                self.assertEqual(followup["parent"], ident)
                self.assertEqual(lab.run_batch(self.db, followup["scripts"])["comparisons"], 2)
            else:
                self.assertEqual(failed, [])

    def test_atomic_rejection(self):
        good = self.templates["octonion"]
        bad = copy.deepcopy(good)
        bad["operands"][0][2] = [True]
        with self.assertRaisesRegex(ValueError, "Script 2"):
            lab.run_batch(self.db, [good, bad])
        self.assertEqual(lab.catalog(self.db)["runs"], [])

    def test_typed_edges_and_persistence(self):
        operands = self.templates["octonion"]["operands"][0]
        graph = [dict(op="x", inputs=[]), dict(op="equal", inputs=[0, 0])]
        result = typed_graph.save(self.db, graph, operands, "octonion")
        self.assertIs(result["value"], True)
        self.assertEqual(typed_graph.graph_list(self.db)[0]["nodes"], graph)
        for links in ([0, 1], [0, 2], [-1, 0], [True, 0]):
            with self.assertRaises(ValueError):
                typed_graph.execute(graph + [dict(op="add", inputs=links)], operands, "octonion")
