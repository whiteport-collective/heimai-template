"""Tests for heim-install: every preset walks the screens it should, and nothing touches the real computer.

    python -m unittest test_install.py        (from this folder)
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import install

HERE = Path(__file__).resolve().parent
STATES = HERE / "states"

AFTER_GITHUB = ["github-auth", "github-auth-you", "heim", "sync", "heim-you", "heim-you", "glass", "glass-you",
                "move-in", "move-in-you"]
START = ["welcome", "purpose", "permissions"]
WIN_PROGRAMS = ["programs", "programs-you", "programs-you"]  # git, then the GitHub CLI: one click each (FR5)
MAC_PROGRAMS = ["programs", "programs", "programs"]  # Homebrew asks nothing
BW = ["bitwarden", "bitwarden", "bitwarden-you"]  # an account or not, then the server, then the person's part
EXPECTED = {
    "clean-windows": START + WIN_PROGRAMS + BW + ["github", "github-you"] + AFTER_GITHUB,
    "clean-windows-sv": START + WIN_PROGRAMS + BW + ["github", "github-you"] + AFTER_GITHUB,
    "clean-mac": START + MAC_PROGRAMS + BW + ["github", "github-you"] + AFTER_GITHUB,
    "clean-mac-no-homebrew": ["welcome", "homebrew-you", "python", "purpose", "permissions"] + MAC_PROGRAMS + BW
    + ["github", "github-you"] + AFTER_GITHUB[:8]
    + ["tools", "tools", "tools", "tools-you", "tools", "tools", "tools", "tools", "tools", "tools", "move-in", "move-in-you"],
    "bitwarden-app-eu": START + WIN_PROGRAMS + ["bitwarden", "bitwarden-you", "github", "github-you"] + AFTER_GITHUB,
    "bitwarden-skipped": START + WIN_PROGRAMS + ["bitwarden", "github", "github-you"] + AFTER_GITHUB,
    "existing-heim": START + ["bitwarden", "github", "github-auth", "github-auth-you", "heim", "heim"] + AFTER_GITHUB[3:],
    "has-git": START + ["programs", "programs-you"] + BW + ["github"] + AFTER_GITHUB,  # the username, at once
    "account-no-access": ["github"] + AFTER_GITHUB,
    "heim-no-glass": AFTER_GITHUB[4:],
    "all-done": ["done"],
    "programs-fail-once": START + ["programs", "programs-you", "error", "programs", "programs-you", "programs-you"] + BW
    + ["github", "github-you"] + AFTER_GITHUB,
    "no-winget": START + ["programs", "error", "programs", "error", "stopped"],
}


def sim(preset: str, tmp: Path, auto: bool = True) -> install.SimComputer:
    f = tmp / f"{preset}.json"
    shutil.copy(STATES / f"{preset}.json", f)
    return install.SimComputer(str(f), auto_person=auto, wait=5)


def runs(s: dict) -> list[str]:
    return ([s["run"]] if s.get("run") else []) + [ch["run"] for ch in s.get("choices", [])]


class NoRealComputer(unittest.TestCase):
    """The simulation must never run a program or write outside its state file."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for target in ("subprocess.run", "subprocess.Popen", "urllib.request.urlopen", "webbrowser.open"):
            p = mock.patch(target, side_effect=AssertionError(f"{target} called in a simulation"))
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class Walks(NoRealComputer):
    def test_every_preset_has_an_expectation(self):
        self.assertEqual(sorted(p.stem for p in STATES.glob("*.json")), sorted(EXPECTED))

    def test_each_preset_walks_its_screens(self):
        for preset, expected in EXPECTED.items():
            with self.subTest(preset=preset):
                seen = install.walk(sim(preset, self.tmp), None)
                self.assertEqual([s["state"] for s in seen], expected)

    def test_the_presets_show_every_screen(self):
        seen = {s["state"] for p in EXPECTED for s in install.walk(sim(p, self.tmp), None)}
        self.assertTrue(set(install.SCREENS) <= seen, set(install.SCREENS) - seen)

    def test_every_screen_has_a_page_step(self):
        for state in install.SCREENS:
            self.assertIn(install.SCREEN_STEP.get(state, state.removesuffix("-you")), install.PAGE_STEPS, state)

    def test_the_agent_is_only_told_to_run_npx_heimai(self):
        # Story 1.2 AC2: no step's run is anything but the installer itself, in every preset
        for preset in EXPECTED:
            for s in install.walk(sim(preset, self.tmp), None):
                self.assertFalse(s.get("run") and s.get("choices"), s["state"])
                for r in runs(s):
                    self.assertTrue(r.startswith("npx heimai "), r)
                    self.assertNotIn("#", r)
                    self.assertNotIn("&&", r)

    def test_one_question_at_a_time(self):
        for preset in EXPECTED:
            for s in install.walk(sim(preset, self.tmp), None):
                self.assertLessEqual(s.get("ask", "").count("?"), 1, s.get("ask"))

    def test_one_thing_for_the_person_per_screen(self):
        # FR5: a `you` line names one thing; the one that opens a page has the page
        for preset in EXPECTED:
            for s in install.walk(sim(preset, self.tmp), None):
                if s["state"].endswith("-you"):
                    self.assertTrue(s.get("you"), s["state"])

    def test_every_screen_has_a_page_on_firstrun_until_done(self):
        for s in install.walk(sim("clean-mac", self.tmp), None):
            if s["state"] in install.SCREENS:
                code = f"?code={s['code']}" if s.get("code") else ""
                self.assertEqual(s["page"], f"{install.PAGES}#{s['state']}{code}")

    def test_at_done_the_glass_is_shown_once(self):
        # The sandbox run, 2026-12-13: the glass was both the page and opened in the person's own browser
        c = sim("clean-windows", self.tmp)
        c.state["person"]["move-in"] = "no"
        c.save()
        s = install.walk(c, None)[-1]
        self.assertEqual((s["state"], s["page"]), ("done", install.GLASS))
        self.assertNotIn("open", s)

    def test_the_installation_moves_into_the_heim_s_folder(self):
        c = sim("clean-windows", self.tmp)
        install.walk(c, None)
        opened = [r for r in c.state["ran"] if r.startswith("open a session in ")]
        self.assertEqual(len(opened), 1)
        self.assertIn("C:/heim/alex-berg/alex-heim", opened[0])
        self.assertIn("npx heimai", opened[0])
        self.assertIn(" start", opened[0])
        self.assertEqual(c.memory()["start_folder"], "C:/heim/alex-berg/alex-heim")
        self.assertLess(c.state["ran"].index(opened[0]), c.state["ran"].index("tick 'Sign in to the glass' in first-run.md; commit; push"))

    def test_without_the_claude_command_the_person_is_told_the_folder(self):
        c2 = sim("heim-no-glass", self.tmp)
        c2.state["claude_cli"] = False
        c2.save()
        out = []
        install.do(c2, "session", argparse.Namespace(), out.append)
        self.assertIn("not on this computer", out[0]["say"])
        self.assertIn("alex-berg-heim", out[0]["say"])
        self.assertNotIn("run", out[0])

    def test_after_the_move_the_old_session_is_told_to_stop(self):
        c = sim("heim-no-glass", self.tmp)
        out = []
        install.do(c, "session", argparse.Namespace(), out.append)
        self.assertEqual(out[0]["state"], "heim-you")
        self.assertNotIn("run", out[0])
        self.assertEqual(install.next_screen(c)["state"], "glass")

    def test_the_heim_holds_the_installation_and_the_glass_is_ticked(self):
        c = sim("bitwarden-skipped", self.tmp)
        install.walk(c, None)
        lines = c.state["heim"]["first_run"]
        self.assertIn("  - [x] Bitwarden skipped for now", lines)
        self.assertIn("  - [x] Sign in to the glass at heim.heimai.org", lines)
        self.assertIn("  - [x] This Heim created, `alex-berg/alex-heim`", lines)

    def test_the_person_s_language_reaches_the_per_computer_file(self):
        # The sandbox run, 2026-12-13: a Swedish person on an English computer got `language: en`
        for preset in ("clean-windows-sv", "existing-heim"):
            with self.subTest(preset=preset):
                c = sim(preset, self.tmp)
                heim = [s for s in install.walk(c, None) if s["state"] == "heim"]
                for r in [r for s in heim for r in runs(s)]:
                    self.assertIn("--language <language>", r)
                self.assertTrue(heim)
                self.assertEqual(c.state["me"]["language"], c.state["language"])
        c = sim("clean-windows-sv", self.tmp)
        install.walk(c, None)
        self.assertEqual((c.state["me"]["name"], c.state["me"]["language"]), ("Ingrid Falk", "sv"))

    def test_a_language_left_out_is_the_computer_s(self):
        with mock.patch.dict(os.environ, {"HEIM_LANG": "de"}):
            self.assertEqual(install.chosen_language("SV"), "sv")
            for left_out in (None, "", "<language>", "svenska"):
                self.assertEqual(install.chosen_language(left_out), "de", left_out)

    def test_the_repo_is_named_after_the_first_name_in_ascii(self):
        c = sim("clean-windows", self.tmp)
        self.assertEqual(install.first_name_slug("Åsa Berg"), "asa")
        self.assertEqual(install.first_name_slug("Robin Ekberg"), "robin")
        self.assertEqual(install.first_name_slug("  "), "")
        self.assertEqual(install.heim_name(c, "robinekberg1", "Robin Ekberg"), "robin-heim")
        self.assertEqual(install.heim_name(c, "robinekberg1", "robinekberg1"), "robinekberg1-heim")
        c.remember(heim_repo="chosen-heim")
        self.assertEqual(install.heim_name(c, "x", "Robin"), "chosen-heim")

    def test_the_login_names_the_repo_when_the_first_name_is_taken(self):
        c = sim("clean-windows", self.tmp)
        c.repo_exists = lambda full: True
        c.heim_written = lambda path: False
        self.assertEqual(install.heim_name(c, "robinekberg1", "Robin Ekberg"), "robinekberg1-heim")

    def test_npx_heimai_alone_prints_the_loop_rules_then_the_welcome(self):
        # FR1: no arguments is the start
        c = sim("clean-windows", self.tmp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(install.main(["--sim", str(c.path), "start", "--json"]), 0)
        first, second = [json.loads(l) for l in out.getvalue().splitlines()]
        self.assertEqual(first["state"], "start")
        for word in ("page", "same tab", "say", "you", "ask", "run", "npx heimai", install.ALLOW_RULE):
            self.assertTrue(any(word in r for r in first["rules"]), word)
        self.assertEqual(second["state"], "welcome")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(install.main(["--sim", str(c.path)]), 0)
        self.assertIn("[welcome]", out.getvalue())

    def test_the_welcome_says_what_heim_does_and_asks_whether_to_start(self):
        c = sim("clean-windows", self.tmp)
        s = install.next_screen(c)
        self.assertEqual(s["state"], "welcome")
        self.assertIn("never have to explain yourself again", s["say"])
        self.assertEqual([ch["answer"] for ch in s["choices"]], ["yes", "no"])
        with mock.patch.dict(os.environ, {"HEIM_LANG": "sv"}):
            self.assertIn("Heim", install.next_screen(c)["say"])
            self.assertNotEqual(install.next_screen(c)["say"], s["say"])
        out = []
        install.do(c, "welcome", argparse.Namespace(no=True), out.append)
        self.assertNotIn("run", out[-1])
        self.assertEqual(install.next_screen(c)["state"], "welcome")

    def test_a_step_cannot_start_before_the_one_before_it(self):
        c = sim("clean-windows", self.tmp)
        with self.assertRaises(install.InstallError):
            install.do(c, "heim", argparse.Namespace(name=None, language="en"), lambda s: None)

    def test_an_unknown_username_is_an_error_with_a_fix(self):
        c = sim("account-no-access", self.tmp)
        o = argparse.Namespace(new=False, has_account=False, user="someone-else", skip=False, seen=False)
        with self.assertRaises(install.InstallError) as e:
            install.do(c, "github", o, lambda s: None)
        self.assertIn("someone-else", e.exception.error)
        self.assertTrue(e.exception.fix)

    def test_a_heim_missing_in_the_glass(self):
        c = sim("heim-no-glass", self.tmp)
        c.remember(moved=True)
        o = argparse.Namespace(seen=False, missing=False)
        install.do(c, "glass", o, lambda s: None)
        o.missing = True
        with self.assertRaises(install.InstallError) as e:  # the agent's to handle, not a screen of its own
            install.do(c, "glass", o, lambda s: None)
        self.assertIn("All repositories", e.exception.fix)
        self.assertIn("do glass --seen", e.exception.fix)
        self.assertEqual(install.next_screen(c)["state"], "glass-you")
        with self.assertRaises(install.InstallError) as e:
            install.do(c, "glass", o, lambda s: None)
        self.assertIn("still missing", e.exception.error)

    def test_the_installation_is_asked_before_settings(self):
        # HEI-125: on All repositories already, nobody is sent into GitHub's settings
        for found, said, not_said in [("all", "nothing to change", "Configure"),
                                      ("selected", "alex-berg-heim", "apps/heimai-glass"),
                                      ("none", "apps/heimai-glass/installations/new", "Configure")]:
            c = sim("heim-no-glass", self.tmp)
            c.state["glass"]["installation"] = found
            c.save()
            with self.assertRaises(install.InstallError) as e:
                install.do(c, "glass", argparse.Namespace(seen=False, missing=True), lambda s: None)
            self.assertIn(said, e.exception.fix)
            self.assertNotIn(not_said, e.exception.fix)
            self.assertIn("do glass --seen", e.exception.fix)

    def test_the_markdown_transcript(self):
        c = sim("clean-windows", self.tmp)
        md = self.tmp / "t.md"
        install.walk(c, str(md))
        text = md.read_text(encoding="utf-8")
        self.assertIn("`github-auth-you`", text)
        self.assertIn("first-run list holds afterwards", text)


class Permissions(NoRealComputer):
    """Story 1.2: the installer widens none of Claude's permissions; the person allows `npx heimai` once."""

    def test_the_permissions_step_makes_the_dev_root_only(self):
        c = sim("clean-windows", self.tmp)
        install.walk(c, None)
        self.assertIn("mkdir C:/heim", c.state["ran"])
        self.assertFalse([r for r in c.state["ran"] if "settings.json" in r or "rules" in r])

    def test_the_real_step_writes_no_rule(self):
        home = self.tmp / "home"
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(home / ".claude")}):
            c = install.RealComputer(str(self.tmp / "heim"), dry=False)
            c.make_dev_root()
        self.assertTrue((self.tmp / "heim").is_dir())
        self.assertFalse((home / ".claude").exists())
        self.assertFalse(hasattr(install, "permission_rules"))

    def test_the_rule_is_claude_code_s_own_form(self):
        # Claude Code's permissions page, read 2026-12-15: a trailing ` *` also matches the bare command
        self.assertEqual(install.ALLOW_RULE, "Bash(npx heimai *)")

    def test_the_homebrew_and_python_steps_are_the_node_part_s(self):
        c = install.RealComputer(str(self.tmp / "heim"), dry=True)
        with self.assertRaises(install.InstallError) as e:
            install.do(c, "homebrew", argparse.Namespace(), lambda s: None)
        self.assertIn("npx heimai", e.exception.fix)


    def test_a_heim_that_has_its_agents_is_synced_from_its_own_copy(self):
        # Mårten, 2026-12-20, before Robin's Mac: the released HeimAI is older than the agents her Heim already has
        heim = self.tmp / "robin" / "robin-studio"
        (heim / ".heimai" / "agents" / "heim" / "tools" / "heim-sync").mkdir(parents=True)
        (heim / ".heimai" / "agents" / "heim" / "tools" / "heim-sync" / "sync.py").write_text("", encoding="utf-8")
        self.assertEqual(install.own_agents(heim), heim / ".heimai" / "agents")
        self.assertIsNone(install.own_agents(self.tmp / "robin" / "new-heim"))
        c = install.RealComputer(str(self.tmp / "heim"), dry=True)
        with mock.patch.object(c, "sources", side_effect=AssertionError("the released HeimAI was asked for")):
            c.sync(heim)
        own = (heim / ".heimai" / "agents").as_posix()
        self.assertTrue(any(f"--from {Path(own)}" in line for line in c.ran), c.ran)


    def test_a_heim_without_a_watchdog_gets_the_template_s(self):
        # Mårten, 2026-12-20: every Heim has its Watchdog, whatever it is for; Robin's had none
        heim = self.tmp / "robin" / "robin-studio"
        (heim / ".heimai" / "agents" / "heim" / "tools" / "heim-sync").mkdir(parents=True)
        (heim / ".heimai" / "agents" / "heim" / "tools" / "heim-sync" / "sync.py").write_text("", encoding="utf-8")
        c = install.RealComputer(str(self.tmp / "heim"), dry=False)

        def out(cmd, cwd=None):
            if cmd[:3] == ["gh", "api", "-i"]:
                return "HTTP/2.0 200 OK\nX-Oauth-Scopes: gist, read:org, repo, workflow\n\n{}"
            return "name: Watchdog" if cmd[:2] == ["gh", "api"] else None

        with mock.patch.object(c, "act"), mock.patch.object(c, "commit_heim"), mock.patch.object(c, "out", side_effect=out):
            c.sync(heim)
        wf = heim / ".github" / "workflows" / "watchdog.yml"
        self.assertEqual(wf.read_text(encoding="utf-8"), "name: Watchdog\n")
        # one already there is left as it is, and a sign-in that may not push workflows leaves it out
        wf.write_text("mine", encoding="utf-8")
        with mock.patch.object(c, "act"), mock.patch.object(c, "commit_heim"), mock.patch.object(c, "out", side_effect=out):
            c.sync(heim)
        self.assertEqual(wf.read_text(encoding="utf-8"), "mine")
        wf.unlink()
        with mock.patch.object(c, "act"), mock.patch.object(c, "commit_heim"), mock.patch.object(c, "out", return_value="X-Oauth-Scopes: repo"):
            c.sync(heim)
        self.assertFalse(wf.exists())
        self.assertTrue(any("may not push workflows" in r for r in c.ran))


    def test_the_older_installer_s_open_rules_are_taken_away(self):
        # 2026-12-20: git, gh and the package manager in any folder, and the projects folder read and edited, without a prompt
        settings = self.tmp / "settings.json"
        mine = ["Bash(npm test)", "Bash(bw:*)", "Read(//c/dev/notes/**)"]
        old_mac = ["Bash(/Users/alex/heim/.heim-install/heim-install *)", "Bash(git *)", "Bash(gh *)", "Bash(brew install *)",
                   "Read(/Users/alex/heim/**)", "Edit(/Users/alex/heim/**)"]
        old_win = ["PowerShell(C:/heim/.heim-install/heim-install.cmd *)", "PowerShell(git *)", "PowerShell(winget install *)",
                   "Read(//c/heim/**)", "Edit(//c/heim/**)"]
        settings.write_text(json.dumps({"permissions": {"allow": mine + old_mac + old_win}, "model": "x"}), encoding="utf-8")
        gone = install.remove_open_rules(settings)
        self.assertEqual(sorted(gone), sorted(old_mac + old_win))
        after = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual(after["permissions"]["allow"], mine)
        self.assertEqual(after["model"], "x")
        self.assertTrue((self.tmp / "settings.json.before-heimai").is_file())
        self.assertEqual(install.remove_open_rules(settings), [])
        self.assertEqual(install.remove_open_rules(self.tmp / "none.json"), [])


class TheWayIn(NoRealComputer):
    """Stories 1.3 to 1.8: the programs before Python, what is there, the code, heim-sync, what Heim is for, the end."""

    def test_a_mac_without_homebrew_gets_it_in_a_window_of_its_own(self):
        c = sim("clean-mac-no-homebrew", self.tmp)
        seen = install.walk(c, None)
        brew = next(s for s in seen if s["state"] == "homebrew-you")
        self.assertIn("password", brew["you"])
        self.assertIn("open a window: Homebrew's installer", c.state["ran"])
        self.assertIn("add brew shellenv to ~/.zprofile and ~/.zshenv", c.state["ran"])
        self.assertLess(c.state["ran"].index("brew install python"), c.state["ran"].index("brew install git"))

    def test_bitwarden_s_app_means_log_in_on_its_server(self):
        c = sim("bitwarden-app-eu", self.tmp)
        seen = install.walk(c, None)
        bw = [s for s in seen if s["step"] == "bitwarden"]
        self.assertIn("bitwarden.eu", bw[0]["ask"])
        self.assertIn("Log in", bw[-1]["you"])
        self.assertNotIn("Create", bw[-1]["you"])
        self.assertNotIn("open", bw[-1])
        ran = c.state["ran"]
        self.assertLess(ran.index("bw config server https://vault.bitwarden.eu"), ran.index("open a window: bw login"))

    def test_a_new_bitwarden_account_is_made_on_the_chosen_server(self):
        c = sim("clean-windows", self.tmp)
        c.state["person"]["bitwarden_server"] = "eu"
        c.save()
        you = next(s for s in install.walk(c, None) if s["state"] == "bitwarden-you")
        self.assertEqual(you["open"], "https://vault.bitwarden.eu/#/register")
        self.assertIn("Create", you["you"])

    def test_a_server_the_cli_already_has_is_not_asked(self):
        c = sim("clean-windows", self.tmp)
        c.state["bitwarden"] = {"installed": True, "status": "unauthenticated", "server": "https://vault.bitwarden.eu", "app": True}
        c.remember(started=True, purpose=[])
        c.state.update(permissions=True, programs={"git": True, "gh": True, "pyyaml": True})
        c.save()
        s = install.next_screen(c)
        self.assertEqual(s["state"], "bitwarden")
        self.assertNotIn("ask", s)
        self.assertIn("--server eu", s["run"])

    def test_an_existing_heim_is_cloned_and_none_is_made(self):
        c = sim("existing-heim", self.tmp)
        seen = install.walk(c, None)
        ask = next(s for s in seen if s["state"] == "heim" and s.get("ask"))
        self.assertIn("alex-berg/alexs-heim", ask["say"])
        self.assertTrue(any(r.startswith("gh repo clone alex-berg/alexs-heim ~/heim/alex-berg/alexs-heim") for r in c.state["ran"]))
        self.assertFalse([r for r in c.state["ran"] if r.startswith("gh repo create")])
        self.assertFalse([r for r in c.state["ran"] if "first-run.md" in r])
        self.assertEqual(c.memory()["start_folder"], "~/heim/alex-berg/alexs-heim")

    def test_the_heims_offered_are_the_private_ones_else_the_person_s_own(self):
        found = [{"full": "acme/acme-heim", "owner": "acme", "private": False},
                 {"full": "alex-berg/notes", "owner": "alex-berg", "private": False}]
        self.assertEqual(install.heim_choices(found, "alex-berg"), [found[1]])
        found.append({"full": "alex-berg/alexs-heim", "owner": "alex-berg", "private": True})
        self.assertEqual(install.heim_choices(found, "alex-berg"), [found[2]])

    def test_a_new_heim_beside_the_ones_found(self):
        c = sim("existing-heim", self.tmp)
        c.state["person"]["heim"] = "new"
        c.save()
        install.walk(c, None)
        self.assertTrue([r for r in c.state["ran"] if r.startswith("gh repo create alex-berg/alex-heim")])

    def test_github_s_code_is_where_the_person_looks(self):
        c = sim("account-no-access", self.tmp)
        s = next(s for s in install.walk(c, None) if s["state"] == "github-auth-you")
        self.assertIn("WDJB-MJHT", s["you"])
        self.assertIn("the code Claude shows you", s["you"])
        self.assertIn("the code Claude shows you", s["say"])
        self.assertTrue(s["page"].endswith("#github-auth-you?code=WDJB-MJHT"))

    def test_the_installer_opens_the_person_s_page_itself(self):
        c = sim("account-no-access", self.tmp)
        c.remember(github_user="alex-berg")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            install.main(["--sim", str(c.path), "--auto-person", "do", "github-auth", "--json"])
        c.refresh()
        self.assertIn("open https://github.com/login/device", c.state["ran"])

    def test_heim_sync_runs_as_soon_as_the_heim_is_there(self):
        c = sim("clean-windows", self.tmp)
        install.walk(c, None)
        ran = c.state["ran"]
        sync = next(i for i, r in enumerate(ran) if r.startswith("heim-sync run --yes"))
        self.assertLess(next(i for i, r in enumerate(ran) if r.startswith("gh repo clone alex-berg")), sync)
        self.assertLess(sync, next(i for i, r in enumerate(ran) if r.startswith("open a session")))
        self.assertIn("user-level pointers", ran[sync])

    def test_what_heim_is_for_wakes_its_agents_and_installs_their_packages_one_at_a_time(self):
        c = sim("clean-mac-no-homebrew", self.tmp)
        seen = install.walk(c, None)
        purpose = next(s for s in seen if s["state"] == "purpose")
        self.assertEqual([o["value"] for o in purpose["options"]], ["personal", "media", "projects", "lighthouse"])
        self.assertIn("<purposes>", purpose["run"])
        self.assertEqual(c.state["heim"]["woken"], ["viska"])
        tools = [s for s in seen if s["step"] == "tools"]
        self.assertEqual(len(tools), 1 + len(c.state["agent_packages"]["viska"]["mac"]))
        cask = next(s for s in tools if s["state"] == "tools-you")
        self.assertIn("adobe-dng-converter", cask["you"])
        self.assertEqual(c.state["installed_packages"], c.state["agent_packages"]["viska"]["mac"])

    def test_the_four_choices_wake_their_agents_and_earlier_answers_still_count(self):
        # Mårten, 2026-12-20: personal productivity (Ivonne), film and video, projects with others, a Lighthouse
        c = sim("clean-windows", self.tmp)
        c.remember(started=True)
        install.do(c, "purpose", argparse.Namespace(purposes="personal,media,projects"), lambda s: None)
        # Ivonne is kept in the answer and woken once a source has her; the others now
        self.assertEqual(c.memory()["purpose"], ["personal", "media", "projects"])
        self.assertEqual(install.purpose_agents(c.memory()), ["viska", "saga", "freya", "mimir", "idun"])
        self.assertEqual(install.purpose_agents({"purpose": ["film-photo", "development"]}), ["viska", "saga", "freya", "mimir", "idun"])
        self.assertEqual(install.purpose_agents({"purpose": ["social", "build"]}), ["viska", "saga", "freya", "mimir", "idun"])
        self.assertEqual(install.purpose_agents({"purpose": ["personal"]}), [])

    def test_a_purpose_that_is_not_one_is_an_error(self):
        c = sim("clean-windows", self.tmp)
        c.remember(started=True)
        with self.assertRaises(install.InstallError):
            install.do(c, "purpose", argparse.Namespace(purposes="cooking"), lambda s: None)

    def test_the_last_screen_hands_to_idun(self):
        c = sim("heim-no-glass", self.tmp)
        last = install.walk(c, None)[-1]
        self.assertEqual(last["state"], "move-in-you")
        self.assertIn(".claude/commands/idun.md", last["say"])
        self.assertNotIn("run", last)
        c2 = sim("heim-no-glass", self.tmp)
        c2.state["person"]["move-in"] = "no"
        c2.save()
        self.assertEqual(install.walk(c2, None)[-1]["state"], "done")


class ThePersonClicks(NoRealComputer):
    def test_a_step_waits_for_the_persons_click(self):
        c = sim("account-no-access", self.tmp, auto=False)
        c.remember(github_user="alex-berg")
        screens: list[dict] = []
        t = threading.Thread(target=install.do, args=(c, "github-auth", argparse.Namespace(), screens.append))
        t.start()
        time.sleep(1)
        self.assertEqual(screens[-1]["state"], "github-auth-you")
        self.assertEqual(screens[-1]["code"], "WDJB-MJHT")
        other = install.SimComputer(str(c.path), auto_person=False, wait=5)
        install.act_as_person(other, "github-auth")
        t.join(timeout=10)
        self.assertFalse(t.is_alive())
        self.assertEqual(screens[-1]["state"], "heim")


class Files(unittest.TestCase):
    def setUp(self):
        self.heim = Path(tempfile.mkdtemp())
        (self.heim / ".heimai" / "tasks").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.heim, ignore_errors=True)

    LINES = ["  - [x] Installed: git", "  - [ ] Sign in to the glass at heim.heimai.org"]

    def test_the_installation_goes_first_under_the_first_step(self):
        f = self.heim / ".heimai" / "tasks" / "first-run.md"
        f.write_text("---\nkind: first-run\nsteps: [setup, brief]\n---\n# First run\n\n- [ ] Heim setup `/idun`\n"
                     "  Idun sets up the Heim with you.\n  - [ ] Ask what the Heim is about\n- [ ] Brief `/saga`\n",
                     encoding="utf-8")
        install.write_first_run(self.heim, self.LINES)
        install.write_first_run(self.heim, self.LINES)  # twice: written once
        text = f.read_text(encoding="utf-8").splitlines()
        i = text.index("  Idun sets up the Heim with you.")
        self.assertEqual(text[i + 1:i + 4], [*self.LINES, "  - [ ] Ask what the Heim is about"])
        self.assertEqual(sum(l == self.LINES[0] for l in text), 1)

    def test_a_heim_without_a_first_run_list_gets_one(self):
        install.write_first_run(self.heim, self.LINES)
        f = install.first_run_file(self.heim)
        self.assertIsNotNone(f)
        self.assertIn("kind: first-run", f.read_text(encoding="utf-8"))

    def test_the_floor_plan_is_named_and_wakes_the_agents(self):
        f = self.heim / ".heimai" / "heimai.yaml"
        f.write_text("heimai: 2\nname: My Heim\ndescription: A Heim made from HeimAI's template; the glass names it\n"
                     "kind: private\nagents_woken: [idun, saga]\n", encoding="utf-8")
        install.write_floor_plan(self.heim, "Alex Berg", ["viska", "saga"])
        t = f.read_text(encoding="utf-8")
        self.assertIn("name: Alex Berg's Heim\n", t)
        self.assertIn("description: Alex Berg's own Heim\n", t)
        self.assertIn("kind: private\n", t)
        self.assertIn("agents_woken: [idun, saga, viska]\n", t)


class DevRoot(unittest.TestCase):
    """Decision 48: C:/heim and ~/heim on a new computer; a computer that already names its dev_root keeps it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.me = Path(self.tmp.name) / "me.md"
        self.saved = os.environ.pop("HEIM_DEV_ROOT", None)

    def tearDown(self):
        if self.saved is not None:
            os.environ["HEIM_DEV_ROOT"] = self.saved
        self.tmp.cleanup()

    def test_a_new_computer_gets_heim(self):
        self.assertEqual(install.Computer(None).dev_root.name, "heim")

    def test_an_existing_dev_root_is_kept(self):
        self.me.write_text("user: alex\ndev_root: C:/dev  \n", encoding="utf-8")
        self.assertEqual(install.dev_root_in(self.me), "C:/dev")
        with mock.patch.object(install.RealComputer, "known_dev_root", lambda c: install.dev_root_in(self.me)):
            self.assertEqual(install.RealComputer(None, dry=True).dev_root, Path("C:/dev"))

    def test_no_file_or_no_line_means_none(self):
        self.assertIsNone(install.dev_root_in(self.me))
        self.me.write_text("user: alex\n", encoding="utf-8")
        self.assertIsNone(install.dev_root_in(self.me))


class Machine(unittest.TestCase):
    """Story 1.7: the packages the chosen agents' tools name, read from the sources' front matter."""

    def setUp(self):
        sys.path.insert(0, str(HERE.parent / "machine"))
        import machine
        self.m = machine
        self.src = Path(tempfile.mkdtemp())
        for kind, name, fm in [("agents", "viska", "skills: [media-ingest]\ntools: [heim/ffmpeg]"),
                               ("skills", "media-ingest", "tools: [heim/exiftool, heim/ffmpeg, taste/other]"),
                               ("tools", "ffmpeg", "needs: ffmpeg\npackages:\n  mac: [brew:ffmpeg-full!link]\n  windows: [winget:Gyan.FFmpeg]"),
                               ("tools", "exiftool", "packages:\n  mac: [brew:exiftool, venv:whisper:av<17]\n  windows: [winget:OliverBetz.ExifTool]")]:
            d = self.src / "heim" / kind / name
            d.mkdir(parents=True)
            (d / self.m.FILES[kind]).write_text(f"---\n{fm}\n---\n# {name}\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)

    def test_the_agents_tools_packages_in_order_each_once(self):
        self.assertEqual(self.m.packages_for(["viska"], self.src, "mac"),
                         ["brew:ffmpeg-full!link", "brew:exiftool", "venv:whisper:av<17"])
        self.assertEqual(self.m.packages_for(["viska"], self.src, "windows"), ["winget:Gyan.FFmpeg", "winget:OliverBetz.ExifTool"])
        self.assertEqual(self.m.packages_for(["nobody"], self.src, "mac"), [])

    def test_a_spec_s_parts(self):
        self.assertEqual(self.m.split("venv:whisper:av<17"), ("venv", "av<17", "whisper"))
        self.assertEqual(self.m.split("brew:ffmpeg-full!link"), ("brew", "ffmpeg-full", "link"))
        self.assertEqual(self.m.label("venv:whisper:av<17"), "av")
        self.assertEqual(self.m.window_command("cask:adobe-dng-converter"), "brew install --cask adobe-dng-converter")
        self.assertIsNone(self.m.window_command("brew:exiftool"))

    def test_film_and_photo_on_a_mac_is_what_the_mac_got_by_hand(self):
        # Story 1.7 AC3, from the Mac's setup on 2026-12-15
        got = self.m.packages_for(["viska"], HERE.parents[2], "mac")
        for spec in ("brew:ffmpeg-full!link", "brew:exiftool", "cask:adobe-dng-converter", "pip:rawpy", "pip:numpy",
                     "pip:opencv-python", "venv:whisper:faster-whisper", "venv:whisper:av<17"):
            self.assertIn(spec, got)
        self.assertNotIn("brew:ffmpeg", got)


class BitwardenData(unittest.TestCase):
    """HEI-18: with APPDATA empty (an agent's sandbox), bw put Bitwarden CLI/data.json in the working folder."""

    def test_the_data_folder_is_named_from_the_home_folder(self):
        with mock.patch.dict(os.environ, {"APPDATA": "", "XDG_CONFIG_HOME": ""}):
            os.environ.pop("BITWARDENCLI_APPDATA_DIR", None)
            d = Path(install.child_env()["BITWARDENCLI_APPDATA_DIR"])
        self.assertTrue(d.is_absolute())
        self.assertEqual(d.name, "Bitwarden CLI")
        self.assertTrue(d.is_relative_to(Path.home()))

    def test_a_folder_already_named_is_kept(self):
        with mock.patch.dict(os.environ, {"BITWARDENCLI_APPDATA_DIR": "D:/vault"}):
            self.assertEqual(install.child_env()["BITWARDENCLI_APPDATA_DIR"], "D:/vault")

    def test_bw_and_its_window_get_the_folder(self):
        c = install.RealComputer("C:/heim", dry=False)
        c.system = "windows"
        with mock.patch.object(c, "which", return_value="bw"), \
                mock.patch("subprocess.run", return_value=mock.Mock(returncode=0, stdout='{"status": "locked"}')) as run, \
                mock.patch("subprocess.Popen") as popen:
            self.assertEqual(c.bw_status(), "locked")
            c.open_window("bw login")
        self.assertIn("BITWARDENCLI_APPDATA_DIR", run.call_args.kwargs["env"])
        self.assertIn("BITWARDENCLI_APPDATA_DIR", popen.call_args.kwargs["env"])

    def test_the_windows_get_their_title_in_quotes(self):
        """HEI-327: `start Heim ...` ran a program named Heim; the title must be quoted, in a string, not a list."""
        c = install.RealComputer("C:/heim", dry=False)
        c.system = "windows"
        with mock.patch.object(c, "which", return_value="claude"), mock.patch("subprocess.Popen") as popen:
            c.open_window("bw login")
            self.assertTrue(c.launch_session(Path("C:/heim/my heim"), "Go on with the Heim installation"))
        window, session = (call.args[0] for call in popen.call_args_list)
        self.assertEqual(window, 'cmd /c start "Heim" cmd /k bw login')
        self.assertEqual(session, f'cmd /c start "Heim" /D "{Path("C:/heim/my heim")}" cmd /k claude "Go on with the Heim installation"')

    @unittest.skipUnless(sys.platform == "win32", "cmd's start is Windows only")
    def test_the_real_start_runs_the_command_in_the_folder(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            folder = Path(tmp) / "a heim"
            folder.mkdir()
            (folder / "mark.cmd").write_text("@cd > here.txt\n@exit\n", encoding="utf-8")
            # .\ because an agent's environment may set NoDefaultCurrentDirectoryInExePath
            line = install.start_line(r".\mark.cmd", folder).replace("start ", "start /MIN ", 1)
            subprocess.run(line, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(100):
                if (folder / "here.txt").exists():
                    break
                time.sleep(0.1)
            self.assertTrue(os.path.samefile((folder / "here.txt").read_text().strip(), folder))

    @unittest.skipUnless(shutil.which("bw"), "the Bitwarden CLI is not installed here")
    def test_the_real_bw_writes_nothing_in_the_working_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            work, data = Path(tmp) / "work", Path(tmp) / "data" / "Bitwarden CLI"
            work.mkdir()
            with mock.patch.dict(os.environ, {"APPDATA": ""}), mock.patch.object(install, "bw_data_dir", return_value=data):
                os.environ.pop("BITWARDENCLI_APPDATA_DIR", None)
                install.RealComputer("C:/heim", dry=True).out(["bw", "status"], cwd=work)
            self.assertEqual(list(work.iterdir()), [])
            self.assertTrue((data / "data.json").is_file())


class PyYAML(unittest.TestCase):
    """The sandbox run, 2026-12-13: PyYAML installed with pip --user was not importable in the same process."""

    def test_what_pip_installs_in_a_new_user_site_is_importable_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            user_site = Path(tmp) / "site-packages"
            path = list(sys.path)
            self.addCleanup(sys.path.__setitem__, slice(None), path)

            def pip(cmd, what):  # the user site does not exist until pip makes it
                user_site.mkdir()
                (user_site / "heim_test_yaml.py").write_text("OK = True\n", encoding="utf-8")

            c = install.RealComputer("C:/heim", dry=False)
            with mock.patch.object(c, "act", side_effect=pip), \
                    mock.patch("site.getusersitepackages", return_value=str(user_site)):
                c.install("pyyaml")
            import heim_test_yaml
            self.assertTrue(heim_test_yaml.OK)
            sys.modules.pop("heim_test_yaml", None)


if __name__ == "__main__":
    unittest.main()
