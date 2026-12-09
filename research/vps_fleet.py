"""Continuously dispatch bounded synthetic research to workers on one VPS."""

from __future__ import annotations

import argparse
from contextlib import ExitStack, closing
from dataclasses import dataclass
from typing import BinaryIO
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid

from research import adaptive_partial_campaign as episodes, verified_partial
from workbench import offline_frontier as frontier

ROOT = frontier.ROOT
SCOPE = "synthetic_development_only"
SCHEMA = "nsr.vps_fleet/1"
MAX_ATTEMPTS = 3
MAX_PENDING = 72
MAX_RESULT = 128 * 1024
HEARTBEAT_SECONDS = 2
MIN_FREE_BYTES = 128 * 1024 * 1024
SOURCES = (Path(__file__), Path(verified_partial.__file__), *frontier.SOURCES)

GOALS = {"off": (), "balanced": episodes.SIZES,
         **{f"size-{size}": (size,) for size in episodes.SIZES}}
PRACTICE_INTERVAL = 60


def practice_goal(state):
    try:
        value = (state / "practice-goal").read_text(encoding="ascii")
    except FileNotFoundError:
        return "off"
    return value if value in GOALS else "off"


def set_practice_goal(state, goal):
    if goal not in GOALS:
        raise ValueError("Unknown practice goal")
    with tempfile.NamedTemporaryFile(mode="w", dir=state, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(goal)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(temporary, state / "practice-goal")
        finally:
            temporary.unlink(missing_ok=True)


def schedule_practice(db, goal, now):
    """Admit one fresh development case when the fleet has spare capacity."""
    sizes = GOALS[goal]
    if not sizes or db.execute("SELECT 1 FROM jobs WHERE state IN ('queued','running') LIMIT 1").fetchone():
        return
    last = db.execute("SELECT size,queued_at,state,finished FROM jobs WHERE submission GLOB 'practice-*' "
                      "ORDER BY id DESC LIMIT 1").fetchone()
    if last and now - last["queued_at"] < PRACTICE_INTERVAL:
        return
    if last and last["state"] == "failed" and not db.execute(
            "SELECT 1 FROM jobs WHERE state='verified' AND finished > ? LIMIT 1",
            (last["finished"],)).fetchone():
        return
    start = (sizes.index(last["size"]) + 1) % len(sizes) if last and last["size"] in sizes else 0
    for size in sizes[start:] + sizes[:start]:
        # Reserve upper-half seeds for idle work by convention. Skip any manual reservations.
        previous = db.execute("SELECT MAX(seed) FROM jobs WHERE size=? AND submission GLOB 'practice-*'",
                              (size,)).fetchone()[0]
        seed = (previous or 49999) + 1
        while seed <= 100000 and db.execute("SELECT 1 FROM jobs WHERE size=? AND seed=?",
                                            (size, seed)).fetchone():
            seed += 1
        if seed <= 100000:
            ident = f"practice-{size}-{seed}"
            with db:
                db.execute("INSERT INTO submissions VALUES (?, 'accepted', ?, ?)", (ident, goal, now))
                db.execute("INSERT INTO jobs(submission,size,seed,state,queued_at) VALUES (?,?,?,'queued',?)",
                           (ident, size, seed, now))
            return


DDL = """
CREATE TABLE IF NOT EXISTS submissions (
    id TEXT PRIMARY KEY, outcome TEXT NOT NULL, detail TEXT NOT NULL, submitted REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY, submission TEXT NOT NULL REFERENCES submissions(id),
    size INTEGER NOT NULL, seed INTEGER NOT NULL, state TEXT NOT NULL, queued_at REAL NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0, decision TEXT, context TEXT,
    finished REAL, receipt TEXT, result TEXT, UNIQUE(size, seed)
);
CREATE TABLE IF NOT EXISTS attempts (
    job INTEGER NOT NULL REFERENCES jobs(id), number INTEGER NOT NULL, token TEXT NOT NULL,
    slot INTEGER NOT NULL, started REAL NOT NULL, deadline REAL NOT NULL,
    finished REAL, outcome TEXT, wall_seconds REAL, result_bytes INTEGER,
    PRIMARY KEY(job, number)
);
CREATE INDEX IF NOT EXISTS fleet_queue ON jobs(state,id);
CREATE INDEX IF NOT EXISTS fleet_history ON jobs(size,finished DESC,id DESC) WHERE state='verified';
"""


def source_hashes():
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def read_json(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("JSON record exceeds size limit")
    return json.loads(raw)


def submission(seed, count):
    if type(count) is not int or not 1 <= count <= 36:
        raise ValueError("A submission must contain 1–36 episodes")
    if type(seed) is not int or not 0 <= seed <= 100000 - (count - 1) // len(episodes.SIZES):
        raise ValueError("Seed range must fit 0–100000")
    return {"schema": "nsr.vps_fleet_submission/1", "first_seed": seed, "jobs": count}


def submit(state, seed, count):
    request = submission(seed, count)
    ident = episodes.digest(request)
    inbox = state / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    # A unique temporary name also lets concurrent submissions safely retry the same ID.
    with tempfile.NamedTemporaryFile(mode="w", dir=inbox, delete=False, encoding="utf-8") as stream:
        temporary = Path(stream.name)
        try:
            stream.write(encode(request))
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink()
            raise
    try:
        os.replace(temporary, inbox / (ident + ".json"))
    finally:
        temporary.unlink(missing_ok=True)
    return ident


def ingest(db, inbox):
    for path in sorted(inbox.glob("*.json"), key=lambda p: (p.stat().st_mtime_ns, p.name)):
        ident = path.stem
        if not re.fullmatch("[0-9a-f]{64}", ident):
            continue
        if db.execute("SELECT 1 FROM submissions WHERE id=?", (ident,)).fetchone():
            path.unlink(missing_ok=True)
            continue
        try:
            raw = read_json(path, 1024)
            request = submission(raw["first_seed"], raw["jobs"])
            if raw != request or episodes.digest(request) != ident:
                raise ValueError("Submission identity mismatch")
        except (ValueError, KeyError, TypeError) as exc:
            with db:
                db.execute("INSERT INTO submissions VALUES (?, 'rejected', ?, ?)",
                           (ident, str(exc), time.time()))
            path.unlink(missing_ok=True)
            continue
        keys = [(episodes.SIZES[i % len(episodes.SIZES)],
                 request["first_seed"] + i // len(episodes.SIZES)) for i in range(request["jobs"])]
        pending = db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]
        if pending + len(keys) > MAX_PENDING:
            continue
        overlap = any(db.execute("SELECT 1 FROM jobs WHERE size=? AND seed=?", pair).fetchone()
                      for pair in keys)
        now = time.time()
        with db:
            db.execute("INSERT INTO submissions VALUES (?, ?, ?, ?)",
                       (ident, "rejected" if overlap else "accepted",
                        "Episode already registered" if overlap else f"{len(keys)} episodes", now))
            if not overlap:
                db.executemany("""INSERT INTO jobs(submission,size,seed,state,queued_at)
                                  VALUES (?,?,?,'queued',?)""",
                               ((ident, size, seed, now) for size, seed in keys))
        path.unlink(missing_ok=True)


def open_db(state):
    db = sqlite3.connect(state / "fleet.sqlite")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(DDL)
    return db


def finish_attempt(db, job, number, token, outcome, wall_seconds=None, result_bytes=None,
                   receipt=None, result=None):
    """Commit a verified receipt only while this exact attempt owns the job."""
    now = time.time()
    with db:
        changed = db.execute("""UPDATE attempts
            SET finished=?, outcome=?, wall_seconds=?, result_bytes=?
            WHERE job=? AND number=? AND token=? AND finished IS NULL
              AND EXISTS (SELECT 1 FROM jobs WHERE id=? AND attempt=? AND state='running')""",
                             (now, outcome, wall_seconds, result_bytes, job, number, token, job, number))
        if not changed.rowcount:
            return False
        state = "verified" if receipt is not None else "failed" if number >= MAX_ATTEMPTS else "queued"
        db.execute("UPDATE jobs SET state=?,finished=?,receipt=?,result=? WHERE id=?",
                   (state, None if state == "queued" else now,
                    encode(receipt) if receipt is not None else None,
                    encode(result) if result is not None else None, job))
    return True


def recover(db):
    rows = db.execute("SELECT job,number,token FROM attempts WHERE finished IS NULL").fetchall()
    for job, number, token in rows:
        finish_attempt(db, job, number, token, "coordinator_restarted")
    return len(rows)


def policy_context(db, size):
    previous = db.execute("""SELECT size,json_extract(result,'$.policy') AS policy,
                             json_extract(result,'$.terminal') AS terminal,
                             json_extract(result,'$.probes') AS probes,
                             json_extract(result,'$.cpu_seconds') AS cpu_seconds
                             FROM jobs WHERE size=? AND state='verified'
                             ORDER BY finished DESC,id DESC LIMIT 64""", (size,)).fetchall()
    return frontier.context({"probe_cost": 1., "cpu_cost": 1., "unresolved_cost": 10.},
                            list(reversed(previous)), size)


@dataclass
class Running:
    job: int
    size: int
    seed: int
    policy: str
    number: int
    token: str
    process: subprocess.Popen
    output: BinaryIO
    start: float
    expires: float


def dispatch(db, row, slot, timeout, state):
    if row["decision"] is None:
        context = policy_context(db, row["size"])
        decision = frontier.choose(context, time.monotonic() + 10)
    else:
        # Retries must execute the same frozen experiment.
        decision, context = json.loads(row["decision"]), json.loads(row["context"])
    job, size, seed, number = row["id"], row["size"], row["seed"], row["attempt"] + 1
    policy = decision["policy"]
    token = uuid.uuid4().hex
    started = time.time()
    with db:
        db.execute("UPDATE jobs SET state='running',attempt=?,decision=?,context=? WHERE id=?",
                   (number, encode(decision), encode(context), job))
        db.execute("""INSERT INTO attempts(job,number,token,slot,started,deadline)
                      VALUES (?,?,?,?,?,?)""", (job, number, token, slot, started, started + timeout))
    output = None
    try:
        output = tempfile.TemporaryFile(dir=state)
        start = time.monotonic()
        proc = subprocess.Popen([sys.executable, "-B", "-m", "research.vps_fleet", "episode",
                                 str(seed), str(size), policy], cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=output, env={"PATH": os.defpath, "LANG": "C.UTF-8",
                                                    "PYTHONDONTWRITEBYTECODE": "1"})
    except OSError:
        if output is not None:
            output.close()
        finish_attempt(db, job, number, token, "worker_launch_failed")
        return None
    return Running(job, size, seed, policy, number, token, proc, output, start, start + timeout)


def collect(db, running):
    proc = running.process
    code = proc.poll()
    now = time.monotonic()
    if code is None and now < running.expires:
        return False
    receipt = result = length = None
    if now >= running.expires:
        if code is None:
            proc.kill()
            proc.wait()
        outcome = "lease_expired"
    elif code != 0:
        outcome = f"worker_exit_{code}"
    else:
        try:
            running.output.seek(0)
            raw = running.output.read(MAX_RESULT + 1)
            length = len(raw)
            if length > MAX_RESULT:
                raise ValueError("Worker result exceeds size limit")
            result = json.loads(raw)
            if (result["seed"], result["size"], result["policy"], result["budget"]) != (
                    running.seed, running.size, running.policy, episodes.BUDGET):
                raise ValueError("Worker result does not match its assigned episode")
            result["probes"] = len(result["events"])
            receipt = verified_partial.verify(result)
            outcome = "verified"
        except (ValueError, TypeError, KeyError, IndexError):
            result = None
            outcome = "invalid_evidence"
    running.output.close()
    finish_attempt(db, running.job, running.number, running.token, outcome,
                   round(now - running.start, 6), length, receipt, result)
    return True


def resolution_history(db):
    """Two disjoint windows of independently verified cases for each graph size."""
    history = {}
    for size in episodes.SIZES:
        rows = db.execute("""SELECT json_extract(result,'$.terminal') FROM jobs
                             WHERE size=? AND state='verified'
                             ORDER BY finished DESC,id DESC LIMIT 16""", (size,)).fetchall()
        history[str(size)] = [{"cases": len(window),
                               "resolved": sum(row[0] in ("entailed", "contradicted") for row in window)}
                              for window in (rows[8:], rows[:8])]
    return history


def snapshot(db, state, slots, workers, stage, manifest):
    counts = {name: 0 for name in ("queued", "running", "verified", "failed")}
    counts.update(dict(db.execute("SELECT state,count(*) FROM jobs GROUP BY state")))
    recent = [dict(row) for row in db.execute("""SELECT j.id,j.size,j.seed,j.state,j.attempt,
                   a.outcome,a.wall_seconds,a.result_bytes,
                   round(a.started-j.queued_at,3) AS queue_and_retry_seconds,
                   json_extract(j.result,'$.terminal') AS terminal,
                   json_extract(j.result,'$.cpu_seconds') AS cpu_seconds,
                   json_extract(j.receipt,'$.result_sha256') AS result_sha256
          FROM jobs j LEFT JOIN attempts a ON a.job=j.id AND a.number=j.attempt
          WHERE a.job IS NOT NULL ORDER BY a.started DESC,j.id DESC LIMIT 16""")]
    requests = [dict(row) for row in db.execute("""SELECT id,outcome,detail FROM submissions
                                                  ORDER BY submitted DESC,id LIMIT 8""")]
    now = time.time()
    view = dict(schema=SCHEMA, scope=SCOPE, state=stage, updated_at=now,
                physical_status="unknown", revision=manifest["revision"],
                manifest_sha256=episodes.digest(manifest),
                counts=counts, workers=[], recent_jobs=recent, recent_submissions=requests,
                resolution_history=resolution_history(db), practice_goal=practice_goal(state),
                pending_submissions=sum(1 for _ in (state / "inbox").glob("*.json")))
    for slot in range(1, slots + 1):
        job = workers.get(slot)
        entry = dict(id=f"worker-{slot}", state="running" if job else "idle")
        if job:
            remaining = max(0, job.expires - time.monotonic())
            entry.update(job=job.job, pid=job.process.pid, size=job.size, seed=job.seed,
                         policy=job.policy, attempt=job.number, lease_remaining_seconds=round(remaining, 2))
        view["workers"].append(entry)
    episodes.atomic(state / "status.json", view)


def run(state, slots, timeout, stopping):
    from research.vps_mailbox import revision

    state.mkdir(parents=True, exist_ok=True)
    inbox = state / "inbox"
    inbox.mkdir(exist_ok=True)
    pause = state / "PAUSE"
    with frontier.lock(state), ExitStack() as resources:
        sources = source_hashes()
        manifest = dict(schema=SCHEMA, scope=SCOPE, sources=sources, probe_budget=episodes.BUDGET,
                        revision=revision(), python=platform.python_version())
        path = state / "manifest.json"
        if not path.exists():
            episodes.atomic(path, manifest)
        elif read_json(path, MAX_RESULT) != manifest:
            raise ValueError("Fleet source pins changed. Use a new state directory for the new revision.")
        db = resources.enter_context(closing(open_db(state)))
        recover(db)
        workers = {}
        next_heartbeat = 0
        try:
            while not stopping():
                changed = False
                for slot, item in tuple(workers.items()):
                    if item.process.poll() is not None and source_hashes() != sources:
                        raise ValueError("Fleet source pins changed during execution")
                    if collect(db, item):
                        del workers[slot]
                        changed = True
                disk_low = shutil.disk_usage(state).free < MIN_FREE_BYTES
                if not disk_low:
                    ingest(db, inbox)
                paused = pause.exists()
                if not paused and not disk_low:
                    if not workers and not stopping() and not any(inbox.glob("*.json")):
                        schedule_practice(db, practice_goal(state), time.time())
                    busy_sizes = {item.size for item in workers.values()}
                    for slot in range(1, slots + 1):
                        if slot in workers or pause.exists() or stopping():
                            continue
                        row = next((row for row in db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY id")
                                    if row["size"] not in busy_sizes), None)
                        if row is None:
                            break
                        if source_hashes() != sources:
                            raise ValueError("Fleet source pins changed during execution")
                        item = dispatch(db, row, slot, timeout, state)
                        if item is not None:
                            workers[slot] = item
                        busy_sizes.add(row["size"])
                        changed = True
                now = time.monotonic()
                if changed or now >= next_heartbeat:
                    stage = "disk_space_low" if disk_low else "paused" if paused else "working" if workers else "idle"
                    snapshot(db, state, slots, workers, stage, manifest)
                    next_heartbeat = now + HEARTBEAT_SECONDS
                time.sleep(.1 if workers else .5)
        finally:
            for item in workers.values():
                # A stopping or source-mismatched coordinator leaves unfinished attempts retryable.
                if item.process.poll() is None:
                    item.process.kill()
                item.process.wait()
                item.output.close()
                finish_attempt(db, item.job, item.number, item.token, "coordinator_stopped",
                               round(time.monotonic() - item.start, 6))
            snapshot(db, state, slots, {}, "stopped", manifest)


def evidence(state, job):
    uri = (state / "fleet.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute("BEGIN")
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job,)).fetchone()
        if row is None:
            raise ValueError("Unknown fleet job")
        value = dict(row)
        for key in ("decision", "context", "receipt", "result"):
            if value[key] is not None:
                value[key] = json.loads(value[key])
        fields = "number,slot,started,deadline,finished,outcome,wall_seconds,result_bytes"
        value["attempts"] = [dict(row) for row in db.execute(
            f"SELECT {fields} FROM attempts WHERE job=? ORDER BY number", (job,))]
    return {"schema": SCHEMA, "manifest": read_json(state / "manifest.json", MAX_RESULT), "job": value}


def verify_evidence(record):
    job = record["job"]
    manifest = record["manifest"]
    if manifest["schema"] != SCHEMA or manifest["scope"] != SCOPE:
        raise ValueError("Unexpected evidence scope")
    if manifest["sources"] != source_hashes():
        raise ValueError("Evidence source pins differ from this checkout")
    if job["state"] != "verified":
        raise ValueError("Job has no verified result")
    decision = frontier.choose(job["context"], time.monotonic() + 10)
    if decision != job["decision"]:
        raise ValueError("Stored Prolog decision does not replay")
    result = job["result"]
    if (result["size"], result["seed"], result["policy"], result["budget"]) != (
            job["size"], job["seed"], decision["policy"], manifest["probe_budget"]):
        raise ValueError("Evidence does not match this job")
    if verified_partial.verify(result) != job["receipt"]:
        raise ValueError("Stored evidence receipt does not replay")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("run", "submit", "pause", "resume", "status", "evidence"):
        actions.add_parser(name).add_argument("state", type=Path)
    actions.choices["run"].add_argument("--workers", type=int, choices=range(1, 4), default=1)
    actions.choices["run"].add_argument("--worker-seconds", type=int, choices=range(1, 121),
                                       metavar="1..120", default=60)
    actions.choices["submit"].add_argument("--first-seed", type=int, required=True)
    actions.choices["submit"].add_argument("--jobs", type=int, default=12)
    actions.choices["evidence"].add_argument("job", type=int)
    actions.choices["evidence"].add_argument("--verify", action="store_true")
    worker = actions.add_parser("episode")
    worker.add_argument("seed", type=int)
    worker.add_argument("size", type=int, choices=episodes.SIZES)
    worker.add_argument("policy", choices=episodes.POLICIES)
    args = parser.parse_args(argv)
    try:
        if args.action == "episode":
            submission(args.seed, 1)
            print(encode(episodes.episode(args.seed, args.size, args.policy)))
            return
        state = args.state.resolve()
        if args.action == "submit":
            print(submit(state, args.first_seed, args.jobs))
        elif args.action == "pause":
            (state / "PAUSE").touch()
        elif args.action == "resume":
            (state / "PAUSE").unlink(missing_ok=True)
        elif args.action == "status":
            print(encode(read_json(state / "status.json", MAX_RESULT)))
        elif args.action == "evidence":
            record = evidence(state, args.job)
            if args.verify:
                verify_evidence(record)
                record["offline_replay"] = "verified"
            print(encode(record))
        else:
            if not sys.platform.startswith("linux") or os.geteuid() == 0:
                parser.error("Run the coordinator as a non-root Linux user")
            stop = False

            def request_stop(*_):
                nonlocal stop
                stop = True

            signal.signal(signal.SIGTERM, request_stop)
            signal.signal(signal.SIGINT, request_stop)
            run(state, args.workers, args.worker_seconds, lambda: stop)
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Fleet {args.action}: {exc}\n")


if __name__ == "__main__":
    main()
