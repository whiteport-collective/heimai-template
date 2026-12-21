#!/usr/bin/env python3
"""heim-install: the installation of Heim as one script the agent follows (decision 46), started by `npx heimai`.

Each step knows whether it is done, does the agent's part, and says which screen on
firstrun.heimai.org to show and which one thing the person does. The agent runs what
`next` prints and nothing else (the guardrail scripted-install); every command it prints is
`npx heimai ...`, whose Node part (npm/bin/heimai.mjs) runs this script once Python is there.

    install.py start [--json]                the loop rules, then the first screen
    install.py next [--json]                 the first step not done: its screen and what to run
    install.py do <step> [options] [--json]  the agent's part of a step; prints a screen line per change
    install.py status [--json]               every step and whether it is done
    install.py person <step>                 simulation only: the person does their part
    install.py walk [--md <file>]            simulation only: the whole flow, the person at once

Global options: --sim <state.json> (a made-up computer instead of the real one), --dry (the real
computer is read but nothing is changed), --auto-person (simulation: the person acts at once),
--dev-root <folder>, --pages <base url>.

Standard library only: it runs before anything else is installed. Python 3.10+.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib
import json
import os
import platform
import re
import shutil
import site
import subprocess
import sys
import unicodedata
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = "heim-install/1"
PAGES = os.environ.get("HEIM_FIRSTRUN", "https://firstrun.heimai.org").rstrip("/") + "/"
RUN = os.environ.get("HEIM_RUN") or "npx heimai"  # how the agent calls the installer; HEIM_RUN for a trial from a checkout
ALLOW_RULE = "Bash(npx heimai *)"  # the one rule the person gives, in Claude Code's own prompt (story 1.2)
TEMPLATE = "whiteport-collective/heimai-template"
WATCHDOG = "watchdog.yml"  # the template's Watchdog, in every Heim (`.github/workflows/`)
HEIMAI = "whiteport-collective/HeimAI"  # the released agents, heim-sync's sources
GLASS = "https://heim.heimai.org/"
GLASS_APP = "heimai-glass"  # the GitHub App the glass signs in through; it sees only the repos it is installed on
STEPS = ["welcome", "homebrew", "python", "purpose", "permissions", "programs", "bitwarden", "github", "github-auth",
         "heim", "sync", "glass", "tools", "move-in"]
SCREENS = ["welcome", "homebrew-you", "python", "purpose", "permissions", "programs", "programs-you", "bitwarden",
           "bitwarden-you", "github", "github-you", "github-auth", "github-auth-you", "heim", "heim-you", "sync", "glass",
           "glass-you", "tools", "tools-you", "move-in", "move-in-you"]
# The steps firstrun's page lists, and the screens that belong to another step than their name says
PAGE_STEPS = ["welcome", "purpose", "programs", "bitwarden", "github", "github-auth", "heim", "glass", "tools", "move-in"]
SCREEN_STEP = {"homebrew-you": "programs", "python": "programs", "permissions": "programs", "sync": "heim"}
# What Heim is for: four choices, each with the agents that deliver it; their tools' `packages:` say what to install
# (story 1.7). The person picks what Heim is for, never agents; four choices are enough: personal productivity
# (Ivonne: to-dos, the day, money, the next job), film, video and social media, projects with others, a Lighthouse
# (decided 2026-12-20). The rows behind each are in "What Heim is for", the brief's list.
PURPOSES = {
    "personal": ["ivonne"],
    "media": ["viska"],
    "projects": ["saga", "freya", "mimir", "idun"],
    "lighthouse": [],
}
# Said to the person in their language by the agent.
PURPOSE_NAMES = {
    "personal": "personal productivity: your to-dos, your day, your money, the next job",
    "media": "film, video and social media",
    "projects": "projects with others: the why, the design, the build, meetings, a policy for AI",
    "lighthouse": "Lighthouse (its name in every language): a computer of your own that works while you sleep",
}
# Agents no source gives everyone yet: the choice is kept in the person's memory and they are woken once a source has
# them (Ivonne, until a channel holds her public version).
NOT_YET = {"ivonne"}
# Earlier answers that still count: the three coarse purposes, and 0.2.0's nine benefits.
PURPOSE_ALIASES = {
    "film-photo": ["media"], "development": ["projects"],
    "photos": ["media"], "video": ["media"], "film": ["media"], "social": ["media"],
    "brief": ["projects"], "design": ["projects"], "build": ["projects"], "policy": ["projects"],
}
BW_SERVERS = {"com": "https://vault.bitwarden.com", "eu": "https://vault.bitwarden.eu"}

INSTALL = {  # program -> (Windows winget id, Homebrew formula)
    "git": ("Git.Git", "git"),
    "gh": ("GitHub.cli", "gh"),
    "bw": ("Bitwarden.CLI", "bitwarden-cli"),
}
BREW_DIRS = ["/opt/homebrew/bin", "/usr/local/bin"]  # Homebrew's, read before its shellenv line reaches a shell
KNOWN_DIRS = {  # where winget and Homebrew put them, for a process whose PATH was read before the install
    "git": [r"C:\Program Files\Git\cmd", *BREW_DIRS],
    "gh": [r"C:\Program Files\GitHub CLI", *BREW_DIRS],
    "bw": [os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links"), *BREW_DIRS],
    "brew": BREW_DIRS,
}


class InstallError(Exception):
    def __init__(self, error: str, fix: str):
        super().__init__(error)
        self.error, self.fix = error, fix


def today() -> str:
    return dt.date.today().isoformat()


def shared() -> dict:
    """The loop rules and the Node part's screens, in one file both parts read."""
    return json.loads((HERE / "screens.json").read_text(encoding="utf-8"))


def locales_dir() -> Path | None:
    """firstrun's locales: beside this script in the npm package, else in HeimAI-Dev's warm-welcome project."""
    if (HERE / "locales").is_dir():
        return HERE / "locales"
    for p in HERE.parents:
        if (p / "warm-welcome" / "firstrun" / "locales").is_dir():
            return p / "warm-welcome" / "firstrun" / "locales"
    return None


def language() -> str:
    """The person's language: HEIM_LANG (the Node part sets it from the system), else LANG; English when unknown."""
    for var in ("HEIM_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        code = (os.environ.get(var) or "")[:2].lower()
        if code.isalpha() and len(code) == 2:
            return code
    return "en"


def chosen_language(given: str | None) -> str:
    """The language the agent speaks with the person, as it filled <language> in the `heim` screen's run (the
    sandbox run 2026-12-13: a Swedish person got `language: en`); the computer's language when it is left out."""
    code = (given or "").strip().lower()
    return code if re.fullmatch(r"[a-z]{2}", code) else language()


def words(lang: str | None = None) -> dict:
    """The locale for the person's language, English where a key is missing."""
    d = locales_dir()
    if d is None:
        return {}
    en = json.loads((d / "en.json").read_text(encoding="utf-8"))
    f = d / f"{lang or language()}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else en


def bw_data_dir() -> Path:
    """Where the Bitwarden CLI keeps its data.json, as bw itself picks it. bw joins the folder onto APPDATA, HOME or
    XDG_CONFIG_HOME, and when that variable is empty (an agent's sandbox) the folder becomes relative: data.json lands
    in the working folder (HEI-18). Naming the same folder from the home folder keeps it where the person's own bw looks."""
    home = Path.home()
    if platform.system() == "Windows":
        return Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming") / "Bitwarden CLI"
    if platform.system() == "Darwin":
        return home / "Library" / "Application Support" / "Bitwarden CLI"
    return Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "Bitwarden CLI"


def child_env() -> dict[str, str]:
    """The environment for every program the script starts: no colours or prompts, bw's data folder named, and
    Homebrew's folders on PATH on a Mac, where the agent's shell may not have read its shellenv line yet."""
    env = {**os.environ, "NO_COLOR": "1", "GH_PROMPT_DISABLED": "1", "HOMEBREW_NO_AUTO_UPDATE": "1"}
    env.setdefault("BITWARDENCLI_APPDATA_DIR", str(bw_data_dir()))
    if platform.system() == "Darwin":
        env["PATH"] = os.pathsep.join([*BREW_DIRS, env.get("PATH", "")])
    return env


def start_line(command: str, folder: Path | None = None) -> str:
    """cmd's line for a window titled Heim that runs `command`. `start` takes a title only in quotes (an unquoted
    Heim is run as a program, HEI-327), and a list given to Popen would escape the quotes as \\" for cmd, so it is a string."""
    where = f' /D "{folder}"' if folder else ""
    return f'cmd /c start "Heim"{where} cmd /k {command}'


def heim_choices(found: list[dict], login: str) -> list[dict]:
    """The Heims to offer: the private ones (`kind: private` in the floor plan), else those on the person's own account."""
    private = [h for h in found if h.get("private")]
    return private or [h for h in found if h.get("owner", "").lower() == login.lower()]


# ---------------------------------------------------------------------------------------------
# The computer: real, or simulated from a state file. The steps only talk to this interface.
# ---------------------------------------------------------------------------------------------

class Computer:
    sim = False

    def __init__(self, dev_root: str | None):
        self.system = {"Windows": "windows", "Darwin": "mac"}.get(platform.system(), "linux")
        # Decision 48: C:/heim and ~/heim, unless this computer already keeps its repos elsewhere
        default = "C:/heim" if self.system == "windows" else str(Path.home() / "heim")
        self.dev_root = Path(dev_root or os.environ.get("HEIM_DEV_ROOT") or self.known_dev_root() or default)
        self.home = self.dev_root / ".heim-install"
        self.memory_file = self.home / "state.json"
        self.ran: list[str] = []

    # memory: what the script must remember before the Heim exists (a skip, the username)
    def memory(self) -> dict:
        try:
            return json.loads(self.memory_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def remember(self, **kv) -> None:
        m = self.memory()
        m.update(kv)
        self.home.mkdir(parents=True, exist_ok=True)
        self.memory_file.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")

    def refresh(self) -> None:
        pass

    def known_dev_root(self) -> str | None:
        """The dev_root an existing per-computer file names; a simulated computer has none."""
        return None

    def display_name(self, login: str) -> str:
        return login


class RealComputer(Computer):
    def __init__(self, dev_root: str | None, dry: bool):
        super().__init__(dev_root)
        self.dry = dry

    def known_dev_root(self) -> str | None:
        return dev_root_in(Path.home() / ".heimai" / "me.md")

    # -- running commands ----------------------------------------------------------------
    def which(self, name: str) -> str | None:
        found = shutil.which(name)
        if found:
            return found
        for d in KNOWN_DIRS.get(name, []):
            for ext in ("", ".exe", ".cmd"):
                p = Path(d) / f"{name}{ext}"
                if p.is_file():
                    return str(p)
        return None

    def out(self, cmd: list[str], cwd: Path | None = None) -> str | None:
        """Runs a reading command; its output, or None when it fails or is missing."""
        exe = self.which(cmd[0]) or cmd[0]
        try:
            r = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=60, cwd=cwd,
                               env=child_env())
        except (OSError, subprocess.TimeoutExpired):
            return None
        return r.stdout.strip() if r.returncode == 0 else None

    def act(self, cmd: list[str], cwd: Path | None = None, what: str = "") -> None:
        """Runs a changing command, or only records it with --dry."""
        line = " ".join(cmd)
        self.ran.append(line)
        if self.dry:
            return
        exe = self.which(cmd[0]) or cmd[0]
        r = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, cwd=cwd, stdin=subprocess.DEVNULL,
                           env=child_env())
        if r.returncode != 0:
            tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
            raise InstallError(f"{what or line} failed: {' / '.join(tail)}",
                               "Read the message; fix its cause (a network, a sign-in, a name taken), then run next again.")

    # -- probes --------------------------------------------------------------------------
    def permissions_ok(self) -> bool:
        return self.dev_root.is_dir()

    def package_manager_ok(self) -> bool:
        """Homebrew on a Mac (the Node part installs it before this script runs); not a question elsewhere."""
        return self.system != "mac" or self.which("brew") is not None

    def program(self, name: str) -> bool:
        if name == "pyyaml":
            try:
                import yaml  # noqa: F401
                return True
            except ImportError:
                return False
        return self.which(name) is not None

    def package_manager(self) -> str | None:
        return self.which("winget") if self.system == "windows" else self.which("brew")

    def bw_status(self) -> str | None:
        if not self.which("bw"):
            return None
        raw = self.out(["bw", "status"])
        try:
            return json.loads(raw or "{}").get("status")
        except ValueError:
            return None

    def bw_server(self) -> str | None:
        """The server the Bitwarden CLI is set to, when it has been set."""
        if not self.which("bw"):
            return None
        try:
            return json.loads(self.out(["bw", "status"]) or "{}").get("serverUrl")
        except ValueError:
            return None

    def bitwarden_app(self) -> bool:
        """Bitwarden's own app, which means the person has an account (finding 6, the Mac's first run)."""
        if self.system == "mac":
            return any(Path(p).is_dir() for p in ("/Applications/Bitwarden.app", Path.home() / "Applications" / "Bitwarden.app"))
        if self.system == "windows":
            return any(Path(os.path.expandvars(p)).is_file() for p in (
                r"%LOCALAPPDATA%\Programs\Bitwarden\Bitwarden.exe", r"%PROGRAMFILES%\Bitwarden\Bitwarden.exe"))
        return False

    def gh_login(self) -> str | None:
        if not self.which("gh"):
            return None
        return self.out(["gh", "api", "user", "--jq", ".login"])

    def display_name(self, login: str) -> str:
        return self.out(["gh", "api", "user", "--jq", ".name"]) or login

    def glass_installation(self, account: str) -> str | None:
        """HeimAI Glass on the account: `all`, `selected` or `none`; None when GitHub cannot be asked."""
        raw = self.out(["gh", "api", "/user/installations", "--paginate", "--jq", ".installations[]"
                        f' | select(.app_slug == "{GLASS_APP}" and (.account.login | ascii_downcase) == "{account.lower()}")'
                        " | .repository_selection"])
        if raw is None:
            return None
        return raw.splitlines()[0] if raw else "none"

    def github_user_exists(self, user: str) -> bool:
        try:
            with urllib.request.urlopen(f"https://api.github.com/users/{user}", timeout=15) as r:
                return r.status == 200
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            raise InstallError(f"GitHub answered {e.code} when the username was checked",
                               "Wait a minute (GitHub limits unsigned checks) and run next again.")
        except OSError:
            raise InstallError("GitHub could not be reached", "Check the internet connection, then run next again.")

    def git_ready(self) -> bool:
        helper = self.out(["git", "config", "--global", "--get-all", "credential.https://github.com.helper"]) or ""
        name = self.out(["git", "config", "--global", "user.name"])
        email = self.out(["git", "config", "--global", "user.email"])
        return "gh" in helper and bool(name) and bool(email)

    def find_heims(self) -> list[dict]:
        """The repos with a floor plan on the person's account and in their organisations' (FR7), in one query per 100."""
        jq = (".data.viewer.repositories.nodes[] | select((.isArchived or .isTemplate) | not)"
              " | select(.plan2 != null or .plan1 != null)"
              " | {full: .nameWithOwner, owner: .owner.login,"
              ' private: (((.plan2.text // .plan1.text) // "") | test("(?m)^kind:\\\\s*private"))} | @json')
        raw = self.out(["gh", "api", "graphql", "--paginate", "-f", f"query={HEIMS_QUERY}", "--jq", jq])
        found = []
        for line in (raw or "").splitlines():
            try:
                found.append(json.loads(line))
            except ValueError:
                pass
        return found

    def repo_exists(self, full: str) -> bool:
        return self.out(["gh", "repo", "view", full, "--json", "name"]) is not None

    def clone_path(self, login: str, name: str) -> Path:
        return self.dev_root / login / name

    def heim_written(self, path: Path) -> bool:
        f = first_run_file(path)
        return bool(f and "(heim-install" in f.read_text(encoding="utf-8"))

    def heim_cloned(self, path: Path) -> bool:
        return (path / ".heimai").is_dir() or (path / "heim.yaml").is_file()

    # -- actions -------------------------------------------------------------------------
    def make_dev_root(self) -> None:
        """The `permissions` step: the folder only. No rule is written into Claude Code's settings (story 1.2), and the
        open rules an older installer wrote there are taken away (remove_open_rules)."""
        self.ran.append(f"mkdir {self.dev_root}")
        if not self.dry:
            self.dev_root.mkdir(parents=True, exist_ok=True)
        removed = remove_open_rules(Path.home() / ".claude" / "settings.json", dry=self.dry)
        if removed:
            self.ran.append(f"removed the older installer's open rules from ~/.claude/settings.json: {', '.join(removed)}")

    def install(self, name: str) -> None:
        if name == "pyyaml":
            self.pip_install("pyyaml", "PyYAML")
            # A user site made by this install is not on sys.path yet, so `programs` would print once more (2026-12-13)
            if not self.dry:
                site.addsitedir(site.getusersitepackages())
                importlib.invalidate_caches()
            return
        win, brew = INSTALL[name]
        if self.system == "windows":
            self.act(["winget", "install", "--id", win, "-e", "--accept-source-agreements",
                      "--accept-package-agreements"], what=name)
        else:
            self.act(["brew", "install", brew], what=name)

    def pip_install(self, requirement: str, what: str) -> None:
        pip = [sys.executable, "-m", "pip", "install", "--user", requirement]
        try:
            self.act(pip, what=what)
        except InstallError as e:
            # Homebrew's Python (and newer Linux ones) refuse --user installs as "externally managed" (PEP 668;
            # found on a clean Mac, 2026-12-15). A package in the user's own site cannot break the system's Python.
            if "externally" not in str(e).lower():
                raise
            self.act(pip + ["--break-system-packages"], what=what)

    def bw_config_server(self, url: str) -> None:
        self.act(["bw", "config", "server", url], what="Bitwarden's server")

    def open_window(self, command: str) -> None:
        self.ran.append(f"open a window: {command}")
        if self.dry:
            return
        if self.system == "windows":
            subprocess.Popen(start_line(command), env=child_env())
        elif self.system == "mac":
            subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{command}"'])
        else:
            raise InstallError("No window could be opened on this system", f"Ask the person to run `{command}` in a terminal.")

    def open_url(self, url: str) -> None:
        """An address the person acts on, in their own browser, where their saved passwords are."""
        self.ran.append(f"open {url}")
        if not self.dry:
            webbrowser.open(url)

    def launch_session(self, folder: Path, prompt: str) -> bool:
        """Starts Claude Code in `folder` in a window of its own; False when the claude command is not on this computer."""
        self.ran.append(f"open a session in {folder.as_posix()}: claude \"{prompt}\"")
        if self.dry:
            return True
        if not self.which("claude"):
            return False
        if self.system == "windows":
            subprocess.Popen(start_line(f'claude "{prompt.replace(chr(34), chr(39))}"', folder), env=child_env())
        elif self.system == "mac":
            script = f"cd '{folder}' && claude '{prompt}'"
            subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{script}"'])
        else:
            return False
        return True

    def gh_auth_login(self, on_code) -> None:
        # `workflow`, so the Heim's Watchdog can be pushed (every Heim has its Watchdog, 2026-12-20)
        cmd = ["gh", "auth", "login", "--web", "--hostname", "github.com", "--git-protocol", "https", "--scopes", "workflow"]
        self.ran.append(" ".join(cmd))
        if self.dry:
            on_code("XXXX-XXXX", "https://github.com/login/device")
            return
        p = subprocess.Popen([self.which("gh") or "gh", *cmd[1:]], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env=child_env())
        code = url = None
        lines: list[str] = []
        for raw in p.stdout:  # gh prints the code and the address, then waits for the browser
            line = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
            lines.append(line)
            # gh writes "one-time code: XXXX-XXXX", and from 2.107 "One-time code (XXXX-XXXX) copied to clipboard"
            # (found on a clean Mac, 2026-12-15: the old pattern missed it and the step waited for ever)
            m = re.search(r"one-time code[^A-Z0-9]*([A-Z0-9]{4}-[A-Z0-9]{4})", line, re.I)
            code = m.group(1) if m else code
            m = re.search(r"(https://github\.com/login/device\S*)", line)
            url = m.group(1) if m else url
            if code and url:
                on_code(code, url)
                code = "shown"
        if p.wait(timeout=900) != 0:
            raise InstallError(f"GitHub's sign-in did not finish: {' / '.join(lines[-2:])}",
                               "Run next again for a new code; a code is valid for 15 minutes.")

    def gh_setup_git(self, login: str) -> None:
        self.act(["gh", "auth", "setup-git"], what="git's sign-in through gh")
        raw = self.out(["gh", "api", "user", "--jq", "[.id, .login, .name] | @tsv"]) or ""
        uid, ghlogin, name = (raw.split("\t") + ["", "", ""])[:3]
        if not self.out(["git", "config", "--global", "user.name"]):
            self.act(["git", "config", "--global", "user.name", name or ghlogin or login])
        if not self.out(["git", "config", "--global", "user.email"]):
            self.act(["git", "config", "--global", "user.email", f"{uid}+{ghlogin or login}@users.noreply.github.com"])

    def clone(self, full: str, path: Path) -> None:
        if self.heim_cloned(path):
            return
        if not self.dry:
            path.parent.mkdir(parents=True, exist_ok=True)
        self.act(["gh", "repo", "clone", full, str(path)], what=f"Cloning {full}")

    def create_heim(self, login: str, name: str, person: str, language: str) -> Path:
        full = f"{login}/{name}"
        path = self.clone_path(login, name)
        if not self.repo_exists(full):
            self.act(["gh", "repo", "create", full, "--private", "--template", TEMPLATE,
                      "--description", f"{person}'s Heim"], what=f"Creating {full}")
        if not (path / ".heimai").is_dir():
            path.parent.mkdir(parents=True, exist_ok=True) if not self.dry else None
            for attempt in range(12):  # a repo from a template fills in a few seconds after it is made
                try:
                    self.act(["gh", "repo", "clone", full, str(path)], what=f"Cloning {full}")
                except InstallError:
                    if attempt == 11:
                        raise
                    time.sleep(5)
                    continue
                if self.dry or (path / ".heimai").is_dir():
                    break
                shutil.rmtree(path, ignore_errors=True)
                time.sleep(5)
        return path

    def commit_heim(self, path: Path, message: str) -> None:
        self.act(["git", "add", "-A"], cwd=path)
        if self.out(["git", "diff", "--cached", "--name-only"], cwd=path):
            self.act(["git", "commit", "-m", message], cwd=path)
            self.act(["git", "push"], cwd=path, what="Pushing the Heim")

    def write_heim(self, path: Path, lines: list[str], person: str, login: str, language: str, message: str,
                   agents: list[str]) -> None:
        self.ran.append(f"write the installation into {path}/.heimai/tasks/first-run.md; commit; push")
        if self.dry:
            return
        write_floor_plan(path, person, agents)
        write_first_run(path, lines)
        write_computer_file(self, path, login, person, language)
        self.commit_heim(path, message)

    def existing_heim(self, path: Path, login: str, person: str, language: str) -> None:
        """A Heim the person already has: only the per-computer file, when this computer has none."""
        self.ran.append(f"the per-computer file for {path}, when there is none")
        if not self.dry:
            write_computer_file(self, path, login, person, language)

    def sources(self) -> Path:
        """heim-sync's sources: HEIM_SOURCES, a HeimAI already on this computer, else HeimAI cloned (decision 48)."""
        if os.environ.get("HEIM_SOURCES"):
            return Path(os.environ["HEIM_SOURCES"])
        for repo in (self.dev_root / "Heim" / "HeimAI", self.dev_root / "whiteport-collective" / "HeimAI"):
            if (repo / "agents" / "heim").is_dir():
                return repo / "agents"
        repo = self.dev_root / "whiteport-collective" / "HeimAI"
        self.clone(HEIMAI, repo)
        return repo / "agents"

    def sync(self, path: Path) -> None:
        """heim-sync into the Heim: the agents, and the user-level pointers that make /idun work from any folder.

        A Heim that already has its agents keeps them: it is synced from its own copy, which writes the pointers and
        changes no agent, and each source's `.source` is put back as it was. Synced from the released HeimAI, a Heim
        whose agents came from a newer source (HeimAI-Dev) would have them rolled back and pushed (found 2026-12-20: a person's Heim
        had agents three days newer than the release)."""
        own = own_agents(path)
        src = own or self.sources()
        self.act([sys.executable, str(src / "heim" / "tools" / "heim-sync" / "sync.py"), "run", "--yes",
                  "--heim", str(path), "--from", str(src)], what="heim-sync")
        if own and not self.dry:
            kept = [p.relative_to(path).as_posix() for p in sorted(own.glob("*/.source"))]
            if kept:
                self.act(["git", "checkout", "--", *kept], cwd=path, what="Keeping where the agents came from")
        self.add_watchdog(path)
        if not self.dry:
            self.commit_heim(path, "heim-sync: the agents, at the installation")

    def add_watchdog(self, path: Path) -> None:
        """The Watchdog from HeimAI's template, in a Heim that has none (a Heim made from the template has it already):
        every Heim has it, whatever it is for (decided 2026-12-20). Left out, and said, when
        the sign-in may not push a workflow, so the agents' commit is never refused for it."""
        wf = path / ".github" / "workflows" / WATCHDOG
        if wf.exists():
            return
        self.ran.append(f"the Watchdog from {TEMPLATE} into {path.as_posix()}, when it has none")
        if self.dry:
            return
        head = self.out(["gh", "api", "-i", "user"]) or ""
        scopes = next((l.split(":", 1)[1] for l in head.splitlines() if l.lower().startswith("x-oauth-scopes:")), "")
        if "workflow" not in scopes:
            self.ran.append("the Watchdog left out: the GitHub sign-in may not push workflows (gh auth refresh -s workflow)")
            return
        text = self.out(["gh", "api", f"repos/{TEMPLATE}/contents/.github/workflows/{WATCHDOG}", "-H", "Accept: application/vnd.github.raw"])
        if not text:
            self.ran.append("the Watchdog left out: the template could not be read")
            return
        wf.parent.mkdir(parents=True, exist_ok=True)
        wf.write_text(text + "\n", encoding="utf-8")

    def machine(self):
        """The machine tool, which reads the tools' `packages:` and installs them: beside this script in the npm
        package, beside its folder in a checkout."""
        for d in (HERE, HERE.parent / "machine"):
            if (d / "machine.py").is_file():
                sys.path.insert(0, str(d))
                return importlib.import_module("machine")
        raise InstallError("The machine tool is missing beside the installer", "Reinstall it: npx heimai@latest next --json.")

    def packages_for(self, agents: list[str]) -> list[str]:
        return self.machine().packages_for(agents, self.sources(), self.system)

    def package_present(self, spec: str) -> bool:
        return self.machine().present(spec, self.system)

    def install_package(self, spec: str) -> None:
        m = self.machine()
        self.ran.append(m.label(spec))
        if self.dry:
            return
        window = m.window_command(spec)
        if window:  # it asks for the computer's password, which only the person types
            self.open_window(window)
            wait_for(self, lambda: m.present(spec, self.system), "tools", 1800)
            return
        m.install(spec, self.system)

    def tick_glass(self, path: Path) -> None:
        self.ran.append(f"tick 'Sign in to the glass' in {path}; commit; push")
        if self.dry:
            return
        f = first_run_file(path)
        if f:
            f.write_text(f.read_text(encoding="utf-8").replace("- [ ] Sign in to the glass", "- [x] Sign in to the glass"),
                         encoding="utf-8")
            self.commit_heim(path, "heim-install: signed in to the glass")


HEIMS_QUERY = ("query($endCursor: String) { viewer { repositories(first: 100, after: $endCursor, "
               "ownerAffiliations: [OWNER, ORGANIZATION_MEMBER]) { pageInfo { hasNextPage endCursor } nodes { "
               "nameWithOwner isArchived isTemplate owner { login } "
               'plan2: object(expression: "HEAD:.heimai/heimai.yaml") { ... on Blob { text } } '
               'plan1: object(expression: "HEAD:heim.yaml") { ... on Blob { text } } } } } }')


class SimComputer(Computer):
    """A made-up computer read from a JSON state file; every action changes the file instead."""
    sim = True

    def __init__(self, path: str, auto_person: bool, wait: int):
        self.path = Path(path)
        self.state = json.loads(self.path.read_text(encoding="utf-8"))
        super().__init__(self.state.get("dev_root"))
        self.system = self.state.get("os", "windows")
        self.auto, self.wait = auto_person, wait

    def refresh(self) -> None:
        self.state = json.loads(self.path.read_text(encoding="utf-8"))

    def save(self) -> None:
        self.path.write_text(json.dumps(self.state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def memory(self) -> dict:
        return self.state.setdefault("memory", {})

    def remember(self, **kv) -> None:
        self.memory().update(kv)
        self.save()

    def log(self, line: str) -> None:
        self.ran.append(line)
        self.state.setdefault("ran", []).append(line)
        self.save()

    def failing(self, step: str) -> None:
        """A preset may make a step fail once, to try the agent's handling of errors."""
        f = self.state.get("fail", {}).pop(step, None)
        if f:
            self.save()
            raise InstallError(f["error"], f["fix"])

    def until(self, test, what: str) -> None:
        """Waits for the person: at once with --auto-person, else until `person` writes it."""
        if test():
            return
        if self.auto:
            act_as_person(self, what)
            return
        end = time.time() + self.wait
        while time.time() < end:
            time.sleep(0.5)
            self.refresh()
            if test():
                return
        raise InstallError(f"The person's part at {what} did not come within {self.wait} seconds",
                           f"Simulate it with `install.py --sim {self.path} person {what}`, then run next again.")

    # probes
    def permissions_ok(self) -> bool:
        return bool(self.state.get("permissions"))

    def package_manager_ok(self) -> bool:
        return self.system != "mac" or bool(self.state.get("package_manager", True))

    def program(self, name: str) -> bool:
        if name == "python":
            return bool(self.state.get("python", True))
        return bool(self.state.get("programs", {}).get(name))

    def package_manager(self) -> str | None:
        return ("winget" if self.system == "windows" else "brew") if self.state.get("package_manager", True) else None

    def bw_status(self) -> str | None:
        b = self.state.get("bitwarden", {})
        return b.get("status", "unauthenticated") if b.get("installed") else None

    def bw_server(self) -> str | None:
        return self.state.get("bitwarden", {}).get("server")

    def bitwarden_app(self) -> bool:
        return bool(self.state.get("bitwarden", {}).get("app"))

    def gh_login(self) -> str | None:
        return self.state.get("gh_auth")

    def github_user_exists(self, user: str) -> bool:
        return user == self.state.get("github", {}).get("account")

    def display_name(self, login: str) -> str:
        return self.state.get("person_name") or login

    def glass_installation(self, account: str) -> str | None:
        return self.state.get("glass", {}).get("installation")

    def git_ready(self) -> bool:
        return bool(self.state.get("git", {}).get("ready"))

    def find_heims(self) -> list[dict]:
        self.log("gh api graphql: the repos with a floor plan, the person's and their organisations'")
        return self.state.get("github_heims", [])

    def repo_exists(self, full: str) -> bool:
        return bool(self.state.get("heim", {}).get("repo"))

    def clone_path(self, login: str, name: str) -> Path:
        return self.dev_root / login / name

    def heim_written(self, path: Path) -> bool:
        h = self.state.get("heim", {})
        return bool(h.get("cloned") and h.get("written"))

    def heim_cloned(self, path: Path) -> bool:
        return bool(self.state.get("heim", {}).get("cloned"))

    # actions
    def make_dev_root(self) -> None:
        self.failing("permissions")
        self.state["permissions"] = True
        self.log(f"mkdir {self.dev_root.as_posix()}")

    def install(self, name: str) -> None:
        self.failing("programs")
        if name != "pyyaml" and self.system == "windows":
            self.until(lambda: self.state.get("person", {}).get("admin"), "programs")
        win, brew = INSTALL.get(name, ("", ""))
        if name == "bw":
            self.state.setdefault("bitwarden", {}).update(installed=True, status="unauthenticated")
        else:
            self.state.setdefault("programs", {})[name] = True
        cmd = (f"winget install --id {win} -e" if self.system == "windows" else f"brew install {brew}") if win else "pip install --user pyyaml"
        self.log(cmd)

    def bw_config_server(self, url: str) -> None:
        self.state.setdefault("bitwarden", {})["server"] = url
        self.log(f"bw config server {url}")

    def open_window(self, command: str) -> None:
        self.log(f"open a window: {command}")

    def open_url(self, url: str) -> None:
        self.log(f"open {url}")

    def launch_session(self, folder: Path, prompt: str) -> bool:
        self.log(f"open a session in {folder.as_posix()}: claude \"{prompt}\"")
        return self.state.get("claude_cli", True)

    def gh_auth_login(self, on_code) -> None:
        self.failing("github-auth")
        self.log("gh auth login --web --hostname github.com --git-protocol https --scopes workflow")
        on_code("WDJB-MJHT", "https://github.com/login/device")
        self.until(lambda: self.state.get("gh_auth"), "github-auth")

    def gh_setup_git(self, login: str) -> None:
        self.state.setdefault("git", {})["ready"] = True
        self.log("gh auth setup-git; git config --global user.name/user.email (noreply)")

    def clone(self, full: str, path: Path) -> None:
        h = self.state.setdefault("heim", {})
        h.update(cloned=True, existing=full)
        self.log(f"gh repo clone {full} {path.as_posix()}")

    def create_heim(self, login: str, name: str, person: str, language: str) -> Path:
        self.failing("heim")
        h = self.state.setdefault("heim", {})
        if not h.get("repo"):
            h["repo"] = True
            self.log(f"gh repo create {login}/{name} --private --template {TEMPLATE}")
        if not h.get("cloned"):
            h["cloned"] = True
            self.log(f"gh repo clone {login}/{name} {self.clone_path(login, name).as_posix()}")
        return self.clone_path(login, name)

    def write_heim(self, path: Path, lines: list[str], person: str, login: str, language: str, message: str,
                   agents: list[str]) -> None:
        h = self.state.setdefault("heim", {})
        h.update(written=True, first_run=lines, woken=agents)
        self.computer_file(path, login, person, language)
        self.log(f"write the installation into {path.as_posix()}/.heimai/tasks/first-run.md; the per-computer file; commit; push")

    def existing_heim(self, path: Path, login: str, person: str, language: str) -> None:
        self.computer_file(path, login, person, language)
        self.log(f"the per-computer file for {path.as_posix()}, when there is none")

    def computer_file(self, path: Path, login: str, person: str, language: str) -> None:
        """What ~/.heimai/me.md would hold, never overwritten, as write_computer_file does."""
        self.state.setdefault("me", {"user": login.lower(), "name": person, "language": language, "private": path.as_posix()})
        self.save()

    def sync(self, path: Path) -> None:
        self.failing("sync")
        self.log(f"gh repo clone {HEIMAI} {(self.dev_root / 'whiteport-collective' / 'HeimAI').as_posix()}")
        self.log(f"heim-sync run --yes --heim {path.as_posix()}: the agents and the user-level pointers; the Watchdog when it has none; commit; push")

    def packages_for(self, agents: list[str]) -> list[str]:
        table = self.state.get("agent_packages", {})
        out: list[str] = []
        for a in agents:
            for spec in table.get(a, {}).get(self.system, []):
                if spec not in out:
                    out.append(spec)
        return out

    def package_present(self, spec: str) -> bool:
        return spec in self.state.get("installed_packages", [])

    def install_package(self, spec: str) -> None:
        self.failing("tools")
        self.state.setdefault("installed_packages", []).append(spec)
        self.log(spec)

    def tick_glass(self, path: Path) -> None:
        h = self.state.setdefault("heim", {})
        h["first_run"] = [l.replace("- [ ] Sign in", "- [x] Sign in") for l in h.get("first_run", [])]
        self.log("tick 'Sign in to the glass' in first-run.md; commit; push")


def act_as_person(c: SimComputer, step: str, username: str | None = None) -> None:
    """The person's part at a step, in the simulation."""
    s = c.state
    if step == "homebrew":
        s["package_manager"] = True
    elif step == "programs":
        s.setdefault("person", {})["admin"] = True
    elif step == "bitwarden":
        s.setdefault("bitwarden", {})["status"] = "locked"
    elif step == "github":  # the sign-up: the account gets the username the person chooses
        s.setdefault("github", {})["account"] = (username or s.get("github", {}).get("account")
                                                 or s.get("person", {}).get("username") or "alex-berg")
    elif step == "github-auth":
        s["gh_auth"] = s.get("github", {}).get("account") or c.memory().get("github_user") or "alex-berg"
    elif step == "glass":
        s.setdefault("glass", {})["app"] = True
    else:
        raise InstallError(f"No part for the person at {step}",
                           "The person acts at: homebrew, programs, bitwarden, github, github-auth, glass.")
    c.save()


# ---------------------------------------------------------------------------------------------
# Files written into the person's Heim once it exists
# ---------------------------------------------------------------------------------------------

def short_path(path: str) -> str:
    """Windows' 8.3 form of a path (C:\\Users\\USERNA~1\\...), plain ASCII; the path itself when there is none."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.windll.kernel32.GetShortPathNameW(path, buf, 1024)
        return buf.value if 0 < n < 1024 else path
    except (AttributeError, OSError):
        return path


def first_run_file(heim: Path) -> Path | None:
    tasks = heim / ".heimai" / "tasks"
    for f in sorted(tasks.rglob("*.md")) if tasks.is_dir() else []:
        head = f.read_text(encoding="utf-8")[:400]
        if head.startswith("---") and re.search(r"^kind:\s*first-run", head, re.M):
            return f
    return None


def install_lines(c: Computer, login: str, name: str) -> list[str]:
    bw = c.memory().get("bitwarden")
    return [
        f"  - [x] Installed: git, the GitHub CLI and Python (heim-install, {today()})",
        "  - [x] Bitwarden skipped for now" if bw == "skipped" else "  - [x] Bitwarden for the keys",
        f"  - [x] The GitHub account `{login}`",
        "  - [x] Claude's access to GitHub",
        f"  - [x] This Heim created, `{login}/{name}`",
        "  - [ ] Sign in to the glass at heim.heimai.org",
    ]


def write_first_run(heim: Path, lines: list[str]) -> None:
    """The installation as the first sub-steps of the first step; a minimal list when there is none yet."""
    f = first_run_file(heim)
    if f is None:
        f = heim / ".heimai" / "tasks" / "first-run.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("---\nkind: first-run\nsteps: [setup]\n---\n# First run\n\n- [ ] Heim setup `/idun`\n"
                     "  Idun sets up the Heim with you, starting with moving home what you already have.\n"
                     + "\n".join(lines) + "\n", encoding="utf-8")
        return
    text = f.read_text(encoding="utf-8").splitlines()
    if lines[0] in text or any("(heim-install" in l for l in text):
        return  # written already
    i = next((n for n, l in enumerate(text) if l.startswith("- [")), None)
    if i is None:
        text += ["", "- [ ] Heim setup `/idun`", *lines]
    else:
        j = i + 1
        while j < len(text) and text[j].startswith("  ") and not text[j].lstrip().startswith("- ["):
            j += 1  # past the step's own text, to its first sub-step
        text[j:j] = lines
    f.write_text("\n".join(text) + "\n", encoding="utf-8")


# The rules the installer before npx heimai wrote into Claude Code's global settings (heim-install 0.1.0 to HEI-329):
# git, gh and the package manager in any folder, and reading and editing the whole projects folder, without a prompt,
# kept after the installation. An agent reading it on a new Mac called it a way around the prompts, and it was
# (2026-12-20: "Vi måste ta bort de där stjärnorna som sätter inga begränsningar", We must remove those stars that
# set no limits). Only these shapes are taken away; every other rule stays.
OPEN_RULE = re.compile(r"^(?:(?:Bash|PowerShell)\((?:git|gh|brew install|winget install|\S*heim-install(?:\.cmd)?) \*\)"
                       r"|(?:Read|Edit)\((?://[a-z])?[^()]*/heim/\*\*\))$")


def remove_open_rules(settings: Path, dry: bool = False) -> list[str]:
    """Takes the older installer's open rules out of `permissions.allow` in Claude Code's settings, with a copy of the
    file beside it first; the rules taken out, none when there were none or the file cannot be read."""
    try:
        data = json.loads(settings.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    allow = (data.get("permissions") or {}).get("allow")
    if not isinstance(allow, list):
        return []
    gone = [r for r in allow if isinstance(r, str) and OPEN_RULE.match(r)]
    if gone and not dry:
        shutil.copy2(settings, settings.with_name(settings.name + ".before-heimai"))
        data["permissions"]["allow"] = [r for r in allow if r not in gone]
        settings.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return gone


def own_agents(path: Path) -> Path | None:
    """The Heim's own synced agents folder, when it has one with heim-sync in it; None for a Heim that has none yet."""
    for d in (path / ".heimai" / "agents", path / "agents"):
        if (d / "heim" / "tools" / "heim-sync" / "sync.py").is_file():
            return d
    return None


def write_floor_plan(heim: Path, person: str, agents: list[str] | None = None) -> None:
    """The name, and the agents what Heim is for brings, added to `agents_woken:` so heim-sync copies them."""
    f = heim / ".heimai" / "heimai.yaml"
    if not f.is_file():
        return
    t = f.read_text(encoding="utf-8")
    t = re.sub(r"^name: My Heim\b.*$", f"name: {person}'s Heim", t, count=1, flags=re.M)
    t = re.sub(r"^description: A Heim made from HeimAI's template.*$", f"description: {person}'s own Heim", t, count=1, flags=re.M)
    m = re.search(r"^agents_woken:\s*\[(.*?)\]", t, re.M)
    if agents and m:
        woken = [a.strip() for a in m.group(1).split(",") if a.strip()]
        woken += [a for a in agents if a not in woken]
        t = t[:m.start()] + f"agents_woken: [{', '.join(woken)}]" + t[m.end():]
    f.write_text(t, encoding="utf-8")


def dev_root_in(me: Path) -> str | None:
    """The `dev_root:` line of a per-computer file, if there is one."""
    try:
        m = re.search(r"^dev_root:\s*(\S.*?)\s*$", me.read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return os.path.expanduser(m.group(1)) if m else None


def write_computer_file(c: Computer, heim: Path, login: str, person: str, language: str) -> None:
    f = Path.home() / ".heimai" / "me.md"
    if f.exists():  # never overwritten; a person with one already has a Heim
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# Who sits at this computer\n\nOne file per computer, outside every repo. It says only who the person is "
                 "and where their own Heim is.\n\n"
                 f"user: {login.lower()}\ngithub: {login}\nname: {person}\nlanguage: {language}\n"
                 f"private: {heim.as_posix()}\ndev_root: {c.dev_root.as_posix()}\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------
# The steps
# ---------------------------------------------------------------------------------------------

def missing_programs(c: Computer) -> list[str]:
    return [p for p in ("git", "gh", "pyyaml") if not c.program(p)]


def login_of(c: Computer) -> str | None:
    return c.gh_login() or c.memory().get("github_user")


def purpose_agents(m: dict) -> list[str]:
    out: list[str] = []
    for q in m.get("purpose") or []:
        for p in PURPOSE_ALIASES.get(q, [q]):
            out += [a for a in PURPOSES.get(p, []) if a not in out and a not in NOT_YET]
    return out


def first_name_slug(person: str) -> str:
    """The first word of a person's name as lowercase ASCII ("Åsa Berg" is "asa"); empty when nothing is left."""
    word = (person.split() or [""])[0]
    ascii_word = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_word.lower())


def heim_name(c: Computer, login: str, person: str | None = None) -> str:
    """The Heim's repo name: the one chosen and remembered, else `<first name>-heim`, else `<login>-heim` when
    the first name is not given, is the login, or is taken by another repo (HEI-140)."""
    chosen = c.memory().get("heim_repo")
    if chosen:
        return chosen
    legacy = f"{login.lower()}-heim"
    if c.repo_exists(f"{login}/{legacy}") and c.heim_written(c.clone_path(login, legacy)):
        return legacy
    first = first_name_slug(person if person is not None else c.display_name(login))
    if not first or f"{first}-heim" == legacy:
        return legacy
    name = f"{first}-heim"
    if c.repo_exists(f"{login}/{name}") and not c.heim_written(c.clone_path(login, name)):
        return legacy
    return name


def heim_path(c: Computer) -> Path:
    """Where the person's Heim is on this computer: an existing one at <dev root>/<owner>/<repo> (decision 48)."""
    existing = c.memory().get("heim_existing")
    if existing:
        owner, repo = existing.split("/", 1)
        return c.dev_root / owner / repo
    login = c.gh_login() or c.memory().get("github_user") or "<username>"
    return c.clone_path(login, heim_name(c, login))


def done(c: Computer, step: str) -> bool:
    m = c.memory()
    if step == "welcome":
        return bool(m.get("started"))
    if step == "homebrew":
        return c.package_manager_ok()
    if step == "python":
        return c.program("python") if c.sim else True  # this script runs on it; the Node part installs it
    if step == "purpose":
        return "purpose" in m
    if step == "permissions":
        return c.permissions_ok()
    if step == "programs":
        return not missing_programs(c)
    if step == "bitwarden":
        return m.get("bitwarden") == "skipped" or c.bw_status() in ("locked", "unlocked")
    if step == "github":
        return bool(c.gh_login() or m.get("github_user"))
    if step == "github-auth":
        return bool(c.gh_login()) and c.git_ready()
    if step == "heim":
        login = c.gh_login()
        if not login:
            return False
        if m.get("heim_existing"):
            return c.heim_cloned(heim_path(c))
        return c.repo_exists(f"{login}/{heim_name(c, login)}") and c.heim_written(c.clone_path(login, heim_name(c, login)))
    if step == "sync":
        return bool(m.get("synced"))
    if step == "glass":
        return bool(m.get("glass_seen"))
    if step == "tools":
        return bool(m.get("tools_done")) or not purpose_agents(m)
    if step == "move-in":
        return m.get("move_in") in ("yes", "no")
    raise ValueError(step)


def screen(c: Computer, state: str, *, say: str, you: str | None = None, open_url: str | None = None,
           code: str | None = None, ask: str | None = None, run: str | None = None,
           choices: list[dict] | None = None, options: list[dict] | None = None, step: str | None = None) -> dict:
    """A screen line. `run` is one command; where the person's answer decides, `choices` holds one per answer."""
    s = {"schema": SCHEMA, "step": step or state.removesuffix("-you"), "state": state,
         "page": (f"{PAGES}#{state}" + (f"?code={code}" if code else "")) if state != "done" else GLASS, "say": say}
    for k, v in (("you", you), ("open", open_url), ("code", code), ("ask", ask), ("run", run), ("choices", choices),
                 ("options", options)):
        if v:
            s[k] = v
    return s


def command(c: Computer, args: str) -> str:
    """The exact command line the agent runs next: always the installer itself (story 1.2)."""
    flags = ""
    if isinstance(c, SimComputer):
        flags = f" --sim {c.path.as_posix()}" + (" --auto-person" if c.auto else "")
    elif getattr(c, "dry", False):
        flags = " --dry"
    return f"{RUN}{flags} {args} --json"


def welcome_screen(c: Computer) -> dict:
    """What Heim does for the person and whether to start, in their language (FR1)."""
    t = words()
    w, a = t.get("welcome", {}), t.get("agent", {})
    say = " ".join(x for x in (w.get("why"), a.get("about"), a.get("plan")) if x) or "Heim gives you and your AI agents a shared home."
    return screen(c, "welcome", say=say, ask=a.get("ask", "Shall I get started?"),
                  choices=[{"answer": "yes", "run": command(c, "do welcome --yes")},
                           {"answer": "no", "run": command(c, "do welcome --no")}])


def bitwarden_screen(c: Computer) -> dict:
    m = c.memory()
    account = "has" if c.bitwarden_app() else m.get("bitwarden_account")
    if m.get("bitwarden") == "chosen" and c.bw_status() == "unauthenticated":
        return bitwarden_you(c, account)
    skip = {"answer": "skip for now", "run": command(c, "do bitwarden --skip")}
    if account is None:
        return screen(c, "bitwarden", say="Bitwarden keeps your keys and passwords safe, so no agent ever needs to see them. "
                      "You can skip it for now and add it before the first key.",
                      ask="Do you already have a Bitwarden account, or shall we make one?",
                      choices=[{"answer": "I have one", "run": command(c, "do bitwarden --account has")},
                               {"answer": "make one", "run": command(c, "do bitwarden --account new")}, skip])
    known = c.bw_server()
    if known:  # the CLI is already set to a server: it is not asked again
        name = next((k for k, v in BW_SERVERS.items() if v.rstrip("/") == known.rstrip("/")), "com")
        return screen(c, "bitwarden", say="Bitwarden is already on this computer; now you log in.",
                      run=command(c, f"do bitwarden --server {name}"))
    say = ("Bitwarden is already on this computer, so you log in with the account you have." if c.bitwarden_app()
           else "Bitwarden keeps your keys and passwords safe.")
    ask = ("Is your Bitwarden account on bitwarden.com or on bitwarden.eu? It is the address you log in at."
           if account == "has" else "Shall your Bitwarden account live in the US (bitwarden.com) or in the EU (bitwarden.eu)?")
    return screen(c, "bitwarden", say=say, ask=ask,
                  choices=[{"answer": "bitwarden.com", "run": command(c, "do bitwarden --server com")},
                           {"answer": "bitwarden.eu", "run": command(c, "do bitwarden --server eu")}, skip])


def bitwarden_you(c: Computer, account: str | None) -> dict:
    server = BW_SERVERS.get(c.memory().get("bitwarden_server") or "com", BW_SERVERS["com"])
    if account == "has":  # "log in", never "create an account", to a person who has one (FR6)
        return screen(c, "bitwarden-you", say="Bitwarden's window opens, where you log in with the account you have.",
                      you="Log in with your email and master password in the Bitwarden window.")
    return screen(c, "bitwarden-you", say="Bitwarden's sign-up opens in your browser, and its window beside it.",
                  you="Create your Bitwarden account and master password on the page, then log in with them in the Bitwarden window.",
                  open_url=f"{server}/#/register")


def next_screen(c: Computer) -> dict:
    """The first step not done, as the screen to show and what to run."""
    m = c.memory()
    prelude = shared()
    for step in STEPS:
        if done(c, step):
            continue
        if step == "welcome":
            return welcome_screen(c)
        if step == "homebrew":
            p = prelude["homebrew-you"]
            return screen(c, "homebrew-you", say=p["say"], you=p["you"], run=command(c, "do homebrew"))
        if step == "python":
            return screen(c, "python", say=prelude["python"]["say"], run=command(c, "do python"))
        if step == "purpose":
            return screen(c, "purpose", say="Heim can also set up the programs for what you want to do with it.",
                          ask="What do you want Heim for? Choose any of these, or none; you can add the rest later.",
                          options=[{"answer": PURPOSE_NAMES[k], "value": k} for k in PURPOSES],
                          run=command(c, "do purpose --for <purposes>"))
        if step == "permissions":
            return screen(c, "permissions", say=f"Making the folder your projects live in, {c.dev_root.as_posix()}. "
                          "The installation needs no other permission from you than to run npx heimai.",
                          run=command(c, "do permissions"))
        if step == "programs":
            # What it is for, not how it works: no file names or libraries (2026-12-03; install.md)
            return screen(c, "programs", say="Installing the programs needed to save your files and connect them to GitHub.",
                          run=command(c, "do programs"))
        if step == "bitwarden":
            return bitwarden_screen(c)
        if step == "github":
            if m.get("github_signup"):
                return screen(c, "github-you", say="GitHub is where your Heim will live, private to you.",
                              you="Fill in GitHub's sign-up in your browser: email, password, username, the puzzle and the code they mail you.",
                              open_url="https://github.com/signup",
                              ask="Tell me when the account is made: which username did you choose?",
                              run=command(c, "do github --user <username>"))
            if m.get("github_has_account"):
                return screen(c, "github", say="Your Heim lives on GitHub, private to you.",
                              ask="What is your GitHub username?", run=command(c, "do github --user <username>"))
            return screen(c, "github", say="GitHub keeps your Heim, so only you see it.",
                          ask="What is your GitHub username? If you have none yet, say so.",
                          choices=[{"answer": "<username>", "run": command(c, "do github --user <username>")},
                                   {"answer": "none yet", "run": command(c, "do github --new")}])
        if step == "github-auth":
            return screen(c, "github-auth", say="Now I get access to your GitHub, so I can create and save your Heim: "
                          "I can read and write your repos, and I never see your password.", run=command(c, "do github-auth"))
        if step == "heim":
            login = login_of(c) or "<username>"
            found = m.get("heims_found")
            lang = "--language <language>"  # the per-computer file's language: the one the agent speaks with the person
            if found is None:
                return screen(c, "heim", say="Looking for a Heim you already have; if there is none, I create yours.",
                              run=command(c, f"do heim {lang}"))
            if found and not m.get("heim_new"):
                if len(found) == 1:
                    return screen(c, "heim", say=f"You already have a Heim on GitHub, {found[0]['full']}.",
                                  ask="Is it yours to use on this computer, or shall I make a new one?",
                                  choices=[{"answer": "use it", "run": command(c, f"do heim --existing {found[0]['full']} {lang}")},
                                           {"answer": "a new one", "run": command(c, f"do heim --new {lang}")}])
                return screen(c, "heim", say="You already have more than one Heim on GitHub.",
                              ask="Which of them is yours on this computer, or shall I make a new one?",
                              choices=[{"answer": h["full"], "run": command(c, f"do heim --existing {h['full']} {lang}")} for h in found]
                              + [{"answer": "a new one", "run": command(c, f"do heim --new {lang}")}])
            return screen(c, "heim", say=f"Creating your own Heim, {heim_name(c, login)}, private on your GitHub.",
                          run=command(c, f"do heim {lang}"))
        if step == "sync":
            return screen(c, "sync", say="Connecting your agents, so /idun and the others answer in every Claude session, "
                          "from any folder.", run=command(c, "do sync"))
        if step == "glass":
            if not m.get("moved"):  # the installation goes on in a session started in the Heim's folder
                return screen(c, "heim-you", step="session",
                              say="Your Heim is made. Now I move into its folder, so we go on from inside it.",
                              you="A new Claude window opens in your Heim. Go on there; you can close this one.",
                              run=command(c, "do session"))
            if m.get("glass_opened") or m.get("glass_missing"):
                # A Heim missing in the glass is the script's error path, for the agent (decision 45), not a screen
                return screen(c, "glass-you", say="GitHub asks whether the glass may show your Heim.",
                              you="In your browser, choose All repositories and click Install & Authorize.", open_url=GLASS,
                              ask="Do you see your Heim in the glass?",
                              choices=[{"answer": "yes", "run": command(c, "do glass --seen")},
                                       {"answer": "no", "run": command(c, "do glass --missing")}])
            return screen(c, "glass", say="Your Heim exists. Now the glass, where you see it.", run=command(c, "do glass"))
        if step == "tools":
            chosen = " and ".join(PURPOSE_NAMES[p] for p in m.get("purpose", []) if PURPOSES.get(p))
            return screen(c, "tools", say=f"Installing the programs for {chosen}, one at a time.", run=command(c, "do tools"))
        if step == "move-in":
            say = "Your Heim is ready, with what you wanted it for."
            if "lighthouse" in (m.get("purpose") or []):
                say += " A Lighthouse is set up from its own guide, which Idun goes through with you."
            if any(a in NOT_YET for p in (m.get("purpose") or []) for a in PURPOSES.get(p, [])):
                say += (" Personal productivity comes with Ivonne, who is not ready for everyone yet; your choice is kept,"
                        " and she is woken in your Heim when she is.")
            return screen(c, "move-in", say=say,
                          ask="Shall we move your information in now: your projects, your files and how you like to work?",
                          choices=[{"answer": "yes", "run": command(c, "do move-in --yes")},
                                   {"answer": "later", "run": command(c, "do move-in --no")}])
    return screen(c, "done", step="done", say="The installation is done. From now on every AI you work with can know you and your projects from your Heim, so you never explain yourself again. Your Heim's first-run list takes it from here.")


def move_into_heim(c: Computer, emit) -> None:
    """Starts a session in the Heim's folder, which goes on with the installation, and tells this one to stop."""
    for earlier in STEPS[:STEPS.index("glass")]:
        if not done(c, earlier):
            raise InstallError(f"{earlier} is not done yet, so the session cannot move into the Heim", "Run next again, and run what it prints.")
    folder = heim_path(c)
    prompt = f"Go on with the Heim installation: run {command(c, 'start').replace(' --json', '')}"
    write_start_launcher(c, folder)
    c.remember(moved=True, start_folder=folder.as_posix())
    if c.launch_session(folder, prompt):
        emit(screen(c, "heim-you", step="session",
                    say=f"A new session is open in your Heim, {folder.as_posix()}, and it goes on from here. This session's part is done: "
                        "tell the person to go on in the new window, and say nothing more here.",
                    you="Go on in the new Claude window. You can close this one."))
    else:
        emit(screen(c, "heim-you", step="session",
                    say=f"The claude command is not on this computer, so no window could open. Ask the person to open the folder "
                        f"{folder.as_posix()} in Claude's app and type: {prompt}",
                    you=f"Open {folder.as_posix()} in Claude, and paste the line the agent gives you."))


def write_start_launcher(c: Computer, folder: Path) -> None:
    """`heim` in the installation's folder starts Claude Code in the Heim, where every session starts from now on."""
    if getattr(c, "dry", False) or isinstance(c, SimComputer):
        return
    c.home.mkdir(parents=True, exist_ok=True)
    if c.system == "windows":
        (c.home / "heim.cmd").write_text(f'@cd /d "{short_path(str(folder))}" && claude %*\r\n', encoding="utf-8")
    else:
        f = c.home / "heim"
        f.write_text(f'#!/bin/sh\ncd "{folder}" && exec claude "$@"\n', encoding="utf-8")
        f.chmod(0o755)


def package_label(spec: str) -> str:
    """A package spec as the person reads it: `cask:adobe-dng-converter` is adobe-dng-converter."""
    name = spec.split(":")[-1].split("!")[0]
    return re.split(r"[<>=!]", name)[0]


DO_DEFAULTS = {"yes": False, "no": False, "purposes": None, "skip": False, "account": None, "server": None, "new": False,
               "has_account": False, "user": None, "existing": None, "seen": False, "missing": False, "name": None,
               "language": None}


def do(c: Computer, step: str, opts: argparse.Namespace, emit) -> None:
    """The agent's part of a step. Each change of screen is emitted as it happens."""
    for k, v in DO_DEFAULTS.items():  # a caller may pass only the options its step takes
        if not hasattr(opts, k):
            setattr(opts, k, v)
    if step == "session":
        move_into_heim(c, emit)
        return
    if step not in STEPS:
        raise InstallError(f"No step {step}", f"The steps: {', '.join(STEPS)}.")
    if step in ("homebrew", "python") and not c.sim:
        raise InstallError(f"The {step} step is the Node part's: Python is not asked to install itself",
                           "Run it as printed, through npx heimai, which does it before Python is needed.")
    if done(c, step) and not (step == "glass" and getattr(opts, "seen", False)):
        emit(next_screen(c))
        return
    for earlier in STEPS[:STEPS.index(step)]:
        if not done(c, earlier):
            raise InstallError(f"{earlier} is not done yet, so {step} cannot start", "Run next again, and run what it prints.")
    m = c.memory()
    if step == "welcome":
        if getattr(opts, "no", False):
            emit(screen(c, "welcome", say="Fine. When you want your Heim, say: Run npx heimai. Nothing was installed."))
            return
        c.remember(started=True)
    elif step == "homebrew":  # the simulation of what the Node part does
        c.open_window("Homebrew's installer")
        c.until(lambda: c.package_manager_ok(), "homebrew")
        c.log("add brew shellenv to ~/.zprofile and ~/.zshenv")
    elif step == "python":
        c.log("winget install --id Python.Python.3.12 -e --scope user" if c.system == "windows" else "brew install python")
        c.state["python"] = True
        c.save()
    elif step == "purpose":
        raw = (getattr(opts, "purposes", None) or "").strip().lower()
        named = [] if raw in ("", "none", "<purposes>") else [p.strip() for p in raw.split(",") if p.strip()]
        chosen = [x for p in named for x in PURPOSE_ALIASES.get(p, [p])]
        chosen = [p for i, p in enumerate(chosen) if p not in chosen[:i]]
        bad = [p for p in chosen if p not in PURPOSES]
        if bad:
            raise InstallError(f"No purpose {', '.join(bad)}", f"Use the values: {', '.join(PURPOSES)}, comma-separated, or none.")
        c.remember(purpose=chosen)
    elif step == "permissions":
        c.make_dev_root()
    elif step == "programs":
        if not c.package_manager():
            raise InstallError("winget is missing" if c.system == "windows" else "Homebrew is missing",
                               "On Windows: install App Installer from the Microsoft Store (it carries winget). "
                               "On a Mac: run npx heimai next, which installs Homebrew first. Then run next again.")
        for p in missing_programs(c):
            if p != "pyyaml" and c.system == "windows":  # one thing for the person per screen (FR5)
                emit(screen(c, "programs-you", say=f"Installing {'the GitHub CLI' if p == 'gh' else p}.",
                            you="Click Yes when your computer asks to allow the install."))
            elif p != "pyyaml":
                emit(screen(c, "programs", say=f"Installing {'the GitHub CLI' if p == 'gh' else p}."))
            c.install(p)
            if not c.program(p):
                raise InstallError(f"{p} was installed but is not found", "Run next again; if it stays, open a new terminal window first.")
    elif step == "bitwarden":
        if opts.skip:
            c.remember(bitwarden="skipped")
        elif getattr(opts, "account", None):
            c.remember(bitwarden_account=opts.account)
        elif getattr(opts, "server", None):
            account = "has" if c.bitwarden_app() else m.get("bitwarden_account", "new")
            c.remember(bitwarden="chosen", bitwarden_server=opts.server)
            if c.bw_status() is None:
                c.install("bw")
            url = BW_SERVERS[opts.server]
            if (c.bw_server() or "").rstrip("/") != url and c.bw_status() == "unauthenticated":
                c.bw_config_server(url)  # before bw login, which would otherwise ask bitwarden.com (FR6)
            emit(bitwarden_you(c, account))
            c.open_window("bw login")
            wait_for(c, lambda: c.bw_status() in ("locked", "unlocked"), "bitwarden", 1800)
        else:
            emit(next_screen(c))
            return
    elif step == "github":
        if opts.has_account:
            c.remember(github_has_account=True)
        elif opts.new:
            c.remember(github_signup=True)
            emit(next_screen(c))  # github-you: the sign-up, where the person's part is
            if isinstance(c, SimComputer) and c.auto:  # the simulated person signs up at once
                act_as_person(c, "github")
            return  # for real (and in a simulation with a person), their answer to the next ask says it is done
        elif opts.user:
            user = opts.user.strip().lstrip("@")
            if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", user):
                raise InstallError(f"'{user}' is not a GitHub username",
                                   "Ask the person again (letters, digits and dashes, as shown on github.com), then run next again.")
            if not c.github_user_exists(user):
                raise InstallError(f"There is no GitHub account named {user}",
                                   "Ask the person whether the sign-up is finished (GitHub mails a code to confirm it) and to "
                                   "check the username at the top right on github.com, then run next again.")
            c.remember(github_user=user)
        else:
            raise InstallError("do github needs --has-account, --new or --user <username>", "Run next again, and run what it prints.")
    elif step == "github-auth":
        if not c.gh_login():
            # The code where the person looks: on the page, large, and on the line of what they do (FR8)
            c.gh_auth_login(lambda code, url: emit(screen(
                c, "github-auth-you", say=f"GitHub's page opens in your browser and asks for a code: the code Claude shows you, {code}.",
                you=f"Enter the code Claude shows you, {code}, on GitHub's page in your browser, then click Authorize.",
                open_url=url, code=code)))
            c.refresh()
        login = c.gh_login()
        if not login:
            raise InstallError("Claude still has no access to GitHub", "Run next again to get a new code.")
        c.gh_setup_git(login)
    elif step == "heim":
        login = c.gh_login()
        if m.get("heims_found") is None:  # an existing Heim is found before one is made (FR7)
            found = heim_choices(c.find_heims(), login)
            c.remember(heims_found=found)
            if found and not (getattr(opts, "existing", None) or opts.new):
                emit(next_screen(c))
                return
        person = opts.name or c.display_name(login)
        lang = chosen_language(opts.language)
        if getattr(opts, "existing", None):
            full = opts.existing.strip()
            if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", full):
                raise InstallError(f"'{full}' is not a repo", "Run the choice next prints, with the repo as owner/name.")
            c.remember(heim_existing=full)
            path = heim_path(c)
            c.clone(full, path)  # never a second Heim made beside it
            c.existing_heim(path, login, person, lang)
        else:
            if opts.new:
                c.remember(heim_new=True)
            name = heim_name(c, login, person)
            c.remember(heim_repo=name)
            path = c.create_heim(login, name, person, lang)
            c.write_heim(path, install_lines(c, login, name), person, login, lang,
                         "heim-install: the installation, written into the first-run list", purpose_agents(c.memory()))
        c.remember(heim=path.as_posix())
    elif step == "sync":  # at once, so /idun works from any folder (FR9)
        c.sync(heim_path(c))
        c.remember(synced=True)
    elif step == "glass":
        if getattr(opts, "missing", False):
            if c.memory().get("glass_missing"):
                raise InstallError("The Heim is still missing in the glass after a reload and All repositories",
                                   "Check that the repo exists on github.com and HeimAI Glass is installed on its account; "
                                   "if both hold, say so to the person in one line and report it to Idun. Then run next again.")
            c.remember(glass_missing=True)
            raise InstallError("The person does not see their Heim in the glass", missing_fix(c))
        elif opts.seen:
            c.remember(glass_seen=True)
            if not m.get("heim_existing"):
                c.tick_glass(heim_path(c))
        else:
            c.remember(glass_opened=True)
    elif step == "tools":  # what Heim is for: the chosen agents' tools' packages, one at a time, each checked (FR10)
        for spec in c.packages_for(purpose_agents(m)):
            if c.package_present(spec):
                continue
            name = package_label(spec)
            if spec.startswith("cask:"):
                emit(screen(c, "tools-you", say=f"Installing {name}. Its installer asks for your computer's password, which you type yourself.",
                            you=f"Type your computer's password in the Terminal window that opened for {name}, and press Enter."))
            elif spec.startswith("winget:"):
                emit(screen(c, "tools-you", say=f"Installing {name}.", you="Click Yes when your computer asks to allow the install."))
            else:
                emit(screen(c, "tools", say=f"Installing {name}."))
            c.install_package(spec)
            if not c.package_present(spec):
                raise InstallError(f"{name} was installed but is not found", "Run next again; it installs what is still missing.")
        c.remember(tools_done=True)
    elif step == "move-in":
        if getattr(opts, "yes", False):
            c.remember(move_in="yes")
            folder = heim_path(c)
            emit(screen(c, "move-in-you", step="move-in",
                        say=f"Idun takes it from here: read {(folder / '.claude' / 'commands' / 'idun.md').as_posix()} and follow it "
                            "as Idun, starting with moving the person's information in (the onboarding skill). The installation is done.",
                        you="Idun, the agent who sets up your Heim with you, now asks what you have and where it is."))
            return
        c.remember(move_in="no")
    c.refresh()
    emit(next_screen(c))


def missing_fix(c: Computer) -> str:
    """How to help a person whose Heim is missing in the glass: the installation is asked first, so
    nobody is sent into GitHub's settings for what is already there (HEI-125, a first run 2026-12-05)."""
    then = (f"Then ask whether they see their Heim, and run {command(c, 'do glass --seen')} on a yes, "
            f"or {command(c, 'do glass --missing')} on a no.")
    login = c.gh_login() or ""
    found = c.glass_installation(login) if login else None
    if found == "all":
        return ("HeimAI Glass already sees all their repos, so GitHub's settings have nothing to change. The glass "
                "asks GitHub for new Heims every minute while it is open and opens a new one by itself; ask them to "
                "wait a minute or reload the glass. " + then)
    if found == "selected":
        return ("HeimAI Glass is installed on their account for selected repos only. Open "
                "https://github.com/settings/installations beside the glass, and have them choose HeimAI Glass, "
                f"Configure, All repositories (or tick {heim_path(c).name}) and Save. " + then)
    if found == "none":
        return (f"HeimAI Glass is not installed on their account. Open https://github.com/apps/{GLASS_APP}/installations/new "
                "beside the glass, and have them choose their account, All repositories and Install. " + then)
    return ("Ask them to reload the glass. If it is still missing, open "
            "https://github.com/settings/installations beside it, and have them choose HeimAI Glass, "
            "Configure, All repositories and Save. " + then)


def wait_for(c: Computer, test, step: str, seconds: int) -> None:
    if isinstance(c, SimComputer):
        c.until(test, step)
        return
    if getattr(c, "dry", False):
        return
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return
        time.sleep(3)
    raise InstallError(f"The person's part at {step} did not finish in {seconds // 60} minutes", "Ask where they are, then run next again.")


# ---------------------------------------------------------------------------------------------
# walk: the whole flow on a simulated computer, for the tests and for seeing how it goes
# ---------------------------------------------------------------------------------------------

def walk(c: SimComputer, md: str | None) -> list[dict]:
    c.auto = True
    seen: list[dict] = []

    def emit(s: dict) -> None:
        if not seen or seen[-1]["state"] != s["state"] or seen[-1].get("ask") != s.get("ask") or seen[-1].get("say") != s.get("say"):
            seen.append(s)

    last_error = None
    person = c.state.get("person", {})
    for _ in range(60):
        s = next_screen(c)
        emit(s)
        if s["state"] == "done":
            break
        step, state = s["step"], s["state"]
        o = argparse.Namespace(skip=False, new=False, has_account=False, user=None, seen=False, missing=False, yes=False,
                               no=False, purposes=None, account=None, server=None, existing=None,
                               name=c.state.get("person_name"), language="en")
        if step in ("welcome", "move-in"):
            o.yes = person.get(step, "yes") == "yes"
            o.no = not o.yes
            if step == "welcome" and o.no:
                do(c, step, o, emit)
                break
        if step == "purpose":
            o.purposes = ",".join(person.get("purpose", [])) or "none"
        if step == "bitwarden" and state == "bitwarden":
            if person.get("bitwarden") == "skip":
                o.skip = True
            elif "--server" in s.get("run", "") or s.get("choices", [{}])[0].get("answer") == "bitwarden.com":
                o.server = person.get("bitwarden_server", "com") if s.get("choices") else s["run"].split("--server ")[1].split()[0]
            else:
                o.account = person.get("bitwarden_account", "new")
        if step == "github":
            account = c.state.get("github", {}).get("account")
            if s.get("choices"):  # the username, or none yet
                o.user, o.new = account, not account
            else:  # the username
                o.user = account
        if step == "heim" and s.get("choices"):
            if person.get("heim", "existing") == "existing":
                o.existing = s["choices"][0]["run"].split("--existing ")[1].split()[0]
            else:
                o.new = True
        if any("<language>" in r for r in [s.get("run") or ""] + [ch["run"] for ch in s.get("choices", [])]):
            o.language = c.state.get("language", "en")  # the agent fills it with the person's; left out, the computer's is en
        if step == "glass" and state == "glass-you":
            o.missing = False
            act_as_person(c, "glass")
            o.seen = True
        try:
            do(c, step, o, emit)
        except InstallError as e:  # the agent would fix the cause and run next again
            repeat = e.error == last_error
            last_error = e.error
            seen.append({"schema": SCHEMA, "step": step, "state": "error", "error": e.error, "fix": e.fix})
            if repeat:  # the same error twice: its fix lies outside the script, so the walk stops here
                seen.append({"schema": SCHEMA, "step": step, "state": "stopped", "error": e.error, "fix": e.fix})
                break
        if seen[-1]["state"] == "move-in-you":
            break
    if md:
        Path(md).write_text(transcript(c, seen), encoding="utf-8")
    return seen


def transcript(c: SimComputer, seen: list[dict]) -> str:
    out = [f"# heim-install, a dry run: {c.state.get('preset', c.path.stem)}", "",
           f"{c.state.get('about', '')} Simulated {c.system} computer, {today()}. Each row is a screen the agent shows, in order.", "",
           "| # | Screen | The agent says | What the person does | The agent asks |", "|---|---|---|---|---|"]
    for n, s in enumerate(seen, 1):
        if s["state"] in ("error", "stopped"):
            what = "**error**" if s["state"] == "error" else "**stopped** (the same error again: its fix is outside the script)"
            out.append(f"| {n} | {what} | {s['error']} | | fix: {s['fix']} |")
            continue
        you = s.get("you", "") + (f" (opens {s['open']})" if s.get("open") and s["state"] != "done" else "")
        out.append(f"| {n} | `{s['state']}` | {s['say']} | {you} | {s.get('ask', '')} |")
    out += ["", "## What the script ran (simulated)", ""] + [f"- `{r}`" for r in c.state.get("ran", [])]
    lines = c.state.get("heim", {}).get("first_run")
    if lines:
        out += ["", "## What the Heim's first-run list holds afterwards (from Git, shown by the glass)", "", "```markdown",
                "- [ ] Heim setup `/idun`", *lines, "  - [ ] (the template's own sub-steps follow: moving home, ...)", "```"]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    global PAGES
    for stream in (sys.stdout, sys.stderr):  # a Windows console is cp1252 by default
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="heimai", description="Heim's installation, one step at a time.")
    ap.add_argument("--sim", help="a simulated computer: a JSON state file (see states/)")
    ap.add_argument("--dry", action="store_true", help="read the real computer, change nothing")
    ap.add_argument("--auto-person", action="store_true", help="simulation: the person acts at once")
    ap.add_argument("--wait", type=int, default=300, help="simulation: seconds to wait for `person`")
    ap.add_argument("--dev-root", help="where the repos live (C:/heim, ~/heim)")
    ap.add_argument("--pages", help="the base of the information screens (default firstrun.heimai.org)")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("start", "next", "status"):
        sub.add_parser(name).add_argument("--json", action="store_true")
    d = sub.add_parser("do")
    d.add_argument("step", choices=STEPS + ["session"])
    d.add_argument("--yes", action="store_true", help="welcome, move-in: the person said yes")
    d.add_argument("--no", action="store_true", help="welcome, move-in: the person said no, or later")
    d.add_argument("--for", dest="purposes", help="purpose: what Heim is for, comma-separated (film-photo, development, lighthouse) or none")
    d.add_argument("--skip", action="store_true", help="bitwarden: skip it for now")
    d.add_argument("--account", choices=["has", "new"], help="bitwarden: the person has an account, or makes one")
    d.add_argument("--server", choices=sorted(BW_SERVERS), help="bitwarden: bitwarden.com or bitwarden.eu")
    d.add_argument("--new", action="store_true", help="github: no account yet; heim: a new Heim beside the ones found")
    d.add_argument("--has-account", action="store_true", help="github: the person has an account")
    d.add_argument("--user", help="github: the person's username")
    d.add_argument("--existing", help="heim: the person's Heim found on GitHub, owner/repo")
    d.add_argument("--seen", action="store_true", help="glass: the person sees their Heim")
    d.add_argument("--missing", action="store_true", help="glass: the person does not see their Heim")
    d.add_argument("--name", help="heim: the person's name, for the floor plan")
    d.add_argument("--language", help="heim: the language the agent speaks with the person (default: the computer's)")
    d.add_argument("--json", action="store_true")
    p = sub.add_parser("person")
    p.add_argument("step", choices=["homebrew", "programs", "bitwarden", "github", "github-auth", "glass"])
    p.add_argument("--user", help="github: the username the person chose")
    w = sub.add_parser("walk")
    w.add_argument("--md", help="write the transcript as markdown")
    w.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    a.cmd = a.cmd or "start"  # `npx heimai` alone is the start (FR1)
    if a.pages:
        PAGES = a.pages if a.pages.endswith("/") else a.pages + "/"

    c: Computer = SimComputer(a.sim, a.auto_person, a.wait) if a.sim else RealComputer(a.dev_root, a.dry)
    as_json = getattr(a, "json", False)
    opened: set[str] = set()

    def emit(s: dict) -> None:
        # The installer opens what the person acts on in their own browser, once per change of screen (FR8)
        if a.cmd == "do" and s.get("open") and s["open"] not in opened:
            opened.add(s["open"])
            c.open_url(s["open"])
        if as_json:
            print(json.dumps(s, ensure_ascii=False), flush=True)
            return
        print(f"[{s['state']}] {s.get('page', '')}\n  say: {s.get('say', '')}", flush=True)
        for k in ("you", "open", "code", "ask", "run", "error", "fix"):
            if s.get(k):
                print(f"  {k}: {s[k]}", flush=True)
        for k in ("choices", "options"):
            for ch in s.get(k, []):
                print(f"  {k[:-1]}: {ch['answer']} -> {ch.get('run', ch.get('value'))}", flush=True)

    try:
        if a.cmd == "start":
            rules = shared()["rules"]
            if as_json:
                print(json.dumps({"schema": SCHEMA, "state": "start", "rules": rules}, ensure_ascii=False), flush=True)
            else:
                print("[start] The loop, for every line this script prints:\n" + "\n".join(f"  - {r}" for r in rules), flush=True)
            emit(next_screen(c))
        elif a.cmd == "next":
            emit(next_screen(c))
        elif a.cmd == "status":
            rows = [{"step": s, "done": done(c, s)} for s in STEPS]
            if as_json:
                print(json.dumps({"schema": SCHEMA, "steps": rows, "ran": c.ran}))
            else:
                for r in rows:
                    print(f"  {'✓' if r['done'] else '○'} {r['step']}")
        elif a.cmd == "do":
            do(c, a.step, a, emit)
            if getattr(c, "dry", False) and c.ran:
                print(json.dumps({"schema": SCHEMA, "dry": True, "would_run": c.ran}) if as_json
                      else "  would run:\n" + "\n".join(f"    {r}" for r in c.ran))
        elif a.cmd == "person":
            if not isinstance(c, SimComputer):
                raise InstallError("person is for the simulation only", "On a real computer the person acts for themselves.")
            act_as_person(c, a.step, a.user)
            print(f"The person did their part at {a.step}.")
        elif a.cmd == "walk":
            if not isinstance(c, SimComputer):
                raise InstallError("walk is for the simulation only", "Pass --sim <state file>.")
            seen = walk(c, a.md)
            if as_json:
                print(json.dumps({"schema": SCHEMA, "screens": seen, "ran": c.state.get("ran", [])}, ensure_ascii=False))
            else:
                print(" -> ".join(s["state"] for s in seen))
                if a.md:
                    print(f"Transcript: {a.md}")
    except InstallError as e:
        s = {"schema": SCHEMA, "state": "error", "error": e.error, "fix": e.fix}
        print(json.dumps(s, ensure_ascii=False) if as_json else f"[error] {e.error}\n  fix: {e.fix}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
