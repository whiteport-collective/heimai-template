"""Tests for governance-init. Run: python -m unittest discover -s <this folder>"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
import floor  # noqa: E402

SCAFFOLD = HERE.parent / "heim-scaffold" / "scaffold.py"
INIT = HERE / "init.py"


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8")


class Trace(unittest.TestCase):
    def heim(self, d):
        run(SCAFFOLD, "create", "--name", "Northwind", "--kind", "business", "--into", d, "--yes")
        return Path(d) / ".heimai"

    def test_it_writes_a_structure_line_and_a_ledger_line(self):
        with tempfile.TemporaryDirectory() as d:
            hd = self.heim(d)
            r = run(INIT, "--org", "northwind", "--name", "Northwind", "--heim", d, "--yes", "--date", "2026-12-11")
            self.assertEqual(r.returncode, 0, r.stderr)
            cfg = floor.read_yaml(hd / "heimai.yaml")
            self.assertIn("governance", cfg["structure"])
            self.assertEqual(cfg["governance"], ".heimai/governance-compliance/")
            self.assertIn(".heimai/governance-compliance", floor.made(d))

    def test_a_second_run_adds_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            hd = self.heim(d)
            run(INIT, "--org", "northwind", "--name", "Northwind", "--heim", d, "--yes")
            once = (hd / "heimai.yaml").read_text(encoding="utf-8"), (hd / "made.log").read_text(encoding="utf-8")
            run(INIT, "--org", "northwind", "--name", "Northwind", "--heim", d, "--yes")
            self.assertEqual(((hd / "heimai.yaml").read_text(encoding="utf-8"), (hd / "made.log").read_text(encoding="utf-8")), once)

    def test_nothing_is_written_without_yes(self):
        with tempfile.TemporaryDirectory() as d:
            hd = self.heim(d)
            before = (hd / "heimai.yaml").read_text(encoding="utf-8")
            run(INIT, "--org", "northwind", "--name", "Northwind", "--heim", d)
            self.assertEqual((hd / "heimai.yaml").read_text(encoding="utf-8"), before)
            self.assertNotIn(".heimai/governance-compliance", floor.made(d))


if __name__ == "__main__":
    unittest.main()
