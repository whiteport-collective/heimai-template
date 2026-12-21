"""Tests for thread.py and field.py. Run: python -m unittest discover -s <this folder>"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(script, *args):
    return subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True, encoding="utf-8")


def heim(root, plan="heimai: 2\nname: Test\n"):
    (root / ".heimai").mkdir(parents=True, exist_ok=True)
    (root / ".heimai" / "heimai.yaml").write_text(plan, encoding="utf-8")


class Fields(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        heim(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_field_is_made_with_its_card_and_never_overwritten(self):
        r = run("field.py", "new", "Car care", "--heim", str(self.root), "--title", "Car care", "--about", "The car.", "--owner", "marten")
        self.assertEqual(r.returncode, 0, r.stderr)
        card = (self.root / ".heimai" / "tasks" / "car-care" / "field.md").read_text(encoding="utf-8")
        self.assertIn("field: Car care", card)
        self.assertIn('{who: "marten", as: owner}', card)
        self.assertTrue(card.rstrip().endswith("## Threads"))
        again = run("field.py", "new", "car-care", "--heim", str(self.root))
        self.assertIn("exists", again.stdout)
        self.assertEqual((self.root / ".heimai" / "tasks" / "car-care" / "field.md").read_text(encoding="utf-8"), card)

    def test_an_owner_left_out_is_marked_needed(self):
        r = run("field.py", "new", "work", "--heim", str(self.root))
        self.assertIn("[needed: the owner's id]", r.stdout)


class ThreadOwner(unittest.TestCase):
    def test_without_an_owner_on_the_command_or_the_field_it_asks_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root)
            run("field.py", "new", "car", "--heim", d, "--title", "Car")
            r = run("thread.py", "new", "car", "Tyres", "--heim", d)
            self.assertEqual(r.returncode, 2)
            self.assertIn("--owner", r.stderr)
            self.assertFalse((root / ".heimai" / "tasks" / "car" / "tyres.md").exists())
            self.assertEqual(run("thread.py", "new", "car", "Tyres", "--heim", d, "--owner", "Lena").returncode, 0)


class Threads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        heim(self.root)
        run("field.py", "new", "car", "--heim", str(self.root), "--title", "Car", "--owner", "sam")
        self.field = self.root / ".heimai" / "tasks" / "car"

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_thread_has_its_line_points_history_and_a_link_from_the_field(self):
        r = run("thread.py", "new", "car", "Yearly inspection", "--heim", str(self.root), "--owner", "Sam", "--due", "2027-01-31",
                "--about", "The car's inspection.", "--point", "Book it", "--point", "Inspect it", "--by", "Idun")
        self.assertEqual(r.returncode, 0, r.stderr)
        t = (self.field / "yearly-inspection.md").read_text(encoding="utf-8")
        self.assertTrue(t.startswith("# Yearly inspection\nDue by 2027-01-31 · Field: car · Owner: Sam\n"))
        self.assertIn("| Book it | | [needed: who] | open |\n| Inspect it | | [needed: who] | open |", t)
        self.assertIn("| The thread created | Idun |", t)
        self.assertIn("- [Yearly inspection](yearly-inspection.md)", (self.field / "field.md").read_text(encoding="utf-8"))
        self.assertIn("[needed: what is settled", r.stdout)

    def test_no_due_date_is_ongoing_and_the_owner_is_the_fields_and_points_are_marked_needed(self):
        run("thread.py", "new", "car", "Tyres", "--heim", str(self.root))
        t = (self.field / "tyres.md").read_text(encoding="utf-8")
        self.assertIn("Ongoing · Field: car · Owner: sam", t)
        self.assertIn("| [needed: the first point] |", t)

    def test_a_field_with_no_card_is_refused_with_the_command_to_make_it(self):
        r = run("thread.py", "new", "house", "Roof", "--heim", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertIn("field.py new house", r.stderr)
        self.assertFalse((self.root / ".heimai" / "tasks" / "house").exists())

    def test_the_same_thread_twice_is_left_as_it_is_and_the_link_stays_one(self):
        run("thread.py", "new", "car", "Tyres", "--heim", str(self.root))
        (self.field / "tyres.md").write_text("mine\n", encoding="utf-8")
        again = run("thread.py", "new", "car", "Tyres", "--heim", str(self.root))
        self.assertIn("exists", again.stdout)
        self.assertEqual((self.field / "tyres.md").read_text(encoding="utf-8"), "mine\n")
        self.assertEqual((self.field / "field.md").read_text(encoding="utf-8").count("tyres.md"), 1)

    def test_the_tasks_folder_comes_from_the_floor_plan(self):
        root = self.root / "other"
        heim(root, "heimai: 2\nname: O\ntasks: [work/inbox.md, work/**/*.md]\n")
        run("field.py", "new", "a", "--heim", str(root))
        self.assertTrue((root / "work" / "a" / "field.md").is_file())
        root2 = self.root / "other2"
        heim(root2, "heimai: 2\nname: O\ntasks: [.heimai/tasks/]\n")
        (root2 / ".heimai" / "tasks").mkdir()
        run("field.py", "new", "b", "--heim", str(root2))
        self.assertTrue((root2 / ".heimai" / "tasks" / "b" / "field.md").is_file())

    def test_the_title_in_swedish_makes_a_plain_file_name(self):
        run("thread.py", "new", "car", "Besiktning på våren", "--heim", str(self.root))
        self.assertTrue((self.field / "besiktning-pa-varen.md").is_file())

    def test_a_point_takes_its_who_and_when_after_bars(self):
        r = run("thread.py", "new", "car", "Tyres", "--heim", str(self.root), "--point", "Book it | Sam",
                "--point", "Fit them | before 1 Nov | Lena", "--point", "Pay")
        self.assertEqual(r.returncode, 0, r.stderr)
        t = (self.field / "tyres.md").read_text(encoding="utf-8")
        self.assertIn("| Book it | | Sam | open |" + chr(10) + "| Fit them | before 1 Nov | Lena | open |" + chr(10) + "| Pay | | [needed: who] | open |", t)

    def test_a_point_with_too_many_bars_is_refused(self):
        r = run("thread.py", "new", "car", "Tyres", "--heim", str(self.root), "--point", "a | b | c | d")
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.field / "tyres.md").exists())

    def test_the_field_can_be_an_option(self):
        r = run("thread.py", "new", "--field", "car", "Tyres", "--heim", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.field / "tyres.md").is_file())
        r = run("thread.py", "new", "Tyres", "--heim", str(self.root))
        self.assertEqual(r.returncode, 2)


class History(unittest.TestCase):
    def test_a_dated_row_goes_at_the_end_of_the_history_table_and_never_into_another_section(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root)
            run("field.py", "new", "car", "--heim", d, "--owner", "sam")
            run("thread.py", "new", "car", "Tyres", "--heim", d)
            path = root / ".heimai" / "tasks" / "car" / "tyres.md"
            path.write_text(path.read_text(encoding="utf-8") + "\n## Later\nText.\n", encoding="utf-8")
            r = run("thread.py", "history", "car", "tyres.md", "Fitted | all four", "--note", "Idun", "--date", "2026-12-15", "--heim", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            run("thread.py", "history", "car", "tyres", "Checked", "--date", "2026-12-16", "--heim", d)
            t = path.read_text(encoding="utf-8")
            self.assertIn("| The thread created | an agent |\n| 2026-12-15 | Fitted / all four | Idun |\n| 2026-12-16 | Checked | |\n\n## Later", t)

    def test_a_thread_with_no_history_gets_one_and_a_missing_thread_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root)
            run("field.py", "new", "car", "--heim", d, "--owner", "sam")
            old = root / ".heimai" / "tasks" / "car" / "old.md"
            old.write_text("# Old\n\nText.\n", encoding="utf-8")
            self.assertEqual(run("thread.py", "history", "car", "old", "Done", "--date", "2026-12-15", "--heim", d).returncode, 0)
            self.assertTrue(old.read_text(encoding="utf-8").endswith("## History\n| Date | What | Note |\n|---|---|---|\n| 2026-12-15 | Done | |\n"))
            r = run("thread.py", "history", "car", "nope", "x", "--heim", d)
            self.assertEqual(r.returncode, 2)
            self.assertIn("thread.py new car", r.stderr)


class Ledger(unittest.TestCase):
    def test_what_a_script_makes_is_stamped_once_in_the_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root)
            self.assertEqual(run("field.py", "new", "products", "--heim", str(root)).returncode, 0)
            run("field.py", "new", "products", "--heim", str(root))
            run("thread.py", "new", "products", "A thread", "--heim", str(root), "--owner", "sam")
            lines = (root / ".heimai" / "made.log").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(lines[0].endswith(" field.py field .heimai/tasks/products/field.md"))
            self.assertTrue(lines[1].endswith(" thread.py thread .heimai/tasks/products/a-thread.md"))


if __name__ == "__main__":
    unittest.main()
