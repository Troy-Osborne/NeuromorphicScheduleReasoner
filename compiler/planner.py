"""Simple deterministic serial construction policy (not an optimal scheduler)."""
from __future__ import annotations
from copy import deepcopy
from compiler import model as M


def compile_schedule(spec):
    graph = M.expand(spec)
    t = spec["timing"]
    M.require(t["slots"] <= spec["capacity"] or not graph["nodes"], "Infeasible compute capacity")
    cursor, stages, by_id = 0, [], {}
    for node in graph["nodes"]:
        start = cursor
        execute = start+t["construct"]
        finish = execute+t["execute"]
        ready = finish+t["transfer"]
        stage = dict(id=node["id"], construct=start, execute=execute, finish=finish,
                     ready=ready, release=ready, store_until=ready+1)
        for arg in node["args"]:
            if "out" in arg:
                producer = by_id[arg["out"]]
                producer["store_until"] = max(producer["store_until"], execute+1)
        stages.append(stage)
        by_id[node["id"]] = stage
        cursor = ready
    if "out" in graph["output"]:
        p = by_id[graph["output"]["out"]]
        p["store_until"] = max(p["store_until"], cursor+1)
    body = dict(schema=M.MANIFEST, scope="exact_boolean_temporal_reference_only",
                physical_status="unknown", spec=deepcopy(spec), spec_sha256=M.digest(spec),
                sources=M.source_pins(), graph=graph, stages=stages, result_at=cursor,
                policy="serial_release_after_transfer")
    manifest = dict(id=M.digest(body), **body)
    # A serial policy can fail even if another schedule is feasible.
    from compiler.verifier import verify
    verify(manifest)
    return manifest
