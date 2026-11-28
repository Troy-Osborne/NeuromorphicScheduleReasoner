"""Regression tests for the controlled frequency-shift task harness."""
import copy
from pathlib import Path

import torch

from symplectic_rf import CASTE_CON, CASTE_ERA
from experiments.frequency_shift_task import decode_frequency
from experiments.frequency_shift_evidence import PHASES, PROTOCOL, TARGETS, validate_results
from experiments.experiment_batch import read


def test_task_readout_uses_measured_response_not_node_creation():
    amplitudes = torch.tensor([0.1, 0.9, 0.2])
    carriers = torch.tensor([45.0, 54.0, 48.0])
    alpha = torch.ones(3)
    caste = torch.tensor([CASTE_CON, CASTE_CON, CASTE_ERA])
    prediction, scores = decode_frequency(amplitudes, carriers, alpha, caste)
    assert prediction == 54
    assert scores["54"] > scores["45"]


def test_task_readout_does_not_award_dead_or_unallocated_nodes():
    amplitudes = torch.tensor([100.0, 0.1, 0.0])
    carriers = torch.tensor([54.0, 45.0, 54.0])
    alpha = torch.tensor([0.0, 1.0, 1.0])
    caste = torch.tensor([CASTE_CON, CASTE_CON, CASTE_ERA])
    prediction, scores = decode_frequency(amplitudes, carriers, alpha, caste)
    assert prediction == 45
    assert scores["54"] == 0.0


def test_task_readout_maps_intermediate_forks_to_nearest_task_class():
    amplitudes = torch.tensor([0.2, 0.8])
    carriers = torch.tensor([48.0, 51.0])
    alpha = torch.ones(2)
    caste = torch.full((2,), CASTE_CON)
    prediction, scores = decode_frequency(amplitudes, carriers, alpha, caste)
    assert prediction == 54
    assert scores["54"] > scores["45"]


def test_midpoint_excluded_from_both_pools():
    prediction, scores = decode_frequency(torch.tensor([100.0, 0.2, 0.8]),
        torch.tensor([49.5, 45., 54.]), torch.ones(3), torch.full((3,), CASTE_CON))
    assert prediction == 54
    assert abs(scores["45"] - .2) < 1e-6 and abs(scores["54"] - .8) < 1e-6


def test_silent_and_tied_pools_abstain():
    carriers = torch.tensor([45., 54.])
    alpha = torch.ones(2)
    caste = torch.full((2,), CASTE_CON)
    for values in ([0.,0.],[.5,.5]):
        prediction, _ = decode_frequency(torch.tensor(values), carriers, alpha, caste)
        assert prediction is None


def evidence_example():
    manifest = read(Path(__file__).resolve().parent / "experiments/manifests/frequency_shift_r1_v3.json")
    condition = "no_fork_shift"
    configuration = {**manifest["common_config"], **manifest["conditions"][condition]}
    manifest["seeds"] = [0]
    manifest["conditions"] = {condition: manifest["conditions"][condition]}
    probes = [
        {"target_hz": target, "phase_offset_rad": phase, "prediction_hz": 45,
         "correct": target == 45, "abstained": False, "pool_rms": {"45": 1.0, "54": 0.0}}
        for target in TARGETS for phase in PHASES
    ]
    result = {
        "schema_version": 3, "protocol": PROTOCOL, "condition": condition, "seed": 0,
        "source_sha256": manifest["source_sha256"], "config": configuration,
        "outcome": {"probes": probes, "abstentions": 0, "balanced_accuracy": 0.5,
                    "task_reward": 0.5, "accuracy_by_target_hz": {"45.0": 1.0, "54.0": 0.0},
                    "forks_created": 0, "final_live_con_nodes": 21},
    }
    return manifest, result


def test_frequency_evidence_validates_complete_grid():
    manifest, result = evidence_example()
    result["outcome"]["probes"].reverse()
    summary = validate_results(manifest, [result])
    assert summary["records"] == 1 and summary["probes"] == 4
    assert summary["conditions"]["no_fork_shift"]["correct_45_hz"] == 2
    assert summary["conditions"]["no_fork_shift"]["correct_54_hz"] == 0


def test_frequency_evidence_rejects_incomplete_or_conflicting_results():
    manifest, result = evidence_example()
    wrong_source = copy.deepcopy(result)
    wrong_source["source_sha256"]["symplectic_rf.py"] = "0" * 64
    wrong_config = copy.deepcopy(result)
    wrong_config["config"]["post_ticks"] -= 1
    wrong_probe = copy.deepcopy(result)
    wrong_probe["outcome"]["probes"][0]["phase_offset_rad"] = 0.1
    wrong_prediction = copy.deepcopy(result)
    wrong_prediction["outcome"]["probes"][0]["prediction_hz"] = 54
    wrong_accuracy = copy.deepcopy(result)
    wrong_accuracy["outcome"]["balanced_accuracy"] = 1.0
    for rows, message in (
        ([], "missing condition and seed"),
        ([result, result], "duplicate condition and seed"),
        ([wrong_source], "source fingerprints differ"),
        ([wrong_config], "configuration differs"),
        ([wrong_probe], "frequency/phase"),
        ([wrong_prediction], "classification mismatch"),
        ([wrong_accuracy], "disagree with probes"),
    ):
        try:
            validate_results(manifest, rows)
        except ValueError as exc:
            assert message in str(exc)
        else:
            raise AssertionError(f"accepted invalid frequency evidence: {message}")


if __name__ == "__main__":
    import sys
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
