import tempfile
from pathlib import Path
import unittest
from research import vps_parallel as P

class Tests(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(P.capacity(2,255,P.MIN_DISK),0)
        self.assertEqual(P.capacity(2,399,P.MIN_DISK),1)
        self.assertEqual(P.capacity(2,400,P.MIN_DISK),2)
        self.assertEqual(P.capacity(1,900,P.MIN_DISK),1)
        self.assertEqual(P.capacity(2,900,P.MIN_DISK-1),0)
    def test_catalog(self):
        self.assertEqual(len(P.jobs("smoke")),2)
        self.assertEqual(len(P.jobs("full")),4)
        self.assertEqual(len({x[0] for x in P.jobs("full")}),4)
        self.assertTrue(all(x[1] in P.TERMINALS for x in P.jobs("full")))
    def test_stop_marker(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/"runs"/"compiler";target.mkdir(parents=True)
            a={"compiler":{"phase":"run"}}
            P.stop_children(a,folder);self.assertFalse((target/"STOP").exists())
            (target/"manifest.json").write_text("{}")
            P.stop_children(a,folder);self.assertTrue((target/"STOP").exists())
if __name__=="__main__":unittest.main()
