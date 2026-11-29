"""Run physical compartments with separate policing, node budgets and RNG streams."""
from __future__ import annotations

from dataclasses import dataclass
import math
import random

import numpy as np
import torch

from research.shadow_state import ShadowSnapshot, restore_rng, rng_state
from symplectic_rf import CASTE_CON


@dataclass(frozen=True)
class SpikeLink:
    """A declared output spike delivers current to one input one sample later."""

    source: str
    output_slot: int
    destination: str
    input_slot: int
    current: float


class PartitionedSubstrate:
    def __init__(self, compartments, seeds, links=()):
        if not compartments or set(compartments) != set(seeds):
            raise ValueError("Each compartment needs a stable name and a seed")
        states = {}
        for name, substrate in compartments.items():
            if not isinstance(name, str) or not name or type(seeds[name]) is not int:
                raise ValueError("Compartment names must be nonempty and seeds must be integers")
            with ShadowSnapshot(substrate).branch() as private:
                states[name] = private
        if len({s.dt for s in states.values()}) != 1:
            raise ValueError("Compartments need a common sample period")
        links = tuple(links)
        bindings = set()
        for link in links:
            if not isinstance(link, SpikeLink) or link.source == link.destination:
                raise ValueError("Links must declare two distinct compartments")
            try:
                valid = all(type(slot) is int and 0 <= slot < states[name].N
                            and states[name].caste[slot] == CASTE_CON and states[name].sensory_mask[slot]
                            for name, slot in ((link.source, link.output_slot), (link.destination, link.input_slot)))
            except KeyError:
                valid = False
            if not valid or not math.isfinite(link.current):
                raise ValueError("Link must use finite current and declared persistent sensory slots")
            key = (link.source, link.output_slot, link.destination, link.input_slot)
            if key in bindings:
                raise ValueError("Duplicate spike link")
            bindings.add(key)
        self.compartments = states
        self.links = links
        self._previous = {name: torch.zeros(s.N, dtype=torch.bool) for name, s in states.items()}
        self._rng = {name: (random.Random(seed).getstate(), np.random.RandomState(seed % 2**32).get_state(),
                            torch.Generator().manual_seed(seed).get_state())
                     for name, seed in seeds.items()}

    def step(self, drives):
        if set(drives) != set(self.compartments):
            raise ValueError("Provide currents for every compartment")
        currents = {}
        for name, s in self.compartments.items():
            vector = torch.as_tensor(drives[name], device=s.device, dtype=s.x.dtype)
            if vector.shape != s.x.shape or not torch.isfinite(vector).all():
                raise ValueError("Current vectors must be finite and match compartment slot counts")
            currents[name] = vector.clone()
        for link in self.links:
            if self._previous[link.source][link.output_slot]:
                currents[link.destination][link.input_slot] += link.current
        spikes = {name: s.step_oscillators(currents[name], drive_mask=torch.ones_like(s.x))
                  for name, s in self.compartments.items()}
        self._previous = {name: vector.clone() for name, vector in spikes.items()}
        return spikes

    def develop(self, rewards):
        if set(rewards) != set(self.compartments) or any(not math.isfinite(v) for v in rewards.values()):
            raise ValueError("Provide a finite developmental reward for every compartment")
        caller = rng_state()
        outcomes = {}
        try:
            for name, s in self.compartments.items():
                restore_rng(self._rng[name])
                try:
                    outcomes[name] = s.step_metabolism_and_rewrites(
                        s._err_accum / max(1, s._err_count), rewards[name])
                    s._err_accum.zero_()
                    s._err_count = 0
                finally:
                    self._rng[name] = rng_state()
        finally:
            restore_rng(caller)
        return outcomes
