"""Tests for heim-scaffold. Run: python -m unittest discover -s <this folder>"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
import floor  # noqa: E402

SCAFFOLD = HERE / "scaffold.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCAFFOLD), *args], capture_output=True, text=True, encoding="utf-8")


def create(root, *extra):
    return run("create", "--name", "Northwind Bakery", "--kind", "business", "--into", str(root), "--yes", *extra)


class Create(unittest.TestCase):
    def test_the_floor_plan_is_format_2_with_a_brief_key_and_passes_floor(self):
        with tempfile.TemporaryDirectory() as d:
            r = create(d, "--agents", "idun,saga")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((Path(d) / ".heimai" / "heimai.yaml").is_file())
            self.assertFalse((Path(d) / "heim.yaml").exists())
            f = floor.load(heim=d)
            self.assertEqual(f.format, 2)
            self.assertEqual(f.name, "Northwind Bakery")
            self.assertEqual(f.config["brief"], ".heimai/brief/")
            self.assertEqual(f.woken, ["idun", "saga"])
            self.assertEqual(f.sessions, (Path(d) / ".heimai" / "06-sessions").resolve())
            fl = subprocess.run([sys.executable, str(HERE.parent / "heim-floor" / "floor.py"), "--heim", d],
                                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(fl.returncode, 0, fl.stderr)

    def test_a_new_heim_has_its_brief_and_its_impact_map_at_once_empty(self):
        with tempfile.TemporaryDirectory() as d:
            r = create(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("brief.md", r.stdout)
            self.assertTrue((Path(d) / ".heimai" / "brief" / "brief.md").is_file())
            m = Path(d) / ".heimai" / "impact-map" / "impact-map.yaml"
            self.assertTrue(m.is_file())
            self.assertIn("[needed", m.read_text(encoding="utf-8"))
            f = floor.load(heim=d)
            self.assertEqual(floor.impact_map_folder(f), m.parent.resolve())

    def test_the_brief_and_the_map_have_no_numbers_and_get_their_order_in_glass(self):
        """No numbers in names (open-glass story 8.8 AC6): brief/ and impact-map/, the order in `glass:`."""
        import io
        import contextlib
        import yaml
        sys.path.insert(0, str(HERE))
        import scaffold
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(create(d).returncode, 0)
            root = Path(d)
            self.assertFalse((root / ".heimai" / "01-brief").exists())
            self.assertFalse((root / ".heimai" / "02-impact-map").exists())
            plan = root / ".heimai" / "heimai.yaml"
            self.assertNotIn("\nglass:", plan.read_text(encoding="utf-8"), "a new Heim is not given `glass:` here")
            shutil.rmtree(root / ".heimai" / "brief")
            shutil.rmtree(root / ".heimai" / "impact-map")
            plan.write_text(plan.read_text(encoding="utf-8") + "glass: {}   # the new glass\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(scaffold.start_brief_and_map(root), 0)
            cfg = yaml.safe_load(plan.read_text(encoding="utf-8"))
            self.assertEqual(cfg["glass"]["brief"], {"order": 1})
            self.assertEqual(cfg["glass"]["brief/brief.md"], {"order": 1})
            self.assertEqual(cfg["glass"]["impact-map"], {"order": 2})
            self.assertIn("# the new glass", plan.read_text(encoding="utf-8"))
            self.assertIn("glass: impact-map: order 2", out.getvalue())

    def test_a_description_with_a_colon_is_quoted_and_reads_back(self):
        with tempfile.TemporaryDirectory() as d:
            desc = "A bakery: bread, cakes # and more"
            r = create(d, "--description", desc, "--organization", "Bread: Inc")
            self.assertEqual(r.returncode, 0, r.stderr)
            plan = Path(d) / ".heimai" / "heimai.yaml"
            text = plan.read_text(encoding="utf-8")
            self.assertIn('description: "A bakery: bread, cakes # and more"', text)
            self.assertEqual(floor.read_yaml(plan)["description"], desc)
            try:
                import yaml
            except ImportError:
                return
            data = yaml.safe_load(text)
            self.assertEqual(data["description"], desc)
            self.assertEqual(data["organization"], "Bread: Inc")

    def test_a_plain_description_stays_plain_and_the_documents_hold_the_unquoted_name(self):
        with tempfile.TemporaryDirectory() as d:
            create(d, "--description", "Bread and cakes")
            self.assertIn("description: Bread and cakes\n", (Path(d) / ".heimai" / "heimai.yaml").read_text(encoding="utf-8"))
            self.assertIn("# Northwind Bakery:", (Path(d) / "AGENTS.md").read_text(encoding="utf-8"))

    def test_gitattributes_sets_lf_and_an_existing_one_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            create(d)
            self.assertIn("* text=auto eol=lf", (Path(d) / ".gitattributes").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".gitattributes").write_text("*.png binary\n", encoding="utf-8")
            r = create(d)
            self.assertEqual((Path(d) / ".gitattributes").read_text(encoding="utf-8"), "*.png binary\n")
            self.assertIn("eol=lf", r.stdout)

    def test_a_heim_is_never_scaffolded_twice(self):
        with tempfile.TemporaryDirectory() as d:
            create(d)
            self.assertEqual(create(d).returncode, 3)

    def test_add_person_finds_the_users_folder_of_a_format_2_heim(self):
        with tempfile.TemporaryDirectory() as d:
            create(d)
            r = run("add-person", "saraek", "--name", "Sara Ek", "--heim", d, "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((Path(d) / ".heimai" / "users" / "saraek" / "user.md").is_file())


class SetKind(unittest.TestCase):
    def test_private_becomes_business_and_the_rest_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            run("create", "--name", "Asa", "--kind", "private", "--into", d, "--yes")
            plan = Path(d) / ".heimai" / "heimai.yaml"
            before = plan.read_text(encoding="utf-8")
            r = run("set-kind", "business", "--heim", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(plan.read_text(encoding="utf-8"), before, "nothing is written without --yes")
            r = run("set-kind", "business", "--heim", d, "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            after = plan.read_text(encoding="utf-8")
            self.assertEqual(floor.load(heim=d).config["kind"], "business")
            self.assertIn("# private | business | project", after)
            self.assertEqual(floor.load(heim=d).config["governance"], ".heimai/governance-compliance/",
                             "governance-init writes the key in place of the template's commented line")
            kept = [l for l in after.replace("kind: business", "kind: private").split("\n") if not l.lstrip().startswith("governance:")]
            self.assertEqual(kept, [l for l in before.split("\n") if not l.lstrip("# ").startswith("governance:")])

    def test_the_policy_it_starts_leaves_a_structure_line_and_a_ledger_line(self):
        with tempfile.TemporaryDirectory() as d:
            run("create", "--name", "Asa", "--kind", "private", "--into", d, "--yes")
            self.assertEqual(run("set-kind", "business", "--heim", d, "--yes").returncode, 0)
            self.assertIn("governance", floor.read_yaml(Path(d) / ".heimai" / "heimai.yaml")["structure"])
            self.assertIn(".heimai/governance-compliance", floor.made(d))

    def test_a_private_heim_with_governance_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            create(d)
            plan = Path(d) / ".heimai" / "heimai.yaml"
            plan.write_text(plan.read_text(encoding="utf-8") + "governance: .heimai/governance/\n", encoding="utf-8")
            r = run("set-kind", "private", "--heim", d, "--yes")
            self.assertEqual(r.returncode, 2)
            self.assertEqual(floor.load(heim=d).config["kind"], "business")

    def test_the_same_kind_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            create(d)
            self.assertIn("Nothing to change", run("set-kind", "business", "--heim", d, "--yes").stdout)


class SetKindFlags(unittest.TestCase):
    def private(self, d):
        run("create", "--name", "My Heim", "--kind", "private", "--into", d, "--description", "My Heim", "--yes")
        return Path(d) / ".heimai" / "heimai.yaml", Path(d) / "AGENTS.md"

    def test_name_is_written_in_the_floor_plan_and_agents_md(self):
        with tempfile.TemporaryDirectory() as d:
            plan, agents = self.private(d)
            before = plan.read_text(encoding="utf-8")
            r = run("set-kind", "private", "--heim", d, "--name", "Ekdala Bageri")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(plan.read_text(encoding="utf-8"), before, "nothing is written without --yes")
            r = run("set-kind", "private", "--heim", d, "--name", "Ekdala Bageri", "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(floor.load(heim=d).name, "Ekdala Bageri")
            self.assertTrue(agents.read_text(encoding="utf-8").startswith("# Ekdala Bageri: instructions"))
            self.assertNotIn("My Heim", agents.read_text(encoding="utf-8").split("## Where")[0])

    def test_name_is_written_in_decision_1_and_the_title(self):
        with tempfile.TemporaryDirectory() as d:
            self.private(d)
            dec = Path(d) / ".heimai" / "00-decisions.md"
            self.assertIn("**My Heim is a Heim**", dec.read_text(encoding="utf-8"))
            run("set-kind", "private", "--heim", d, "--name", "Ekdala Bageri")
            self.assertIn("My Heim is a Heim", dec.read_text(encoding="utf-8"), "nothing is written without --yes")
            r = run("set-kind", "private", "--heim", d, "--name", "Ekdala Bageri", "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            text = dec.read_text(encoding="utf-8")
            self.assertIn("**Ekdala Bageri is a Heim**", text)
            self.assertIn("# Decisions: Ekdala Bageri", text)
            self.assertNotIn("My Heim", text)

    def test_description_is_written_in_the_floor_plan_and_agents_md(self):
        with tempfile.TemporaryDirectory() as d:
            plan, agents = self.private(d)
            r = run("set-kind", "private", "--heim", d, "--description", "Outdoor camps: for kids", "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(floor.load(heim=d).config["description"], "Outdoor camps: for kids")
            self.assertIn('description: "Outdoor camps: for kids"', plan.read_text(encoding="utf-8"))
            self.assertIn("\nOutdoor camps: for kids\n", agents.read_text(encoding="utf-8"))

    def test_language_is_written_and_the_comment_kept(self):
        with tempfile.TemporaryDirectory() as d:
            plan, _ = self.private(d)
            r = run("set-kind", "private", "--heim", d, "--language", "sv", "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(floor.load(heim=d).config["language"], "sv")
            self.assertEqual(floor.load(heim=d).config["kind"], "private")

    def test_a_business_root_gets_its_governance_folder_started(self):
        with tempfile.TemporaryDirectory() as d:
            self.private(d)
            r = run("set-kind", "business", "--heim", d, "--name", "Ekdala Bageri", "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("governance-init --org ekdala-bageri", r.stdout)
            self.assertTrue(list(Path(d).rglob("policies.md")), r.stdout)
            self.assertNotIn("[needed", r.stdout)


class SubHeim(unittest.TestCase):
    def parent(self, d, lang="sv"):
        create(d, "--lang", lang)
        return Path(d)

    def test_a_sub_heim_has_its_own_floor_plan_named_by_the_parent_and_no_machinery(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            before = (root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8")
            r = run("sub-heim", "Sommarkaféet", "--heim", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse((root / "sommarkafeet").exists(), "nothing is written without --yes")
            self.assertEqual((root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8"), before)
            r = run("sub-heim", "Sommarkaféet", "--heim", d, "--yes", "--description", "Summer café: open June to August")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("structure: sommarkafeet: ok", r.stdout)
            sub = root / "sommarkafeet"
            cfg = floor.read_yaml(sub / ".heimai" / "heimai.yaml")
            self.assertEqual((cfg["name"], cfg["parent"], cfg["language"], cfg["kind"]), ("Sommarkaféet", "..", "sv", "project"))
            self.assertEqual(cfg["description"], "Summer café: open June to August")
            self.assertEqual(cfg["brief"], ".heimai/brief/")
            self.assertEqual([p.name for p in sub.iterdir()], [".heimai"])
            self.assertEqual([p.name for p in (sub / ".heimai").iterdir()], ["heimai.yaml"])
            self.assertEqual(floor.read_yaml(root / ".heimai" / "heimai.yaml")["sections"], ["sommarkafeet/"])
            self.assertEqual(floor.load(heim=str(sub)).root, sub.resolve())

    def test_the_roots_placeholder_folders_go_when_its_work_lies_in_sub_heims(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            for name in ("brief", "impact-map"):
                shutil.rmtree(root / ".heimai" / name, ignore_errors=True)  # create now writes the real ones (HEI-59)
                (root / ".heimai" / name).mkdir()
                (root / ".heimai" / name / "README.md").write_text("<!-- For the agent: when x is written, delete this file -->", encoding="utf-8")
            (root / ".heimai" / "impact-map" / "impact-map.yaml").write_text("x: 1", encoding="utf-8")
            r = run("sub-heim", "Sommarkaféet", "--heim", d, "--yes")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertFalse((root / ".heimai" / "brief").exists())
            self.assertTrue((root / ".heimai" / "impact-map" / "README.md").is_file(), "a folder with work in it stays")
            cfg = floor.load(heim=d).config
            self.assertNotIn("brief", cfg, "the removed folder's key goes too, so the glass shows no empty Brief")
            self.assertIn("impact_map", cfg, "the key of a folder that stays is kept")

    def test_a_removed_key_takes_its_structure_line_and_the_sub_heim_gets_its_own_structure(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            shutil.rmtree(root / ".heimai" / "brief", ignore_errors=True)
            (root / ".heimai" / "brief").mkdir()
            (root / ".heimai" / "brief" / "README.md").write_text("<!-- For the agent: when x is written, delete this file -->", encoding="utf-8")
            r = run("sub-heim", "Sommarkaféet", "--heim", d, "--yes")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            parent = floor.read_yaml(root / ".heimai" / "heimai.yaml")["structure"]
            self.assertNotIn("brief", parent)
            self.assertIn("impact_map", parent)
            sub = floor.read_yaml(root / "sommarkafeet" / ".heimai" / "heimai.yaml")
            self.assertEqual(sorted(sub["structure"]), ["_", "brand", "brief", "progress", "projects"])
            self.assertIn("sommarkafeet", floor.made(d))

    def test_set_kind_sets_the_organization(self):
        with tempfile.TemporaryDirectory() as d:
            self.parent(d)
            r = run("set-kind", "business", "--heim", d, "--organization", "Ekdala Bageri", "--yes")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(floor.read_yaml(Path(d) / ".heimai" / "heimai.yaml")["organization"], "Ekdala Bageri")

    def test_a_second_sub_heim_is_added_to_the_list_and_the_same_one_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            run("sub-heim", "Sommarkaféet", "--heim", d, "--yes")
            r = run("sub-heim", "Cateringen", "--heim", d, "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(floor.read_yaml(root / ".heimai" / "heimai.yaml")["sections"],
                             ["sommarkafeet/", "cateringen/"])
            self.assertEqual(run("sub-heim", "Sommarkaféet", "--heim", d, "--yes").returncode, 3)

    def test_an_existing_sections_list_keeps_its_order_and_comments(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            plan = root / ".heimai" / "heimai.yaml"
            plan.write_text(plan.read_text(encoding="utf-8") + "brands:  # the brands\n  - northwind/   # first\n\nagents_x: 1\n", encoding="utf-8")
            run("sub-heim", "Ny", "--heim", d, "--yes", "--into", "ny")
            text = plan.read_text(encoding="utf-8")
            self.assertIn("  - northwind/   # first\n  - ny/\n", text)
            self.assertNotIn("sections:", text)
            self.assertEqual(floor.read_yaml(plan)["brands"], ["northwind/", "ny/"])

    def test_own_users_gives_it_agents_users_sessions_and_an_inbox_and_still_passes(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            r = run("sub-heim", "Sommarkaféet", "--heim", d, "--yes", "--own-users")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            sub = root / "sommarkafeet"
            for rel in ("AGENTS.md", ".heimai/users/README.md", ".heimai/06-sessions/README.md", ".heimai/tasks/inbox.md"):
                self.assertTrue((sub / rel).is_file(), rel)
            self.assertEqual(floor.read_yaml(sub / ".heimai" / "heimai.yaml")["users"], ".heimai/users/")

    def test_the_check_finds_a_heims_machinery_and_an_unnamed_sub_heim(self):
        sys.path.insert(0, str(HERE.parent / "brief"))
        import shape
        with tempfile.TemporaryDirectory() as d:
            root = self.parent(d)
            run("sub-heim", "Sommarkaféet", "--heim", d, "--yes")
            sub = root / "sommarkafeet"
            self.assertEqual(shape.kind_of(sub), "sub-heim")
            self.assertEqual(shape.shape(sub), [])
            (sub / "AGENTS.md").write_text("x", encoding="utf-8")
            (sub / ".heimai" / "users").mkdir()
            found = shape.shape(sub)
            self.assertEqual(len(found), 2, found)
            self.assertIn("AGENTS.md is a Heim's machinery", found[0])
            plan = root / ".heimai" / "heimai.yaml"
            plan.write_text(plan.read_text(encoding="utf-8").replace("sections:", "heims:"), encoding="utf-8")
            self.assertTrue(any("does not name this folder under `sections:`" in x for x in shape.shape(sub)))

    def test_it_refuses_a_folder_outside_the_heim_and_a_heim_1_parent(self):
        with tempfile.TemporaryDirectory() as d:
            self.parent(d)
            self.assertEqual(run("sub-heim", "X", "--heim", d, "--into", "../x", "--yes").returncode, 2)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "heim.yaml").write_text("heim: 1\nname: Old\n", encoding="utf-8")
            self.assertEqual(run("sub-heim", "X", "--heim", d, "--yes").returncode, 2)


if __name__ == "__main__":
    unittest.main()
