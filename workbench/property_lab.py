"""Frozen finite algebra experiments and their evidence-derived follow-ups."""
import hashlib
import json
from pathlib import Path

from modal import encoded_worlds as worlds
from workbench.symbolic_queue import transaction

SCHEMA = "nsr.property-script/1"
LAWS = {
    "associativity": "(xy)z = x(yz)",
    "left_distributivity": "x(y+z) = xy+xz",
    "right_distributivity": "(x+y)z = xz+yz",
}
HERE = Path(__file__).parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def source_id(path):
    return hashlib.sha256(Path(path).read_text(encoding="utf-8").encode()).hexdigest()


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS wb_property_runs
        (id TEXT PRIMARY KEY, manifest TEXT NOT NULL, evidence TEXT NOT NULL)""")


def validate(script):
    if not isinstance(script, dict) or set(script) != {"schema", "algebra", "properties", "operands"}:
        raise ValueError("Expected schema, algebra, properties and operands")
    width = worlds.WIDTH.get(script["algebra"])
    if script["schema"] != SCHEMA or not width:
        raise ValueError("Unknown script schema or algebra")
    laws = script["properties"]
    if not isinstance(laws, list) or not laws or any(p not in LAWS for p in laws) or len(set(laws)) != len(laws):
        raise ValueError("Choose distinct registered properties")
    cases = script["operands"]
    if not isinstance(cases, list) or not 1 <= len(cases) <= 32:
        raise ValueError("Supply 1–32 frozen operand triples")
    for triple in cases:
        if not isinstance(triple, list) or len(triple) != 3:
            raise ValueError("Each case needs three vectors")
        for vector in triple:
            if (not isinstance(vector, list) or len(vector) != width or
                    any(type(x) is not int or abs(x) > 10000 for x in vector)):
                raise ValueError(f"Expected {width} integer coefficients in [-10000,10000]")


def evaluate(law, x, y, z):
    mul, add = worlds.multiply, worlds.add
    if law == "associativity":
        return mul(mul(x, y), z), mul(x, mul(y, z))
    if law == "left_distributivity":
        return mul(x, add(y, z)), add(mul(x, y), mul(x, z))
    if law == "right_distributivity":
        return mul(add(x, y), z), add(mul(x, z), mul(y, z))
    raise ValueError("Unknown law")


def run_batch(db, scripts, parent=None):
    if not isinstance(scripts, list) or not 1 <= len(scripts) <= 32:
        raise ValueError("Submit an array of 1–32 scripts")
    budget = 0
    for index, script in enumerate(scripts, 1):
        try:
            validate(script)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Script {index}: {exc}") from exc
        budget += len(script["properties"]) * len(script["operands"])
    if budget > 256:
        raise ValueError("Maximum 256 property comparisons per batch")
    if parent is not None and followup(db, parent)["scripts"] != scripts:
        raise ValueError("Follow-up no longer matches its parent evidence")
    pins = {"laws": source_id(__file__), "arithmetic": source_id(worlds.__file__)}
    runs = []
    for script in scripts:
        ident = digest([script, pins, parent])
        rows = []
        for case, triple in enumerate(script["operands"]):
            for law in script["properties"]:
                left, right = evaluate(law, *map(tuple, triple))
                rows.append(dict(case=case, property=law, left=left, right=right, equal=left == right))
        runs.append((ident, canonical(script), canonical(dict(scope="frozen_symbolic_cases", parent=parent, sources=pins, rows=rows))))
    with transaction(db):
        db.executemany("INSERT OR IGNORE INTO wb_property_runs VALUES(?,?,?)", runs)
    return {"run_ids": [row[0] for row in runs], "comparisons": budget}


def read_run(db, ident):
    row = db.execute("SELECT manifest,evidence FROM wb_property_runs WHERE id=?", (ident,)).fetchone()
    if not row:
        raise ValueError("Unknown property run")
    return {"id": ident, "script": json.loads(row[0]), **json.loads(row[1])}


def followup(db, ident):
    run = read_run(db, ident)
    script = run["script"]
    witness = next((r for r in run["rows"] if not r["equal"]), None)
    row = witness or run["rows"][0]
    x, y, z = script["operands"][row["case"]]
    # A witness motivates an order intervention; otherwise probe sign sensitivity.
    cases = [[y, x, z], [z, y, x]] if witness else [[[-a for a in x], y, z]]
    return dict(parent=ident, case=row["case"], reason="permute_counterexample" if witness else "negate_first_operand",
                scripts=[dict(script, properties=[row["property"]], operands=cases)])


def catalog(db):
    counts = db.execute("""
        SELECT json_extract(manifest,'$.algebra'), json_extract(r.value,'$.property'),
               count(*), sum(json_extract(r.value,'$.equal')=0)
        FROM wb_property_runs, json_each(evidence,'$.rows') AS r GROUP BY 1,2 ORDER BY 1,2
    """)
    observations = [dict(algebra=a, property=p, comparisons=n, counterexamples=c) for a,p,n,c in counts]
    return {"definitions": LAWS, "observations": observations, "templates": {p.stem: json.loads(p.read_text()) for p in
            sorted((HERE / "manifests").glob("*.json"))}, "runs": [
        {"id": ident, "algebra": algebra} for ident, algebra in db.execute(
            "SELECT id,json_extract(manifest,'$.algebra') FROM wb_property_runs ORDER BY rowid DESC LIMIT 100")]}
