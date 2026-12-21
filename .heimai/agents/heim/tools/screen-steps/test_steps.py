"""Tests for screen-steps mark: one line in steps.jsonl on the recording's clock. The same mark on a recording made by
local.py on a stand-in sound card is in meeting-live's tests (CheckOnARunningRecording).
Run: python -m unittest discover -s <this folder>"""
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import steps  # noqa: E402


class Mark(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def row(self, r):
        with open(self.d / "transcript.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    def marks(self):
        return [json.loads(l) for l in (self.d / "steps.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_t_is_seconds_on_the_transcripts_clock(self):
        self.row({"event": "joined", "title": "t", "at": "2026-12-13T21:05:00", "t0": time.time() - 74.2})
        code, line = steps.mark(self.d, "do", "Open BotFather in Telegram and send /newbot")
        self.assertEqual(code, 0, line)
        self.assertTrue(line.startswith("Marked do at 1:14: "), line)
        code, line = steps.mark(self.d, "private-start", "bot token shown")
        code, line = steps.mark(self.d, "private-end")
        m = self.marks()
        self.assertEqual([x["kind"] for x in m], ["do", "private-start", "private-end"])
        self.assertAlmostEqual(m[0]["t"], 74.2, delta=0.3)
        self.assertEqual(m[0]["text"], "Open BotFather in Telegram and send /newbot")
        self.assertEqual(m[2]["text"], "")
        self.assertEqual(list(m[0]), ["t", "kind", "text"])

    def test_an_older_transcript_without_t0_uses_its_start_time(self):
        import datetime
        at = (datetime.datetime.now() - datetime.timedelta(seconds=30)).isoformat(timespec="seconds")
        self.row({"event": "joined", "title": "t", "at": at})
        code, line = steps.mark(self.d, "note", "å, ä och ö")
        self.assertEqual(code, 0, line)
        self.assertAlmostEqual(self.marks()[0]["t"], 30, delta=1.5)
        self.assertEqual(self.marks()[0]["text"], "å, ä och ö")

    def test_after_the_end_the_mark_is_at_the_end(self):
        self.row({"event": "joined", "title": "t", "at": "x", "t0": time.time() - 300})
        self.row({"event": "ended", "reason": "stopped", "duration": 253.4})
        code, line = steps.mark(self.d, "done")
        self.assertEqual(code, 0, line)
        self.assertIn("(the recording had ended: at its end)", line)
        self.assertEqual(self.marks()[0]["t"], 253.4)

    def test_every_kind_in_tool_md_and_no_other(self):
        tool = (HERE / "tool.md").read_text(encoding="utf-8")
        line = next(l for l in tool.splitlines() if l.startswith("**Kinds for `mark`:**"))
        listed = tuple(k.strip("` ,.") for k in line.split(":**", 1)[1].split(","))
        self.assertEqual(listed, steps.KINDS)
        self.row({"event": "joined", "title": "t", "at": "x", "t0": time.time()})
        code, line = steps.mark(self.d, "milestone", "x")
        self.assertEqual(code, 1)
        self.assertIn("no kind 'milestone'", line)
        self.assertFalse((self.d / "steps.jsonl").exists())

    def test_no_recording_no_mark(self):
        code, line = steps.mark(self.d, "do", "x")
        self.assertEqual(code, 1)
        self.assertIn("no recording's clock", line)
        self.assertFalse((self.d / "steps.jsonl").exists())

    def test_the_command_line(self):
        self.row({"event": "joined", "title": "t", "at": "x", "t0": time.time() - 5})
        r = subprocess.run([sys.executable, str(HERE / "steps.py"), "mark", str(self.d), "check", "Du ser rutan"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("Marked check at 0:05: "), r.stdout)
        self.assertEqual(self.marks()[0]["text"], "Du ser rutan")


if __name__ == "__main__":
    unittest.main()
