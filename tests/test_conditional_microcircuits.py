"""Exact reference model regression checks; standard library only."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.conditional_microcircuits import *


def test_all_sixteen_two_input_functions():
    tables={tuple(c.evaluate((a,b,0,0)) for a,b in itertools.product((0,1),repeat=2))
            for c in primitive_candidates()}
    assert len(tables)==16, len(tables)


def test_fork_is_function_preserving_and_pruning_is_exact():
    c=Circuit((Gate("g","and",("a","b")),Gate("o","or",("g","g")),
               Gate("unused","xor",("n","e"))),"o")
    f=fork_for_consumer(c,"g","o","copy")
    assert f.cost()==c.cost()+1
    assert f.table()==c.table()
    assert prune(f).table()==f.table()
    assert simplify(f).table()==f.table()
    assert simplify(f).cost()==1


def test_exception_needs_extra_line():
    c=injected("and","a","and","xor")
    base=Circuit((Gate("out","and",("a","b")),),"out")
    for row in DOMAIN:
        if row[2:]!=(1,1):
            assert c.evaluate(row)==base.evaluate(row)
    assert c.evaluate((0,1,1,1))!=base.evaluate((0,1,1,1))
    assert c.evaluate((1,1,1,1))!=base.evaluate((1,1,1,1))
    assert simplify(c).table()==c.table()


def test_learning_and_grid():
    r=run()
    assert r["normal_model"]["train_errors"]==0
    assert r["normal_model"]["test_errors"]==2
    assert r["verified_model"]["train_errors"]==0
    assert r["verified_model"]["test_n"]==0
    assert r["verified_model"]["gates"]==3
    assert all(f["learned_mismatches"]==0 for f in r["grid"]["frames"])
    assert any(f["base_mismatches"]>0 for f in r["grid"]["frames"])


def test_demorgan_contracts_to_and():
    c=Circuit((Gate("na","not",("a",)),Gate("nb","not",("b",)),
               Gate("g","or",("na","nb")),Gate("out","not",("g",))),"out")
    assert simplify(c).cost()==1
    assert simplify(c).table()==c.table()


def test_partial_hypothesis_ambiguity():
    r=run()
    h=r["consistent_partial_hypotheses"]
    assert len(h)>=2
    assert r["discriminating_unobserved_rows"][0]["predict_zero"]>0
    assert r["discriminating_unobserved_rows"][0]["predict_one"]>0


def test_rejects_invalid_graph():
    try:
        Circuit((Gate("x","and",("missing","a")),),"x")
    except ValueError:
        return
    raise AssertionError("invalid graph accepted")


if __name__=="__main__":
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
