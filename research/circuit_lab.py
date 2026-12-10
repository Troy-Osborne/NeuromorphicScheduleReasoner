"""Finite synthetic circuit checks and supervised readouts for the VPS director."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from experiments.conditional_microcircuits import Circuit, DOMAIN, Gate

# Insertion order is the recommended progression. Each task rebuilds its own DAG.
TASKS = {
    "inhibit": "Inhibitory gate · A unless B",
    "select": "Selector · switch between A and B",
    "carry": "Full adder · carry from two half adders",
    "sum": "Full adder · sum from two half adders",
    "fit-carry": "Train carry on raw inputs",
    "fit-sum": "Train sum on raw inputs",
    "fit-mixed": "Train sum with pairwise features",
}


def circuit(name):
    if name == "inhibit":
        return Circuit((Gate("inv", "not", ("b",)), Gate("out", "and", ("a", "inv"))), "out")
    if name == "select":
        return Circuit((Gate("inv", "not", ("n",)), Gate("left", "and", ("a", "inv")),
                        Gate("right", "and", ("b", "n")), Gate("out", "or", ("left", "right"))), "out")
    if name not in ("carry", "sum"):
        raise ValueError("unknown circuit")
    return Circuit((Gate("pair", "xor", ("a", "b")), Gate("c1", "and", ("a", "b")),
                    Gate("sum", "xor", ("pair", "n")), Gate("c2", "and", ("pair", "n")),
                    Gate("carry", "or", ("c1", "c2"))), name)


def expected(name, row):
    a, b, n, _ = row
    return {"inhibit": int(a > b), "select": (a, b)[n],
            "carry": (a+b+n)//2, "sum": (a+b+n)%2}[name]


def fit(task, labels):
    # Hold out both extremes of the three signal bits, for both nuisance values.
    train = [i for i, row in enumerate(DOMAIN) if 0 < sum(row[:3]) < 3]
    test = sorted(set(range(len(DOMAIN))) - set(train))
    mixed = task == "fit-mixed"
    features = [(1, a, b, n, e) + ((a*b, a*n, b*n) if mixed else ())
                for a, b, n, e in DOMAIN]
    weights = [0] * len(features[0])

    def predict(i):
        return int(sum(w*x for w, x in zip(weights, features[i])) > 0)

    for epoch in range(1, 33):
        changes = 0
        for i in train:
            delta = labels[i] - predict(i)
            if delta:
                weights = [w + delta*x for w, x in zip(weights, features[i])]
                changes += 1
        if not changes:
            break
    predictions = list(map(predict, range(len(DOMAIN))))
    return dict(weights=weights, epochs=epoch, predictions=predictions, test_indices=test,
                train_correct=sum(predictions[i] == labels[i] for i in train),
                test_correct=sum(predictions[i] == labels[i] for i in test))


def evaluate(task):
    if task not in TASKS:
        raise ValueError("unknown task")
    name = ("sum" if task == "fit-mixed" else task.removeprefix("fit-"))
    table = list(circuit(name).table())
    if table != [expected(name, row) for row in DOMAIN]:
        raise ValueError("circuit replay failed")
    result = dict(schema="nsr.circuit_lab/1", task=task, scope="synthetic_only",
                  target=name, table=table)
    if task.startswith("fit-"):
        result.update(fit(task, table))
    return result


def location(state, task):
    if task not in TASKS:
        raise ValueError("unknown task")
    return state / "circuit-lab-v1" / (task + ".json")


def canonical(result):
    return json.dumps(result, sort_keys=True, separators=(",", ":")).encode()


def inspect(state, task):
    path = location(state, task)
    try:
        with path.open("rb") as stream:
            raw = stream.read(8193)
    except FileNotFoundError:
        return "pending", None
    result = evaluate(task)
    if raw != canonical(result):
        return "conflict", None
    return "complete", result


def run(state, task):
    path = location(state, task)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = canonical(evaluate(task))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            try:
                os.link(tmp, path)
            except FileExistsError:
                pass
        finally:
            stream.close()
            tmp.unlink()
    status, result = inspect(state, task)
    if status != "complete":
        raise ValueError("existing receipt conflicts with replay")
    return result


def board(state):
    rows = []
    for task in TASKS:
        status, result = inspect(state, task)
        row = dict(task=task, status=status)
        if result:
            row["sha256"] = hashlib.sha256(canonical(result)).hexdigest()
            if "weights" in result:
                row.update(train=result["train_correct"], held_out=result["test_correct"])
        rows.append(row)
    return dict(completed=sum(r["status"] == "complete" for r in rows),
                next_task=next((r["task"] for r in rows if r["status"] == "pending"), None),
                tasks=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("task", choices=["status", "next", *TASKS], default="status", nargs="?")
    args = parser.parse_args()
    task = board(args.state)["next_task"] if args.task == "next" else args.task
    print(json.dumps(run(args.state, task) if task and task != "status" else board(args.state), indent=2))


if __name__ == "__main__":
    main()
