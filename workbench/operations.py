"""Persistent handoff between queue producers, workers and reviewers."""
import json
import time


def migrate(db):
    """Called inside a write transaction. Preserve unattributed v1 evidence."""
    for sql in (
        "CREATE TABLE campaigns(id TEXT PRIMARY KEY, question TEXT, budget INTEGER, reviewed INTEGER DEFAULT 0, review_note TEXT DEFAULT '')",
        """CREATE TABLE jobs(campaign TEXT NOT NULL, ordinal INTEGER NOT NULL, selector TEXT NOT NULL,
           pending_id INTEGER UNIQUE, result_id INTEGER UNIQUE, verdict TEXT,
           PRIMARY KEY(campaign,ordinal))""",
        "CREATE INDEX jobs_by_campaign_verdict ON jobs(campaign,verdict)",
        """CREATE TABLE operator(id INTEGER PRIMARY KEY CHECK(id=1), paused INTEGER DEFAULT 0,
           refill INTEGER DEFAULT 0, heartbeat REAL, fault TEXT)""",
        "INSERT INTO operator(id) VALUES(1)",
        "PRAGMA user_version=2",
    ):
        db.execute(sql)


def dashboard(db):
    paused, refill, beat, fault = db.execute("SELECT paused,refill,heartbeat,fault FROM operator").fetchone()
    runs = []
    for key, question, budget, reviewed, note in db.execute("SELECT * FROM campaigns ORDER BY rowid DESC"):
        counts = dict(db.execute("SELECT verdict,count(*) FROM jobs WHERE campaign=? AND verdict IS NOT NULL GROUP BY verdict",(key,)))
        done = sum(counts.values())
        witness = db.execute("""SELECT j.ordinal,r.id,r.evidence FROM jobs j JOIN results r ON r.id=j.result_id
                                WHERE j.campaign=? AND j.verdict='false' ORDER BY j.ordinal LIMIT 1""",(key,)).fetchone()
        sample = None if witness is None else dict(ordinal=witness[0], result_id=witness[1], evidence=json.loads(witness[2]))
        runs.append(dict(id=key,question=question,budget=budget,done=done,counts=counts,
                         reviewed=bool(reviewed),review_note=note,sample=sample, breakdown=breakdown(db,key)))
    return dict(paused=bool(paused),refill=bool(refill),online=beat is not None and time.time()-beat<10,
                heartbeat=beat,fault=fault,runs=runs)


def breakdown(db,key):
    rows = {}
    for selector,outcome,count in db.execute("""SELECT selector,coalesce(verdict,'pending'),count(*)
        FROM jobs WHERE campaign=? GROUP BY selector,verdict ORDER BY selector""",(key,)):
        rows.setdefault(selector,{})[outcome]=count
    return rows


def review(db, key, note=""):
    if not isinstance(note,str) or len(note)>2000:
        raise ValueError("Use at most 2000 characters for the review")
    updated = db.execute("""UPDATE campaigns SET reviewed=1, review_note=? WHERE id=? AND reviewed=0 AND
                          budget=(SELECT COUNT(result_id) FROM jobs WHERE campaign=campaigns.id)""",(note,key))
    if updated.rowcount!=1:
        raise ValueError("Review requires a completed, unread campaign")


def brief(db, key):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='submissions'").fetchone():
        raise ValueError("Unknown tracked campaign")
    row = db.execute("SELECT plan FROM submissions WHERE digest=?",(key,)).fetchone()
    if not row or not db.execute("SELECT 1 FROM campaigns WHERE id=?",(key,)).fetchone():
        raise ValueError("Unknown tracked campaign")
    cases = []
    for ordinal,selector,result_id,raw in db.execute("""SELECT j.ordinal,j.selector,r.id,r.evidence FROM jobs j
        LEFT JOIN results r ON r.id=j.result_id WHERE j.campaign=? ORDER BY j.ordinal""",(key,)):
        cases.append(dict(ordinal=ordinal,selector=selector,result_id=result_id,
                          evidence=json.loads(raw) if raw else None))
    return dict(schema="nsr.campaign_handoff/1", plan_id=key,plan=json.loads(row[0]),
                source_sha256=db.execute("SELECT source FROM plan").fetchone()[0],
                review_note=db.execute("SELECT review_note FROM campaigns WHERE id=?",(key,)).fetchone()[0],
                outcomes_by_selector=breakdown(db,key), completed=sum(c["result_id"] is not None for c in cases),budget=len(cases),cases=cases)
