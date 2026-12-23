"""The offline page must ship exactly the current fixtures and policy."""
import json
import unittest
from pathlib import Path


class Preview(unittest.TestCase):
    def test_examples_are_current(self):
        directory = Path(__file__).resolve().parent
        page = (directory / "index.html").read_text("utf8")
        data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split('</script>', 1)[0])
        self.assertEqual(data["cases"], {p.stem: json.loads(p.read_text("utf8"))
                                          for p in (directory / "examples").glob("*.json")})
        self.assertEqual(set(data["names"]), set(data["cases"]))
        self.assertEqual(data["lab"], True)

    def test_offline(self):
        page = (Path(__file__).resolve().parent / "index.html").read_text("utf8")
        for marker in ('src="http', 'href="http', 'fetch(', 'XMLHttpRequest', 'WebSocket('):
            self.assertNotIn(marker, page)


if __name__ == "__main__":
    unittest.main()
