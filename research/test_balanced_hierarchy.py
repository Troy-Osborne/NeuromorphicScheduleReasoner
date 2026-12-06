import tempfile
import unittest
from pathlib import Path
from research import balanced_hierarchy as h


def fixture(width, seed, amp, mode):
    edges, _, n=h.topology(width)
    def trial(key):
        bits,arm=key.split("-")
        counts=[8*int(c) for c in bits.ljust(h.ANCHORS,"0")]+[0]*(n-h.ANCHORS)
        for i,(pre,post) in enumerate(edges):
            if post==n-1 and arm==("left" if i==len(edges)-2 else "right"):
                continue
            counts[post]=max(counts[post],counts[pre])
        return dict(counts=counts,recovery=[0]*n,clamp_ticks=[0]*n,output_count=counts[-1],
                    state=dict(initial_state="fixture",initial_rng="fixture"))
    return trial


class HierarchyTests(unittest.TestCase):
    def test_recursive_transfer_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            args=(folder,0,.85,"fixed8")
            result=h.context(*args,factory=fixture,checkpoint=lambda _:None)
            self.assertEqual((result["width"],result["rows"],result["status"]),(8,768,"scoped_grid_passed"))
            def forbidden(*args): self.fail("completed checkpoint was rerun")
            self.assertEqual(h.context(*args,factory=forbidden,checkpoint=lambda _:None),result)

    def test_count_drift_stops_growth(self):
        def drift(width,*args):
            base=fixture(width,*args)
            def trial(key):
                m=base(key)
                if width==4 and key=="1111-live":
                    m["counts"][-1]+=3
                    m["output_count"]+=3
                return m
            return trial
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            result=h.context(folder,0,.85,"fixed8",factory=drift,checkpoint=lambda _:None)
            self.assertEqual(result["status"],"counterexample")
            self.assertEqual(result["failures"][0]["reasons"],["count"])
            self.assertFalse(list(folder.glob("*-8in-*")))

    def test_pause_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            result=h.context(folder,0,.85,"fixed8",factory=fixture,checkpoint=lambda _:None,
                             stop=lambda:True)
            self.assertEqual(result["status"],"paused")
            h.context(folder,0,.85,"fixed8",max_width=2,factory=fixture,checkpoint=lambda _:None)
            p=next(folder.glob("*chunk*.json"))
            p.write_text(p.read_text().replace('"output_count": 8','"output_count": 9'))
            with self.assertRaisesRegex(ValueError,"damaged chunk"):
                h.context(folder,0,.85,"fixed8",max_width=2,factory=fixture,checkpoint=lambda _:None)
