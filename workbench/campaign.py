"""Submit a reproducible priority mix, or export a consistent experiment snapshot."""
import argparse
import hashlib
import json
import random
import sqlite3
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory

from workbench import apparatus as A
from modal import encoded_worlds as W
from workbench import symbolic_queue as Q


def submit(db, plan):
    if set(plan) != {"schema","question","selectors","rounds","shuffle_seed"} or plan["schema"] != "nsr.workbench.mix/1":
        raise ValueError("Unrecognised plan schema")
    selectors, rounds, seed = plan["selectors"], plan["rounds"], plan["shuffle_seed"]
    if (not isinstance(selectors,list) or not selectors or not all(s in W.SELECTORS for s in selectors)
            or type(rounds) is not int or not 1 <= rounds or rounds*len(selectors)>10000
            or type(seed) is not int or not isinstance(plan["question"], str) or not plan["question"].strip()):
        raise ValueError("Invalid mix or budget")
    canonical = json.dumps(plan, sort_keys=True, separators=(",",":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    rng = random.Random(seed)
    with Q.transaction(db):
        db.execute("CREATE TABLE IF NOT EXISTS submissions(digest TEXT PRIMARY KEY, plan TEXT)")
        db.execute("INSERT INTO submissions VALUES(?,?)",(digest,canonical))
        priority = db.execute("SELECT COALESCE(MAX(priority),0)+1 FROM pending").fetchone()[0]
        db.execute("INSERT INTO campaigns(id,question,budget) VALUES(?,?,?)",(digest,plan["question"],rounds*len(selectors)))
        ordinal = 0
        for _ in range(rounds):
            block = selectors.copy()
            rng.shuffle(block)
            for selector in block:
                ordinal += 1
                pending = db.execute("INSERT INTO pending(priority,task) VALUES(?,?)",(priority,selector))
                db.execute("INSERT INTO jobs(campaign,ordinal,selector,pending_id) VALUES(?,?,?,?)",
                           (digest,ordinal,selector,pending.lastrowid))
    return {"plan_sha256":digest,"queued":rounds*len(selectors)}


def export(db, target):
    # SQLite backup captures a consistent view even when a separate worker is active.
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"workbench.sqlite"
        snap = sqlite3.connect(path)
        try:
            db.backup(snap)
            totals = {}
            for key, raw in snap.execute("SELECT task,evidence FROM results ORDER BY id"):
                outcome = json.loads(raw)["box"]
                row = totals.setdefault(key, {"true":0, "false":0, "unknown":0})
                row[{True:"true",False:"false",None:"unknown"}[outcome]] += 1
            status = A.state(snap)
            report = dict(scope="saved symbolic cases across the entire stream",
                          evaluator_sha256=snap.execute("SELECT source FROM plan").fetchone()[0],
                          campaigns=status["desk"]["runs"], completed=status["completed"], box_counts=totals, composite_probes=status["probes"])
        finally:
            snap.close()
        with ZipFile(target,"x",compression=ZIP_DEFLATED) as z:
            z.write(path,"workbench.sqlite")
            z.writestr("summary.json",json.dumps(report,indent=2))
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    sub.add_parser("submit").add_argument("plan",type=Path)
    sub.add_parser("export").add_argument("file",type=Path)
    args=parser.parse_args()
    db=A.open_db()
    try:
        print(json.dumps(submit(db,json.loads(args.plan.read_text())) if args.command=="submit"
                         else export(db,args.file),indent=2))
    finally:
        db.close()
