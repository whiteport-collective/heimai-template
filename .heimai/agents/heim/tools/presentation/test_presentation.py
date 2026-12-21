"""Tests for presentation.py build. Run: python -m unittest discover -s <this folder>"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESENTATION = HERE / "presentation.py"
KICKERS = ["Where a folder stands", "A decision to take", "Research findings", "A demo of something built", "A comparison", "Figures from a dataset", "A tour"]


def build(folder, *args):
    return subprocess.run([sys.executable, str(PRESENTATION), "build", str(folder), *args],
                          capture_output=True, text=True, encoding="utf-8")


def script_of(kicker):
    head = f"---\nlang: en\n---\n# Script: Berg Gardens\n2026-12-09 · *{kicker}*. The deck is written from this script.\n\n"
    return head + "".join(f"## Slide {i}: Part {i}\n**Text:** One · Two\n**Moves:** nothing\n**Document:** nothing\n\n" for i in range(1, 6))


def make(folder, kicker):
    (folder / "presentation-script.md").write_text(script_of(kicker), encoding="utf-8")
    (folder / "view.yaml").write_text("presentation: presentation.html\n", encoding="utf-8")


def slides(html):
    html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
    return len(re.findall(r'<section[^>]*class="slide"', html))


class Build(unittest.TestCase):
    def test_every_kicker_gets_a_deck_with_the_scripts_slides(self):
        for kind in KICKERS:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as d:
                folder = Path(d)
                make(folder, kind)
                r = build(folder)
                self.assertEqual(r.returncode, 0, r.stderr)
                html = (folder / "presentation.html").read_text(encoding="utf-8")
                n = len(re.findall(r"^## Slide \d+", script_of(kind), re.MULTILINE))
                self.assertEqual(slides(html), n)
                self.assertIn("<h1>", html)
                self.assertNotIn("{{", html)
                self.assertIn('<script>', html)

    def test_the_first_slide_is_the_kinds_title_slide_with_its_kicker(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            make(folder, "A decision to take")
            build(folder)
            html = (folder / "presentation.html").read_text(encoding="utf-8")
            self.assertIn('<p class="kicker">A decision to take</p>', html)
            self.assertIn("<title>Berg Gardens</title>", html)

    def test_a_slide_with_a_document_names_it_and_a_needed_one_does_not(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "presentation-script.md").write_text(
                "# Script: X\n\n## Slide 1: X\n**Text:** One\n\n## Slide 2: Price\n**Text:** A **bold** · B\n"
                "**Moves:** nothing\n**Document:** 06-price.md\n\n## Slide 3: Open\n**Text:** C\n**Document:** [needed: the file]\n",
                encoding="utf-8")
            build(folder)
            html = (folder / "presentation.html").read_text(encoding="utf-8")
            self.assertIn('data-doc="06-price.md"', html)
            self.assertEqual(re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL).count("data-doc="), 1)
            self.assertIn("<li>A <b>bold</b></li><li>B</li>", html)

    def test_a_rebuild_changes_only_the_slides(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            make(folder, "A comparison")
            build(folder)
            deck = folder / "presentation.html"
            deck.write_text(deck.read_text(encoding="utf-8").replace("--d-radius: var(--heim-radius, 6px);", "--d-radius: 99px;"), encoding="utf-8")
            script = folder / "presentation-script.md"
            script.write_text(script.read_text(encoding="utf-8") + "\n## Slide 9: Extra\n**Text:** More\n", encoding="utf-8")
            r = build(folder)
            self.assertEqual(r.returncode, 0, r.stderr)
            html = deck.read_text(encoding="utf-8")
            self.assertIn("--d-radius: 99px;", html)
            self.assertIn("<h2>Extra</h2>", html)
            self.assertEqual(slides(html), len(re.findall(r"^## Slide \d+", script.read_text(encoding="utf-8"), re.MULTILINE)))
            again = build(folder)
            self.assertIn("unchanged", again.stdout)

    def test_renaming_slide_one_renames_an_existing_deck(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            make(folder, "A decision to take")
            build(folder)
            script = folder / "presentation-script.md"
            text = script.read_text(encoding="utf-8")
            script.write_text(text.replace("# Script: Berg Gardens", "# Script: Lake & Hills").replace("## Slide 1: Part 1", "## Slide 1: Lake & Hills"), encoding="utf-8")
            r = build(folder)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("rebuilt", r.stdout)
            html = (folder / "presentation.html").read_text(encoding="utf-8")
            self.assertIn("<title>Lake &amp; Hills</title>", html)
            self.assertNotIn("Berg Gardens", html)
            self.assertIn("unchanged", build(folder).stdout)

    def test_the_tokens_link_goes_to_the_clients_design_system(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".heimai" / "03-brand" / "design-system").mkdir(parents=True)
            (root / ".heimai" / "03-brand" / "design-system" / "tokens.css").write_text(":root{}", encoding="utf-8")
            (root / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: T\nlanguage: sv\n", encoding="utf-8")
            folder = root / ".heimai" / "projects" / "p"
            folder.mkdir(parents=True)
            make(folder, "Where a folder stands")
            r = build(folder)
            self.assertEqual(r.returncode, 0, r.stderr)
            html = (folder / "presentation.html").read_text(encoding="utf-8")
            self.assertIn('href="../../03-brand/design-system/tokens.css"', html)

    def test_without_a_design_system_the_deck_says_so_and_has_no_dead_link(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            make(folder, "A tour")
            r = build(folder)
            self.assertIn("neutral fallbacks", r.stdout)
            self.assertNotIn('rel="stylesheet" href=', (folder / "presentation.html").read_text(encoding="utf-8"))

    def test_no_script_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            r = build(d)
            self.assertEqual(r.returncode, 2)


VIBE = """---
lang: sv
---

# Vibe: Sjöbacka Friluft

Updated 2026-12-10 by Saga (wrap)

<!-- a comment -->

## How it feels

Flowing: briefen syns i glaset.

- **Going well:** menyn.

## Projects

- [Lägerskolan](../../lagerskolan/vibe.md) · Flowing · första briefen

## In progress

- <what is being done now> · <who>

## Next

- Gå igenom briefen · Maja
"""


def overview(folder, *args):
    return subprocess.run([sys.executable, str(PRESENTATION), "overview", str(folder), *args], capture_output=True, text=True, encoding="utf-8")


class Overview(unittest.TestCase):
    def test_the_script_is_shown_first_and_written_only_with_yes_then_the_deck_builds_from_it(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "vibe.md").write_text(VIBE, encoding="utf-8")
            r = overview(folder)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Not written", r.stdout)
            self.assertFalse((folder / "overview-script.md").exists())
            r = overview(folder, "--yes")
            self.assertEqual(r.returncode, 0, r.stderr)
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            self.assertTrue(script.startswith("---\nlang: sv\n---\n# Script: Sjöbacka Friluft\n2026-12-10 · *The Heim's overview*\n"))
            self.assertIn("## Slide 1: Sjöbacka Friluft\n**Text:** Flowing: briefen syns i glaset.\n**Going well:** menyn.", script)
            self.assertIn("## Slide 2: Projects\n**Text:** Lägerskolan · Flowing · första briefen\n", script)
            self.assertIn("## Slide 3: Next\n", script)
            self.assertNotIn("In progress", script)
            self.assertNotIn("<", script.replace("<!--", ""))
            (folder / "view.yaml").write_text("presentation: overview.html\n", encoding="utf-8")
            b = subprocess.run([sys.executable, str(PRESENTATION), "build", str(folder)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(b.returncode, 0, b.stderr)
            self.assertIn("Heimets översikt", (folder / "overview.html").read_text(encoding="utf-8"))
            self.assertIn("unchanged", overview(folder, "--yes").stdout)

    def test_no_vibe_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(overview(d, "--yes").returncode, 2)


class Other(unittest.TestCase):
    def test_a_swedish_script_with_bild_headings_builds(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "overview-script.md").write_text(
                "# Manus\n\n## Bild 1: Start\n**Text:** Ett\n\n## Bild 2: Nu\n**Text:** Två\n**Rörelse:** inget\n**Dokument:** a.md\n", encoding="utf-8")
            r = build(folder)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(slides((folder / "overview.html").read_text(encoding="utf-8")), 2)

    def test_a_briefs_script_still_builds_from_the_briefs_template(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "overview-script.md").write_text(
                "# Script for X\n2026-12-09 · The script for `overview.html`.\n\n## Slide 1: X\n**Text:** One\n", encoding="utf-8")
            self.assertEqual(build(folder).returncode, 0)
            self.assertTrue((folder / "overview.html").is_file())


RICH = """---
lang: en
---
# Script: Wind sites
2026-12-15 · *Figures from a dataset*

## Slide 1: Wind sites
**Text:** The state of play

## Slide 2: The numbers
**Text:** Read from the data
**Figures:** sites.csv stats
**Figures:** sites.csv bars
**Parts:**
- steps: Apply | in March · Permit | in June
- status: agreed | The map · open | The budget
- source: Source: the register
**Wireframe:**
- Header ~1 #1 | Menu ~1
- Map ~4 *2 #2 | List ~3
1. The header names the page.
2. The map is the main thing.
"""


class Rich(unittest.TestCase):
    def make(self, d, csv="label,value\nPlanned,610\nBuilt,120\n"):
        folder = Path(d)
        (folder / "presentation-script.md").write_text(RICH, encoding="utf-8")
        (folder / "sites.csv").write_text(csv, encoding="utf-8")
        return folder

    def test_figures_parts_and_a_wireframe_are_written_from_the_script(self):
        with tempfile.TemporaryDirectory() as d:
            folder = self.make(d)
            r = build(folder)
            self.assertEqual(r.returncode, 0, r.stderr)
            html = (folder / "presentation.html").read_text(encoding="utf-8")
            self.assertIn('<div class="n accent">610</div><div class="l">Planned</div>', html)
            self.assertIn('class="bar accent" style="--v:1.000"', html)
            self.assertIn('style="--v:0.197"', html)
            self.assertIn('<ol class="steps"><li><div>Apply<span>in March</span></div></li>', html)
            self.assertIn('<span class="tag agreed">Agreed</span><span>The map</span>', html)
            self.assertIn('<p class="source">Source: the register</p>', html)
            self.assertIn('<div class="box" style="--w:2"><b class="no">2</b><span class="cap">Map</span><i></i><i></i><i></i><i></i></div>', html)
            self.assertIn('<li value="2">The map is the main thing.</li>', html)
            self.assertEqual(html.count(".wire {"), 1)
            self.assertEqual(slides(html), 2)

    def test_a_rebuild_with_a_changed_data_file_refreshes_the_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            folder = self.make(d)
            build(folder)
            (folder / "sites.csv").write_text("label,value\nPlanned,700\nBuilt,120\n", encoding="utf-8")
            self.assertIn("rebuilt", build(folder).stdout)
            html = (folder / "presentation.html").read_text(encoding="utf-8")
            self.assertIn(">700</div>", html)
            self.assertNotIn('<div class="n accent">610</div><div class="l">Planned', html)
            self.assertIn("unchanged", build(folder).stdout)

    def test_an_existing_deck_without_the_wire_style_gets_it(self):
        with tempfile.TemporaryDirectory() as d:
            folder = self.make(d)
            build(folder)
            deck = folder / "presentation.html"
            deck.write_text(re.sub(r"  /\* A wireframe.*?(?=</style>)", "", deck.read_text(encoding="utf-8"), flags=re.DOTALL), encoding="utf-8")
            self.assertNotIn(".wire {", deck.read_text(encoding="utf-8"))
            build(folder)
            self.assertEqual(deck.read_text(encoding="utf-8").count(".wire {"), 1)

    def test_a_missing_data_file_or_a_wrong_part_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            folder = self.make(d)
            (folder / "sites.csv").unlink()
            r = build(folder)
            self.assertEqual(r.returncode, 2)
            self.assertIn("sites.csv", r.stderr)
        with tempfile.TemporaryDirectory() as d:
            folder = self.make(d)
            (folder / "presentation-script.md").write_text(RICH.replace("- steps:", "- carousel:"), encoding="utf-8")
            self.assertEqual(build(folder).returncode, 2)

    def test_a_script_without_the_new_fields_builds_as_before(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            make(folder, "A tour")
            build(folder)
            html = re.sub(r"<!--.*?-->", "", (folder / "presentation.html").read_text(encoding="utf-8"), flags=re.DOTALL)
            self.assertNotIn('class="wire"', html)
            self.assertNotIn(".wire {", html)


if __name__ == "__main__":
    unittest.main()
