"""Continuous local symbolic experiments. Run with python -m workbench.symbolic_queue."""
import argparse
from contextlib import contextmanager, closing
import hashlib
import json
from pathlib import Path
import random
import sqlite3
import time

from modal import encoded_worlds as worlds


def connect(path):
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 1:
        from workbench.operations import migrate
        with transaction(db):
            if db.execute("PRAGMA user_version").fetchone()[0] == 1:
                migrate(db)
    elif version != 2:
        db.close()
        raise ValueError("initialize a stream first")
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def initialize(path, tasks, shuffle, seed):
    # Refuse reuse so an existing stream and its evidence cannot be overwritten.
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE plan(tasks TEXT, shuffle INTEGER, seed INTEGER, cycle INTEGER, source TEXT);
            CREATE TABLE pending(id INTEGER PRIMARY KEY, priority INTEGER, task TEXT);
            CREATE TABLE results(id INTEGER PRIMARY KEY, task TEXT, case_id INTEGER, evidence TEXT,
                                 UNIQUE(task,case_id));
            PRAGMA user_version=1;
        """)
        db.execute("INSERT INTO plan VALUES(?,?,?,0,?)",
                   (json.dumps(tasks), shuffle, seed, fingerprint()))


def fingerprint():
    return hashlib.sha256(Path(worlds.__file__).read_bytes()).hexdigest()


def push(db, tasks):
    with transaction(db):
        # New requests go above older ones, preserving order within the request.
        top = db.execute("SELECT COALESCE(MAX(priority),0)+1 FROM pending").fetchone()[0]
        db.executemany("INSERT INTO pending(priority,task) VALUES(?,?)", [(top,t) for t in tasks])


def step(db, *, passive=False):
    with transaction(db):
        if passive:
            db.execute("UPDATE operator SET heartbeat=strftime('%s','now')")
        paused, refill, fault = db.execute("SELECT paused,refill,fault FROM operator").fetchone()
        if paused or fault:
            return None
        tasks, shuffle, seed, cycle, source = db.execute("SELECT * FROM plan").fetchone()
        if source != fingerprint():
            raise ValueError("component source changed; initialize a new stream")
        if not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone():
            if passive and not refill:
                return None
            mix = json.loads(tasks)
            if shuffle:
                random.Random(f"{seed}:{cycle}").shuffle(mix)
            db.executemany("INSERT INTO pending(priority,task) VALUES(0,?)", [(t,) for t in mix])
            db.execute("UPDATE plan SET cycle=cycle+1")
        item, task = db.execute("SELECT id,task FROM pending ORDER BY priority DESC,id LIMIT 1").fetchone()
        index = db.execute("SELECT COALESCE(MAX(case_id),-1)+1 FROM results WHERE task=?", (task,)).fetchone()[0]
        evidence = worlds.selected_experiment(task, index)
        receipt = db.execute("INSERT INTO results(task,case_id,evidence) VALUES(?,?,?)", (task,index,json.dumps(evidence)))
        verdict = {True:"true", False:"false", None:"unknown"}[evidence["box"]]
        db.execute("UPDATE jobs SET pending_id=NULL,result_id=?,verdict=? WHERE pending_id=?",
                   (receipt.lastrowid, verdict, item))
        db.execute("DELETE FROM pending WHERE id=?", (item,))
        return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("tasks", nargs="+", choices=worlds.SELECTORS)
    init.add_argument("--shuffle", action="store_true")
    init.add_argument("--seed", type=int, default=0)
    sub.add_parser("push").add_argument("tasks", nargs="+", choices=worlds.SELECTORS)
    run = sub.add_parser("run")
    run.add_argument("--limit", type=int, help="stop after this many cases (default: continuous)")
    run.add_argument("--interval", type=float, default=1.0, help="seconds between cases")
    sub.add_parser("status")
    sub.add_parser("latest")
    sub.add_parser("model", help="print latest ground Prolog model")
    args = parser.parse_args()
    if args.action == "init":
        initialize(args.database, args.tasks, args.shuffle, args.seed)
        return
    if not args.database.is_file():
        parser.error("initialize a stream first")
    db = connect(args.database)
    try:
        if args.action == "run":
            import math
            if (args.limit is not None and args.limit < 1) or not math.isfinite(args.interval) or args.interval < 0:
                parser.error("invalid interval or job limit")
            count = 0
            while args.limit is None or count < args.limit:
                result = step(db)
                if result is None:
                    break
                print(result["task"], result["case"], result["operation"], flush=True)
                count += 1
                if count != args.limit:
                    time.sleep(args.interval)
        elif args.action == "push":
            push(db, args.tasks)
        elif args.action == "status":
            print(json.dumps(dict(completed=dict(db.execute("SELECT task,count(*) FROM results GROUP BY task")),
                                  pending=[r[0] for r in db.execute("SELECT task FROM pending ORDER BY priority DESC,id")])))
        else:
            row = db.execute("SELECT evidence FROM results ORDER BY id DESC LIMIT 1").fetchone()
            if args.action == "model" and row:
                print(worlds.prolog_model(json.loads(row[0])) + ".")
            else:
                print(row[0] if row else "null")
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
