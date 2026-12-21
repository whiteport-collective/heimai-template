"""Tests for new.py (scenario). Run: python -m unittest discover -s <this folder>"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = """project: "Camp"
goals:
- {id: G1, name: "Fill the camp", why: "w", objectives: [{objective: "o", target: "40 by May"}]}
personas:
- name: Hanna Hundägare
  id: P1
  priority: 1
  goals: [G1]
  forces:
  - {id: F1, dir: "+", name: "Safe booking", what: "w", why: "y", when: "n", f: 3, i: 3, fit: 3}
"""


def new(*args):
    return subprocess.run([sys.executable, str(HERE / "new.py"), *args], capture_output=True, text=True, encoding="utf-8")


class NewScenario(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".heimai" / "projects" / "camp").mkdir(parents=True)
        (self.root / ".heimai" / "impact-map").mkdir()
        (self.root / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: Camp\nlanguage: sv\n", encoding="utf-8")
        (self.root / ".heimai" / "impact-map" / "impact-map.yaml").write_text(MAP, encoding="utf-8")
        self.sdir = self.root / ".heimai" / "projects" / "camp" / "07-design" / "scenarios"
        self.base = ["camp", "--heim", str(self.root)]

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_persona_or_force_not_on_the_map_is_refused_and_nothing_is_made(self):
        r = new("camp", "Booking", "--persona", "Nobody", "--force", "x", "--heim", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertIn("no persona 'Nobody'", r.stderr)
        r = new("camp", "Booking", "--persona", "Hanna", "--force", "Cheap", "--heim", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.sdir).exists())

    def test_scenarios_are_numbered_in_order_filled_and_in_the_floor_plans_language(self):
        r = new("camp", "Book a camp", "--persona", "Hanna", "--force", "Safe booking", "--heim", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        t = (self.sdir / "01-book-a-camp.md").read_text(encoding="utf-8")
        self.assertIn("scenario: book-a-camp", t)
        self.assertIn("persona: \"Hanna Hundägare\"", t)
        self.assertIn("goal: \"Hanna Hundägare / Safe booking\"", t)
        self.assertIn("lang: sv", t)
        self.assertNotIn("{{", t)
        self.assertIn("[needed: how and why they arrive", r.stdout)
        (self.sdir / "00-index.md").write_text("x", encoding="utf-8")
        new("camp", "Change dates", "--persona", "Hanna", "--force", "Safe booking", "--heim", str(self.root))
        self.assertTrue((self.sdir / "02-change-dates.md").is_file())

    def test_an_older_scenarios_folder_is_only_read_never_added_to(self):
        (self.root / ".heimai" / "projects" / "camp" / "C-UX-Scenarios").mkdir()
        r = new("camp", "Book", "--persona", "Hanna", "--force", "Safe booking", "--heim", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertIn("older shape", r.stderr)


if __name__ == "__main__":
    unittest.main()
