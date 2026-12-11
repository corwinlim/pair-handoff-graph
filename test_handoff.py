"""Exercise the public CLI and reopen the Relate store in every subprocess."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name("handoff.py")


class HandoffTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.store = Path(directory) / "test.rl"
        self.call("seed")

    def call(self, *args, fails=False):
        result = subprocess.run(
            [sys.executable, str(CLI), "--db", str(self.store), *args],
            capture_output=True, text=True, timeout=10,
        )
        if fails:
            self.assertEqual(result.returncode, 1, result.stderr)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_reassignment_and_receipt_survive_reopen(self):
        self.assertEqual(self.call("inspect")["candidate"]["assignee"], "coordinator-a")
        self.assertEqual(self.call("receipt")["status"], "unsigned")
        self.assertEqual(self.call("revoke", "delegation-a")["candidate"]["assignee"],
                         "coordinator-b")
        for person, version in [("coordinator-a", "2"), ("coordinator-b", "1")]:
            self.assertIn("eligible assignee", self.call("ack", person, version, fails=True))
        signed = self.call("ack", "coordinator-b", "2")
        self.assertEqual(signed["receipt"]["receipt_id"], "handoff-001/v2")
        self.assertEqual(signed, self.call("receipt"))
        self.assertEqual(signed, self.call("ack", "coordinator-b", "2"))
        self.assertIn("closed", self.call("revoke", "delegation-b", fails=True))
        self.call("seed", fails=True)
        self.assertEqual(signed, self.call("receipt"))

    def test_no_eligible_assignee(self):
        self.call("revoke", "delegation-a")
        self.assertEqual(self.call("revoke", "delegation-b"), {
            "status": "coordinator_review", "candidate": None,
        })
        self.assertIn("eligible assignee", self.call("ack", "coordinator-b", "3", fails=True))
        self.assertEqual(self.call("receipt")["status"], "unsigned")


if __name__ == "__main__":
    unittest.main()
