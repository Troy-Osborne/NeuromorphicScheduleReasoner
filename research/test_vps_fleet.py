from contextlib import closing
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

from research import vps_fleet as fleet


def eventually(action, predicate, seconds=25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = action()
        if predicate(value):
            return value
        time.sleep(0.05)
    raise AssertionError("Condition did not become true before timeout")


@unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("swipl"),
                     "Linux and SWI-Prolog required")
class FleetLedgerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.state = Path(directory.name)
        self.addCleanup(directory.cleanup)
        self.db = fleet.open_db(self.state)
        self.addCleanup(self.db.close)

    def test_duplicate_and_overlapping_requests(self):
        ident = fleet.submit(self.state, 500, 5)
        self.assertEqual(fleet.submit(self.state, 500, 5), ident)
        fleet.ingest(self.db, self.state / "inbox")
        other = fleet.submit(self.state, 500, 6)
        fleet.ingest(self.db, self.state / "inbox")
        self.assertEqual(self.db.execute("SELECT count(*) FROM jobs").fetchone()[0], 5)
        self.assertEqual(self.db.execute("SELECT outcome FROM submissions WHERE id=?", (ident,)).fetchone()[0],
                         "accepted")
        self.assertEqual(self.db.execute("SELECT outcome FROM submissions WHERE id=?", (other,)).fetchone()[0],
                         "rejected")
        fleet.submit(self.state, 500, 5)
        fleet.ingest(self.db, self.state / "inbox")
        self.assertEqual(self.db.execute("SELECT count(*) FROM jobs").fetchone()[0], 5)

    def test_expiry_and_restart_fence_prior_attempts(self):
        fleet.submit(self.state, 500, 1)
        fleet.ingest(self.db, self.state / "inbox")
        select = "SELECT * FROM jobs"
        launch = subprocess.Popen

        def start_slow_worker(argv, **kwargs):
            if "research.vps_fleet" in argv:
                argv = [sys.executable, "-c", "import time; time.sleep(5)"]
            return launch(argv, **kwargs)

        with patch.object(fleet.subprocess, "Popen", side_effect=start_slow_worker):
            first = fleet.dispatch(self.db, self.db.execute(select).fetchone(), 1, 10, self.state)
            first.expires = 0
            self.assertTrue(fleet.collect(self.db, first))
            self.assertIsNotNone(first.process.poll())
            second = fleet.dispatch(self.db, self.db.execute(select).fetchone(), 1, 10, self.state)
            second.process.kill()
            second.process.wait(timeout=5)
            second.output.close()

        self.assertEqual(fleet.recover(self.db), 1)
        self.assertFalse(fleet.finish_attempt(self.db, second.job, second.number, second.token,
                                              "verified", receipt={"unexpected": True}))
        row = self.db.execute(select).fetchone()
        current = fleet.dispatch(self.db, row, 2, 10, self.state)
        self.assertEqual(current.policy, first.policy)
        self.assertFalse(fleet.finish_attempt(self.db, current.job, current.number, second.token, "stale"))
        current.process.wait(timeout=5)
        self.assertTrue(fleet.collect(self.db, current))
        self.assertEqual(self.db.execute(select).fetchone()["state"], "verified")
        self.assertEqual([row[0] for row in self.db.execute("SELECT outcome FROM attempts ORDER BY number")],
                         ["lease_expired", "coordinator_restarted", "verified"])


@unittest.skipUnless(sys.platform.startswith("linux") and os.geteuid() != 0
                     and shutil.which("swipl"), "Non-root Linux with SWI-Prolog required")
class FleetServiceTests(unittest.TestCase):
    def test_parallel_jobs_verified_through_independent_http_service(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            password_file = state / "status.sha256"
            password = "ab" * 32
            password_file.write_text(hashlib.sha256(password.encode()).hexdigest() + "\n", encoding="utf-8")
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                port = listener.getsockname()[1]
            http = subprocess.Popen(["swipl", "-q", "-s", "workbench/frontier_http.pl",
                                     "-g", "frontier_http:cli", "-t", "halt", "--",
                                     str(state / "status.json"), str(port), str(password_file)],
                                    cwd=fleet.ROOT)
            url = f"http://127.0.0.1:{port}/status"

            def request(credentials="operator:" + password, method="GET"):
                headers = {}
                if credentials:
                    headers["Authorization"] = "Basic " + base64.b64encode(credentials.encode()).decode()
                try:
                    with urllib.request.urlopen(urllib.request.Request(url, headers=headers, method=method),
                                                timeout=2) as response:
                        return response.status, json.load(response), response.headers
                except urllib.error.HTTPError as exc:
                    with exc:
                        return exc.code, None, exc.headers
                except urllib.error.URLError:
                    return None, None, {}

            def coordinator():
                return subprocess.Popen([sys.executable, "-B", "-m", "research.vps_fleet",
                                         "run", str(state), "--workers", "2"], cwd=fleet.ROOT)

            worker = None
            try:
                eventually(request, lambda result: result[0] == 503)
                self.assertEqual(request(None)[0], 401)
                self.assertEqual(request("operator:" + "bc" * 32)[0], 401)
                self.assertIn("NSR Fleet", request(None)[2]["WWW-Authenticate"])
                self.assertIn(request(method="POST")[0], (404, 405))

                (state / "PAUSE").touch()
                fleet.submit(state, 810, 20)
                worker = coordinator()
                paused = eventually(request, lambda r: r[0] == 200 and r[1]["counts"]["queued"] == 20)
                self.assertEqual(paused[1]["state"], "paused")
                self.assertFalse(paused[1]["stale"])
                self.assertEqual(paused[2]["Cache-Control"], "no-store")

                (state / "PAUSE").unlink()
                busy = eventually(request, lambda r: r[0] == 200 and r[1]["counts"]["running"] == 2)
                self.assertEqual(len({w["size"] for w in busy[1]["workers"]}), 2)
                done = eventually(request, lambda r: r[0] == 200 and r[1]["counts"]["verified"] == 20)
                self.assertEqual(done[1]["counts"]["failed"], 0)
                self.assertEqual(len(done[1]["recent_jobs"]), 16)

                worker.terminate()
                self.assertEqual(worker.wait(timeout=5), 0)
                self.assertEqual(request()[1]["state"], "stopped")
                self.assertIsNone(http.poll())

                # The native endpoint survives daemon restart. A new range can be
                # submitted after it exhausts the previous one.
                fleet.submit(state, 900, 1)
                worker = coordinator()
                eventually(request, lambda r: r[0] == 200 and r[1]["counts"]["verified"] == 21)
                uri = (state / "fleet.sqlite").as_uri() + "?mode=ro"
                with closing(sqlite3.connect(uri, uri=True)) as db:
                    ids = [row[0] for row in db.execute("SELECT id FROM jobs ORDER BY id")]
                self.assertEqual(len(ids), 21)
                for ident in ids:
                    fleet.verify_evidence(fleet.evidence(state, ident))
                tampered = fleet.evidence(state, ids[0])
                tampered["job"]["receipt"]["result_sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    fleet.verify_evidence(tampered)

                # The reply clearly marks a stale checkpoint while the server remains reachable.
                worker.terminate()
                worker.wait(timeout=5)
                archived = fleet.read_json(state / "status.json", fleet.MAX_RESULT)
                archived["updated_at"] -= 20
                fleet.episodes.atomic(state / "status.json", archived)
                self.assertTrue(request()[1]["stale"])
            finally:
                for process in (worker, http):
                    if process is not None and process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=5)
