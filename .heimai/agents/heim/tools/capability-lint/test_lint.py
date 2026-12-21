import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint  # noqa: E402

VALUES = ["Nora Example", "Example", "nora@example.org", "C:/Users/Casey/Videos/Heim Recordings", "123456789"]


class PersonalDetail(unittest.TestCase):
    def test_a_name_an_id_and_a_path_are_found(self):
        self.assertTrue(lint.personal_hits("Ask Nora Example first.", VALUES))
        self.assertTrue(lint.personal_hits("chat 123456789 is the bot", VALUES))
        self.assertTrue(lint.personal_hits("save to C:/Users/Casey/Videos", []))

    def test_an_origin_quote_is_skipped(self):
        self.assertEqual(lint.personal_hits('(Nora Example, 2026-12-08, translated: "no")', VALUES), [])
        self.assertEqual(lint.personal_hits("decided: Nora Example, 2026-12-08", VALUES), [])

    def test_a_placeholder_path_is_not_a_person(self):
        self.assertEqual(lint.personal_hits("save to C:/Users/<you>/Videos or /Users/alex/Videos", []), [])



class TestLeak(unittest.TestCase):
    def test_a_tests_names_in_a_capability_are_found_folded(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "capability-tests").mkdir()
            (root / "capability-tests" / "01-x.md").write_text("---\nlang: en\nnames: [Ödeby Skola, Kanotfabriken]\n---\n# T\n",
                                                               encoding="utf-8")
            agents = root / "delivery" / "agents"
            (agents / "heim" / "tools" / "t").mkdir(parents=True)
            (agents / "heim" / "tools" / "t" / "tool.md").write_text("e.g. odeby skola\nNothing here.\n", encoding="utf-8")
            names = lint.test_names(agents)
            self.assertEqual(sorted(names), ["kanotfabriken", "odeby skola"])
            hits = lint.test_leaks(agents, names)
            self.assertEqual([(h["path"], h["line"], h["rule"]) for h in hits], [("heim/tools/t/tool.md", 1, "test-leak")])


class Workers(unittest.TestCase):
    """The workers layer: a specialized domain agent any agent may call, in workers/<name>/worker.md."""

    ORDER = ("---\nlang: en\nworker: w\nfields:\n  request:\n    what: The request, in the person's words\n"
             "    required: true\n    max_chars: 500\n    source: a decision\n    date: 2026-12-10\n---\n# Order\n")

    def make(self, root: Path, worker_fm: str, files=("prompt.md", "order.md", "test.md"), order: str | None = None) -> Path:
        heim = root / "heim"
        (heim / "agents" / "ada").mkdir(parents=True)
        (heim / "agents" / "ada" / "persona.md").write_text(
            "---\nname: ada\nsource: heim\ndescription: d\nskills: [s]\nguardrails: []\nworkers: [w]\n---\n# Ada\n", encoding="utf-8")
        (heim / "skills" / "s").mkdir(parents=True)
        (heim / "skills" / "s" / "SKILL.md").write_text(
            "---\nname: s\ndescription: Does s. Use when s.\nused_by: [ada]\nversion: 0.1.0\ntools: [t]\n---\n# S\n", encoding="utf-8")
        (heim / "tools" / "t").mkdir(parents=True)
        (heim / "tools" / "t" / "tool.md").write_text("---\ntool: t\nused_by: [ada]\nskills: [s]\n---\n# t\n", encoding="utf-8")
        w = heim / "workers" / "w"
        w.mkdir(parents=True)
        (w / "worker.md").write_text(f"---\n{worker_fm}\n---\n# w\n", encoding="utf-8")
        for f in files:
            text = (order or self.ORDER) if f == "order.md" else "---\nlang: en\n---\n# x\n"
            (w / f).write_text(text, encoding="utf-8")
        return root

    def results(self, root: Path) -> list[tuple[str, str]]:
        c = lint.catalog.scan(root)
        return [(r["rule"], r["message"]) for r in lint.check(c, "heim/workers/w") if r["level"] == "error"]

    def test_a_whole_worker_passes_and_names_host_tools_skills_and_tools(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self.make(Path(d), "worker: w\ndescription: Does one thing.\nmodel: opus\neffort: high\ntools: [read, shell, git, t]\nskills: [s]\ntest: tests green\nused_by: [ada]\nversion: 0.1.0")
            self.assertEqual(self.results(root), [])
            c = lint.catalog.scan(root)
            self.assertIn("heim/workers/w", c.objects["heim/agents/ada"].uses["workers"])
            self.assertIn("ada", c.objects["heim/workers/w"].agents)
            self.assertIn("ada", c.objects["heim/tools/t"].agents)

    def test_a_worker_without_its_keys_or_files_fails(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self.make(Path(d), "worker: w\nused_by: [ada]", files=("prompt.md",))
            rules = self.results(root)
            self.assertIn(("required-keys", "missing: description, model, effort, tools, test"), rules)
            self.assertIn("worker-files", [r for r, _ in rules])

    def test_a_skill_that_links_a_worker_it_does_not_name_warns(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self.make(Path(d), "worker: w\ndescription: Does one thing.\nmodel: opus\neffort: high\ntools: [read]\ntest: t\nused_by: [ada]")
            sk = root / "heim" / "skills" / "s" / "SKILL.md"
            sk.write_text(sk.read_text(encoding="utf-8") + "Order the [W](../../workers/w/worker.md) worker.\n", encoding="utf-8")
            hits = [(r["object"], r["rule"]) for r in lint.check(lint.catalog.scan(root), None) if r["rule"] == "worker-unnamed"]
            self.assertEqual(hits, [("heim/skills/s", "worker-unnamed")])
            sk.write_text(sk.read_text(encoding="utf-8").replace("tools: [t]", "tools: [t]\nworkers: [w]"), encoding="utf-8")
            self.assertEqual([r for r in lint.check(lint.catalog.scan(root), None) if r["rule"] == "worker-unnamed"], [])

    def test_a_worker_without_its_order_form_fails(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self.make(Path(d), "worker: w\nmodel: haiku\ntools: [t]\ntest: green\nused_by: [ada]", files=("prompt.md", "test.md"))
            self.assertIn(("worker-files", "no order.md beside worker.md: a worker has its fixed prompt, its order form and its test"),
                          self.results(root))

    def test_an_order_form_not_in_the_shape_fails(self):
        import tempfile
        bad = ("---\nlang: en\nworker: w\nfields:\n  request:\n    what: The request\n    required: maybe\n"
               "    max_chars: 500\n    colour: blue\n---\n# Order\n")
        with tempfile.TemporaryDirectory() as d:
            root = self.make(Path(d), "worker: w\nmodel: haiku\ntools: [t]\ntest: green\nused_by: [ada]", order=bad)
            msgs = [m for r, m in self.results(root) if r == "worker-files"]
            self.assertTrue(any("unknown key colour" in m for m in msgs), msgs)
            self.assertTrue(any("required is true or false" in m for m in msgs), msgs)
            self.assertTrue(any("needs its source" in m for m in msgs), msgs)
            self.assertTrue(any("needs its date" in m for m in msgs), msgs)

    def test_a_form_with_no_fields_fails(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self.make(Path(d), "worker: w\nmodel: haiku\ntools: [t]\ntest: green\nused_by: [ada]",
                             order="---\nlang: en\nworker: w\n---\n# Order\n")
            self.assertTrue(any("no fields" in m for r, m in self.results(root) if r == "worker-files"))


if __name__ == "__main__":
    unittest.main()
