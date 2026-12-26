import io
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import lab


def sample(case="recover"):
    return json.loads((lab.HERE / "examples" / (case + ".json")).read_text("utf8"))


class LabTests(unittest.TestCase):
    @patch("lab.socket.AF_UNIX", 1, create=True)
    @patch("lab.socket.socket")
    def test_empty_or_truncated_response_cannot_prove_staleness(self, create):
        client = create.return_value.__enter__.return_value
        stream = client.makefile.return_value.__enter__.return_value
        for line in (b"", b"\n", b"nonce", b"old", b"x" * 80):
            with self.subTest(line=line):
                stream.readline.return_value = line
                reply = lab.exchange("fake", b"echo nonce")
                self.assertIsNone(reply)
                rows = sample()
                rows[1]["probe"] = lab.probe_result(reply, b"nonce")
                self.assertEqual(lab.classify(rows), "unknown")
        for line, expected in ((b"old\n", "wrong"), (b"nonce\n", "match")):
            stream.readline.return_value = line
            reply = lab.exchange("fake", b"echo nonce")
            self.assertEqual(lab.probe_result(reply, b"nonce"), expected)

    def test_examples(self):
        for case, verdict in [("recover", "recovered"), ("stale", "stale"), ("limit", "limit")]:
            self.assertEqual(lab.classify(sample(case)), verdict)

    def test_bad_baseline(self):
        rows = sample()
        rows[0]["probe"] = "wrong"
        self.assertEqual(lab.classify(rows), "unknown")

    def test_same_process_is_not_a_restart(self):
        rows = sample()
        rows[1]["generation"] = 1
        self.assertEqual(lab.classify(rows), "unknown")

    def test_active_without_fresh_response(self):
        rows = sample()
        rows[1]["probe"] = "none"
        self.assertEqual(lab.classify(rows), "unknown")

    def test_terminal_failure_is_not_always_a_limit(self):
        rows = sample("limit")
        rows[-1]["result"] = "exit-code"
        self.assertEqual(lab.classify(rows), "unknown")

    def test_incomplete_or_inconsistent(self):
        rows = sample()
        for case in (None, [], rows[:1], rows + rows, [None, None], [rows[0], {}],
                     [dict(rows[0], generation=True), rows[1]], sample("limit")[:3]):
            self.assertEqual(lab.classify(case), "unknown")

    def test_explicit_limit(self):
        self.assertTrue(lab.confirmed_limit({"ActiveState": "failed", "Result": "start-limit-hit"},
                                            "fake.service"))

    @patch("lab.command", return_value="fake.service: Start request repeated too quickly.")
    def test_journal_confirmation(self, run):
        state = {"ActiveState": "failed", "Result": "exit-code", "NRestarts": "3"}
        self.assertTrue(lab.confirmed_limit(state, "fake.service"))
        self.assertIn("fake.service", run.call_args.args)

    @patch("lab.time.sleep")
    @patch("lab.command", return_value="other.service: Start request repeated too quickly.")
    def test_unrelated_event_never_confirms(self, run, sleep):
        state = {"ActiveState": "failed", "Result": "exit-code", "NRestarts": "3"}
        self.assertFalse(lab.confirmed_limit(state, "fake.service"))

    def test_offline_cli(self):
        expected = {
            "recover": ("recovered", "Neustart belegt", "Restart verified"),
            "stale": ("stale", "Freigabe stoppen", "Hold the release"),
            "limit": ("limit", "Keine weiteren Starts", "Stop retries"),
        }
        for name in lab.CASES:
            for lang in ("de", "en"):
                result = subprocess.run([sys.executable, "-B", str(lab.HERE / "lab.py"),
                                         "replay", name, "--lang", lang],
                                        timeout=8, capture_output=True)
                self.assertEqual(result.returncode, 0)
                data = json.loads(result.stdout)
                self.assertEqual(data["mode"], "replay")
                self.assertEqual(data["test"], "PASS")
                self.assertEqual(data["observations"], sample(name))
                verdict, de, en = expected[name]
                self.assertEqual(data["verdict"], verdict)
                self.assertIn(de if lang == "de" else en, data["action"])

    def replay_as_recovery(self, rows):
        output = io.StringIO()
        with patch.object(sys, "argv", ["lab.py", "replay", "recover"]), \
                patch.object(lab.Path, "read_text", return_value=json.dumps(rows)), \
                patch.object(sys, "stdout", output):
            self.assertEqual(lab.main(), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["test"], "FAIL")
        return report

    def test_wrong_reply_blocks_expected_recovery(self):
        report = self.replay_as_recovery(sample("stale"))
        self.assertEqual(report["verdict"], "stale")
        self.assertIn("Hold the release", report["action"])

    def test_missing_probe_requires_new_observation(self):
        rows = sample()
        rows[1]["probe"] = "none"
        report = self.replay_as_recovery(rows)
        self.assertEqual(report["verdict"], "unknown")
        self.assertIn("repeat the test", report["action"])


if __name__ == "__main__":
    unittest.main()
