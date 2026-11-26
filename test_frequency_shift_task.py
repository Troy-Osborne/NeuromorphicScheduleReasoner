"""Regression tests for the controlled frequency-shift task harness."""
import torch

from symplectic_rf import CASTE_CON, CASTE_ERA
from experiments.frequency_shift_task import decode_frequency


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


if __name__ == "__main__":
    import sys
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
