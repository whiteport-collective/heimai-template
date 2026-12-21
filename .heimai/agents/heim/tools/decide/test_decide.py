"""Tests for decide.py. Run: python -m unittest discover -s <this folder>"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DECIDE = Path(__file__).resolve().parent / "decide.py"


def decide(*args):
    return subprocess.run([sys.executable, str(DECIDE), *args], capture_output=True, text=True, encoding="utf-8")


class Add(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()
        self.doc = self.root / "docs" / "offer.md"
        self.doc.parent.mkdir()
        self.doc.write_text("# Offer\n\nThe price is **12 000 kr** for the [camp](http://x.se).\n\nWe start in May.\n", encoding="utf-8")
        self.file = self.root / ".heimai" / "decide.yaml"

    def tearDown(self):
        self.tmp.cleanup()

    def test_any_document_gets_an_entry_with_its_path_from_the_repo_root(self):
        r = decide("add", str(self.doc), "--quote", "The price is 12 000 kr for the camp", "--note", "Is this right?")
        self.assertEqual(r.returncode, 0, r.stderr)
        y = self.file.read_text(encoding="utf-8")
        self.assertIn("passages:\n  - path: docs/offer.md\n", y)
        self.assertIn('quote: "The price is 12 000 kr for the camp"', y)
        self.assertIn('note: "Is this right?"', y)

    def test_a_second_passage_joins_the_list_and_the_same_one_twice_is_skipped(self):
        decide("add", str(self.doc), "--quote", "We start in May")
        decide("add", str(self.doc), "--quote", "The price is 12 000 kr")
        again = decide("add", str(self.doc), "--quote", "We start in May")
        self.assertIn("already", again.stdout)
        y = self.file.read_text(encoding="utf-8")
        self.assertEqual((y.count("passages:"), y.count("path:")), (1, 2))

    def test_a_quote_not_found_exactly_once_stops_with_exit_2_and_writes_nothing(self):
        for q in ("Not in the text", "e"):
            r = decide("add", str(self.doc), "--quote", q)
            self.assertEqual(r.returncode, 2)
        self.assertFalse(self.file.exists())
        self.assertEqual(decide("add", str(self.root / "no.md"), "--quote", "x").returncode, 2)


if __name__ == "__main__":
    unittest.main()
