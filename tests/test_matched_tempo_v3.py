"""Focused numerical and paired-comparison tests for V3."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch
from experiments import matched_tempo_v3 as M
from experiments import tempo_reference_baselines as B


def test_v2_signals_preserved_and_snr_measured():
    x,y,snr,sp,np=M.dataset(0,-10.,333,128)
    a,b=B.make_signals(128,-10.,333,torch.Generator().manual_seed(10*10+900+333))
    assert torch.equal(x,a) and torch.equal(y,b)
    assert abs(float(10*torch.log10(sp.sum()/np.sum()))+10)<.3
    assert snr.std()>0


def test_active_mask_and_exact_engine_recurrence():
    torch.set_num_threads(1)
    s=M.R.build_reservoir(0)
    assert int(M.active_nodes(s).sum())==21 and s.N==256
    x,_,_,_,_=M.dataset(0,-10.,40,2)
    for routing in ("broadcast","anchors"):
        s.input_routing=routing
        expected=M.linear_trajectory(s,x,.05)
        actual,_=M.native_trajectory(s,x,.05,"linear_engine_check")
        torch.testing.assert_close(actual,expected,rtol=1e-5,atol=1e-6)
        assert M.quadrature_features(actual).shape==(2,84)
    assert M.linear_poles(s)["max_radius"]<1


def test_finite_window_projection_and_intercept():
    t=torch.arange(100)/1000.
    x=torch.stack([(2*torch.pi*f*t+.7).sin() for f in B.CLASSES_HZ])
    assert M.projection_scores(x).argmax(1).tolist()==list(range(4))
    features=torch.zeros(8,4); y=torch.tensor([2,2,2,2,1,0,3,1])
    assert M.ridge_predict(features,y,features[:2],1.).tolist()==[2,2]


def test_identical_trained_initialisation():
    state=M.paired_model(3,4)
    a=M.new_model(state,4,False); b=M.new_model(state,4,True)
    assert M.tensor_hash(a.state_dict())==M.tensor_hash(b.state_dict())==M.tensor_hash(state)
    with torch.no_grad(): a.W.add_(1.)
    assert M.tensor_hash(a.state_dict())!=M.tensor_hash(state)
    assert M.tensor_hash(b.state_dict())==M.tensor_hash(state)


def test_small_paired_runs():
    torch.set_num_threads(1)
    a=M.fixed_run(0,-10.,40,12,6,.05)
    b=M.trained_run(0,-10.,40,12,6,4,1,[.003])
    assert a["data_sha256"]==b["data_sha256"] and a["test_sha256"]==b["test_sha256"]
    for row in (a,b):
        for r in row["results"].values():
            assert len(r["predictions"])==6
            assert r["correct"]==sum(p==y for p,y in zip(r["predictions"],row["labels"][12:]))
    assert len({a["results"][k]["features"] for k in ("linear","uncoupled_spiking","native")})==1
    assert b["results"]["trained_linear"]["initial_sha256"]==b["results"]["trained_tanh"]["initial_sha256"]


if __name__=="__main__":
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
