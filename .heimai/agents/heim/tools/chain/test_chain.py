import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import chain  # noqa: E402

ACTION = """---
lang: sv
kind: action
---
# Filmen ut

Text.

## Kedjan

Ordningen.

| # | Konto | Vad | Vem | Efter | Tid | Status |
|---|---|---|---|---|---|---|
| 1 | Kanal, YouTube | Publicera | Hugin | | | klar 2026-12-20 |
| 2 | Anna, LinkedIn | Delar inlägget | Hugin, med Annas inloggning | 1 | inom 1h | öppen |
| 3 | Kanal, YouTube | Fäst kommentaren | Anna | 1 | | |
| 4 | Bo, LinkedIn | Gillar | Hugin | 2 | | öppen |

## Annat

| a | b |
|---|---|
| x | y |
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "000-01-filmen.md"
        self.path.write_text(ACTION, encoding="utf-8")
        self.made = []
        self.closed = []

        def fake_gh(*args):
            if args[:2] == ("issue", "create"):
                n = 100 + len(self.made)
                self.made.append(args)
                return f"https://github.com/o/r/issues/{n}"
            if args[:2] == ("issue", "close"):
                self.closed.append(args[2])
            return "1"

        self.p = [mock.patch.object(chain, "gh", fake_gh), mock.patch.object(chain, "ensure_label", lambda *a: None),
                  mock.patch.object(chain, "add_sub_issue", lambda *a: None),
                  mock.patch.object(chain, "file_url", lambda p, r: "https://github.com/o/r/blob/main/x.md#kedjan")]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def run_cmd(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = chain.main([*argv])
        return code, out.getvalue()


class Read(Base):
    def test_steps_as_the_glass_reads_them(self):
        steps = chain.Chain(self.path).steps()
        self.assertEqual([s["n"] for s in steps], ["1", "2", "3", "4"])
        self.assertEqual(steps[1]["who"], "Hugin, med Annas inloggning")
        self.assertEqual(steps[1]["time"], "inom 1h")

    def test_state(self):
        st = {s["n"]: s["state"] for s in chain.state_of(chain.Chain(self.path).steps())}
        self.assertEqual(st, {"1": "done", "2": "ready", "3": "ready", "4": "waiting"})

    def test_only_the_chain_table(self):
        self.assertEqual(len(chain.Chain(self.path).rows), 4)


class Start(Base):
    def test_dry_run_makes_nothing(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r")
        self.assertEqual(self.made, [])
        self.assertEqual(self.path.read_text(encoding="utf-8"), ACTION)

    def test_start_makes_parent_and_one_issue_per_open_step(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        titles = [a[a.index("--title") + 1] for a in self.made]
        self.assertEqual(titles, ["Filmen ut", "2. Anna, LinkedIn: Delar inlägget", "3. Kanal, YouTube: Fäst kommentaren",
                                  "4. Bo, LinkedIn: Gillar"])
        body = self.made[1][self.made[1].index("--body") + 1]
        self.assertEqual(body, "Step 2 of [Filmen ut](https://github.com/o/r/blob/main/x.md#kedjan).")
        c = chain.Chain(self.path)
        st = {s["n"]: s["status"] for s in c.steps()}
        self.assertEqual(st["2"], "öppen · #101")
        self.assertEqual(st["3"], "öppen · #102")
        self.assertIn('started: "', c.front)
        self.assertEqual(set(chain.started_steps(c.front)), {"2", "3", "4"})
        self.assertEqual(chain.front_value(c.front, "chain_issue"), "o/r#100")
        self.assertIn("## Annat", c.text)

    def test_second_start_makes_nothing_new(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        n = len(self.made)
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        self.assertEqual(len(self.made), n)


class Next(Base):
    def test_not_started_is_refused(self):
        with self.assertRaises(SystemExit):
            self.run_cmd("next", str(self.path))

    def test_ravens_only_and_ready_only(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        _, out = self.run_cmd("next", str(self.path), "--ravens", "--json")
        rows = json.loads(out)
        self.assertEqual([r["n"] for r in rows], ["2"])
        self.assertEqual(rows[0]["issue"], 101)
        self.assertFalse(rows[0]["changed"])

    def test_a_step_changed_after_the_start(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        text = self.path.read_text(encoding="utf-8").replace("Delar inlägget", "Delar och kommenterar")
        self.path.write_text(text, encoding="utf-8")
        _, out = self.run_cmd("next", str(self.path), "--ravens", "--json")
        self.assertTrue(json.loads(out)[0]["changed"])
        with self.assertRaises(SystemExit):
            self.run_cmd("done", str(self.path), "2", "--note", "delat", "--repo", "o/r", "--yes")


class Done(Base):
    def test_done_writes_status_closes_issue_and_frees_the_next(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        self.run_cmd("done", str(self.path), "2", "--note", "https://x/1", "--repo", "o/r", "--yes")
        c = chain.Chain(self.path)
        st = {s["n"]: s for s in chain.state_of(c.steps())}
        self.assertTrue(st["2"]["status"].startswith("klar "))
        self.assertIn("https://x/1", st["2"]["status"])
        self.assertEqual(self.closed, ["101"])
        self.assertEqual(st["4"]["state"], "ready")

    def test_done_dry_run_writes_nothing(self):
        self.run_cmd("start", str(self.path), "--by", "Mårten", "--repo", "o/r", "--yes")
        before = self.path.read_text(encoding="utf-8")
        self.run_cmd("done", str(self.path), "2", "--note", "x", "--repo", "o/r")
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)
        self.assertEqual(self.closed, [])


if __name__ == "__main__":
    unittest.main()
