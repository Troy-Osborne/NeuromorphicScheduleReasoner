"""Run the frozen context-switch and black-box protocols from the Workbench."""

import argparse
from contextlib import ExitStack, closing
import errno
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
import zipfile

from experiments.experiment_batch import digest, lock, read, sha
from research import box_ladder, context_switch_evidence
from workbench import paths, symbolic_queue

CAMPAIGNS = {
    "context": ("research.context_switch_v1", "context-switch"),
    "ladder": ("research.box_ladder", "black-box"),
}
SELECTIONS = {"both": ("context", "ladder"), "context": ("context",), "ladder": ("ladder",)}
PROFILES = ("smoke", "development")
TERMINAL = ("completed", "failed")


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS wb_auto_work (
        id TEXT PRIMARY KEY, selection TEXT NOT NULL, profile TEXT NOT NULL,
        status TEXT NOT NULL, created REAL NOT NULL, attempt INTEGER NOT NULL DEFAULT 0
    )""")


def folder(ident):
    if not isinstance(ident, str) or not re.fullmatch("[0-9a-f]{32}", ident):
        raise ValueError("Invalid Auto-work run ID")
    path = paths.ACTIVE / ".nsr" / "auto-work" / ident
    if path.resolve() != path:
        raise ValueError("Auto-work data folder is linked")
    return path


def start(db, selection, profile):
    if not isinstance(selection, str) or selection not in SELECTIONS or profile not in PROFILES:
        raise ValueError("Choose a campaign and a supported profile")
    with symbolic_queue.transaction(db):
        existing = db.execute(
            """SELECT id FROM wb_auto_work WHERE selection=? AND profile=?
               AND status IN ('queued', 'running')""", (selection, profile)).fetchone()
        if existing:
            return {"id": existing[0]}
        ident = uuid.uuid4().hex
        db.execute("""INSERT INTO wb_auto_work (id, selection, profile, status, created)
                      VALUES (?, ?, ?, 'queued', ?)""", (ident, selection, profile, time.time()))
    return {"id": ident}


def retry(db, ident):
    folder(ident)
    with symbolic_queue.transaction(db):
        updated = db.execute("UPDATE wb_auto_work SET status='queued' WHERE id=? AND status='failed'", (ident,))
        if not updated.rowcount:
            raise ValueError("Only a failed run can be retried")
    return {"id": ident}


def download(db, ident):
    filename = folder(ident) / "auto-work.zip"
    row = db.execute("SELECT status, attempt FROM wb_auto_work WHERE id=?", (ident,)).fetchone()
    if (not row or row[0] not in TERMINAL or not filename.is_file() or filename.is_symlink()
            or not current_report(filename.parent, row[1])):
        raise ValueError("Evidence ZIP is available after the run ends")
    return {"file": str(filename)}


def current_report(root, attempt):
    path = root / "evidence.json"
    if path.is_file() and not path.is_symlink():
        report = read(path)
        if report["attempt"] == attempt:
            return report
    return None


def snapshot(db):
    runs = []
    for ident, selection, profile, status, attempt in db.execute(
        """SELECT id, selection, profile, status, attempt FROM wb_auto_work
           ORDER BY status NOT IN ('queued', 'running'), created DESC, id LIMIT 20"""
    ):
        root = folder(ident)
        report = current_report(root, attempt) if status in TERMINAL else None
        progress = {}
        if status == "running":
            for name in SELECTIONS[selection]:
                log = root / f"{name}-{attempt:04}.log"
                if log.is_file():
                    with log.open("rb") as stream:
                        stream.seek(max(0, log.stat().st_size - 4096))
                        progress[name] = stream.read(4096).decode("utf-8", "replace").splitlines()[-4:]
        runs.append(dict(id=ident, selection=selection, profile=profile, status=status, attempt=attempt,
                         evidence=report, archive=bool(report) and (root / "auto-work.zip").is_file(),
                         progress=progress))
    return {"runs": runs, "paused": bool(db.execute("SELECT paused FROM operator").fetchone()[0])}


def waiting(db):
    return db.execute("""SELECT 1 FROM wb_auto_work WHERE status IN ('queued', 'running')
                         AND NOT (SELECT paused FROM operator)
                         AND NOT EXISTS (SELECT 1 FROM wb_runs WHERE status='running')""").fetchone()


def claim(db):
    with symbolic_queue.transaction(db):
        if not waiting(db):
            return None
        row = db.execute("""SELECT id, selection, profile, attempt FROM wb_auto_work
                            WHERE status IN ('queued', 'running')
                            ORDER BY status='queued', created, id LIMIT 1""").fetchone()
        ident, selection, profile, attempt = row
        if attempt:
            # The native runner can briefly outlive a stopped Auto-work process.
            with ExitStack() as locks:
                for name in SELECTIONS[selection]:
                    target = folder(ident) / CAMPAIGNS[name][1]
                    if target.is_dir() and target.resolve() == target:
                        try:
                            locks.enter_context(lock(target))
                        except OSError as exc:
                            if exc.errno in (errno.EACCES, errno.EAGAIN):
                                return None
                            raise
        db.execute("UPDATE wb_auto_work SET status='running', attempt=? WHERE id=?", (attempt + 1, ident))
    return ident, selection, profile, attempt + 1


def context_results(root, profile):
    validator = context_switch_evidence
    jobs = ([("c03", 9)] if profile == "smoke"
            else list(itertools.product(validator.TABLES, (9, 10, 11))))
    manifest = read(root / "manifest.json")
    split = "smoke" if profile == "smoke" else "dev"
    if (manifest["schema"] != "nsr.context_switch_campaign/1" or manifest["split"] != split
            or manifest["jobs"] != [list(job) for job in jobs]
            or manifest["endpoint_evidence"] != validator.EVIDENCE):
        raise ValueError("Unexpected context-switch manifest")
    shards = []
    for candidate, seed in jobs:
        path = root / f"{candidate}-{seed}.json"
        if path.is_file():
            summary = validator.verify(read(path), candidate, seed, digest(manifest))
            misses = [row for row in summary["rows"] if not
                      (row["endpoint_match"] and row["target_matches_reset"] and row["return_matches_initial"])]
            shards.append(dict(candidate=candidate, seed=seed, sha256=sha(path), rows=len(summary["rows"]),
                               endpoint_matches=summary["endpoint_matches"], reset_matches=summary["reset_matches"],
                               return_matches=summary["return_matches"], counterexamples=misses))
    return dict(planned=len(jobs), completed=len(shards), shards=shards)


def ladder_results(root, profile):
    filename = root / "return.zip"
    report = box_ladder.verify_return(filename)
    # The upstream verifier checks the grids named by the manifest. Also bind
    # that manifest to the requested profile's exact grid before reporting it.
    expected = ([[0, .85, "fixed8"]] if profile == "smoke" else
                [list(x) for x in itertools.product((0, 1, 2), (.4, .6, .85), ("native2", "fixed8"))])
    with zipfile.ZipFile(filename) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    native_profile = "smoke" if profile == "smoke" else "overnight"
    if manifest["profile"] != native_profile or manifest["contexts"] != expected:
        raise ValueError("Unexpected black-box ladder manifest")
    return dict(planned=report["planned_contexts"], completed=report["completed_contexts"],
                decisions=report["decisions"], test_exit_codes=report["test_exit_codes"],
                return_sha256=sha(filename))


def execute_campaign(root, name, profile, attempt):
    module, directory = CAMPAIGNS[name]
    target = root / directory
    if target.resolve() != target:
        raise ValueError("Campaign data folder is linked")
    mode = "smoke" if profile == "smoke" else ("dev" if name == "context" else "overnight")
    args = (["run", str(target), "--split", mode] if name == "context"
            else [str(target), "--profile", mode])
    with (root / f"{name}-{attempt:04}.log").open("xb") as log:
        code = subprocess.run([sys.executable, "-u", "-m", module, *args],
                              cwd=paths.ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
    result = {"exit_code": code}
    try:
        verifier = context_results if name == "context" else ladder_results
        result.update(verifier(target, profile))
        if result["completed"] != result["planned"]:
            result["error"] = "The verified grid is incomplete"
    except (OSError, ValueError, TypeError, KeyError, IndexError, zipfile.BadZipFile) as exc:
        result["error"] = str(exc)
    return result


def package(root, report):
    encoded_report = box_ladder.encoded(report)
    files = sorted(root.glob("*.log"))
    if (root / "plan.json").is_file():
        files.append(root / "plan.json")
    context_dir = root / "context-switch"
    if context_dir.is_dir() and not context_dir.is_symlink():
        files.extend(p for p in sorted(context_dir.glob("*.json"))
                     if p.name == "manifest.json" or re.fullmatch(r"c\d{2}-\d+\.json", p.name))
    ladder = root / "black-box" / "return.zip"
    if ladder.is_file() and ladder.parent.resolve() == ladder.parent:
        files.append(ladder)
    temporary = root / "auto-work.zip.tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        inventory = {"evidence.json": hashlib.sha256(encoded_report).hexdigest()}
        archive.writestr("evidence.json", encoded_report)
        for path in files:
            if not path.is_symlink():
                name = path.relative_to(root).as_posix()
                contents = path.read_bytes()
                inventory[name] = hashlib.sha256(contents).hexdigest()
                archive.writestr(name, contents)
        archive.writestr("sha256.json", box_ladder.encoded(inventory))
    temporary.replace(root / "auto-work.zip")
    box_ladder.atomic(root / "evidence.json", encoded_report)


def run(db, ident, selection, profile, attempt):
    root = folder(ident)
    stages = SELECTIONS[selection]
    report = dict(schema="nsr.auto_work_evidence/1", id=ident, selection=selection, profile=profile,
                  attempt=attempt, scope="exploratory_cpu_simulation", campaigns={})
    status = "failed"
    try:
        root.mkdir(parents=True, exist_ok=True)
        sources = {"workbench/auto_work.py"}
        if "context" in stages:
            sources.update(("research/context_switch_v1.py", "research/context_switch_evidence.py"))
        if "ladder" in stages:
            sources.update(box_ladder.SOURCES)
        fingerprints = {name: sha(paths.ROOT / name) for name in sorted(sources)}
        plan = dict(schema="nsr.auto_work_plan/1", selection=selection, profile=profile, sources=fingerprints)
        box_ladder.freeze(root / "plan.json", plan)
        for name in stages:
            report["campaigns"][name] = execute_campaign(root, name, profile, attempt)
        if any(sha(paths.ROOT / name) != value for name, value in fingerprints.items()):
            raise ValueError("Auto-work source files changed during this run")
        if all(result["exit_code"] == 0 and "error" not in result for result in report["campaigns"].values()):
            status = "completed"
    except (OSError, ValueError) as exc:
        report["error"] = str(exc)
    report["status"] = status
    try:
        package(root, report)
    except OSError as exc:
        print(f"Auto-work evidence could not be written: {exc}", file=sys.stderr)
        status = "failed"
    db.execute("UPDATE wb_auto_work SET status=? WHERE id=?", (status, ident))


def main():
    from workbench.apparatus import open_db

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    database = args.db.resolve()
    control = database.parent / f"{database.name}.auto-work"
    control.mkdir(exist_ok=True)
    with closing(open_db(database)) as db, ExitStack() as locks:
        try:
            locks.enter_context(lock(control))
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                return
            raise
        item = claim(db)
        if item:
            run(db, *item)


if __name__ == "__main__":
    main()
