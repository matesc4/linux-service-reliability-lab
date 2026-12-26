"""The offline page must ship exactly the current fixtures and policy."""
import json
import unittest
from pathlib import Path


class Preview(unittest.TestCase):
    directory = Path(__file__).resolve().parent
    page = (directory / "index.html").read_text("utf8")
    data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split('</script>', 1)[0])

    def test_examples_are_current(self):
        examples = (self.directory / "examples").glob("*.json")
        self.assertEqual(self.data["cases"], {p.stem: json.loads(p.read_text("utf8")) for p in examples})
        self.assertEqual(set(self.data["names"]), set(self.data["cases"]))
        self.assertEqual(self.data["lab"], True)

    def test_initial_checkpoint_is_the_wrong_reply_after_restart(self):
        initial = self.data["initial"]
        case = initial["chosen"]
        self.assertEqual(case, "stale")
        self.assertEqual(self.data["names"][case], ["Falsche Antwort", "Wrong reply"])
        row = self.data["cases"][case][initial["selected"]]
        self.assertEqual((row["state"], row["generation"], row["probe"]), ("active", 2, "wrong"))

    def test_offline(self):
        for marker in ('src="http', 'href="http', 'fetch(', 'XMLHttpRequest', 'WebSocket('):
            self.assertNotIn(marker, self.page)


if __name__ == "__main__":
    unittest.main()
