"""Tests for the session file two computers could share. Run: python test_taken.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import handover  # noqa: E402


def run(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class TakenUpstream(unittest.TestCase):
    def test_the_other_computers_file_is_seen(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            run("init", "-q", "--bare", "-b", "main", str(t / "origin.git"), cwd=t)
            for name in ("mac", "surface"):
                run("clone", "-q", str(t / "origin.git"), name, cwd=t)
                run("config", "user.email", "a@example.com", cwd=t / name)
                run("config", "user.name", "A", cwd=t / name)
            (t / "surface" / "README.md").write_text("x\n", encoding="utf-8")
            run("add", ".", cwd=t / "surface")
            run("commit", "-q", "-m", "first", cwd=t / "surface")
            run("push", "-q", "-u", "origin", "main", cwd=t / "surface")
            run("pull", "-q", "origin", "main", cwd=t / "mac")
            rel = "sessions/u/idun/2026-12-15_20-25-u-idun-active.md"
            (t / "mac" / rel).parent.mkdir(parents=True)
            (t / "mac" / rel).write_text("x\n", encoding="utf-8")
            run("add", ".", cwd=t / "mac")
            run("commit", "-q", "-m", "session", cwd=t / "mac")
            run("push", "-q", "origin", "main", cwd=t / "mac")
            self.assertTrue(handover.taken_upstream(t / "surface" / rel, t / "surface"))
            self.assertFalse(handover.taken_upstream(t / "surface" / rel.replace("20-25", "20-26"), t / "surface"))

    def test_next_minute(self):
        self.assertEqual(handover.next_minute("2026-12-15_20-25-u"), "2026-12-15_20-26-u")
        self.assertEqual(handover.next_minute("2026-12-15_23-59-u"), "2026-12-16_00-00-u")


if __name__ == "__main__":
    unittest.main()
