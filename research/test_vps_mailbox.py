import tempfile
import unittest
from pathlib import Path
from research import vps_mailbox as M

class MailboxTests(unittest.TestCase):
    def test_exact_allowlist(self):
        c={"user":{"login":"owner"},"body":"NSR JOB context-smoke"}
        self.assertEqual(M.command(c,{"owner"}),"context-smoke")
        self.assertIsNone(M.command(c,{"other"}))
        for body in ["NSR JOB shell","NSR JOB context-smoke; ls","NSR JOB status\nother","NSR RESULT 1 status"]:
            self.assertIsNone(M.command({**c,"body":body},{"owner"}))
    def test_no_replay_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"mailbox.sqlite"
            db=M.connect(path)
            self.assertTrue(M.initialize(db,[{"id":12}]))
            self.assertFalse(M.claim(db,12,"status"))
            self.assertTrue(M.claim(db,13,"status"))
            self.assertFalse(M.claim(db,13,"status"))
            db.close()
            db=M.connect(path)
            M.recover(db)
            self.assertFalse(M.initialize(db,[{"id":13}]))
            self.assertFalse(M.claim(db,13,"status"))
            self.assertEqual(db.execute("SELECT state FROM jobs WHERE id=13").fetchone()[0],"interrupted")
            self.assertTrue(M.claim(db,14,"status"))
            M.finish(db,14,"complete",{"ok":True})
            self.assertEqual(db.execute("SELECT state FROM jobs WHERE id=14").fetchone()[0],"complete")
            db.close()
    def test_outbox_retries(self):
        class API:
            def __init__(self): self.messages=[]
            def post(self,body): self.messages.append(body)
        with tempfile.TemporaryDirectory() as tmp:
            db=M.connect(Path(tmp)/"db")
            M.initialize(db,[])
            api=API()
            M.deliver(db,api)
            M.deliver(db,api)
            self.assertEqual(len(api.messages),1)
            self.assertIn("Ready",api.messages[0])
            db.close()

if __name__=="__main__":
    unittest.main()
