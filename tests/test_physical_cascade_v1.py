"""Focused checks for the isolated cascade pilot (run directly)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from experiments import physical_cascade_v1 as C


def test_path_and_cut_are_exact():
    for depth in C.DEPTHS:
        path = C.path_nodes(depth)
        assert path[0] == C.SOURCE and path[-1] == C.OUT
        assert len(path) == depth+1 and len(set(path)) == len(path)
        live, cut = C.edges(depth,"live"), C.edges(depth,"cut")
        assert len(live) == depth and len(cut) == depth-1
        assert set(cut) < set(live)


def test_only_source_is_driven_and_edges_are_explicit():
    for candidate in C.CANDIDATES:
        for arm in C.ARMS:
            s, fixed, gain = C.build(0,4,candidate,arm)
            assert torch.where(s.sensory_mask)[0].tolist() == [C.SOURCE]
            posts, pres = torch.where(s.W!=0)
            assert set(zip(pres.tolist(),posts.tolist())) == set(C.edges(4,arm))
            assert all(float(s.W[post,pre])==2. for pre,post in C.edges(4,arm) if pre==C.SOURCE)
            assert len(fixed) == (sum(pre!=C.SOURCE for pre,post in C.edges(4,arm)) if gain is not None else 0)


def test_windows_and_decision():
    windows = [C.window(t) for t in range(3*C.MEASURE+2*C.SETTLE)]
    for k in ("quiet","on","recovery"):
        assert windows.count(k)==C.MEASURE
    assert C.classify({"quiet":0,"on":6,"recovery":5},"live")==([0,1,0],True)
    assert not C.classify({"quiet":0,"on":6,"recovery":6},"live")[1]
    assert C.classify({"quiet":0,"on":0,"recovery":0},"cut")[1]


def test_real_substrate_cut_and_replay():
    torch.set_num_threads(1)
    cut = C.execute(0,2,"native2","cut",.85,0.)
    assert cut["output_counts"]=={"quiet":0,"on":0,"recovery":0}
    assert cut["counts"]["on"][C.SOURCE]>=C.MIN_SPIKES
    a = C.execute(0,1,"native2","live",.85,0.)
    b = C.execute(0,1,"native4","live",.85,0.)
    assert a["counts"]==b["counts"]
    assert a==C.execute(0,1,"native2","live",.85,0.)


def test_summary_rejects_missing_pair():
    row = dict(depth=1,candidate="native2",seed=0,amplitude=.4,phase=0.,arm="live")
    try:
        C.summarize([row])
    except ValueError:
        return
    raise AssertionError("missing control accepted")


if __name__ == "__main__":
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
