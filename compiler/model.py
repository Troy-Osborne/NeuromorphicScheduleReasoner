"""Reuse NSR's exact Boolean requests and nested library without physical promotion."""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from modal import boolean_composites as library, composite_contract as C

SCHEMA = "nsr.temporal_request/1"
MANIFEST = "nsr.temporal_manifest/1"
MAX_LEAVES = 128
MAX_DEPTH = 16
MAX_TICK = 8192


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def integer(x, lo, hi):
    return type(x) is int and lo <= x <= hi


def exact(obj, keys):
    return type(obj) is dict and set(obj) == set(keys.split())


def validate(spec):
    require(exact(spec, "schema route world capacity storage_capacity deadline timing") and
            spec["schema"] == SCHEMA, "Temporal request fields")
    require(type(spec["world"]) is str and 0 < len(spec["world"]) <= 256, "Invalid world label")
    for k in ("capacity", "storage_capacity"):
        require(integer(spec[k], 1, MAX_LEAVES*4), "Invalid " + k)
    require(integer(spec["deadline"], 1, MAX_TICK), "Invalid deadline")
    timing = spec["timing"]
    require(exact(timing, "slots construct execute transfer ttl"), "Timing fields")
    require(all(integer(v, 1, MAX_TICK) for v in timing.values()), "Invalid timing/cost")
    require(timing["slots"] <= MAX_LEAVES*4, "Invalid slots")
    C.validate(spec["route"])
    require(C.execute(spec["route"])["prediction_matches"], "Static route does not meet target")
    return spec


def expand(spec):
    """Flatten known nested library definitions only at exact matching tables.
    Other keys are opaque user-declared *reference* primitives. Generated
    instance IDs are independent of user paths; lineage remains explicit.
    """
    validate(spec)
    route = spec["route"]
    reg = C.validate(route)
    known, _ = library.check_library()
    nodes, bindings = [], {}
    def instantiate(key, entry, args, path, stack):
        require(len(stack) <= MAX_DEPTH and key not in stack, "Recursive library cycle/depth")
        if key in known:
            require(digest(entry) == digest(known[key]), "Known library key/table mismatch: "+key)
        if key in library.COMPOSITES:
            comp = library.COMPOSITES[key]
            env = dict(zip(C.PORTS[:comp.arity], args))
            for name, child, handles in comp.nodes:
                require(name not in env and all(h in env for h in handles), "Malformed library dependency")
                env[name] = instantiate(child, known[child], [env[h] for h in handles],
                                        path+[name], stack+[key])
            return env[comp.output]
        require(len(nodes) < MAX_LEAVES, "Expansion bound exceeded")
        iid = "p%03d" % len(nodes)
        nodes.append(dict(id=iid, key=key, table=deepcopy(entry["table"]), args=deepcopy(args),
                          lineage=path))
        return {"out":iid}
    def wire(w):
        return bindings[w["out"]] if "out" in w else w
    for node in route["nodes"]:
        bindings[node["id"]] = instantiate(node["key"], reg[node["key"]],
                                           [wire(w) for w in node["args"]], [node["id"]], [])
    return dict(nodes=nodes, output=deepcopy(wire(route["output"])))


def source_pins():
    from compiler import planner, verifier
    paths = (Path(__file__), Path(planner.__file__), Path(verifier.__file__),
             Path(library.__file__), Path(C.__file__))
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
