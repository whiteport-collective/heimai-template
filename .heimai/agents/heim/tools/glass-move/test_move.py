"""Tests for glass-move's heimapp.yaml (open-glass story 8.2 AC9). Run: python -m unittest discover -s <this folder>"""
import io
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import move  # noqa: E402
import yaml  # noqa: E402


class HeimApps(unittest.TestCase):
    """Each folder `glass:` runs by an app carries it in heimapp.yaml, with Heim's address at the version of the Heim's copy."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.docs = Path(self.tmp.name)
        for d in ("documentation/brief", "documentation/seo/presentation", "documentation/own"):
            (self.docs / d).mkdir(parents=True)
        app = self.docs / "agents" / "heim" / "apps" / "brief"
        app.mkdir(parents=True)
        (app / "app.md").write_text("---\napp: brief\nversion: 0.4.0\n---\n\n# The brief app\n\nversion: 9.9.9 is not this\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_folder_run_by_an_app_gets_one(self):
        glass = {
            "documentation/brief": {"apps": ["brief", "folder"]},
            "documentation/seo/presentation": {"apps": ["presentation"]},
            "documentation/brief/brief.md": {"order": 1},
            "documentation/gone": {"apps": ["brief"]},
        }
        files, notes = move.heimapps(self.docs, glass)
        got = {f.relative_to(self.docs).as_posix(): text for f, text in files}
        self.assertEqual(sorted(got), ["documentation/brief/heimapp.yaml", "documentation/seo/presentation/heimapp.yaml"])
        self.assertIn("app: brief\nsource: github:whiteport-collective/HeimAI/agents/heim/apps/brief@brief-v0.4.0\n", got["documentation/brief/heimapp.yaml"])
        # The Heim has no copy of the presentation app here, so its version is this tool's own copy's.
        self.assertRegex(got["documentation/seo/presentation/heimapp.yaml"], r"apps/presentation@presentation-v\d+\.\d+\.\d+\n$")
        self.assertEqual(notes, [])

    def test_a_folder_with_one_keeps_it_and_a_disagreement_is_noted(self):
        (self.docs / "documentation/brief/heimapp.yaml").write_text("app: presentation\n", encoding="utf-8")
        files, notes = move.heimapps(self.docs, {"documentation/brief": {"apps": ["brief"]}})
        self.assertEqual(files, [])
        self.assertEqual(len(notes), 1)
        self.assertIn("the folder's file wins", notes[0])

    def test_an_app_not_heims_is_left_for_the_person(self):
        files, notes = move.heimapps(self.docs, {"documentation/own": {"apps": ["our-own-app"]}})
        self.assertEqual(files, [])
        self.assertIn("our-own-app is not one of Heim's apps", notes[0])


class DeckFolders(unittest.TestCase):
    """Today's decks made deck folders (open-glass story 8.2 AC7): the page as index.html, its script and the files only it
    names inside, its links one level deeper, run by the presentation app through its heimapp.yaml."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        h = self.root / ".heimai"
        brief, brand = h / "01-brief", h / "03-brand"
        (brief / "images").mkdir(parents=True)
        brand.mkdir(parents=True)
        (brand / "tokens.css").write_text(":root{}\n", encoding="utf-8")
        (brief / "01-brief.md").write_text("# Brief\n", encoding="utf-8")
        (brief / "images" / "logo.png").write_bytes(b"png")
        (brief / "images" / "shared.png").write_bytes(b"png")
        (brief / "notes.md").write_text("# Notes\n\n![](images/shared.png)\n", encoding="utf-8")
        (brief / "overview.html").write_text(
            '<link rel="stylesheet" href="../03-brand/tokens.css"><link href="https://example.com/f.css">\n'
            '<!-- data-doc="<file>.md" -->\n<section class="slide" data-doc="01-brief.md"><img src="images/logo.png">'
            '<img src="images/shared.png"><a href="#top">top</a></section>\n', encoding="utf-8")
        (brief / "overview-script.md").write_text("## Slide 1\n**Dokument:** 01-brief.md\n**Text:** Hi\n", encoding="utf-8")
        (brief / "view.yaml").write_text("presentation: overview.html\n", encoding="utf-8")
        (h / "heimai.yaml").write_text("heimai: 2\nname: T\nheimdocs: .heimai/\nbrief: .heimai/01-brief/\nbrand: .heimai/03-brand/\n", encoding="utf-8")
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "start"]):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_deck_becomes_a_deck_folder(self):
        with redirect_stdout(io.StringIO()) as out:
            move.run(self.root, True)
        docs = self.root / ".heimai" / "documentation"
        box = docs / "brief" / "overview"
        self.assertEqual(sorted(p.relative_to(box).as_posix() for p in box.rglob("*") if p.is_file()),
                         ["heimapp.yaml", "images/logo.png", "index.html", "overview-script.md"])
        # A file the deck shares with a document stays where the document finds it.
        self.assertTrue((docs / "brief" / "images" / "shared.png").is_file())
        self.assertIn("named by more than the deck", out.getvalue())
        page = (box / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="../../design-system/tokens.css"', page)
        self.assertIn('data-doc="../brief.md"', page)
        self.assertIn('src="images/logo.png"', page)
        self.assertIn('src="../images/shared.png"', page)
        self.assertIn('href="https://example.com/f.css"', page)
        self.assertIn('href="#top"', page)
        self.assertIn('data-doc="<file>.md"', page)
        self.assertIn("**Dokument:** ../brief.md", (box / "overview-script.md").read_text(encoding="utf-8"))
        self.assertIn("app: presentation\n", (box / "heimapp.yaml").read_text(encoding="utf-8"))
        glass = yaml.safe_load((self.root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8"))["glass"]
        self.assertEqual(glass["documentation/brief/overview"]["apps"], ["presentation"])
        self.assertEqual(glass["documentation/brief/overview"]["order"], -1)
        self.assertEqual(glass["documentation/brief/overview/overview-script.md"], {"form": "hidden"})
        self.assertNotIn("documentation/brief/overview.html", glass)
        self.assertEqual(glass["documentation/brief"]["apps"], ["brief"])


if __name__ == "__main__":
    unittest.main()
