"""Frozen, result-gated sprint campaigns for the local Workbench worker."""
import json
import re
from pathlib import Path

from workbench import handoff_verify as oracle
from workbench import property_lab as lab
from workbench.symbolic_queue import transaction

CURRENT = Path(__file__).with_name("sprints") / "current.json"
OUTCOMES = {"all_equal", "counterexample"}


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS wb_sprints(
            id TEXT PRIMARY KEY, manifest TEXT NOT NULL, sources TEXT NOT NULL,
            review TEXT, reviewed_at TEXT);
        CREATE TABLE IF NOT EXISTS wb_sprint_steps(
            sprint TEXT NOT NULL, name TEXT NOT NULL, ordinal INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'waiting', outcome TEXT, run_id TEXT, detail TEXT,
            PRIMARY KEY(sprint,name));
    """)


def current():
    plan = json.loads(CURRENT.read_text(encoding="utf-8"))
    validate(plan)
    return plan


def validate(plan):
    if plan.get("schema") != "nsr.sprint/1" or not plan.get("revision"):
        raise ValueError("Expected a versioned sprint manifest")
    stages = plan["stages"]
    if not isinstance(stages, list) or not 1 <= len(stages) <= 32:
        raise ValueError("Expected 1–32 stages")
    known = set()
    for stage in stages:
        key = stage["id"]
        if not re.fullmatch("[a-z][a-z0-9_]{0,63}", key) or key in known or not stage["validate"].strip():
            raise ValueError("Each stage needs a unique ID and review criterion")
        lab.validate(stage["script"])
        if any(parent not in known or outcome not in OUTCOMES for parent, outcome in stage["when"].items()):
            raise ValueError("Conditions must reference an earlier stage and a registered outcome")
        known.add(key)


def sources():
    return {name: lab.source_id(path) for name, path in (
        ("runner", __file__), ("laws", lab.__file__), ("arithmetic", lab.worlds.__file__),
        ("oracle", oracle.__file__))}


def start(db):
    plan, pins = current(), sources()
    key = lab.digest([plan, pins])
    with transaction(db):
        db.execute("INSERT OR IGNORE INTO wb_sprints(id,manifest,sources) VALUES(?,?,?)",
                   (key, lab.canonical(plan), lab.canonical(pins)))
        db.executemany("INSERT OR IGNORE INTO wb_sprint_steps(sprint,name,ordinal) VALUES(?,?,?)",
                       [(key, stage["id"], i) for i, stage in enumerate(plan["stages"])])
    return {"id": key}


def audit(run):
    """Independently reconstruct both values, the verdict and every expected row."""
    script = run["script"]
    rows = []
    mul = oracle.product
    def add(x, y):
        return [a + b for a, b in zip(x, y, strict=True)]
    for i, (x, y, z) in enumerate(script["operands"]):
        for law in script["properties"]:
            if law == "associativity":
                left, right = mul(mul(x, y), z), mul(x, mul(y, z))
            elif law == "left_distributivity":
                left, right = mul(x, add(y, z)), add(mul(x, y), mul(x, z))
            elif law == "right_distributivity":
                left, right = mul(add(x, y), z), add(mul(x, z), mul(y, z))
            else:
                raise ValueError("No independent check for property")
            rows.append(dict(case=i, property=law, left=left, right=right, equal=left == right))
    if lab.canonical(rows) != lab.canonical(run["rows"]):
        raise ValueError("Independent arithmetic disagreed with recorded evidence")
    return "all_equal" if all(row["equal"] for row in rows) else "counterexample"


def tick(db):
    """Receipts are content-addressed. A crash before linking one is safe to replay."""
    if db.execute("SELECT paused OR fault IS NOT NULL FROM operator").fetchone()[0]:
        return
    row = db.execute("""SELECT s.id,s.manifest,s.sources,t.name,t.ordinal FROM wb_sprints s
        JOIN wb_sprint_steps t ON t.sprint=s.id WHERE t.status='waiting'
        ORDER BY s.rowid,t.ordinal LIMIT 1""").fetchone()
    if not row:
        return
    key, raw, pins, name, index = row
    stage = json.loads(raw)["stages"][index]
    previous = {n:(s,o) for n,s,o in db.execute(
        "SELECT name,status,outcome FROM wb_sprint_steps WHERE sprint=?", (key,))}
    status, outcome, receipt, detail = "done", None, None, ""
    for parent, required in stage["when"].items():
        state, actual = previous[parent]
        if state == "waiting":
            return
        if state != "done" or actual != required:
            status = "skipped"
            detail = f"{parent} requires {required}; observed {actual or state}"
            break
    if status == "done":
        try:
            if json.loads(pins) != sources():
                raise ValueError("Evaluator sources changed since start. Start the current revision.")
            receipt = lab.run_batch(db, [stage["script"]])["run_ids"][0]
            outcome = audit(lab.read_run(db, receipt))
        except (ValueError, ArithmeticError) as exc:
            status, detail = "error", str(exc)
    db.execute("""UPDATE wb_sprint_steps SET status=?,outcome=?,run_id=?,detail=?
                  WHERE sprint=? AND name=? AND status='waiting'""",
               (status, outcome, receipt, detail, key, name))


def report(db, key, evidence=False):
    row = db.execute("SELECT manifest,sources,review,reviewed_at FROM wb_sprints WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Unknown sprint")
    plan = json.loads(row[0])
    stages = []
    for name,index,status,outcome,receipt,detail in db.execute("""SELECT name,ordinal,status,outcome,run_id,detail
            FROM wb_sprint_steps WHERE sprint=? ORDER BY ordinal""", (key,)):
        entry = dict(id=name, status=status, outcome=outcome, run_id=receipt, detail=detail,
                     validate=plan["stages"][index]["validate"], when=plan["stages"][index]["when"])
        if receipt and evidence:
            entry["evidence"] = lab.read_run(db, receipt)
        stages.append(entry)
    return dict(id=key, plan=plan, sources=json.loads(row[1]), stages=stages, review=row[2], reviewed_at=row[3],
                finished=all(s["status"] != "waiting" for s in stages))


def review(db, key, note):
    if not isinstance(note, str) or not 1 <= len(note.strip()) <= 4000:
        raise ValueError("Enter a review note of 1–4000 characters")
    with transaction(db):
        if not report(db, key)["finished"]:
            raise ValueError("Wait for terminal results before recording your review")
        db.execute("UPDATE wb_sprints SET review=?,reviewed_at=CURRENT_TIMESTAMP WHERE id=?", (note.strip(), key))
    return {"id": key}


def desk(db):
    return dict(current=current(), runs=[dict(id=k, revision=r) for k,r in db.execute(
        "SELECT id,json_extract(manifest,'$.revision') FROM wb_sprints ORDER BY rowid DESC")])
