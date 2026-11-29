"""Reference gates and nested Boolean composites for the finite NSR model."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import itertools
import json
from pathlib import Path
from typing import Callable

from modal import composite_contract as contract


@dataclass(frozen=True)
class Component:
    arity: int
    reference: Callable[..., int]
    nodes: tuple[tuple[str, str, tuple[str, ...]], ...]
    output: str


# Each literal gate table is checked against a separately specified operation.
PRIMITIVES = {
    "and": ((0, 0, 0, 1), lambda a, b: a * b),
    "not": ((1, 0), lambda a: 1 - a),
    "xor": ((0, 1, 1, 0), lambda a, b: (a + b) % 2),
    "nand": ((1, 1, 1, 0), lambda a, b: 1 - a * b),
    "equal": ((1, 0, 0, 1), lambda a, b: int(a == b)),
}

COMPOSITES = {
    "xor_from_nand": Component(2, lambda a, b: int(a != b), (
        ("shared", "nand", ("a", "b")),
        ("left", "nand", ("a", "shared")),
        ("right", "nand", ("b", "shared")),
        ("result", "nand", ("left", "right")),
    ), "result"),
    "equal_from_xor": Component(2, lambda a, b: int(a == b), (
        ("difference", "xor", ("a", "b")),
        ("result", "not", ("difference",)),
    ), "result"),
    "half_adder_sum": Component(2, lambda a, b: (a + b) % 2, (
        ("sum", "xor", ("a", "b")),
    ), "sum"),
    "half_adder_carry": Component(2, lambda a, b: (a + b) // 2, (
        ("carry", "and", ("a", "b")),
    ), "carry"),
    "full_adder_sum": Component(3, lambda a, b, carry: (a + b + carry) % 2, (
        ("partial", "half_adder_sum", ("a", "b")),
        ("sum", "half_adder_sum", ("partial", "n")),
    ), "sum"),
    "full_adder_carry": Component(3, lambda a, b, carry: (a + b + carry) // 2, (
        ("partial", "half_adder_sum", ("a", "b")),
        ("first", "half_adder_carry", ("a", "b")),
        ("second", "half_adder_carry", ("partial", "n")),
        ("first_low", "not", ("first",)),
        ("second_low", "not", ("second",)),
        ("carry", "nand", ("first_low", "second_low")),
    ), "carry"),
    "mux2": Component(3, lambda a, b, select: (a, b)[select], (
        ("select_low", "not", ("n",)),
        ("left_low", "nand", ("a", "select_low")),
        ("right_low", "nand", ("b", "n")),
        ("selected", "nand", ("left_low", "right_low")),
    ), "selected"),
    "parity4": Component(4, lambda *bits: sum(bits) % 2, (
        ("left", "xor_from_nand", ("a", "b")),
        ("right", "half_adder_sum", ("n", "e")),
        ("parity", "xor", ("left", "right")),
    ), "parity"),
    "equal2": Component(4, lambda a, b, n, e: int((a, b) == (n, e)), (
        ("first", "equal", ("a", "n")),
        ("second", "equal_from_xor", ("b", "e")),
        ("match", "and", ("first", "second")),
    ), "match"),
    "mux_pair_parity": Component(4, lambda a, b, select, invert: ((a, b)[select] + invert) % 2, (
        ("picked", "mux2", ("a", "b", "n")),
        ("parity", "half_adder_sum", ("picked", "e")),
    ), "parity"),
}


def wire(handle):
    return {"input": handle} if handle in contract.PORTS else {"out": handle}


def request(name, arity, reference, nodes, output, registry):
    return {
        "schema": contract.SCHEMA, "id": name, "context": "finite_boolean_reference_v1",
        "registry": list(registry.values()), "nodes": nodes, "output": output,
        "expected_table": [reference(*row[:arity]) for row in contract.DOMAIN],
        "physical_obligations": ["Measure matched physical instances and bindings before physical use."],
    }


def check_library():
    """Build each nested entry from the independently evaluated lower-order tables."""
    registry, results = {}, []
    for name, (table, reference) in PRIMITIVES.items():
        arity = 1 if len(table) == 2 else 2
        registry[name] = {"key": name, "arity": arity, "table": list(table)}
        nodes = [{"id": "gate", "key": name, "args": [wire(p) for p in contract.PORTS[:arity]]}]
        result = check(request(name, arity, reference, nodes, wire("gate"), {name: registry[name]}))
        results.append(result)

    for name, spec in COMPOSITES.items():
        nodes = [{"id": node, "key": key, "args": [wire(arg) for arg in args]}
                 for node, key, args in spec.nodes]
        dependencies = {key: registry[key] for _, key, _ in spec.nodes}
        result = check(request(name, spec.arity, spec.reference, nodes, wire(spec.output), dependencies))
        results.append(result)
        # Irrelevant trailing ports are duplicate rows of the 16-row reference domain.
        stride = 2 ** (len(contract.PORTS) - spec.arity)
        registry[name] = {"key": name, "arity": spec.arity, "table": result["observed_table"][::stride]}
    return registry, results


def check(candidate):
    result = contract.execute(candidate)
    if not result["prediction_matches"]:
        raise ValueError(f"{candidate['id']} disagrees at {result['mismatch_indices']}")
    return {"request": candidate, **result}


def substitution():
    """Same context, same output table, alternate circuit implementations."""
    registry, _ = check_library()
    expected = lambda a, b, c, d: (a + b + c + d) % 2
    rows = []
    for key in ("xor", "xor_from_nand", "equal"):
        nodes = [
            {"id": "left", "key": key, "args": [wire("a"), wire("b")]},
            {"id": "right", "key": "xor", "args": [wire("n"), wire("e")]},
            {"id": "parity", "key": "xor", "args": [wire("left"), wire("right")]},
        ]
        candidate = request(key, 4, expected, nodes, wire("parity"),
                            {k: registry[k] for k in {key: None, "xor": None}})
        rows.append({"request": candidate, **contract.execute(candidate)})
    if [len(row["mismatch_indices"]) for row in rows] != [0, 0, 16]:
        raise ValueError("Boolean substitution controls disagree with their expected effects")
    return rows


def inspect_component(name):
    registry, results = check_library()
    if name not in registry:
        raise ValueError(f"Unknown Boolean component: {name}")
    return next(result for result in results if result["request"]["id"] == name)


def experiment():
    registry, results = check_library()
    full_sum = registry["full_adder_sum"]["table"]
    full_carry = registry["full_adder_carry"]["table"]
    for row, (total, carry) in zip(itertools.product((0, 1), repeat=3), zip(full_sum, full_carry)):
        if total + 2 * carry != sum(row):
            raise ValueError("Full-adder outputs disagree")
    return {"schema": "nsr.boolean_composites/1", "physical_status": "unknown",
            "registry": list(registry.values()), "component_checks": results, "substitutions": substitution()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = experiment()
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
