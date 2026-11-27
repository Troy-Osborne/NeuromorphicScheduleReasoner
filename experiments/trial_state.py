"""Independent deterministic fast-loop trials from a fixed baseline.

Clone the complete substrate and clear transient probe state. W, G, eligibility,
topology and developmental state are retained at the initial baseline; G and
eligibility may evolve inside a trial. This is not an RNG-aware checkpoint
for stochastic developmental execution.
"""
from copy import deepcopy


def independent_probe(baseline):
    trial = deepcopy(baseline)
    for name in ("x", "y", "demod_c", "demod_s", "ref_phase", "x_history",
                 "I_history", "phase_history", "dev_tick_spike_ring",
                 "dev_tick_had_spike", "refract_ticks", "spike_ring",
                 "delivered_spikes", "local_error", "_err_accum"):
        getattr(trial, name).zero_()
    trial._err_count = 0
    trial.ring_head = 0
    return trial
