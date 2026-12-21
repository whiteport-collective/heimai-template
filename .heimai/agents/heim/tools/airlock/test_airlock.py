"""Tests for airlock.py where and new. Run: python -m unittest discover -s <this folder>"""
import datetime
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import airlock  # noqa: E402

FIXED = lambda path: None  # noqa: E731  a local fixed drive


class Refused(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_plain_local_folder_is_allowed(self):
        self.assertIsNone(airlock.refused(self.root / "Heim Recordings", [], FIXED))

    def test_synced_git_removable_and_network_are_refused(self):
        self.assertIn("OneDrive syncs", airlock.refused(self.root / "OneDrive" / "Videos" / "Heim Recordings",
                                                        [str(self.root / "OneDrive")], FIXED))
        self.assertIn("cloud client", airlock.refused(Path("G:/My Drive/Heim Recordings"), [], FIXED))
        self.assertIn("cloud client", airlock.refused(self.root / "Dropbox" / "x", [], FIXED))
        self.assertIn("cloud client", airlock.refused(self.root / "OneDrive - Northwind" / "x", [], FIXED))
        (self.root / "repo" / ".git").mkdir(parents=True)
        self.assertIn("git repo", airlock.refused(self.root / "repo" / "rec", [], FIXED))
        self.assertIn("removable", airlock.refused(self.root / "x", [], lambda p: "removable"))
        self.assertIn("network", airlock.refused(self.root / "x", [], lambda p: "network"))


class New(unittest.TestCase):
    def test_date_time_title_and_never_twice(self):
        with tempfile.TemporaryDirectory() as t:
            now = datetime.datetime(2026, 12, 13, 21, 5)
            a = airlock.new("Demo 4: agents & tools", Path(t) / "Heim Recordings", now)
            b = airlock.new("Demo 4: agents & tools", Path(t) / "Heim Recordings", now)
            self.assertEqual(a.name, "2026-12-13_21-05-demo-4-agents-tools")
            self.assertEqual(b.name, "2026-12-13_21-05-demo-4-agents-tools-2")
            self.assertTrue(a.is_dir() and b.is_dir())

    def test_slug_keeps_swedish_letters_readable(self):
        self.assertEqual(airlock.slug("Möte med Åsa"), "mote-med-asa")
        self.assertEqual(airlock.slug("!!!"), "recording")


class Command(unittest.TestCase):
    def test_where_prints_the_folder_and_its_source(self):
        r = subprocess.run([sys.executable, str(HERE / "airlock.py"), "where"], capture_output=True, text=True, encoding="utf-8")
        self.assertIn("Heim Recordings" if r.returncode == 0 else "Refused", r.stdout)


if __name__ == "__main__":
    unittest.main()
