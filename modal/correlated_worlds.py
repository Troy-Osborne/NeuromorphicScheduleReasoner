"""Bounded correlated Boolean worlds; exact within declared models, never physical proof."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from modal import composite_contract as C
from modal import partial_composite as P

MAX_VARIABLES = 128
DEFAULT_NODES = 12000
DEFAULT_STEPS = 120000


class Limit(Exception):
    pass


class BDD:
    """Reduced ordered binary decision diagram, with shared unknown table entries."""

    def __init__(self, nodes, steps):
        self.limit = nodes
        self.remaining = steps
        self.nodes = [None, None]
        self.unique = {}
        self.cache = {}

    def tick(self):
        self.remaining -= 1
        if self.remaining < 0:
            raise Limit("operation_budget")

    def mk(self, var, low, high):
        if low == high:
            return low
        key = (var, low, high)
        if key not in self.unique:
            if len(self.nodes) >= self.limit:
                raise Limit("node_budget")
            self.unique[key] = len(self.nodes)
            self.nodes.append(key)
        return self.unique[key]

    def ite(self, test, yes, no):
        self.tick()
        if test == 1 or yes == no:
            return yes
        if test == 0:
            return no
        if yes == 1 and no == 0:
            return test
        key = (test, yes, no)
        if key not in self.cache:
            var = min(self.nodes[n][0] for n in key if n > 1)
            def branch(n, bit):
                return self.nodes[n][bit + 1] if n > 1 and self.nodes[n][0] == var else n
            low = self.ite(*(branch(n, 0) for n in key))
            high = self.ite(*(branch(n, 1) for n in key))
            self.cache[key] = self.mk(var, low, high)
        return self.cache[key]

    def possible(self, root, var, bit):
        """Possible terminals after observing one shared variable."""
        seen, terminals, todo = set(), set(), [root]
        while todo:
            self.tick()
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            if n < 2:
                terminals.add(n)
            else:
                v, lo, hi = self.nodes[n]
                todo.extend([hi if bit else lo] if v == var else [lo, hi])
        return sorted(terminals)

    def witness(self, root, desired):
        if root == 1 - desired:
            return None
        assignment = {}
        while root > 1:
            self.tick()
            var, lo, hi = self.nodes[root]
            # Every nonterminal reduced BDD admits both Boolean outcomes.
            bit = int(lo == 1 - desired)
            assignment[var] = bit
            root = hi if bit else lo
        if root != desired:
            raise AssertionError("inconsistent witness")
        return assignment


def label(values):
    return "guaranteed" if values == [1] else "impossible" if values == [0] else "contingent"


def assess(request, target_rows=None, *, node_budget=DEFAULT_NODES, step_budget=DEFAULT_STEPS):
    """Evaluate whether ONE shared completion satisfies ALL demanded rows."""
    unknown = sorted(P.validate(request))
    rows = list(range(16)) if target_rows is None else list(target_rows)
    if (not rows or any(type(i) is not int or not 0 <= i < 16 for i in rows)
            or len(set(rows)) != len(rows)):
        raise ValueError("invalid target rows")
    if (type(node_budget) is not int or not 2 <= node_budget <= DEFAULT_NODES
            or type(step_budget) is not int or not 1 <= step_budget <= DEFAULT_STEPS):
        raise ValueError("invalid reasoning budget")
    # Restrict work to the backwards dependency cone of the declared output.
    by_id = {n["id"]: n for n in request["nodes"]}
    active = set()
    todo = [request["output"]]
    while todo:
        w = todo.pop()
        if "out" in w and w["out"] not in active:
            active.add(w["out"])
            todo.extend(by_id[w["out"]]["args"])
    used = {by_id[n]["key"] for n in active}
    relevant = [p for p in unknown if p[0] in used]
    result = dict(schema="nsr.correlated_worlds/1", scope="declared_finite_boolean_model_only",
                  physical_status="unknown", execution_authority="none", target_rows=rows,
                  unknown_entries=len(unknown), relevant_entries=len(relevant),
                  node_budget=node_budget, step_budget=step_budget)
    b = BDD(node_budget, step_budget)
    try:
        if len(relevant) > MAX_VARIABLES:
            raise Limit("variable_budget")
        variables = {p: i for i, p in enumerate(relevant)}
        tables = {e["key"]: e["table"] for e in request["registry"]}
        goal = 1
        per_row = []
        for row in rows:
            env = dict(zip(C.PORTS, C.DOMAIN[row]))
            values = {}
            def wire(w):
                k, v = next(iter(w.items()))
                return env[v] if k == "input" else v if k == "const" else values[v]
            for n in request["nodes"]:
                if n["id"] not in active:
                    continue
                key = n["key"]
                args = [wire(w) for w in n["args"]]
                def lookup(depth, index):
                    b.tick()
                    if depth == len(args):
                        value = tables[key][index]
                        return b.mk(variables[(key, index)], 0, 1) if value is None else value
                    arg = args[depth]
                    if arg < 2:
                        return lookup(depth + 1, index * 2 + arg)
                    return b.ite(arg, lookup(depth + 1, index * 2 + 1),
                                 lookup(depth + 1, index * 2))
                values[n["id"]] = lookup(0, 0)
            output = wire(request["output"])
            expected = request["expected_table"][row]
            per_row.append(dict(row=row, possible=[output] if output < 2 else [0, 1]))
            predicate = output if expected else b.ite(output, 0, 1)
            goal = b.ite(goal, predicate, 0)
        witnesses = {}
        for bit, name in ((1, "satisfying"), (0, "violating")):
            assignment = b.witness(goal, bit)
            if assignment is None:
                witnesses[name] = None
                continue
            # Complete all unspecified rows with zero and independently execute.
            world = copy.deepcopy(request)
            entries = {e["key"]: e for e in world["registry"]}
            observations = []
            for key, row in unknown:
                value = assignment.get(variables.get((key, row)), 0)
                entries[key]["table"][row] = value
                observations.append(dict(key=key, row=row, bit=value))
            actual = C.execute(world)["observed_table"]
            if all(actual[i] == request["expected_table"][i] for i in rows) != bool(bit):
                raise AssertionError("witness replay failed")
            witnesses[name] = dict(completion=observations, observed_table=actual)
        # Only variables on the joint goal's support can change its truth.
        support, seen, todo = set(), set(), [goal]
        while todo:
            b.tick()
            n = todo.pop()
            if n < 2 or n in seen:
                continue
            seen.add(n)
            v, lo, hi = b.nodes[n]
            support.add(v)
            todo.extend((lo, hi))
        # Probe advice is optional: preserve exact answer even if ranking hits its cap.
        probes = []
        truncated = len(support) > 32
        try:
            for var in sorted(support)[:32]:
                branches = [label(b.possible(goal, var, bit)) for bit in (0, 1)]
                key, row = relevant[var]
                probes.append(dict(key=key, row=row, branches=branches,
                                   decisive_branches=sum(v != "contingent" for v in branches)))
        except Limit:
            truncated = True
        probes.sort(key=lambda p: (-p["decisive_branches"], p["key"], p["row"]))
        result.update(method="exact_correlated_bdd", verdict=label([goal] if goal < 2 else [0, 1]),
                      rows=per_row, witnesses=witnesses, probes=probes,
                      probe_search_truncated=truncated, support_entries=len(support))
    except Limit as exc:
        # Never infer impossibility from a failed search or call relaxed uncertainty contingent.
        fallback = P.assess(request, rows, rank=False, exact_limit=0)
        verdict = {"entailed": "guaranteed", "contradicted": "impossible",
                   "unknown": "unknown"}[fallback["verdict"]]
        result.update(method="conservative_fallback", verdict=verdict,
                      reason=str(exc), rows=[{"row": i, "possible": fallback["rows"][i]["possible"]}
                                            for i in rows],
                      witnesses=None, probes=[], probe_search_truncated=True, support_entries=None)
    result.update(bdd_nodes=len(b.nodes), steps_used=min(step_budget, step_budget-b.remaining))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rows", type=int, nargs="+")
    parser.add_argument("--nodes", type=int, default=DEFAULT_NODES)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    a = parser.parse_args()
    result = assess(C.read(a.request), a.rows, node_budget=a.nodes, step_budget=a.steps)
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(result["verdict"], result["method"], "physical status:", result["physical_status"])


if __name__ == "__main__":
    main()
