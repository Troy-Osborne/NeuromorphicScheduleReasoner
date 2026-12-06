"""Exploratory OR2 -> OR4 -> OR8 physical black-box transfer, with frozen panels."""
import hashlib
import itertools
import json
import math
import random
from pathlib import Path

from research import box_ladder as lab

ANCHORS = 8
ARMS = ("live", "left", "right")
WIDTHS = (2, 4, 8)


def topology(width):
    if width not in WIDTHS:
        raise ValueError("unsupported width")
    level = list(range(width))
    edges, parents = [], []
    next_slot = ANCHORS
    while len(level) > 1:
        new = []
        for a, b in zip(level[::2], level[1::2]):
            edges.extend([(a, next_slot), (b, next_slot)])
            parents.append((a, b))
            new.append(next_slot)
            next_slot += 1
        level = new
    return edges, parents[-1], next_slot


def panel(width, primitive=None, child=None):
    """Predict parent from the previous isolated child and primitive tables."""
    result = {}
    for bits in lab.rows(width):
        for arm in ARMS:
            if width == 2:
                a, b = map(int, bits)
                result[bits+"-"+arm] = dict(bit=int((a if arm != "left" else 0) or
                                                    (b if arm != "right" else 0)))
            else:
                mid = width//2
                a, b = (child[part+"-live"]["output_count"] for part in (bits[:mid], bits[mid:]))
                key = str(int(a >= lab.THRESHOLD and arm != "left")) + str(int(b >= lab.THRESHOLD and arm != "right"))
                count = primitive[key+"-live"]["output_count"]
                result[bits+"-"+arm] = dict(bit=int(count >= lab.THRESHOLD), count=count, children=[a,b])
    return result


def assess(width, expected, observed):
    if set(expected) != set(observed):
        raise ValueError("incomplete measured panel")
    _, children, n = topology(width)
    failures = []
    for key, p in expected.items():
        m = observed[key]
        for field in ("counts", "recovery", "clamp_ticks"):
            if len(m[field]) != n or any(type(v) is not int or v < 0 for v in m[field]):
                raise ValueError("invalid measurement: "+key)
        if m["output_count"] != m["counts"][-1]:
            raise ValueError("invalid output count")
        checks = dict(bit=int(m["output_count"] >= lab.THRESHOLD)==p["bit"],
                      recovery=m["recovery"][-1]<lab.THRESHOLD, unclamped=not any(m["clamp_ticks"]))
        if width > 2:
            checks.update(count=abs(m["output_count"]-p["count"])<=lab.COUNT_MARGIN,
                          children=[m["counts"][i] for i in children]==p["children"])
        if not all(checks.values()):
            failures.append(dict(row=key, reasons=[k for k,v in checks.items() if not v],
                                 predicted=p, observed=m["output_count"]))
    return failures


def physical_trial(width, seed, amp, mode):
    """Same RF dynamics and 45 Hz/decoder as physical_or_v1, eight fixed anchors."""
    import numpy as np
    import torch
    from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
    from research.shadow_state import ShadowSnapshot
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from physical_or_v1 import SETTLE, MEASURE, MODES, MIN_SPIKES
    if MIN_SPIKES != lab.THRESHOLD:
        raise ValueError("decoder drift")
    torch.set_num_threads(1)
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    edges, children, n = topology(width)
    cfg = dict(max_nodes=n,seed_nodes=n,phasor_dim=32,resonant_band_hz=(45,45),
               n_anchors=ANCHORS,input_routing="anchors",damping_mode="bandwidth",
               resonance_bw_hz=3.,telemetry_mode="lazy_provenance",max_axonal_delay_ms=0)
    s = MorphogeneticSubstrate(cfg,device="cpu")
    for i in range(n):
        s._init_con_node(i,45.)
    s.sensory_mask.zero_(); s.sensory_mask[:ANCHORS]=True
    s.W.zero_(); s.G.zero_(); s.elig.zero_()
    weight,gain = MODES[mode]
    for pre,post in edges:
        s.W[post,pre] = 2. if pre<ANCHORS else weight
        s.G[post,pre] = .5
    if not bool((s.caste==CASTE_CON).all()):
        raise RuntimeError("unexpected caste")
    snapshot = ShadowSnapshot(s)

    @torch.no_grad()
    def measure(t, bits):
        counts = torch.zeros(n,dtype=torch.int64)
        recovery = counts.clone(); clamp = counts.clone()
        w = t.W.clone(); drive = torch.zeros(n)
        mask = torch.tensor([int(x) for x in bits.ljust(ANCHORS,"0")],dtype=drive.dtype)
        for tick in range(2*(SETTLE+MEASURE)):
            drive[:ANCHORS] = mask * (amp*math.sin(2*math.pi*45*tick*t.dt) if tick<SETTLE+MEASURE else 0.)
            if gain is not None:
                for pre,post in edges:
                    if pre>=ANCHORS and t.W[post,pre]!=0:
                        t.G[post,pre]=gain
            spikes=t.step_oscillators(drive)
            if SETTLE<=tick<SETTLE+MEASURE: counts+=spikes.long()
            if tick>=2*SETTLE+MEASURE: recovery+=spikes.long()
            clamp+=((t.x.abs()>=.9*t.state_clamp)|(t.y.abs()>=.9*t.state_clamp)).long()
        if not torch.equal(w,t.W):
            raise RuntimeError("weights changed")
        return dict(counts=counts.tolist(),recovery=recovery.tolist(),
                    clamp_ticks=clamp.tolist(),output_count=int(counts[-1]))

    def trial(key):
        bits,arm=key.split("-")
        def intervene(t):
            if arm != "live":
                pre=children[ARMS.index(arm)-1]
                t.W[-1,pre]=t.G[-1,pre]=t.elig[-1,pre]=0.
        m,state=snapshot.execute(intervene,lambda t:measure(t,bits))
        return dict(**m,state=state)
    return trial


def receipt(path, prediction, generate):
    """Resume only if a complete chunk and its hash match the frozen request."""
    if path.exists():
        saved=json.loads(path.read_bytes())
        payload=saved["payload"]
        if saved["sha256"]!=hashlib.sha256(lab.encoded(payload)).hexdigest():
            raise ValueError("damaged chunk: "+path.name)
        if payload["prediction"]!=prediction:
            raise ValueError("changed chunk request: "+path.name)
    else:
        payload=dict(prediction=prediction,measured=generate())
        lab.freeze(path,dict(payload=payload,sha256=hashlib.sha256(lab.encoded(payload)).hexdigest()))
    return payload["measured"]


def context(folder, seed, amp, mode, max_width=8, factory=physical_trial,
            checkpoint=lab.archive, stop=lambda:False):
    primitive=child=None
    for width in WIDTHS:
        if width>max_width: break
        stem=f"balanced-s{seed}-a{amp}-{mode}-{width}in"
        expected=panel(width,primitive,child)
        lab.freeze(folder/(stem+"-prediction.json"),expected)
        keys=list(expected)
        observed={}
        trial=None
        def get_trial(key):
            nonlocal trial
            if trial is None: trial=factory(width,seed,amp,mode)
            return trial(key)
        for start in range(0,len(keys),12):
            if stop(): return dict(status="paused",stage=stem)
            subset={k:expected[k] for k in keys[start:start+12]}
            out=receipt(folder/(stem+f"-chunk{start//12:03d}.json"),subset,
                        lambda:{k:get_trial(k) for k in subset})
            if set(out)!=set(subset): raise ValueError("incorrect chunk inventory")
            observed.update(out)
            checkpoint(folder)
            print(stem, min(start+12,len(keys)), "/", len(keys),flush=True)
        if stop(): return dict(status="paused",stage=stem)
        # Fresh replay of a driven row in all three arms, also after resume.
        replay_keys=["1"*width+"-"+arm for arm in ARMS]
        replay=receipt(folder/(stem+"-replay.json"),{k:expected[k] for k in replay_keys},
                       lambda:{k:get_trial(k) for k in replay_keys})
        if replay!={k:observed[k] for k in replay_keys}:
            raise RuntimeError("replay mismatch: "+stem)
        initials={(m["state"]["initial_state"],m["state"]["initial_rng"]) for m in observed.values()}
        if len(initials)!=1: raise RuntimeError("inconsistent trial baseline: "+stem)
        failures=assess(width,expected,observed)
        decision=dict(stage=stem,width=width,rows=len(observed),failures=failures,
                      status="counterexample" if failures else "scoped_grid_passed",
                      physical_promotion=False)
        lab.freeze(folder/(stem+"-decision.json"),decision)
        checkpoint(folder)
        if failures: return decision
        if width==2: primitive=observed
        child=observed
    return decision
