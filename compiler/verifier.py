"""Independently check a frozen schedule, then execute all 16 input rows.

The checker uses interval arithmetic and an exact static oracle, not the
planner's scheduling algorithm. It shares only the checked expansion model.
"""
from __future__ import annotations
from compiler import model as M
from modal import composite_contract as C


def value(w, env, vals):
    if "const" in w:
        return w["const"]
    if "input" in w:
        return env[w["input"]]
    return vals[w["out"]]


def occupancy(intervals):
    events = {}
    for start,end,weight in intervals:
        M.require(start < end, "Empty occupancy")
        events[start] = events.get(start,0)+weight
        events[end] = events.get(end,0)-weight
    total = peak = integral = last = 0
    for tick, delta in sorted(events.items()):
        integral += (tick-last)*total
        total += delta
        peak = max(peak,total)
        last = tick
    M.require(total == 0, "Unbalanced allocation")
    return peak,integral


def verify(manifest):
    M.require(M.exact(manifest, "id schema scope physical_status spec spec_sha256 sources graph stages result_at policy")
              and manifest["schema"] == M.MANIFEST and
              manifest["scope"] == "exact_boolean_temporal_reference_only" and
              manifest["physical_status"] == "unknown", "Manifest scope or fields")
    body = {k:v for k,v in manifest.items() if k!="id"}
    M.require(manifest["id"] == M.digest(body), "Manifest digest changed")
    spec = M.validate(manifest["spec"])
    M.require(manifest["spec_sha256"] == M.digest(spec) and manifest["sources"] == M.source_pins(),
              "Request or implementation pins changed")
    graph = M.expand(spec)
    M.require(M.digest(graph) == M.digest(manifest["graph"]), "Expanded dependencies changed")
    nodes = {n["id"]:n for n in graph["nodes"]}
    stages = manifest["stages"]
    M.require(type(stages) is list and len(stages)==len(nodes), "Stage count")
    t = spec["timing"]
    result_at = manifest["result_at"]
    M.require(M.integer(result_at,0,spec["deadline"]), "Result exceeds deadline")
    lookup = {}
    compute, storage = [], []
    for s in stages:
        M.require(M.exact(s,"id construct execute finish ready release store_until"), "Stage fields")
        iid = s["id"]
        M.require(type(iid) is str and iid in nodes and iid not in lookup, "Missing/duplicate instance")
        M.require(all(M.integer(s[k],0,M.MAX_TICK+1) for k in s if k!="id"), "Invalid tick")
        start,execute,finish,ready,release,until = (s[k] for k in
            ("construct","execute","finish","ready","release","store_until"))
        M.require(execute-start >= t["construct"] and finish-execute == t["execute"] and
                  ready-finish == t["transfer"], "Construction/execution/transfer duration")
        M.require(ready <= release <= result_at and ready < until <= result_at+1,
                  "Premature release, missing storage or post-result allocation")
        M.require(until <= ready+t["ttl"], "State lifetime exceeded")
        lookup[iid] = s
        compute.append((start,release,t["slots"]))
        # Includes in-flight state during transfer, one bit per output.
        storage.append((finish,until,1))
    for n in nodes.values():
        read = lookup[n["id"]]["execute"]
        for wire in n["args"]:
            if "out" in wire:
                p = lookup[wire["out"]]
                M.require(p["ready"] <= read < p["store_until"], "Read before ready or after expiry")
    if "out" in graph["output"]:
        p = lookup[graph["output"]["out"]]
        M.require(p["ready"] <= result_at < p["store_until"], "Final output not available")
    cp,ct = occupancy(compute)
    sp,st = occupancy(storage)
    M.require(cp <= spec["capacity"], "Compute capacity exceeded")
    M.require(sp <= spec["storage_capacity"], "Intermediate storage capacity exceeded")
    order = sorted(nodes.values(),key=lambda n:(lookup[n["id"]]["execute"],n["id"]))
    static = C.execute(spec["route"])
    rows = []
    for row, oracle in zip(C.DOMAIN,static["observed_table"]):
        env = dict(zip(C.PORTS,row))
        vals = {}
        for n in order:
            index = 0
            for w in n["args"]:
                index = index*2+value(w,env,vals)
            vals[n["id"]] = n["table"][index]
        observed = value(graph["output"],env,vals)
        M.require(observed == oracle, "Scheduled result disagrees with independent static oracle")
        rows.append(dict(inputs=list(row),output=observed))
    # Counterfactual permanent allocation of the *same expanded graph* for
    # the same horizon; not a fastest static schedule or device energy model.
    permanent = len(nodes)*t["slots"]
    return dict(schema="nsr.temporal_verification/1", manifest=manifest["id"],
                scope=manifest["scope"], physical_status="unknown", rows=rows,
                peak_compute_slots=cp, compute_slot_ticks=ct,
                peak_intermediate_bits=sp, intermediate_bit_ticks=st,
                external_input_bits=len(C.PORTS), result_at=result_at,
                construction_count=len(nodes), transfer_count=len(nodes),
                permanent_compute_slots=permanent,
                permanent_compute_slot_ticks=permanent*result_at,
                permanent_fits_capacity=permanent<=spec["capacity"],
                cost_basis="abstract_units_same_horizon_not_measured_energy",
                limitations=["Serial planner is not an infeasibility proof or optimiser.",
                             "Stateless exact Boolean model; no physical execution or mode switching."])
