"""CPU-only, in-process shadow snapshots for the RF substrate.

This is an exact continuation of a captured state, not a cold probe reset.
No serialization or untrusted checkpoint loading. Single-threaded execution:
Python, NumPy and Torch default RNGs are process-global. External generators,
GPU state, arbitrary attached callbacks and backend settings are out of scope.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
import random
import struct
from contextlib import contextmanager
import numpy as np
import torch


def fingerprint(value):
    """Type-tagged digest of supported state; preserve object/storage aliases.

    Tensor logical values, shape, dtype, stride, offset and storage extent are
    hashed, not pointer addresses. Unused bytes outside logical views are not
    included. Reject unsupported types rather than silently omitting state.
    """
    h = hashlib.sha256()
    objects, storages = {}, {}

    def put(data):
        h.update(struct.pack('>Q', len(data)))
        h.update(data)

    def visit(v):
        t = type(v)
        put((t.__module__ + '.' + t.__qualname__).encode())
        if v is None:
            return
        if t in (bool, int, str):
            put(str(v).encode()); return
        if t is float:
            put(struct.pack('>d', v)); return
        if t in (torch.device, torch.dtype):
            put(str(v).encode()); return
        if t not in (dict, list, tuple, torch.Tensor, np.ndarray):
            raise TypeError('unsupported snapshot value: ' + str(t))
        # Only mutable objects can introduce aliases affecting continuation.
        if t is not tuple:
            if id(v) in objects:
                put(b'ref'); put(str(objects[id(v)]).encode()); return
            objects[id(v)] = len(objects)
        if t is dict:
            # Preserve insertion order: a loop over state may depend on it.
            put(str(len(v)).encode())
            for k, item in v.items():
                if type(k) not in (str, int):
                    raise TypeError('unsupported snapshot dictionary key')
                visit(k); visit(item)
        elif t in (list, tuple):
            put(str(len(v)).encode())
            for item in v:
                visit(item)
        elif t is np.ndarray:
            if v.dtype.hasobject or not v.flags.c_contiguous or not v.flags.owndata:
                raise TypeError('unsupported NumPy array storage')
            visit(v.dtype.str); visit(v.shape); put(v.tobytes())
        else:
            if v.device.type != 'cpu' or v.layout != torch.strided or v.requires_grad or v.is_quantized:
                raise TypeError('snapshot requires dense CPU tensors without gradients')
            if v.is_conj() or v.is_neg():
                raise TypeError('conjugate/negative tensor view unsupported')
            storage = v.untyped_storage()
            # _cdata identifies shared storage in this process only; assign a
            # traversal-local index, not a machine-dependent pointer digest.
            key = storage._cdata
            if key not in storages:
                storages[key] = len(storages)
            visit(str(v.dtype)); visit(tuple(v.shape)); visit(tuple(v.stride()))
            visit(v.storage_offset()); visit(storage.nbytes()); visit(storages[key])
            put(v.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes())

    visit(value)
    return h.hexdigest()


def state_hash(substrate):
    return fingerprint((type(substrate).__module__, type(substrate).__qualname__, vars(substrate)))


def rng_state():
    return (random.getstate(), np.random.get_state(), torch.random.get_rng_state())


def restore_rng(state):
    random.setstate(state[0]); np.random.set_state(state[1]); torch.random.set_rng_state(state[2])


class ShadowSnapshot:
    def __init__(self, substrate):
        if getattr(substrate, 'device', None) != torch.device('cpu'):
            raise ValueError('only CPU snapshots supported')
        self.state_sha256 = state_hash(substrate)
        self._baseline = deepcopy(substrate)
        self._rng = deepcopy(rng_state())
        self.rng_sha256 = fingerprint(self._rng)
        if state_hash(self._baseline) != self.state_sha256:
            raise ValueError('deepcopy did not preserve snapshot state/aliases')

    @contextmanager
    def branch(self):
        """Independent clone + captured RNG; restore caller RNG even on error."""
        caller = rng_state()
        try:
            if state_hash(self._baseline) != self.state_sha256 or fingerprint(self._rng) != self.rng_sha256:
                raise ValueError('snapshot integrity changed')
            trial = deepcopy(self._baseline)
            if state_hash(trial) != self.state_sha256:
                raise ValueError('clone differs from snapshot')
            restore_rng(self._rng)
            yield trial
        finally:
            restore_rng(caller)

    def execute(self, intervention, workload):
        """Call intervention then workload; return measurement and actual hashes.

        A stochastic intervention may consume RNG, so record the post-action
        RNG separately; common random numbers after intervention are not assumed.
        Both callbacks must be trusted, synchronous, and not change globals other
        than the supported RNGs. Exceptions propagate; no success receipt.
        """
        with self.branch() as trial:
            before = state_hash(trial)
            before_rng = fingerprint(rng_state())
            intervention(trial)
            after_action = state_hash(trial)
            after_action_rng = fingerprint(rng_state())
            measurement = workload(trial)
            return measurement, dict(initial_state=before, initial_rng=before_rng,
                intervention_state=after_action, intervention_rng=after_action_rng,
                final_state=state_hash(trial), final_rng=fingerprint(rng_state()))
