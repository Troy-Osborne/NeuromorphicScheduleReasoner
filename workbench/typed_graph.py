"""Topologically ordered graph with typed ports and an optional MCF backend."""
import importlib
import json

from modal import encoded_worlds as worlds
from workbench.property_lab import canonical, digest, source_id

PORTS = {"x": ([], "vector"), "y": ([], "vector"), "z": ([], "vector"),
         "add": (["vector", "vector"], "vector"), "multiply": (["vector", "vector"], "vector"),
         "equal": (["vector", "vector"], "boolean"), "count_active": (["vector"], "integer")}


def execute(graph, operands, algebra):
    if not isinstance(graph, list) or not 1 <= len(graph) <= 32:
        raise ValueError("Use 1–32 ordered nodes")
    from workbench.property_lab import SCHEMA, validate
    validate(dict(schema=SCHEMA, algebra=algebra, properties=["associativity"], operands=[operands]))
    values = []
    kinds = []
    sources = {}
    for i, node in enumerate(graph):
        if not isinstance(node, dict) or set(node) != {"op", "inputs"} or node["op"] not in PORTS:
            raise ValueError(f"Unknown node at {i}")
        op, links = node["op"], node["inputs"]
        ports, kind = PORTS[op]
        if (not isinstance(links, list) or len(links) != len(ports) or
                any(type(n) is not int or not 0 <= n < i or kinds[n] != t for n, t in zip(links, ports))):
            raise ValueError(f"Node {i} requires earlier outputs of types {ports}")
        args = [values[n] for n in links]
        if op in ("x", "y", "z"):
            value = tuple(operands["xyz".index(op)])
        elif op == "equal":
            value = args[0] == args[1]
        elif op == "count_active":
            try:
                mcf = importlib.import_module("mcf_ops")
            except ImportError as exc:
                raise ValueError("MCF count_active needs mcf_ops and NumPy on the server Python path") from exc
            # Only signs are needed; preserve exactness for very large integer inputs.
            value = int(mcf.count_active([int(n > 0) for n in args[0]]))
            sources["mcf_ops"] = source_id(mcf.__file__)
        else:
            value = worlds.component(op, *args)
            if any(n.bit_length() > 1024 for n in value):
                raise ValueError("Graph exceeds the 1024-bit coefficient budget")
        values.append(value)
        kinds.append(kind)
    return dict(value=values[-1], type=kinds[-1], backend_sources=sources)


def save(db, graph, operands, algebra):
    result = execute(graph, operands, algebra)
    record = dict(nodes=graph, operands=operands, algebra=algebra, result=result)
    ident = digest(record)
    db.execute("INSERT OR IGNORE INTO wb_typed_graphs VALUES(?,?)", (ident, canonical(record)))
    return dict(id=ident, **result)


def graph_list(db):
    return [{"id": ident, **json.loads(raw)} for ident, raw in db.execute(
        "SELECT id,record FROM wb_typed_graphs ORDER BY rowid DESC LIMIT 30")]
