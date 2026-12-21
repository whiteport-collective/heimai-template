"""Tests for new.py (impact map). Run: python -m unittest discover -s <this folder>"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

NEW = Path(__file__).resolve().parent / "new.py"


def new(*args):
    return subprocess.run([sys.executable, str(NEW), *args], capture_output=True, text=True, encoding="utf-8")


class NewMap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".heimai").mkdir()
        (self.root / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: Camp\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_map_starts_in_the_default_folder_filled_and_checked(self):
        r = new("--heim", str(self.root), "--project", "Sommarkafé", "--person", "Åsa")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        y = (self.root / ".heimai" / "impact-map" / "impact-map.yaml").read_text(encoding="utf-8")
        self.assertIn('project: "Sommarkafé"', y)
        self.assertNotIn("{{", y)
        self.assertIn("Result: valid", r.stdout)
        self.assertIn("[needed", r.stdout)

    def test_a_second_run_leaves_the_map_as_it_is_and_workshops_are_numbered(self):
        new("--heim", str(self.root))
        mp = self.root / ".heimai" / "impact-map" / "impact-map.yaml"
        mp.write_text(mp.read_text(encoding="utf-8") + "# mine\n", encoding="utf-8")
        r = new("--heim", str(self.root), "--workshop", "The goals")
        self.assertIn("exists", r.stdout)
        self.assertTrue(mp.read_text(encoding="utf-8").endswith("# mine\n"))
        new("--heim", str(self.root), "--workshop", "Hanna's forces")
        names = sorted(p.name for p in mp.parent.glob("workshop-*.md"))
        self.assertEqual(names, ["workshop-1-the-goals.md", "workshop-2-hanna-s-forces.md"])

    def test_an_old_numbered_folder_is_still_the_heims_map_and_none_is_made_beside_it(self):
        old = self.root / ".heimai" / "02-impact-map"
        old.mkdir()
        r = new("--heim", str(self.root))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((old / "impact-map.yaml").is_file())
        self.assertFalse((self.root / ".heimai" / "impact-map").exists())

    def test_a_folder_the_floor_plan_does_not_name_is_said(self):
        r = new(str(self.root / ".heimai" / "maps" / "x"), "--heim", str(self.root))
        self.assertIn("impact_map:", r.stdout)


if __name__ == "__main__":
    unittest.main()
