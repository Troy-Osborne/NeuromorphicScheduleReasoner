"""Finite Boolean partial models; never a physical certificate."""
from __future__ import annotations
import argparse
import copy
import itertools
import json
from pathlib import Path
from modal import composite_contract as C

EXACT_LIMIT = 10
PROBE_LIMIT = 64

def validate(request):
    # Reuse existing graph validator, but never expose invented bits as evidence.
    filled = copy.deepcopy(request)
    for entry in filled["registry"]:
        entry["table"] = [0 if x is None else x for x in entry["table"]]
    C.validate(filled)
    return {(e["key"], i) for e in request["registry"]
            for i, value in enumerate(e["table"]) if value is None}

def bounds(request, *, exact_limit=EXACT_LIMIT):
    if type(exact_limit) is not int or not 0 <= exact_limit <= EXACT_LIMIT:
        raise ValueError("invalid exact completion limit")
    unknown = sorted(validate(request))
    if len(unknown) <= exact_limit:
        possible = [set() for _ in C.DOMAIN]
        for bits in itertools.product((0, 1), repeat=len(unknown)):
            model = copy.deepcopy(request)
            entries = {e["key"]: e for e in model["registry"]}
            for (key, row), bit in zip(unknown, bits):
                entries[key]["table"][row] = bit
            for i, bit in enumerate(C.execute(model)["observed_table"]):
                possible[i].add(bit)
        return possible, "exact_finite_completions"
    # Sound overapproximation: forget correlations, not possible outcomes.
    registry = {e["key"]: e["table"] for e in request["registry"]}
    possible = []
    for row in C.DOMAIN:
        env = dict(zip(C.PORTS, row))
        values = {}
        def value(w):
            k, v = next(iter(w.items()))
            return {env[v]} if k == "input" else {v} if k == "const" else values[v]
        for n in request["nodes"]:
            result = set()
            for bits in itertools.product(*(value(w) for w in n["args"])):
                index = int("".join(map(str, bits)) or "0", 2)
                bit = registry[n["key"]][index]
                result.update((0, 1) if bit is None else (bit,))
            values[n["id"]] = result
        possible.append(value(request["output"]))
    return possible, "conservative_set_propagation"

def observe(request, key, row, bit):
    if type(row) is not int or type(bit) is not int or bit not in (0, 1):
        raise ValueError("invalid observation")
    if (key, row) not in validate(request):
        raise ValueError("probe must target an unknown row")
    result = copy.deepcopy(request)
    next(e for e in result["registry"] if e["key"] == key)["table"][row] = bit
    return result

def assess(request, target_rows=None, rank=True, *, exact_limit=EXACT_LIMIT):
    unknown = sorted(validate(request))
    if target_rows is None:
        target_rows = list(range(len(C.DOMAIN)))
    if (not target_rows or len(set(target_rows)) != len(target_rows) or
            any(type(i) is not int or not 0 <= i < len(C.DOMAIN) for i in target_rows)):
        raise ValueError("invalid target rows")
    possible, method = bounds(request, exact_limit=exact_limit)
    expected = request["expected_table"]
    def unresolved(p):
        return sum(len(p[i]) > 1 for i in target_rows)
    before = unresolved(possible)
    probes = []
    if rank and before:
        # Bound work; zero immediate gain can still be a useful joint probe.
        for key, row in unknown[:PROBE_LIMIT]:
            remaining = [unresolved(bounds(observe(request, key, row, bit), exact_limit=exact_limit)[0])
                         for bit in (0, 1)]
            probes.append(dict(key=key, row=row, remaining=remaining,
                               worst_case_gain=before-max(remaining),
                               mean_gain_heuristic=before-sum(remaining)/2))
        probes.sort(key=lambda p: (-p["worst_case_gain"], -p["mean_gain_heuristic"],
                                   p["key"], p["row"]))
    rows = [dict(row=i, possible=sorted(p), expected=expected[i],
                 verdict=("entailed" if p == {expected[i]} else
                          "contradicted" if expected[i] not in p else "unknown"))
            for i,p in enumerate(possible)]
    selected = [rows[i] for i in target_rows]
    verdict = ("contradicted" if any(r["verdict"] == "contradicted" for r in selected)
               else "entailed" if all(r["verdict"] == "entailed" for r in selected)
               else "unknown")
    return dict(schema="nsr.partial_composite_result/1", method=method,
                scope="declared_finite_boolean_model_only",
                physical_status="unknown", execution_authority="none",
                target_rows=target_rows, verdict=verdict, rows=rows,
                unknown_component_rows=len(unknown), probes=probes,
                probe_search_truncated=len(unknown)>PROBE_LIMIT,
                recommended_next=("bounded_model_probe" if probes and verdict=="unknown"
                                  else "review_contradiction" if verdict=="contradicted"
                                  else "retain_scoped_prediction" if verdict=="entailed"
                                  else "request_more_model_information"))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("request", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--rows", type=int, nargs="+")
    a = p.parse_args()
    result = assess(C.read(a.request), a.rows)
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")

if __name__ == "__main__":
    main()
