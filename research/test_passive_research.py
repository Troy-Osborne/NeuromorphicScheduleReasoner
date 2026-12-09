import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import time
import unittest

from research import vps_fleet as fleet
from workbench.research_portal import make_app


class PassiveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)
        self.db = fleet.open_db(self.state)
        self.addCleanup(self.db.close)

    def test_queue_precedence_rotation_and_restart(self):
        self.assertEqual(fleet.practice_goal(self.state), "off")
        fleet.submit(self.state, 50000, 1)
        fleet.ingest(self.db, self.state / "inbox")
        fleet.schedule_practice(self.db, "balanced", 100)
        count = lambda: self.db.execute("SELECT count(*) FROM jobs").fetchone()[0]
        self.assertEqual(count(), 1)
        self.db.execute("UPDATE jobs SET state='verified'")
        fleet.schedule_practice(self.db, "balanced", 100)
        self.assertEqual(tuple(self.db.execute("SELECT size,seed FROM jobs WHERE id=2").fetchone()), (6,50001))
        self.db.execute("UPDATE jobs SET state='verified'")
        fleet.schedule_practice(self.db, "balanced", 159)
        self.assertEqual(count(), 2)
        fleet.schedule_practice(self.db, "balanced", 161)
        self.assertEqual(self.db.execute("SELECT size FROM jobs WHERE id=3").fetchone()[0], 16)
        self.db.execute("UPDATE jobs SET state='failed',finished=170 WHERE id=3")
        fleet.schedule_practice(self.db, "size-32", 250)
        self.assertEqual(count(), 3)
        self.db.commit()
        with fleet.open_db(self.state) as restarted:
            restarted.execute("UPDATE jobs SET state='verified',finished=255 WHERE id=1")
            fleet.schedule_practice(restarted, "size-32", 260)
            self.assertEqual(restarted.execute("SELECT size FROM jobs WHERE id=4").fetchone()[0], 32)
        restarted.close()

    def test_auth_goal_and_projection(self):
        credentials = self.state / "accounts"
        credentials.write_text(json.dumps({role: [role, hashlib.sha256(role.encode()).hexdigest()]
                                           for role in ("owner","observer")}))
        origin = "https://nsr.example"
        app = make_app(self.state, credentials, origin)

        def call(path, role="", method="GET", data="", site=origin, query=""):
            auth = base64.b64encode(f"{role}:{role}".encode()).decode()
            env = dict(QUERY_STRING=query, PATH_INFO=path, REQUEST_METHOD=method, HTTP_AUTHORIZATION="Basic " + auth,
                       HTTP_ORIGIN=site, CONTENT_TYPE="application/x-www-form-urlencoded",
                       CONTENT_LENGTH=str(len(data)))
            env["wsgi.input"] = io.BytesIO(data.encode())
            statuses = []
            def capture(status, headers):
                statuses.append(status)
                call.location = dict(headers).get("Location")
            body = b"".join(app(env, capture))
            return int(statuses[0][:3]), body.decode()

        self.assertEqual(call("/research")[0], 401)
        self.assertEqual(call("/research","observer")[0], 503)
        self.assertEqual(call("/director","observer","POST","goal=balanced")[0], 403)
        self.assertEqual(call("/director","owner","POST","goal=balanced","https://other.example")[0], 403)
        self.assertEqual(call("/director","owner","POST","goal=anything")[0], 400)
        self.assertEqual(call("/research","owner","POST","goal=balanced")[0], 405)
        self.assertEqual(fleet.practice_goal(self.state), "off")
        self.assertEqual(call("/director","owner","POST","goal=size-6")[0], 303)
        self.assertEqual(fleet.practice_goal(self.state), "size-6")
        self.assertEqual(call("/director","owner")[0], 200)
        self.assertEqual(call("/director","observer","POST","task=sum")[0], 403)
        self.assertEqual(call("/director","owner","POST","task=sum","https://other.example")[0], 403)
        for bad in ("task=bad", "task=sum&goal=off", "task=sum&task=", "task=sum&task=carry"):
            self.assertEqual(call("/director","owner","POST",bad)[0], 400)
        initial = call("/director", "owner")[1]
        self.assertIn("0 of 7", initial)
        self.assertIn("Run suggested task", initial)
        for key in ("micro", "composite", "training", "fleet"):
            self.assertIn(f"/director?menu={key}#{key}", initial)
            page = call("/director", "owner", query=f"menu={key}")[1]
            self.assertIn(f"<details id='{key}' open>", page)
            self.assertEqual(page.count(" open>"), 1)
        self.assertNotIn("<script>", call("/director", "owner", query="menu=<script>")[1])
        self.assertEqual(call("/director","owner","POST","task=fit-sum")[0], 303)
        self.assertEqual(call.location, "/director?menu=training#training")
        self.assertIn("Held out 0/4", call("/director","owner")[1])
        self.assertEqual(fleet.practice_goal(self.state), "size-6")
        fleet.schedule_practice(self.db, "size-6", time.time())
        result = fleet.episodes.episode(50000,6,"lexicographic")
        receipt = fleet.verified_partial.verify(result)
        self.db.execute("UPDATE jobs SET state='verified', finished=1, result=?,receipt=?",
                        (fleet.encode(result),fleet.encode(receipt)))
        fleet.snapshot(self.db, self.state, 1, {}, "idle", {"revision":"private-revision"})
        view = fleet.read_json(self.state / "status.json", fleet.MAX_RESULT)
        self.assertEqual(view["resolution_history"]["6"][1],
                         {"cases":1,"resolved":int(result["terminal"]!="unknown")})
        view.update(updated_at=0, recent_submissions=[{"detail":"private detail"}])
        fleet.episodes.atomic(self.state / "status.json", view)
        status, body = call("/research","observer")
        self.assertEqual(status, 200)
        self.assertIn("Last checkpoint", body)
        self.assertNotIn("/director", body)
        self.assertIn("Back to director", call("/research", "owner")[1])
        for task in ("inhibit", "select", "carry", "sum", "fit-carry", "fit-mixed"):
            self.assertEqual(call("/director", "owner", "POST", "task="+task)[0], 303)
        finished = call("/director", "owner")[1]
        self.assertIn("All checks recorded", finished)
        self.assertNotIn("Run suggested task", finished)
        self.assertIn("<details id='training' open>", finished)
        for secret in ("private-revision","private detail",receipt["result_sha256"]):
            self.assertNotIn(secret, body)
