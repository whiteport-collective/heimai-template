"""Tests for rule-check's pure checks. Run: python -m unittest discover -s <this folder>"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402


class Decks(unittest.TestCase):
    """A presentation is an HTML deck with its script beside it, never a PowerPoint unless asked for (story 5.19 AC4b)."""

    def test_a_powerpoint_in_a_project_folder_is_a_finding(self):
        for bad in ("projects/a/presentation.pptx", "pitch/Pitch.PPTX", "deck.ppt"):
            self.assertTrue(check.pptx_made(bad), bad)
        # A client's own deck kept as material, and a template, are not.
        for ok in ("brief/inputs/client-deck.pptx", "projects/a/material/old.pptx", "agents/heim/templates/x.pptx", "projects/a/notes.md"):
            self.assertFalse(check.pptx_made(ok), ok)

    def test_a_deck_needs_its_script_beside_it(self):
        has = lambda *files: set(files).__contains__
        self.assertTrue(check.script_beside("p/06-price/presentation.html", has("p/06-price/presentation-script.md")))
        self.assertTrue(check.script_beside("brief/overview.html", has("brief/overview-script.md")))
        self.assertTrue(check.script_beside("pitch/pitch.html", has("pitch/pitch.md")))
        self.assertTrue(check.script_beside("00-pitch/pitch.html", has("00-pitch/01-pitch.md")), "a Heim not yet moved")
        self.assertTrue(check.script_beside("presentation.html", has("presentation-script.md")))
        self.assertFalse(check.script_beside("p/06-price/presentation.html", has("p/presentation-script.md", "p/06-price/01-price.md")))
        self.assertFalse(check.script_beside("p/research/deck.html", has("p/research/pitch.md")))

    def test_only_a_page_with_slides_is_a_deck(self):
        self.assertTrue(check.SLIDE.search('<section class="slide" data-title="A">'))
        self.assertTrue(check.SLIDE.search("<section id=\"s1\" class=\"slide slide--split\">"))
        self.assertFalse(check.SLIDE.search('<section class="slides-intro">'))
        self.assertFalse(check.SLIDE.search('<div class="slide">'))


class WorkersForAll(unittest.TestCase):
    """HEI-48: Start Page (`used_by: [all]`) was never synced into a Heim."""

    def test_every_worker_for_all_is_taken_by_the_sync(self):
        self.assertEqual(check.workers_for_all_missing(), [])


class RunsInAnyHeim(unittest.TestCase):
    """HEI-219 gap 13: rule-check crashed on its first line of the diff scan in heim-test."""

    def test_it_runs_in_a_small_heim_with_no_findings(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            def g(*a):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, capture_output=True, text=True, check=True)
            g("init", "-q", "-b", "main")
            (Path(d) / "heimai.yaml").write_text("name: x\n", encoding="utf-8")
            g("add", "."); g("commit", "-q", "-m", "one")
            g("update-ref", "refs/remotes/origin/main", "HEAD")
            g("checkout", "-q", "-b", "work")
            (Path(d) / "notes.txt").write_text("hello\n", encoding="utf-8")
            g("add", "."); g("commit", "-q", "-m", "two")
            r = subprocess.run([sys.executable, str(Path(check.__file__).resolve())], cwd=d, capture_output=True, text=True, encoding="utf-8")
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("rule-check: 0 finding(s)", r.stdout)
            self.assertEqual(r.returncode, 0)


class ByHand(unittest.TestCase):
    def test_a_structure_with_no_ledger_line_is_found(self):
        added = ["x/.heimai/tasks/products/a.md", "x/.heimai/tasks/products/field.md", "p/feature.yaml", "p/brief/view.yaml",
                 "s/.heimai/heimai.yaml", "tools/thing/view.yaml", "notes.md"]
        found = check.by_hand(added, ["x/.heimai/tasks/products/a.md", "p"])
        self.assertEqual(sorted(found), ["s (sub-Heim)", "x/.heimai/tasks/products/field.md (field)"])

    def test_a_folder_line_covers_what_is_inside_it_but_the_root_line_covers_nothing(self):
        self.assertEqual(check.made("2026-12-10 brief.py new brief sub/.heimai/brief\r\n2026-12-10 field.py field f.md\n"),
                         ["sub/.heimai/brief", "f.md"], "a script with a space in its name, and CRLF")
        self.assertEqual(check.by_hand(["p/feature.yaml"], ["p"]), [])
        self.assertEqual(check.by_hand(["p/feature.yaml"], ["."]), ["p (project)"])

    def test_a_policy_folder_is_a_structure_and_governance_init_stamps_it(self):
        added = [".heimai/governance-compliance/policies.md", ".heimai/governance-compliance/acme/framework.md"]
        self.assertEqual(check.by_hand(added, []), [".heimai/governance-compliance (policy)"])
        self.assertEqual(check.by_hand(added, [".heimai/governance-compliance"]), [])

    def test_templates_and_the_tools_are_not_structures(self):
        self.assertEqual(check.by_hand(["a/templates/thread/view.yaml", "tools/x/feature.yaml"], []), [])

    def test_the_end_to_end_run_finds_a_hand_made_thread_and_not_a_scripted_one(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            def g(*a):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, capture_output=True, text=True, check=True)
            g("init", "-q", "-b", "main")
            (Path(d) / ".heimai").mkdir()
            (Path(d) / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: x\n", encoding="utf-8")
            g("add", "."); g("commit", "-q", "-m", "one")
            g("update-ref", "refs/remotes/origin/main", "HEAD")
            g("checkout", "-q", "-b", "work")
            t = Path(d) / ".heimai" / "tasks" / "f"
            t.mkdir(parents=True)
            (t / "field.md").write_text("---\nlang: en\n---\n# f\n", encoding="utf-8")
            (t / "mine.md").write_text("---\nlang: en\n---\n# mine\n", encoding="utf-8")
            (Path(d) / ".heimai" / "made.log").write_text("2026-12-09 field.py field .heimai/tasks/f/field.md\n", encoding="utf-8")
            g("add", "."); g("commit", "-q", "-m", "two")
            r = subprocess.run([sys.executable, str(Path(check.__file__).resolve())], cwd=d, capture_output=True, text=True, encoding="utf-8")
            self.assertIn("by-hand: .heimai/tasks/f/mine.md (thread)", r.stdout)
            self.assertNotIn("by-hand: .heimai/tasks/f/field.md", r.stdout)


class Structure(unittest.TestCase):
    """The person's structure guides where a document goes, and the start page does not go stale (story 5.20)."""

    PLAN = ("heimai: 2\nbrief: heimdocs/brief/\nprojects: heimdocs/projects/   # one per project\nstructure:\n"
            "  _: General rule.\n  brief: The brief.\n  projects: One folder per project.\n  .heimai/tasks/: Threads.\n"
            "  progress: Where it stands.\nname: x\n")

    def test_a_plan_gives_its_folder_keys_and_its_structure_lines(self):
        keys, lines = check.plan_values(self.PLAN)
        self.assertEqual(keys["brief"], "heimdocs/brief/")
        self.assertEqual(keys["projects"], "heimdocs/projects/")
        self.assertEqual(sorted(lines), [".heimai/tasks/", "_", "brief", "progress", "projects"])
        self.assertEqual(keys["name"], "x")

    def test_a_file_in_no_named_folder_is_unplaced_and_a_key_without_a_path_means_dot_heimai(self):
        keys, lines = check.plan_values(self.PLAN)
        files = ["heimdocs/brief/a.md", "heimdocs/projects/p/b.md", ".heimai/progress/vibe.md", ".heimai/tasks/f/x.md",
                 "heimdocs/loose/c.md", "stray/d.html", "heimdocs/projects/p/skills/s/SKILL.md", "notes.md", "heimdocs/loose/img.png"]
        self.assertEqual(check.unplaced_files(files, keys, lines), ["heimdocs/loose/c.md", "stray/d.html"])

    def test_a_file_a_floor_plan_key_names_is_placed(self):
        keys, lines = check.plan_values(self.PLAN + "decisions: .heimai/00-decisions.md\n")
        self.assertEqual(check.unplaced_files([".heimai/00-decisions.md", ".heimai/other.md"], keys, lines), [".heimai/other.md"])

    def test_a_heim_with_no_structure_is_not_checked(self):
        keys, _ = check.plan_values("heimai: 2\nbrief: b/\n")
        self.assertEqual(check.unplaced_files(["anywhere/a.md"], keys, {}), [])

    def test_a_done_point_is_found_by_its_bold_title_and_a_todo_line_that_names_it_is_stale(self):
        thread = ("| Point | When | Who | Status |\n|---|---|---|---|\n"
                  "| **Script 5: the concept page, the cut of the instructions** (PRD 5.21) | 12-09 | Idun | done |\n"
                  "| **Script 6: something still open and long enough** | 12-09 | Idun | open |\n"
                  "| **Short** | x | y | done |\n")
        closed = check.closed_points(thread)
        self.assertEqual(len(closed), 1)
        vibe = ("## Just done\n\n- Script 5: the concept page, the cut of the instructions\n\n## Next\n\n"
                "- Script 5: the concept page, the cut of the instructions · Idun\n- Script 6: something still open and long enough\n")
        found = check.todo_closed(vibe, closed)
        self.assertEqual(len(found), 1)
        self.assertIn("Script 5", found[0])

    def test_the_end_to_end_run_finds_an_unplaced_file_and_an_overview_older_than_the_vibe(self):
        import os
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            def g(*a, when=None):
                env = {**os.environ, **({"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when} if when else {})}
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, capture_output=True, text=True, check=True, env=env)
            root = Path(d)
            g("init", "-q", "-b", "main")
            (root / ".heimai" / "progress").mkdir(parents=True)
            (root / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: x\nstructure:\n  progress: Where it stands.\n", encoding="utf-8")
            (root / ".heimai" / "progress" / "view.yaml").write_text("presentation: presentation.html\n", encoding="utf-8")
            (root / ".heimai" / "progress" / "presentation.html").write_text("<html></html>", encoding="utf-8")
            g("add", "."); g("commit", "-q", "-m", "one", when="2026-12-01T10:00:00")
            g("update-ref", "refs/remotes/origin/main", "HEAD")
            g("checkout", "-q", "-b", "work")
            (root / ".heimai" / "progress" / "vibe.md").write_text("---\nlang: en\n---\n# Vibe\n", encoding="utf-8")
            (root / "loose").mkdir()
            (root / "loose" / "a.md").write_text("---\nlang: en\n---\n# a\n", encoding="utf-8")
            g("add", "."); g("commit", "-q", "-m", "two", when="2026-12-05T10:00:00")
            r = subprocess.run([sys.executable, str(Path(check.__file__).resolve())], cwd=d, capture_output=True, text=True, encoding="utf-8")
            self.assertIn("unplaced: loose/a.md", r.stdout)
            self.assertIn("overview-stale: .heimai/progress/presentation.html", r.stdout)
            self.assertNotIn("unplaced: .heimai/progress/vibe.md", r.stdout)


class MeetingUnplanned(unittest.TestCase):
    def test_report_without_plan_is_found(self):
        from check import meeting_unplanned
        report = "---\ntitle: M\nrecording: 2026-12-11_10-00\n---\n\n## Summary\n\nx\n\n## Actions\n\n| Who | What | By when |\n"
        self.assertTrue(meeting_unplanned(report))
        self.assertFalse(meeting_unplanned(report + "\n## The plan updated\n\n- Ravens › point: closed\n"))
        self.assertFalse(meeting_unplanned("---\ntitle: notes\n---\n\n## Actions\n"))


class ResponseUnlinked(unittest.TestCase):
    def test_response_without_reply_to_or_channel_is_found(self):
        from check import response_unlinked
        p = "marketing/posts/2026/12/2026-12-15-linkedin-re-anna-berg.md"
        ok = '---\nkind: response\nchannel: "linkedin-alex-berg"\nreply_to: "https://www.linkedin.com/feed/update/1"\n---\nWell said.\n'
        self.assertFalse(response_unlinked(p, ok))
        self.assertTrue(response_unlinked(p, ok.replace('reply_to: "https://www.linkedin.com/feed/update/1"', 'reply_to: ""')))
        self.assertTrue(response_unlinked(p, ok.replace('channel: "linkedin-alex-berg"\n', "")))
        # A post of our own, or a file elsewhere, is not checked.
        self.assertFalse(response_unlinked(p, "---\nchannel: x\n---\n"))
        self.assertFalse(response_unlinked("notes/post.md", '---\nkind: response\n---\n'))
        self.assertFalse(response_unlinked("marketing/posts/2026-12-15-linkedin-re-anna-berg/post.md", '---\nkind: response\n---\n'))


class PostFormat(unittest.TestCase):
    """The post format (where-things-lie, The format; Mårten, 2026-12-21, #137, HEI-374)."""

    def test_good_paths(self):
        for ok in ("p/marketing/posts/2026/12/2026-12-20-linkedin-hillcrest.md", "marketing/posts/2026/12/2026-12-20-linkedin-hillcrest.csv",
                   "marketing/posts/2026/12/2026-12-20-linkedin-hillcrest/receipts/done.png", "marketing/posts/2026/12/2026-12-20-linkedin-hillcrest/c-1.md",
                   "marketing/actions/2026/12/002-01-slug.md", "marketing/campaigns/2026/002-hillcrest.md", "marketing/campaigns/closed/2026/001-x.md",
                   "marketing/campaigns/ideas/idea.md", "marketing/channels/linkedin/a.md", "notes/posts/x.md"):
            self.assertEqual(check.post_misplaced(ok), "", ok)

    def test_the_old_forms_are_found(self):
        for bad in ("marketing/posts/2026-12-20-linkedin-x/post.md", "marketing/posts/2026-12-20-linkedin-x/numbers.csv",
                    "marketing/posts/2026/12/post.md", "marketing/posts/2026/11/2026-12-20-linkedin-x.md", "marketing/posts/2026/12/2026-12-20-linkedin-x.txt",
                    "marketing/actions/002-01-slug.md", "marketing/actions/2026/002-01-slug.md", "marketing/campaigns/002-hillcrest.md"):
            self.assertNotEqual(check.post_misplaced(bad), "", bad)

    def test_the_csv_has_its_header_and_its_record(self):
        p = "marketing/posts/2026/12/2026-12-20-linkedin-x.csv"
        head = check.POST_CSV_HEADER + "\n"
        self.assertEqual(check.post_csv_bad(p, head, lambda f: f.endswith(".md")), "")
        self.assertEqual(check.post_csv_bad(p, "﻿" + head + '2026-12-20T10:00,,views,,,,,12,,,\n', lambda f: True), "")
        self.assertIn("header", check.post_csv_bad(p, "read_at,views,likes\n", lambda f: True))
        self.assertIn("header", check.post_csv_bad(p, "", lambda f: True))
        self.assertIn("record", check.post_csv_bad(p, head, lambda f: False))
        self.assertEqual(check.post_csv_bad("notes/x.csv", "a,b\n", lambda f: False), "")


class TourWordy(unittest.TestCase):
    def test_a_step_says_one_sentence_and_one_comment(self):
        from check import tour_wordy
        ok = "# Demo\nViska · 2026-12-15 · open\n\n## The menu\nGo: #/h/d/x.md\nShow: ui \"Ideas\"\n\nIdeas first, closed last.\nThink about: do you find it at once?\n\n> marten, 2026-12-15: fine\n"
        self.assertEqual(tour_wordy("tours/2026-12-15-demo.md", ok), [])
        two = ok.replace("Ideas first, closed last.", "Ideas first, closed last. Each has a symbol.")
        self.assertEqual(tour_wordy("tours/2026-12-15-demo.md", two), ["The menu"])
        three = ok.replace("Think about:", "A note.\nThink about:")
        self.assertEqual(tour_wordy("tours/2026-12-15-demo.md", three), ["The menu"])
        # Only tour files are checked.
        self.assertEqual(tour_wordy("notes/x.md", two), [])


class SessionLines(unittest.TestCase):
    """Story 5.23 AC2 and AC5: the session lines keep the naming of the session and the sync line."""

    def test_the_lines_as_written_hold_both_rules(self):
        lines = (Path(__file__).resolve().parents[2] / "templates/handover/session-lines.md").read_text(encoding="utf-8")
        self.assertEqual(check.session_rules_missing(lines), [])

    def test_a_line_without_them_is_found(self):
        self.assertEqual(len(check.session_rules_missing("nothing")), 15)


class OfferUnasked(unittest.TestCase):
    no = staticmethod(lambda folder: False)

    def test_own_worker_without_offer(self):
        self.assertTrue(check.offer_unasked(".heimai/agents/local/workers/bank-reader/worker.md", "---\nworker: bank-reader\n---\n", self.no))

    def test_own_skill_with_offer(self):
        self.assertFalse(check.offer_unasked("agents/local/skills/kvitto/SKILL.md", "---\nname: kvitto\noffer: own  # the person's bank\n---\n", self.no))

    def test_heim_source_and_synced_and_delivery(self):
        self.assertFalse(check.offer_unasked(".heimai/agents/heim/tools/thread/tool.md", "---\ntool: thread\n---\n", self.no))
        self.assertFalse(check.offer_unasked(".heimai/agents/harbourline/tools/x/tool.md", "---\ntool: x\n---\n", lambda folder: True))
        self.assertFalse(check.offer_unasked("heimdocs/04-projects/agents-quarters/delivery/agents/ravens/skills/y/SKILL.md", "---\nname: y\n---\n", self.no))

    def test_other_files_ignored(self):
        self.assertFalse(check.offer_unasked("agents/local/workers/bank-reader/prompt.md", "", self.no))

class WorkerMisplaced(unittest.TestCase):
    no = staticmethod(lambda folder: False)

    def test_a_worker_in_a_synced_copy(self):
        self.assertTrue(check.worker_misplaced(".heimai/agents/heim/workers/bank-reader/worker.md", self.no))
        self.assertTrue(check.worker_misplaced("agents/harbourline/workers/x/worker.md", lambda folder: True))

    def test_the_heims_own_source_delivery_and_customizations(self):
        self.assertFalse(check.worker_misplaced(".heimai/agents/local/workers/bank-reader/worker.md", self.no))
        self.assertFalse(check.worker_misplaced("heimdocs/04-projects/agents-quarters/delivery/agents/heim/workers/x/worker.md", self.no))
        self.assertFalse(check.worker_misplaced("agents/heim/customizations/workers/x/worker.md", self.no))
        self.assertFalse(check.worker_misplaced(".heimai/agents/heim/workers/x/prompt.md", self.no))


class VersionUnbumped(unittest.TestCase):
    no = staticmethod(lambda folder: False)

    def test_objects_of_changed_paths(self):
        got = check.changed_objects([
            "heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/thread/thread.py",
            "heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/thread/tool.md",
            "agents/local/skills/kvitto/references/bank.md",
            "heimdocs/04-projects/agents-quarters/delivery/agents/heim/guardrails/memory.md",
            "agents/heim/customizations/skills/brief/additions.md",
            "README.md"], self.no, lambda path: True)
        self.assertEqual(got, {
            "heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/thread": "heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/thread/tool.md",
            "agents/local/skills/kvitto": "agents/local/skills/kvitto/SKILL.md",
            "heimdocs/04-projects/agents-quarters/delivery/agents/heim/guardrails/memory.md": "heimdocs/04-projects/agents-quarters/delivery/agents/heim/guardrails/memory.md"})

    def test_older_skill_file_is_its_own_object(self):
        got = check.changed_objects(["agents/whiteport/skills/operations/deploy-whiteport.md"], self.no, lambda path: False)
        self.assertEqual(got, {"agents/whiteport/skills/operations/deploy-whiteport.md": "agents/whiteport/skills/operations/deploy-whiteport.md"})

    def test_synced_copy_left_out(self):
        self.assertEqual(check.changed_objects([".heimai/agents/heim/skills/brief/SKILL.md"], lambda folder: True), {})

    def test_bumped(self):
        self.assertTrue(check.version_bumped("@@ -7 +7 @@\n-version: 0.1.0\n+version: 0.2.0\n"))
        self.assertFalse(check.version_bumped("@@ -9 +9 @@\n-old line\n+new line\n"))

class KitUnused(unittest.TestCase):
    """Decision 64: an app on the runtime draws with the kit's parts."""

    RUNTIME = "---\napp: brief\napi: 1\nentry: index.html\n---\n\n# The brief app\n"

    def test_an_app_on_the_runtime_without_the_kit_is_a_finding(self):
        self.assertTrue(check.kit_unused(self.RUNTIME, {"index.html": "<div class='card'>mine</div>"}))

    def test_an_app_that_imports_the_kit_is_none(self):
        self.assertFalse(check.kit_unused(self.RUNTIME, {"app.js": 'import { Card } from "../_runtime/heim-parts.js"'}))

    def test_an_app_with_a_server_of_its_own_is_none(self):
        self.assertFalse(check.kit_unused("---\napp: viska-studio\nurl: http://127.0.0.1:8790/\n---\n", {"static/app.js": "x"}))

    def test_the_runtime_is_no_object_to_version(self):
        self.assertEqual(check.changed_objects(["agents/heim/apps/_runtime/heim-parts.js"], synced=lambda f: False), {})

    def test_the_runtime_itself_and_the_app_folder_pattern(self):
        self.assertIsNone(check.APP_FOLDER.match("agents/heim/apps/_runtime/heim-parts.js"))
        self.assertEqual(check.APP_FOLDER.match(".heimai/agents/local/apps/books/app.js").group("app"), ".heimai/agents/local/apps/books")


class HeimAppTest(unittest.TestCase):
    """open-glass story 8.2 AC9: a folder's heimapp.yaml names its app, a contact outside git, and heimai.yaml caches it."""

    OK = "app: presentation\nsource: github:whiteport-collective/HeimAI/agents/heim/apps/presentation@v1\n"
    WEB = "app: deck\nsource: https://apps.example.com/deck\n"

    def test_a_good_file(self):
        self.assertEqual(check.heimapp_problems("a/heimapp.yaml", self.OK, ["presentation", "brief"]), [])
        self.assertEqual(check.heimapp_problems("a/heimapp.yaml", self.OK, None), [])

    def test_no_app(self):
        self.assertTrue(check.heimapp_problems("a/heimapp.yaml", "title: x\n", None)[0].startswith("heimapp-bad"))

    def test_a_contact_outside_git(self):
        self.assertIn("contact", check.heimapp_problems("a/heimapp.yaml", self.WEB, None)[0])
        self.assertEqual(check.heimapp_problems("a/heimapp.yaml", self.WEB + "contact: a@b.se\n", None), [])

    def test_the_cache_disagrees(self):
        self.assertTrue(check.heimapp_problems("a/heimapp.yaml", self.OK, ["brief"])[0].startswith("heimapp-cache"))


if __name__ == "__main__":
    unittest.main()



class PackagesMissing(unittest.TestCase):
    """warm-welcome story 1.7: a tool naming a program in `needs:` carries `packages:`, so the installer can install it."""

    def test_every_tool_naming_a_program_has_packages(self):
        self.assertEqual(check.packages_missing(), [])

    def test_the_programs_it_looks_for(self):
        for needs in ("ffmpeg and ffprobe", "ExifTool", "Adobe DNG Converter", "faster-whisper"):
            self.assertTrue(check.PROGRAMS.search(needs), needs)
        self.assertFalse(check.PROGRAMS.search("Python 3.10+, git"))


class ImportsGiven(unittest.TestCase):
    def test_an_imported_skill_no_user_lists_is_found(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            s = Path(d)
            (s / "taste/skills/look").mkdir(parents=True)
            (s / "taste/skills/look/SKILL.md").write_text("---\nname: look\n---\n")
            (s / "taste/import.yaml").write_text("name: taste\nused_by: [freya, viska]\n")
            for a, skills in (("freya", "[ux-design, taste/look]"), ("viska", "[film-assembly]")):
                (s / f"heim/agents/{a}").mkdir(parents=True)
                (s / f"heim/agents/{a}/persona.md").write_text(f"---\nname: {a}\nskills: {skills}\n---\n")
            self.assertEqual(check.imports_not_given(s), ["viska lacks taste/look"])


class AppSkill(unittest.TestCase):
    """Issue #125: every agent that builds for the person lists glass-app; others are not asked to."""

    def test_builders_without_it_are_found(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name, skills in (("saga", "open-glass, folder-presentation"), ("viska", "open-glass, glass-app"), ("hugin", "open-glass")):
                (root / "agents" / name).mkdir(parents=True)
                (root / "agents" / name / "persona.md").write_text(f"---\nname: {name}\nskills: [{skills}]\n---\n", encoding="utf-8")
            self.assertEqual(check.app_skill_missing(root), [str(Path("agents/saga/persona.md"))])

    def test_the_source_has_it_everywhere(self):
        self.assertEqual(check.app_skill_missing(), [])
