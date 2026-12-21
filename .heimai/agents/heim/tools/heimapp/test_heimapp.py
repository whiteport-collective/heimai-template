"""Tests for heimapp (open-glass story 8.2 AC9). Run: python -m unittest discover -s <this folder>"""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heimapp  # noqa: E402

PLAN = """heimai: 2                     # the format
name: Test
heimdocs: .heimai/
glass:
  documentation: {label: Docs, form: heading, order: 1}
  documentation/brief:
    label: Brief
    # the brief's own symbol
    icon: presentation
  documentation/progress:
    label: Progress
    apps:
      - folder
      - brief
  documentation/brief/deck: {label: {sv: Översikt, en: Overview}, order: -1}
# after the glass
"""


def run(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class Cache(unittest.TestCase):
    """heimai.yaml's `apps:` follows each folder's heimapp.yaml, every other line kept."""

    def test_each_shape_of_entry_is_written_in_place(self):
        want = {"documentation/brief": ["brief"], "documentation/progress": ["brief", "folder"],
                "documentation/brief/deck": ["presentation"], "documentation/new": ["impact-map"]}
        out = heimapp.with_cache(PLAN, want)
        glass = yaml.safe_load(out)["glass"]
        for k, v in want.items():
            self.assertEqual(glass[k]["apps"], v)
        self.assertEqual(glass["documentation/brief/deck"]["label"], {"sv": "Översikt", "en": "Overview"})
        self.assertIn("heimai: 2                     # the format\n", out)
        self.assertIn("    # the brief's own symbol\n", out)
        self.assertTrue(out.endswith("# after the glass\n"))
        # The new folder goes at the end of glass:, before the comment that follows it.
        self.assertLess(out.index("documentation/new"), out.index("# after the glass"))

    def test_the_folders_file_wins_and_views_stay_after_it(self):
        glass = yaml.safe_load(PLAN)["glass"]
        f = lambda key, app: heimapp.Folder(key, Path(key), app, None, None)  # noqa: E731
        self.assertEqual(heimapp.cache_wanted(glass, [f("documentation/progress", "brief"), f("documentation", "folder")]),
                         {"documentation/progress": ["brief", "folder"], "documentation": ["folder"]})
        self.assertEqual(heimapp.cache_wanted({"a": {"apps": ["brief", "folder"]}}, [f("a", "brief")]), {})

    def test_no_glass_is_refused(self):
        with self.assertRaises(ValueError):
            heimapp.with_cache("heimai: 2\n", {"a": ["brief"]})


class Addresses(unittest.TestCase):
    def test_a_git_address_is_taken_apart_as_the_glass_does(self):
        s = heimapp.source_of("github:whiteport-collective/HeimAI-Dev/heimdocs/x/agents/heim/apps/presentation@idun/epic-8")
        self.assertEqual((s.owner, s.repo, s.dir, s.name, s.app, s.ref),
                         ("whiteport-collective", "HeimAI-Dev", "heimdocs/x/agents/heim/apps/presentation", "heim", "presentation", "idun/epic-8"))
        self.assertIsNone(heimapp.source_of("https://apps.example.com/presentation"))

    def test_versions(self):
        self.assertTrue(heimapp.newer("0.10.0", "0.9.3"))
        self.assertFalse(heimapp.newer("0.3.1", "0.3.1"))
        self.assertTrue(heimapp.newer("0.1.0", None))


class Copy(unittest.TestCase):
    """A fetched app copied into the Heim in one commit, with its cache; a newer version offered, taken only when asked."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        # The app's address: a repo whose agents/heim/apps/ has the app and the runtime it names.
        self.src = t / "base" / "acme" / "tools.git"
        apps = self.src / "agents" / "heim" / "apps"
        (apps / "deck").mkdir(parents=True)
        (apps / "_runtime").mkdir(parents=True)
        (apps / "deck" / "app.md").write_text("---\napp: deck\nversion: 0.1.0\n---\n# Deck\n", encoding="utf-8")
        (apps / "deck" / "index.html").write_text('<script type="module" src="deck.js"></script>\n', encoding="utf-8")
        (apps / "deck" / "deck.js").write_text('import { heim } from "../_runtime/heim-app.js"\n', encoding="utf-8")
        (apps / "_runtime" / "heim-app.js").write_text('import "./preact-htm.js"\nexport const heim = {}\n', encoding="utf-8")
        (apps / "_runtime" / "preact-htm.js").write_text("export {}\n", encoding="utf-8")
        (apps / "_runtime" / "unused.js").write_text("export {}\n", encoding="utf-8")
        run("init", "-q", "-b", "main", cwd=self.src)
        run("config", "uploadpack.allowFilter", "true", cwd=self.src)
        run("add", "-A", cwd=self.src)
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "deck 0.1.0", cwd=self.src)
        run("tag", "deck-v0.1.0", cwd=self.src)
        os.environ["HEIMAPP_GIT_BASE"] = (t / "base").as_uri()
        # The Heim: a folder carrying the app, no copy of it, a heim-sync copy of Heim's sources.
        self.root = t / "heim"
        h = self.root / ".heimai"
        (h / "documentation" / "seo" / "deck").mkdir(parents=True)
        (h / "documentation" / "seo" / "deck" / "heimapp.yaml").write_text(
            "app: deck\nsource: github:acme/tools/agents/heim/apps/deck@deck-v0.1.0\n", encoding="utf-8")
        (h / "heimai.yaml").write_text(PLAN.replace("documentation/brief/deck", "documentation/seo/deck"), encoding="utf-8")
        (h / "agents" / "heim" / "apps" / "brief").mkdir(parents=True)
        (h / "agents" / "heim" / "apps" / "brief" / "app.md").write_text("---\napp: brief\nversion: 0.4.0\n---\n", encoding="utf-8")
        (h / "agents" / "heim" / ".source").write_text("# Written by heim-sync.\ngenerated_by: heim-sync\nobjects:\n  apps:\n  - brief\nfiles:\n  apps/brief/app.md: 0\n", encoding="utf-8")
        run("init", "-q", "-b", "main", cwd=self.root)
        run("add", "-A", cwd=self.root)
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "start", cwd=self.root)
        run("config", "user.name", "t", cwd=self.root)
        run("config", "user.email", "t@t", cwd=self.root)

    def tearDown(self):
        os.environ.pop("HEIMAPP_GIT_BASE", None)
        self.tmp.cleanup()

    def heimapp(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = heimapp.main([*args, "--heim", str(self.root)])
        return code, out.getvalue()

    def test_a_plan_writes_nothing(self):
        code, out = self.heimapp("copy")
        self.assertEqual(code, 0)
        self.assertIn("would copy deck", out)
        self.assertFalse((self.root / ".heimai/agents/heim/apps/deck").exists())

    def test_the_app_and_its_cache_in_one_commit(self):
        code, out = self.heimapp("copy", "--yes")
        self.assertEqual(code, 0, out)
        app = self.root / ".heimai/agents/heim/apps/deck"
        self.assertEqual(sorted(p.name for p in app.iterdir()), ["app.md", "deck.js", "index.html"])
        # The runtime files the app names, and those they name; never the rest.
        rt = self.root / ".heimai/agents/heim/apps/_runtime"
        self.assertEqual(sorted(p.name for p in rt.iterdir()), ["heim-app.js", "preact-htm.js"])
        plan = yaml.safe_load((self.root / ".heimai/heimai.yaml").read_text(encoding="utf-8"))
        self.assertEqual(plan["glass"]["documentation/seo/deck"]["apps"], ["deck"])
        source = yaml.safe_load((self.root / ".heimai/agents/heim/.source").read_text(encoding="utf-8"))
        self.assertEqual(source["objects"]["apps"], ["brief", "deck"])
        self.assertIn("apps/deck/app.md", source["files"])
        self.assertIn("apps/_runtime/heim-app.js", source["files"])
        log = subprocess.run(["git", "log", "--format=%s", "--name-only", "-1"], cwd=self.root, capture_output=True, text=True).stdout
        self.assertIn("heimapp: deck 0.1.0 copied", log)
        self.assertIn(".heimai/heimai.yaml", log)
        self.assertIn(".heimai/agents/heim/apps/deck/app.md", log)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.root, capture_output=True, text=True).stdout
        self.assertEqual(status, "")
        # Once copied, nothing more to copy.
        self.assertIn("nothing to copy", self.heimapp("copy", "--yes")[1])

    def test_a_newer_version_is_offered_and_taken_only_when_asked(self):
        self.heimapp("copy", "--yes")
        md = self.src / "agents/heim/apps/deck/app.md"
        md.write_text(md.read_text(encoding="utf-8").replace("0.1.0", "0.2.0"), encoding="utf-8")
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "deck 0.2.0", cwd=self.src)
        run("tag", "deck-v0.2.0", cwd=self.src)
        _, out = self.heimapp("status")
        self.assertIn("offered: deck 0.2.0 (deck-v0.2.0)", out)
        self.assertIn("nothing to copy", self.heimapp("copy", "--yes")[1])
        self.assertIn("version: 0.1.0", (self.root / ".heimai/agents/heim/apps/deck/app.md").read_text(encoding="utf-8"))
        code, out = self.heimapp("copy", "--update", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("version: 0.2.0", (self.root / ".heimai/agents/heim/apps/deck/app.md").read_text(encoding="utf-8"))
        self.assertIn("@deck-v0.2.0", (self.root / ".heimai/documentation/seo/deck/heimapp.yaml").read_text(encoding="utf-8"))

    def test_without_access_nothing_is_copied(self):
        f = self.root / ".heimai/documentation/seo/deck/heimapp.yaml"
        f.write_text("app: deck\nsource: github:acme/private/agents/heim/apps/deck\ncontact: owner@example.com\n", encoding="utf-8")
        code, out = self.heimapp("copy", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("no access", out)
        self.assertIn("ask owner@example.com", out)
        self.assertFalse((self.root / ".heimai/agents/heim/apps/deck").exists())

    def test_an_address_that_is_no_repo_is_noted(self):
        f = self.root / ".heimai/documentation/seo/deck/heimapp.yaml"
        f.write_text("app: deck\nsource: https://apps.example.com/deck\ncontact: owner@example.com\n", encoding="utf-8")
        _, out = self.heimapp("copy", "--yes")
        self.assertIn("which is no git repo; ask owner@example.com", out)

    def test_heim_sync_rewrites_the_cache_from_the_files(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-sync"))
        import sync  # noqa: E402

        heim = sync.load_heim(str(self.root))
        text, want = sync.apps_cache(heim)
        self.assertEqual(want, {"documentation/seo/deck": ["deck"]})
        self.assertEqual(yaml.safe_load(text)["glass"]["documentation/seo/deck"]["apps"], ["deck"])
        # The plan in memory follows it, so the sync brings the app the file names; the file is written only by a run.
        self.assertEqual(heim.config["glass"]["documentation/seo/deck"]["apps"], ["deck"])
        self.assertNotIn("apps: [deck]", (self.root / ".heimai/heimai.yaml").read_text(encoding="utf-8"))
        self.heimapp("cache", "--yes")
        self.assertIsNone(sync.apps_cache(sync.load_heim(str(self.root))))

    def test_cache_command(self):
        code, out = self.heimapp("cache")
        self.assertIn("would set glass: documentation/seo/deck: apps: [deck]", out)
        self.heimapp("cache", "--yes")
        plan = yaml.safe_load((self.root / ".heimai/heimai.yaml").read_text(encoding="utf-8"))
        self.assertEqual(plan["glass"]["documentation/seo/deck"]["apps"], ["deck"])


if __name__ == "__main__":
    unittest.main()
