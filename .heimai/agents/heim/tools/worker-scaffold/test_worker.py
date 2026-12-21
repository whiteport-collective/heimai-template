"""Tests for worker.py: the order form's shape, check, new and order. Run: python -m unittest discover -s <this folder>"""
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WORKER = HERE / "worker.py"
sys.path.insert(0, str(HERE))
import worker  # noqa: E402

FORM = """---
lang: en
worker: linkedin-poster
fields:
  # a comment line
  text:
    what: The post's text   # a trailing comment
    required: true
    max_chars: 20
    source: "LinkedIn's limit: as read"
    date: 2026-12-10
  video:
    what: The film, as a path
    required: false
    format: [mp4, .mov]
    max_minutes: 0.05
    max_mb: 1
    source: a person
    date: 2026-12-10
  audience:
    what: Who sees it
    required: true
    one_of: [anyone, connections]
    source: the settings
    date: 2026-12-10
---
# Form
"""


def run(*args, cwd=None):
    return subprocess.run([sys.executable, str(WORKER), *args], capture_output=True, text=True, encoding="utf-8", cwd=cwd)


def order_file(folder: Path, body: str, name="order.md") -> Path:
    p = folder / name
    p.write_text(body, encoding="utf-8")
    return p


def wav(path: Path, seconds: float) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(struct.pack("<h", 0) * int(8000 * seconds))


class Shape(unittest.TestCase):
    def test_the_documented_form_parses(self):
        fields, errors = worker.parse_form(FORM, "linkedin-poster")
        self.assertEqual(errors, [])
        self.assertEqual(list(fields), ["text", "video", "audience"])
        self.assertEqual(fields["video"]["format"], ["mp4", ".mov"])
        self.assertEqual(fields["text"]["source"], "LinkedIn's limit: as read")
        self.assertIs(fields["text"]["required"], True)

    def test_it_reads_as_pyyaml_does(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("no PyYAML")
        block = worker.front_matter_block(FORM)
        ours = worker.parse_block(block)
        theirs = yaml.safe_load(block)
        theirs["fields"]["text"]["date"] = str(theirs["fields"]["text"]["date"])
        for f in ("video", "audience"):
            theirs["fields"][f]["date"] = str(theirs["fields"][f]["date"])
        self.assertEqual(ours, theirs)

    def test_the_template_and_develop_now_parse(self):
        tpl = (HERE.parent.parent / "templates" / "worker" / "order.md").read_text(encoding="utf-8")
        self.assertEqual(worker.parse_form(tpl.replace("{{name}}", "x-y"), "x-y")[1], [])
        dn = HERE.parent.parent / "workers" / "develop-now" / "order.md"
        self.assertEqual(worker.parse_form(dn.read_text(encoding="utf-8"), "develop-now")[1], [])

    def test_a_form_off_the_shape_is_named_line_by_line(self):
        bad = FORM.replace("    required: false\n", "    required: perhaps\n").replace("    max_mb: 1\n", "    max_mb: 1\n    colour: red\n")
        errors = worker.parse_form(bad, "linkedin-poster")[1]
        self.assertTrue(any("video: required is true or false" in e for e in errors), errors)
        self.assertTrue(any("unknown key colour" in e for e in errors), errors)

    def test_a_limit_without_source_or_date_fails(self):
        bad = "---\nfields:\n  a:\n    what: x\n    required: true\n    max_chars: 5\n    date: 2026-13-40\n---\n"
        errors = worker.parse_form(bad)[1]
        self.assertTrue(any("needs its source" in e for e in errors))
        self.assertTrue(any("needs its date" in e for e in errors))

    def test_the_wrong_worker_name_and_unreadable_yaml_fail(self):
        self.assertTrue(worker.parse_form(FORM, "other-worker")[1])
        self.assertTrue(worker.parse_form("---\nfields:\n  a:\n      what: x\n    required: true\n---\n")[1])
        self.assertTrue(worker.parse_form("no front matter")[1])


class Check(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = Path(self.d.name)
        w = self.root / "heim" / "workers" / "linkedin-poster"
        w.mkdir(parents=True)
        (w / "worker.md").write_text("---\nworker: linkedin-poster\n---\n", encoding="utf-8")
        (w / "order.md").write_text(FORM, encoding="utf-8")
        self.src = str(self.root / "heim")

    def tearDown(self):
        self.d.cleanup()

    def check(self, body, name="order.md"):
        p = order_file(self.root, body, name)
        return run("check", "linkedin-poster", str(p), "--source", self.src)

    def test_an_order_that_fits_passes(self):
        r = self.check("---\nto: linkedin-poster\nstatus: open\norder:\n  text: Hello there\n  audience: anyone\n---\n# Handover\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Passes", r.stdout)

    def test_a_field_not_in_the_form_is_refused(self):
        r = self.check("---\norder:\n  text: Hi\n  audience: anyone\n  hashtags: '#ai'\n---\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("hashtags: not a field in the form", r.stdout)

    def test_a_missing_required_field_is_refused(self):
        r = self.check("---\norder:\n  text: Hi\n  audience: ''\n---\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("audience: required, and missing", r.stdout)

    def test_chars_one_of_and_format_are_checked(self):
        r = self.check("---\norder:\n  text: |\n    This text is far longer than twenty characters.\n"
                       "  audience: everyone\n  video: film.avi\n---\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("characters, the most is 20", r.stdout)
        self.assertIn("'everyone' is not one of anyone, connections", r.stdout)
        self.assertIn("is .avi, the form allows mp4, mov", r.stdout)

    def test_size_and_minutes_are_measured_from_a_file(self):
        (self.root / "big.mp4").write_bytes(b"\0" * (2 * 1024 * 1024))
        r = self.check("---\norder:\n  text: Hi\n  audience: anyone\n  video: big.mp4\n---\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("2.0 MB, the most is 1", r.stdout)
        wav(self.root / "long.wav", 6)
        fields, _ = worker.parse_form(FORM)
        fields["video"]["format"] = ["wav"]
        refused, _ = worker.check_order(fields, {"text": "Hi", "audience": "anyone", "video": "long.wav"}, self.root)
        self.assertTrue(any("minutes, the most is 0.05" in x for x in refused), refused)
        wav(self.root / "short.wav", 1)
        refused, _ = worker.check_order(fields, {"text": "Hi", "audience": "anyone", "video": "short.wav"}, self.root)
        self.assertEqual(refused, [])

    def test_what_cannot_be_measured_is_said_and_not_refused(self):
        r = self.check("---\norder:\n  text: Hi\n  audience: anyone\n  video: https://example.com/film.mp4\n---\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("max_mb not checked", r.stdout)
        self.assertIn("max_minutes not checked", r.stdout)

    def test_an_order_with_no_order_map_is_refused_and_a_yaml_file_works(self):
        self.assertEqual(self.check("---\nto: x\n---\n").returncode, 1)
        r = self.check("order:\n  text: Hi\n  audience: connections\n", name="order.yaml")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_worker_without_an_order_form_is_an_error(self):
        (self.root / "heim" / "workers" / "linkedin-poster" / "order.md").unlink()
        self.assertEqual(self.check("---\norder:\n  text: Hi\n---\n").returncode, 2)


class New(unittest.TestCase):
    def heim(self, root: Path) -> Path:
        (root / ".heimai").mkdir()
        (root / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: Test Heim\nagents: agents/\n", encoding="utf-8")
        (root / "agents" / "heim").mkdir(parents=True)
        return root

    def test_without_yes_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.heim(Path(d))
            r = run("new", "resolve-editor", "--model", "haiku", "--source", str(root / "agents" / "heim"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Nothing written", r.stdout)
            self.assertIn("Still [needed]", r.stdout)
            self.assertFalse((root / "agents" / "heim" / "workers").exists())
            self.assertFalse((root / ".heimai" / "made.log").exists())

    def test_yes_writes_the_five_files_logs_and_checks(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.heim(Path(d))
            src = root / "agents" / "heim"
            r = run("new", "story-cutter", "--model", "fable", "--tools", "read,write", "--used-by", "viska",
                    "--source", str(src), "--yes")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            w = src / "workers" / "story-cutter"
            for n in worker.FILES:
                self.assertTrue((w / n).is_file(), n)
            text = (w / "worker.md").read_text(encoding="utf-8")
            self.assertIn("worker: story-cutter\ndescription: \"[needed:", text)
            self.assertIn("\nmodel: fable\nmax_turns: \"[needed:", text)
            self.assertIn("tools: [read, write]", text)
            self.assertNotIn("{{", "".join((w / n).read_text(encoding="utf-8") for n in worker.FILES))
            self.assertEqual(worker.parse_form((w / "order.md").read_text(encoding="utf-8"), "story-cutter")[1], [])
            log = (root / ".heimai" / "made.log").read_text(encoding="utf-8")
            self.assertRegex(log, r"\d{4}-\d{2}-\d{2} worker.py new worker agents/heim/workers/story-cutter\n")
            self.assertIn("Structure check", r.stdout)
            again = run("new", "story-cutter", "--model", "haiku", "--source", str(src), "--yes")
            self.assertEqual(again.returncode, 1)
            self.assertIn("already exists", again.stdout)

    def test_max_turns_is_written_and_a_cheap_model_needs_none(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.heim(Path(d))
            src = root / "agents" / "heim"
            run("new", "a-b", "--model", "opus", "--max-turns", "30", "--source", str(src), "--yes")
            self.assertIn("max_turns: 30\n", (src / "workers" / "a-b" / "worker.md").read_text(encoding="utf-8"))
            run("new", "c-d", "--model", "haiku", "--source", str(src), "--yes")
            self.assertNotIn("max_turns", (src / "workers" / "c-d" / "worker.md").read_text(encoding="utf-8"))

    def test_own_goes_to_the_heims_own_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.heim(Path(d))
            r = run("new", "instagram-reader", "--model", "haiku", "--source", "own", "--heim", str(root), "--yes")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue((root / "agents" / "local" / "workers" / "instagram-reader" / "worker.md").is_file())

    def test_from_a_synced_copy_the_default_is_the_heims_own(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.heim(Path(d))
            copy = root / "agents" / "heim"
            (copy / ".source").write_text("repo: HeimAI\n", encoding="utf-8")
            self.assertEqual(worker.pick_source(None, str(root), here=copy).resolve(), (root / "agents" / "local").resolve())
            self.assertEqual(worker.pick_source(None, str(root), here=root / "agents" / "nosource"), root / "agents" / "nosource")
            self.assertEqual(worker.pick_source(str(copy), str(root), here=copy), copy.resolve())

    def test_a_bad_name_or_model_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            src = str(Path(d))
            self.assertEqual(run("new", "editor", "--model", "haiku", "--source", src).returncode, 2)
            self.assertEqual(run("new", "Resolve_Editor", "--model", "haiku", "--source", src).returncode, 2)
            self.assertEqual(run("new", "resolve-editor", "--model", "Big Model", "--source", src).returncode, 2)


class Order(unittest.TestCase):
    def test_order_adds_the_form_to_a_worker_without_one_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "heim"
            w = src / "workers" / "old-worker"
            w.mkdir(parents=True)
            (w / "worker.md").write_text("---\nworker: old-worker\n---\n", encoding="utf-8")
            self.assertEqual(run("order", "old-worker", "--source", str(src)).returncode, 0)
            self.assertFalse((w / "order.md").exists())
            self.assertEqual(run("order", "old-worker", "--source", str(src), "--yes").returncode, 0)
            self.assertIn("worker: old-worker", (w / "order.md").read_text(encoding="utf-8"))
            self.assertEqual(run("order", "old-worker", "--source", str(src), "--yes").returncode, 1)


if __name__ == "__main__":
    unittest.main()
