"""Tests for brief.py: the language, the brand path, the deck made from the script, decide. Run: python -m unittest discover -s <this folder>"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BRIEF = HERE / "brief.py"
BUILD = HERE.parent / "presentation" / "presentation.py"


def brief(*args):
    return subprocess.run([sys.executable, str(BRIEF), *args], capture_output=True, text=True, encoding="utf-8")


def heim(root, plan, brand=False):
    (root / ".heimai").mkdir(parents=True, exist_ok=True)
    (root / ".heimai" / "heimai.yaml").write_text(plan, encoding="utf-8")
    if brand:
        (root / ".heimai" / "03-brand" / "design-system").mkdir(parents=True)
        (root / ".heimai" / "03-brand" / "design-system" / "tokens.css").write_text(":root{}", encoding="utf-8")


def uncommented(path):
    return re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)


def deck_slides(folder):
    return len(re.findall(r'<section[^>]*class="slide', uncommented(folder / "overview.html")))


def script_slides(folder):
    return len(re.findall(r"^## Slide \d+", (folder / "overview-script.md").read_text(encoding="utf-8"), re.MULTILINE))


class Language(unittest.TestCase):
    def test_the_floor_plans_language_translates_every_heading_from_the_table(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Bageriet\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "01,10,11,20", "--project", "Bageriet")
            self.assertEqual(r.returncode, 0, r.stderr)
            text = (folder / "brief.md").read_text(encoding="utf-8")
            self.assertIn("## Affärsmodell", text)
            self.assertIn("## Framgångskriterier", text)
            self.assertNotIn("## Business Model", text)
            self.assertIn("## Förslaget", (folder / "solution.md").read_text(encoding="utf-8"))
            self.assertIn('lang="sv"', (folder / "overview.html").read_text(encoding="utf-8"))
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            self.assertIn("## Slide 1: Bageriet", script)
            self.assertIn("**Dokument:**", script)
            self.assertIn("Language: sv", r.stdout)

    def test_a_language_without_a_table_keeps_english_and_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: de\n")
            r = brief("new", str(root / ".heimai" / "brief"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("no heading table", r.stdout)
            self.assertIn("## Business Model", (root / ".heimai" / "brief" / "brief.md").read_text(encoding="utf-8"))

    def test_the_flag_wins_over_the_floor_plan(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: en\n")
            brief("new", str(root / ".heimai" / "brief"), "--lang", "sv")
            self.assertIn("## Affärsmodell", (root / ".heimai" / "brief" / "brief.md").read_text(encoding="utf-8"))


class Deck(unittest.TestCase):
    def test_the_deck_is_built_from_the_script_slide_for_slide_and_check_agrees(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: en\n")
            folder = root / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "01,10,11")
            self.assertEqual(r.returncode, 0, r.stderr)
            n = 1 + 10 + 2   # the title, a slide per topic of brief.md, one per other document
            self.assertEqual(script_slides(folder), n)
            self.assertEqual(deck_slides(folder), n)
            html = uncommented(folder / "overview.html")
            for doc in ("brief.md", "solution.md", "design-system.md"):
                self.assertIn(f'data-doc="{doc}"', html)
            self.assertNotIn("{{", html)
            self.assertIn("presentation: overview.html", (folder / "view.yaml").read_text(encoding="utf-8"))
            self.assertIn("both have 13 slides", brief("check", str(folder)).stdout)

    def test_a_new_document_gets_a_section_and_the_deck_follows_it(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            r = brief("new", str(folder), "--docs", "01,20")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(script_slides(folder), 12)
            self.assertEqual(deck_slides(folder), 12)
            self.assertIn('data-doc="marketing.md"', uncommented(folder / "overview.html"))
            again = brief("new", str(folder), "--docs", "01,20")
            self.assertEqual(script_slides(folder), 12)
            self.assertIn("skipped", again.stdout)

    def test_a_script_edit_is_what_the_deck_shows(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            s = folder / "overview-script.md"
            s.write_text(s.read_text(encoding="utf-8").replace("[needed: what the slide says about Vision, from brief.md]", "Sourdough baked at dawn"), encoding="utf-8")
            r = subprocess.run([sys.executable, str(BUILD), "build", str(folder)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Sourdough baked at dawn", (folder / "overview.html").read_text(encoding="utf-8"))


class Brand(unittest.TestCase):
    def test_a_root_brief_points_at_the_roots_brand_folder_not_a_guess(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nbrand: .heimai/03-brand/\n", brand=True)
            folder = root / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "01,11")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Brand: ../03-brand/", r.stdout)
            self.assertNotIn("does not exist yet", r.stdout)
            self.assertIn("../03-brand/design-system/", (folder / "design-system.md").read_text(encoding="utf-8"))

    def test_a_brief_deeper_in_the_tree_gets_the_path_from_its_own_folder(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nbrand: .heimai/03-brand/\n", brand=True)
            folder = root / ".heimai" / "projects" / "shop" / "brief"
            r = brief("new", str(folder), "--docs", "11")
            self.assertIn("Brand: ../../../03-brand/", r.stdout)
            self.assertIn("../../../03-brand/design-system/", (folder / "design-system.md").read_text(encoding="utf-8"))

    def test_a_sub_heim_without_a_brand_of_its_own_uses_its_parents(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Parent\nsections:\n  - .heimai/bakery/\n", brand=True)
            sub = root / ".heimai" / "bakery"
            heim(sub, "heimai: 2\nname: Bakery\nkind: project\nparent: ../..\nbrand: .heimai/03-brand/\n")
            folder = sub / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "11")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Brand: ../../../03-brand/", r.stdout)
            self.assertNotIn("does not exist yet", r.stdout)

    def test_a_brand_folder_not_made_yet_is_the_floor_plans_not_a_guess(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nbrand: .heimai/03-brand/\n")
            r = brief("new", str(root / ".heimai" / "brief"), "--docs", "11")
            self.assertIn("Brand: ../03-brand/  (does not exist yet)", r.stdout)


class Contact(unittest.TestCase):
    def test_every_document_starts_with_its_language_and_the_clients_person(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "01,10", "--contact", "Åsa Berg", "--extra", "Voices", "--level", "why")
            self.assertEqual(r.returncode, 0, r.stderr)
            for name in ("brief.md", "solution.md", "voices.md"):
                text = (folder / name).read_text(encoding="utf-8")
                self.assertTrue(text.startswith('---\nlang: sv\ncontact: "Åsa Berg"\n---\n'), name)
            self.assertIn("Utkast, Saga med Åsa Berg", (folder / "voices.md").read_text(encoding="utf-8"))

    def test_no_contact_writes_only_the_language(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            self.assertTrue((folder / "brief.md").read_text(encoding="utf-8").startswith("---\nlang: en\n---\n"))

    def test_the_decks_first_slides_are_the_briefs_topics_in_its_language(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            self.assertIn("## Slide 2: Vision", script)
            self.assertIn("## Slide 3: Positionering", script)
            self.assertEqual(script.count("**Dokument:** brief.md"), 10)
            self.assertEqual(uncommented(folder / "overview.html").count('data-doc="brief.md"'), 10)


class Input(unittest.TestCase):
    def test_a_pasted_call_is_filed_with_its_sources_row_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            call = root / "call.txt"
            call.write_text("Åsa: vi vill ha ett bokningssystem.\n", encoding="utf-8")
            args = ("input", str(folder), "--title", "First call", "--date", "2026-12-01", "--file", str(call),
                    "--participants", "Åsa (owner), Nora (Example AB)", "--original", "Fireflies 2026-12-01")
            r = brief(*args)
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = (folder / "inputs" / "2026-12-01-first-call.md").read_text(encoding="utf-8")
            self.assertTrue(doc.startswith('---\nlang: sv\ntitle: "First call"\ndate: 2026-12-01\n'))
            self.assertIn('participants: ["Åsa (owner)", "Nora (Example AB)"]', doc)
            for h in ("## Sammanfattning", "## Beslut", "## Åtgärder", "## Öppna frågor", "## Utskrift"):
                self.assertIn(h, doc)
            self.assertIn("[needed: ", doc)
            self.assertIn("Åsa: vi vill ha ett bokningssystem.", doc)
            self.assertNotIn("<", doc.split("## Utskrift")[0].split("---\n", 2)[2])
            sources = (folder / "inputs" / "sources.md").read_text(encoding="utf-8")
            self.assertIn("| First call (samtal, 2026-12-01) | [2026-12-01-first-call.md](2026-12-01-first-call.md) | Fireflies 2026-12-01 |", sources)
            self.assertNotIn("[needed: the first source]", sources)
            again = brief(*args)
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn("skipped", again.stdout)
            self.assertEqual(sources, (folder / "inputs" / "sources.md").read_text(encoding="utf-8"))
            self.assertIn("Shape: the brief template's", brief("check", str(folder)).stdout)

    def test_a_swedish_call_has_its_table_header_and_recording_placeholder_in_swedish_and_the_holder_is_optional(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            call = root / "call.txt"
            call.write_text("Lena: hej.\n", encoding="utf-8")
            self.assertEqual(brief("input", str(folder), "--title", "Call", "--date", "2026-12-09", "--file", str(call)).returncode, 0)
            doc = (folder / "inputs" / "2026-12-09-call.md").read_text(encoding="utf-8")
            self.assertIn("| Vem | Vad | Senast |", doc)
            self.assertNotIn("| Who | What | By when |", doc)
            self.assertIn('recording: "[needed: inspelningens id', doc)
            self.assertNotIn("held_by", doc)
            self.assertEqual(brief("input", str(folder), "--title", "Call two", "--date", "2026-12-09", "--file", str(call),
                                   "--held-by", "Saga").returncode, 0)
            self.assertIn('held_by: "Saga"', (folder / "inputs" / "2026-12-09-call-two.md").read_text(encoding="utf-8"))

    def test_an_empty_call_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\n")
            empty = root / "empty.txt"
            empty.write_text("  \n", encoding="utf-8")
            r = brief("input", str(root / ".heimai" / "brief"), "--title", "Nothing", "--file", str(empty))
            self.assertEqual(r.returncode, 2)


class SubHeimBrand(unittest.TestCase):
    def test_brand_in_a_sub_heim_makes_its_own_folder_and_leaves_the_parents(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Parent\nsections:\n  - .heimai/bakery/\n", brand=True)
            sub = root / ".heimai" / "bakery"
            heim(sub, "heimai: 2\nname: Bakery\nkind: project\nparent: ../..\nbrand: .heimai/03-brand/\n")
            folder = sub / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "11", "--brand")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((sub / ".heimai" / "03-brand" / "tone-of-voice.md").is_file())
            self.assertFalse((root / ".heimai" / "03-brand" / "tone-of-voice.md").exists())
            self.assertIn("Brand: ../03-brand/", r.stdout)


class Decide(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()
        heim(self.root, "heimai: 2\nname: X\n")
        self.folder = self.root / ".heimai" / "brief"
        brief("new", str(self.folder))
        (self.folder / "brief.md").write_text("# Brief\n\n## Vision\nA **bakery** for [early birds](http://x.se) in town.\n", encoding="utf-8")
        self.decide = self.root / ".heimai" / "decide.yaml"

    def tearDown(self):
        self.tmp.cleanup()

    def test_an_entry_points_at_the_passage_with_the_path_from_the_roots(self):
        r = brief("decide", str(self.folder), "--doc", "brief.md", "--quote", "A bakery for early birds in town", "--note", "Is this right?")
        self.assertEqual(r.returncode, 0, r.stderr)
        y = self.decide.read_text(encoding="utf-8")
        self.assertIn("passages:", y)
        self.assertIn("path: .heimai/brief/brief.md", y)
        self.assertIn('quote: "A bakery for early birds in town"', y)
        self.assertIn('note: "Is this right?"', y)
        again = brief("decide", str(self.folder), "--doc", "brief.md", "--quote", "A bakery for early birds in town")
        self.assertIn("already", again.stdout)
        self.assertEqual(self.decide.read_text(encoding="utf-8").count("path:"), 1)

    def test_a_second_entry_is_added_under_the_same_list(self):
        brief("decide", str(self.folder), "--doc", "brief.md", "--quote", "A bakery for early birds in town")
        brief("decide", str(self.folder), "--doc", "brief.md", "--quote", "Vision")
        y = self.decide.read_text(encoding="utf-8")
        self.assertEqual(y.count("passages:"), 1)
        self.assertEqual(y.count("path:"), 2)

    def test_an_entry_goes_inside_the_list_when_other_keys_follow_and_a_hash_in_a_quote_is_kept(self):
        self.decide.write_text('passages:\n  - path: a.md\n    quote: "x"\nother: 1\n', encoding="utf-8")
        (self.folder / "brief.md").write_text("# Brief\n\n## Vision\nWe teach C# to classes.\n", encoding="utf-8")
        args = ("decide", str(self.folder), "--doc", "brief.md", "--quote", "We teach C# to classes.")
        self.assertEqual(brief(*args).returncode, 0)
        brief(*args)
        y = self.decide.read_text(encoding="utf-8")
        self.assertLess(y.index("C#"), y.index("other: 1"))
        self.assertEqual(y.count("C#"), 1)

    def test_a_quote_not_found_once_is_refused(self):
        r = brief("decide", str(self.folder), "--doc", "brief.md", "--quote", "not in the text")
        self.assertEqual(r.returncode, 2)
        self.assertFalse(self.decide.exists())

    def test_check_names_a_draft_mark_as_open_and_points_to_decide(self):
        (self.folder / "brief.md").write_text("# Brief\n\n## Vision\nA bakery *(draft)*\n", encoding="utf-8")
        r = brief("check", str(self.folder))
        self.assertEqual(r.returncode, 1)
        self.assertIn("brief.py decide", r.stdout)

    def test_the_templates_hold_no_draft_marks(self):
        for p in (HERE.parent.parent / "templates" / "brief").glob("*.md"):
            self.assertNotIn("*(draft", p.read_text(encoding="utf-8"), p.name)


class DeckSync(unittest.TestCase):
    def test_deck_makes_a_slide_per_topic_and_check_finds_inline_markers_and_open_questions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: en\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            (folder / "brief.md").write_text("# X\n\n## Vision\nA bakery [needed: how many loaves] in town.\n\n## Open Questions\n- Who decides?\n", encoding="utf-8")
            script = folder / "overview-script.md"
            text = script.read_text(encoding="utf-8")
            script.write_text(text[:text.index("## Slide 3")].rstrip() + "\n", encoding="utf-8")
            c = brief("check", str(folder))
            self.assertIn("has 2 topics but the script gives it 1 slide", c.stdout)
            self.assertIn("inline marker in the text", c.stdout)
            self.assertIn("- Who decides?", c.stdout)
            r = brief("deck", str(folder))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(script_slides(folder), 3)
            self.assertEqual(deck_slides(folder), 3)
            self.assertNotIn("topics but the script", brief("check", str(folder)).stdout)


SV_BRIEF = """---
lang: sv
---

# Bageriet

## Vision
**Bageriet ska ha färskt bröd varje morgon.**
- Surdeg bakad i gryningen.

## Användare

### Bea Bagare (hon)
**Vill baka utan att stressa.**

## Öppna frågor
- Vad heter bageriet utåt? (ägaren)
- Vilken budget finns? (ägaren)
"""


def finish_title_slide(folder, text="Ett bageri i stan.", moves="Ingenting."):
    s = folder / "overview-script.md"
    t = s.read_text(encoding="utf-8")
    t = re.sub(r"(?m)^\*\*Text:\*\* \[needed: what the project is about, in one sentence\]$", f"**Text:** {text}", t, count=1)
    t = re.sub(r"(?m)^\*\*Rörelser:\*\* \[needed: what moves on the title slide, or \"nothing\"\]$", f"**Rörelser:** {moves}", t, count=1)
    s.write_text(t, encoding="utf-8")


class OpenQuestions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        heim(root, "heimai: 2\nname: Bageriet\nlanguage: sv\n")
        self.folder = root / ".heimai" / "brief"
        brief("new", str(self.folder))
        (self.folder / "brief.md").write_text(SV_BRIEF, encoding="utf-8")
        brief("deck", str(self.folder))
        finish_title_slide(self.folder)
        brief("deck", str(self.folder))

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_passes_when_only_the_open_questions_are_open_and_lists_them(self):
        r = brief("check", str(self.folder))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("open questions: 2", r.stdout)
        self.assertIn("- Vad heter bageriet utåt? (ägaren)", r.stdout)
        self.assertIn("Nothing open.", r.stdout)

    def test_a_needed_marker_still_fails_check(self):
        brief_md = self.folder / "brief.md"
        brief_md.write_text(SV_BRIEF.replace("- Surdeg bakad i gryningen.", "[needed: what it bakes]"), encoding="utf-8")
        r = brief("check", str(self.folder))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("Open.", r.stdout)

    def test_a_needed_marker_under_open_questions_still_fails_check(self):
        brief_md = self.folder / "brief.md"
        brief_md.write_text(SV_BRIEF + "[needed: what the material leaves open]\n", encoding="utf-8")
        self.assertEqual(brief("check", str(self.folder)).returncode, 1)


    def file_call(self, text="Bea: vi vill ha färskt bröd varje morgon. Surdeg bakad i gryningen. Vill baka utan att stressa.\n"):
        call = self.folder.parent / "call.txt"
        call.write_text(text, encoding="utf-8")
        r = brief("input", str(self.folder), "--title", "Samtal", "--date", "2026-12-01", "--file", str(call))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_check_lists_a_line_no_input_supports(self):
        self.file_call()
        r = brief("check", str(self.folder))
        self.assertNotIn("no input in inputs/ supports", r.stdout)   # every line comes from the call
        self.assertEqual(r.returncode, 0, r.stdout)
        brief_md = self.folder / "brief.md"
        brief_md.write_text(SV_BRIEF.replace("- Surdeg bakad i gryningen.", "- Surdeg bakad i gryningen.\n- Sju filialer i Göteborg och egen leveransbil."), encoding="utf-8")
        r = brief("check", str(self.folder))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("1 line(s) of brief.md that no input in inputs/ supports", r.stdout)
        self.assertIn("Sju filialer i Göteborg", r.stdout)
        self.assertNotIn("Surdeg bakad i gryningen.\n", r.stdout.split("Inputs:")[1])
        self.assertIn("1 lines no input supports", r.stdout)

    def test_a_brief_with_no_input_filed_is_not_compared(self):
        (self.folder / "brief.md").write_text(SV_BRIEF + "\n", encoding="utf-8")
        self.assertNotIn("supports", brief("check", str(self.folder)).stdout.replace("0 lines no input supports", ""))


class Participants(unittest.TestCase):
    def call(self, *extra):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        heim(root, "heimai: 2\nname: X\nlanguage: sv\n")
        folder = root / ".heimai" / "brief"
        brief("new", str(folder))
        call = root / "call.txt"
        call.write_text("Bea: vi bakar surdeg.\n", encoding="utf-8")
        r = brief("input", str(folder), "--title", "Samtal", "--date", "2026-12-01", "--file", str(call), *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return folder, (folder / "inputs" / "2026-12-01-samtal.md").read_text(encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_comma_inside_parentheses_does_not_split_a_participant(self):
        _, doc = self.call("--participants", "Bea Bagare (ägare, Bageriet AB), Kalle Kund")
        self.assertIn('participants: ["Bea Bagare (ägare, Bageriet AB)", "Kalle Kund"]', doc)

    def test_no_participants_leaves_the_line_out(self):
        folder, doc = self.call()
        self.assertNotIn("participants:", doc)
        sources = (folder / "inputs" / "sources.md").read_text(encoding="utf-8")
        self.assertIn("| Samtal (samtal, 2026-12-01) |", sources)


class DeckFill(unittest.TestCase):
    def test_deck_fills_each_slide_from_its_sections_bold_line_with_the_topic_as_kicker(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Bageriet\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            (folder / "brief.md").write_text(SV_BRIEF, encoding="utf-8")
            r = brief("deck", str(folder))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            self.assertIn("## Slide 2: Vision\n**Dokument:** brief.md\n**Text:** Bageriet ska ha färskt bröd varje morgon.\n**Rörelser:** Ingenting", script)
            self.assertIn("**Text:** Bea Bagare (hon)", script)
            self.assertIn("**Text:** 2 öppna frågor", script)
            self.assertNotIn("what the slide says about", script)
            html = uncommented(folder / "overview.html")
            self.assertIn('<p class="kicker">Vision</p>\n  <h2>Bageriet ska ha färskt bröd varje morgon.</h2>', html)
            self.assertIn('<p class="kicker">Användare</p>', html)
            self.assertEqual(script_slides(folder), deck_slides(folder))
            self.assertEqual(script_slides(folder), 4)
            again = brief("deck", str(folder))   # a second run keeps the slides as they are
            self.assertEqual(again.returncode, 0)
            self.assertEqual(script, (folder / "overview-script.md").read_text(encoding="utf-8"))
            self.assertEqual(html.count('class="kicker"'), uncommented(folder / "overview.html").count('class="kicker"'))

    def test_a_text_someone_wrote_is_kept_and_a_section_without_a_bold_line_stays_open(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: en\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            (folder / "brief.md").write_text("# X\n\n## Vision\n**Fresh bread every morning.**\n\n## Concept\nA shop.\n", encoding="utf-8")
            brief("deck", str(folder))
            s = folder / "overview-script.md"
            s.write_text(s.read_text(encoding="utf-8").replace("**Text:** Fresh bread every morning.", "**Text:** Bread at six."), encoding="utf-8")
            r = brief("deck", str(folder))
            self.assertIn("text stays open: Concept", r.stdout)
            script = s.read_text(encoding="utf-8")
            self.assertIn("**Text:** Bread at six.", script)
            self.assertIn("**Moves:** nothing", script)
            self.assertIn("[needed: what the slide says about Concept", script)


class TextDrift(unittest.TestCase):
    def test_a_changed_opening_line_that_did_not_reach_the_slide_is_told_by_deck_and_fails_check(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: en\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            b = folder / "brief.md"
            b.write_text("# X\n\n## Vision\n**Fresh bread every morning.**\n", encoding="utf-8")
            brief("deck", str(folder))
            sc = folder / "overview-script.md"
            sc.write_text(re.sub(r"\[needed: what (?:the project is about, in one sentence|moves on the title slide, or \"nothing\")\]", "A bakery.", sc.read_text(encoding="utf-8")), encoding="utf-8")
            brief("deck", str(folder))
            self.assertNotIn("not the brief's opening line", brief("deck", str(folder)).stdout)
            b.write_text("# X\n\n## Vision\n**Bread from six.**\n", encoding="utf-8")
            r = brief("deck", str(folder))
            self.assertIn("kept, but not the brief's opening line: Vision", r.stdout)
            self.assertIn("Fresh bread every morning.", (folder / "overview-script.md").read_text(encoding="utf-8"))
            c = brief("check", str(folder))
            self.assertEqual(c.returncode, 1, c.stdout)
            self.assertIn("say something else than the section's bold opening line", c.stdout)
            self.assertIn("Vision: the slide says 'Fresh bread every morning.', the brief 'Bread from six.'", c.stdout)
            s = folder / "overview-script.md"
            s.write_text(s.read_text(encoding="utf-8").replace("Fresh bread every morning.", "Bread from six."), encoding="utf-8")
            brief("deck", str(folder))
            self.assertNotIn("something else than", brief("check", str(folder)).stdout)


class Lang(unittest.TestCase):
    def test_every_markdown_file_the_tool_writes_has_lang_and_swedish_labels(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Bageriet\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "01,10", "--brand")
            self.assertEqual(r.returncode, 0, r.stderr)
            call = root / "call.txt"
            call.write_text("Bea: vi bakar.\n", encoding="utf-8")
            brief("input", str(folder), "--title", "Samtal", "--file", str(call), "--date", "2026-12-01")
            mds = list(folder.rglob("*.md")) + list((root / ".heimai" / "03-brand").rglob("*.md"))
            self.assertGreaterEqual(len(mds), 7)
            for p in mds:
                self.assertTrue(p.read_text(encoding="utf-8").startswith("---\nlang: sv\n"), p.name)
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            self.assertIn("# Manus för Bageriet", script)
            self.assertIn("Manuset för `overview.html`", script)
            self.assertNotIn("The script for", script)
            sources = (folder / "inputs" / "sources.md").read_text(encoding="utf-8")
            self.assertIn("# Material och källor", sources)
            self.assertIn("| Vad | Kopia här | Originalet |", sources)
            self.assertIn("Allt briefen bygger på", sources)
            self.assertNotIn("Everything the brief builds on", sources)
            self.assertIn('<p class="kicker">Brief</p>', (folder / "overview.html").read_text(encoding="utf-8"))

    def test_an_english_brief_keeps_english_labels_with_lang_en(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Bakery\nlanguage: en\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            self.assertTrue(script.startswith("---\nlang: en\n---\n"))
            self.assertIn("# Script for Bakery", script)
            sources = (folder / "inputs" / "sources.md").read_text(encoding="utf-8")
            self.assertTrue(sources.startswith("---\nlang: en\n---\n"))
            self.assertIn("| What | Copy here | The original |", sources)

    def test_deck_adds_lang_to_a_script_without_it(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nlanguage: sv\n")
            folder = root / ".heimai" / "brief"
            brief("new", str(folder))
            s = folder / "overview-script.md"
            s.write_text(s.read_text(encoding="utf-8").split("---\n", 2)[2].lstrip("\n"), encoding="utf-8")
            self.assertEqual(brief("deck", str(folder)).returncode, 0)
            self.assertTrue(s.read_text(encoding="utf-8").startswith("---\nlang: sv\n---\n"))


class QuickPitch(unittest.TestCase):
    def test_quick_writes_the_pitch_and_its_term_sheet_and_passes_with_no_brief(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Bageriet\n")
            folder = root / ".heimai" / "pitch"
            r = brief("new", str(folder), "--quick", "--project", "Harbour Steps", "--contact", "Alva")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(sorted(p.name for p in folder.iterdir() if not p.name.startswith(".")), ["pitch.md", "term-sheet.md"])
            text = (folder / "pitch.md").read_text(encoding="utf-8")
            self.assertIn("# Harbour Steps", text)
            self.assertIn("Pitch for Alva", text)
            self.assertNotIn("{{", text)
            c = brief("check", str(folder))
            self.assertIn("Shape: the pitch template's", c.stdout)
            self.assertNotIn("brief.md is missing", c.stdout)
            self.assertEqual(brief("new", str(folder), "--quick").stdout.count("skipped"), 2)

    def test_a_projects_pitch_is_the_same_folder_and_swedish_headings_come_from_the_table(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: Bageriet\nlanguage: sv\n")
            folder = root / "projects" / "a" / "pitch"
            self.assertEqual(brief("new", str(folder), "--quick", "--contact", "Alva").returncode, 0)
            text = (folder / "pitch.md").read_text(encoding="utf-8")
            self.assertIn("## Vad vi föreslår", text)
            self.assertIn("Pitch för Alva", text)
            self.assertIn("# Villkorsblad", (folder / "term-sheet.md").read_text(encoding="utf-8").split("---\n", 2)[2].lstrip().split("\n")[0].replace("# ", "# "))

    def test_the_shape_reports_a_missing_pitch_and_a_stray_file_but_never_the_foundation(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "pitch"
            folder.mkdir()
            (folder / "term-sheet.md").write_text("# T\n", encoding="utf-8")
            (folder / "notes.txt").write_text("x", encoding="utf-8")
            c = brief("check", str(folder))
            self.assertNotIn("Shape: the pitch template's", c.stdout)  # no pitch.md yet: not a pitch folder, checked as a brief
            (folder / "pitch.md").write_text("# P\n\n## A\nText\n", encoding="utf-8")
            c = brief("check", str(folder))
            self.assertIn("notes.txt is not in the pitch template", c.stdout)
            self.assertNotIn("view.yaml is missing", c.stdout)
            self.assertNotIn("brief.md", c.stdout)

    def test_quick_refuses_the_brief_options(self):
        with tempfile.TemporaryDirectory() as d:
            r = brief("new", str(Path(d) / "pitch"), "--quick", "--docs", "01")
            self.assertEqual(r.returncode, 2)

    def test_an_old_numbered_pitch_is_still_a_pitch_and_never_gets_a_second_copy(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "00-pitch"
            folder.mkdir()
            (folder / "01-pitch.md").write_text("# P\n\n## A\nText\n", encoding="utf-8")
            (folder / "10-term-sheet.md").write_text("# T\n", encoding="utf-8")
            c = brief("check", str(folder))
            self.assertIn("Shape: the pitch template's", c.stdout)
            r = brief("new", str(folder), "--quick")
            self.assertEqual(r.stdout.count("skipped"), 2, r.stdout)
            self.assertFalse((folder / "pitch.md").exists())


# ---------- no numbers in names (open-glass story 8.8 AC6) ----------

def old_brief(root, docs="01,10"):
    """A brief folder as a Heim not yet moved has it: 01-brief/ with 01-brief.md and 10-solution.md, and a script and
    deck naming them so."""
    new = root / ".heimai" / "brief"
    r = brief("new", str(new), "--docs", docs)
    assert r.returncode == 0, r.stderr
    folder = root / ".heimai" / "01-brief"
    new.rename(folder)
    for code, name in (("01", "brief.md"), ("10", "solution.md"), ("20", "marketing.md")):
        if (folder / name).exists():
            (folder / name).rename(folder / f"{code}-{name}")
    for f in ("overview-script.md", "overview.html"):
        p = folder / f
        p.write_text(re.sub(r"\b(brief|solution|marketing)\.md", lambda m: {"brief": "01-", "solution": "10-", "marketing": "20-"}[m.group(1)] + m.group(0),
                            p.read_text(encoding="utf-8")), encoding="utf-8")
    return folder


class OldNames(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()
        heim(self.root, "heimai: 2\nname: X\nlanguage: en\n")
        self.folder = old_brief(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_reads_the_numbered_names_as_the_template(self):
        c = brief("check", str(self.folder))
        self.assertIn("Shape: the brief template's", c.stdout)
        self.assertNotIn("is missing", c.stdout)
        self.assertIn("01-brief.md: open", c.stdout)
        self.assertNotIn("topics but the script", c.stdout)
        self.assertIn("both have 12 slides", c.stdout)

    def test_new_never_writes_a_second_brief_beside_the_numbered_one_and_writes_a_new_document_unnumbered(self):
        r = brief("new", str(self.folder), "--docs", "01,10,20")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.count("skipped") >= 2, True, r.stdout)
        self.assertFalse((self.folder / "brief.md").exists())
        self.assertFalse((self.folder / "solution.md").exists())
        self.assertTrue((self.folder / "marketing.md").is_file())
        self.assertFalse((self.folder / "20-marketing.md").exists())
        self.assertIn('data-doc="marketing.md"', uncommented(self.folder / "overview.html"))

    def test_decide_finds_the_numbered_brief_by_its_new_name(self):
        (self.folder / "01-brief.md").write_text("# Brief\n\n## Vision\nA bakery in town.\n", encoding="utf-8")
        r = brief("decide", str(self.folder), "--doc", "brief.md", "--quote", "A bakery in town.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("path: .heimai/01-brief/01-brief.md", (self.root / ".heimai" / "decide.yaml").read_text(encoding="utf-8"))

    def test_deck_lays_out_the_numbered_briefs_slides(self):
        (self.folder / "01-brief.md").write_text("# X\n\n## Vision\n**Fresh bread every morning.**\n\n## Concept\n**A shop.**\n", encoding="utf-8")
        r = brief("deck", str(self.folder))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        script = (self.folder / "overview-script.md").read_text(encoding="utf-8")
        self.assertIn("## Slide 2: Vision\n**Document:** 01-brief.md\n**Text:** Fresh bread every morning.", script)
        html = uncommented(self.folder / "overview.html")
        self.assertIn('<p class="kicker">Vision</p>\n  <h2>Fresh bread every morning.</h2>', html)
        self.assertEqual(script_slides(self.folder), deck_slides(self.folder))
        self.assertNotIn("something else than", brief("check", str(self.folder)).stdout)


class NewNames(unittest.TestCase):
    def test_new_writes_every_suite_document_unnumbered_and_the_script_in_their_order(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\n")
            folder = root / ".heimai" / "brief"
            r = brief("new", str(folder), "--docs", "22,01,20,10,21,11", "--extra", "Voices", "--level", "why")
            self.assertEqual(r.returncode, 0, r.stderr)
            mds = sorted(p.name for p in folder.glob("*.md"))
            self.assertEqual(mds, ["brief.md", "design-system.md", "keyword-analysis.md", "marketing.md", "overview-script.md",
                                   "solution.md", "term-sheet.md", "voices.md"])
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            docs = [m for m in re.findall(r"^\*\*Document:\*\* (\S+)$", script, re.M)]
            order = list(dict.fromkeys(docs))
            self.assertEqual(order, ["brief.md", "voices.md", "solution.md", "design-system.md", "marketing.md",
                                     "keyword-analysis.md", "term-sheet.md"])
            self.assertNotIn("glass", r.stdout)
            self.assertEqual((root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8"), "heimai: 2\nname: X\n")
            c = brief("check", str(folder))
            self.assertIn("Shape: the brief template's", c.stdout)


GLASS_PLAN = """heimai: 2
name: X   # the Heim's name
glass:
  documentation: { label: { sv: Dokumentation, en: Documentation }, form: heading, order: 1 }   # the heading
  documentation/brief: { apps: [brief] }
  documentation/brief/term-sheet.md: { order: 99 }
  made.log:
    form: hidden

# after the glass
structure:
  _: x
"""


class GlassOrder(unittest.TestCase):
    def plan(self, root):
        import yaml
        text = (root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8")
        return text, yaml.safe_load(text)

    def test_new_writes_each_documents_order_in_glass_keeping_comments_and_the_persons_order(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, GLASS_PLAN)
            folder = root / ".heimai" / "documentation" / "brief"
            r = brief("new", str(folder), "--docs", "01,10,22", "--extra", "Voices", "--level", "how")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((folder / "brief.md").is_file())
            text, cfg = self.plan(root)
            g = cfg["glass"]
            self.assertEqual(g["documentation/brief/brief.md"], {"order": 1})
            self.assertEqual(g["documentation/brief/solution.md"], {"order": 10})
            self.assertEqual(g["documentation/brief/term-sheet.md"], {"order": 99}, "the person's order is kept")
            self.assertEqual(g["documentation/brief/voices.md"], {"order": 23})
            self.assertEqual(g["made.log"], {"form": "hidden"})
            self.assertEqual(cfg["structure"], {"_": "x"})
            for comment in ("# the Heim's name", "# the heading", "# after the glass"):
                self.assertIn(comment, text)
            self.assertIn("glass: documentation/brief/brief.md: order 1", r.stdout)
            again = brief("new", str(folder), "--docs", "01,10")
            self.assertEqual(text, self.plan(root)[0], again.stdout)
            script = (folder / "overview-script.md").read_text(encoding="utf-8")
            order = list(dict.fromkeys(re.findall(r"^\*\*Document:\*\* (\S+)$", script, re.M)))
            self.assertEqual(order, ["brief.md", "solution.md", "voices.md", "term-sheet.md"])

    def test_an_empty_glass_gets_its_first_entries_and_a_quick_pitch_its_order(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            heim(root, "heimai: 2\nname: X\nglass: {}   # the new glass\nlanguage: en\n")
            r = brief("new", str(root / ".heimai" / "pitch"), "--quick")
            self.assertEqual(r.returncode, 0, r.stderr)
            text, cfg = self.plan(root)
            self.assertEqual(cfg["glass"], {"pitch/pitch.md": {"order": 1}, "pitch/term-sheet.md": {"order": 10}})
            self.assertEqual(cfg["language"], "en")
            self.assertIn("# the new glass", text)

    def test_an_entry_without_an_order_gets_one_inline_or_as_a_line(self):
        sys.path.insert(0, str(HERE))
        import shape
        import yaml
        text = ("glass:\n  a/brief.md: { apps: [brief] }  # kept\n  b/brief.md:\n    label: B\n    apps: [x]\n"
                "  c/brief.md:\n    order: 5\nother: 1\n")
        for key, want in (("a/brief.md", {"apps": ["brief"], "order": 1}), ("b/brief.md", {"label": "B", "apps": ["x"], "order": 1}),
                          ("c/brief.md", {"order": 5}), ("d/brief.md", {"order": 1})):
            new, done = shape._set_order(text, key, 1)
            cfg = yaml.safe_load(new)
            self.assertEqual(cfg["glass"][key], want, new)
            self.assertEqual(cfg["other"], 1)
            self.assertEqual(done, "kept" if key == "c/brief.md" else "added")
        self.assertIn("# kept", shape._set_order(text, "a/brief.md", 1)[0])


if __name__ == "__main__":
    unittest.main()
