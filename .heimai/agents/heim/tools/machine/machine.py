#!/usr/bin/env python3
"""Check which programs a Heim needs are on this computer, and install what chosen agents' tools need.

`check` reads only and prints how to install the rest. `packages` lists, and `install` installs, what the
`packages:` of the tools a set of agents uses name, one at a time, each checked after (warm-welcome story 1.7);
heim-install calls them for what the person wants Heim for. See tool.md.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROGRAMS = [
    # name, command, minimum version, required, Windows install, Mac install
    ("git", ["git", "--version"], None, True, "winget install --id Git.Git -e", "brew install git"),
    ("GitHub CLI", ["gh", "--version"], None, True, "winget install --id GitHub.cli -e", "brew install gh"),
    ("Python", [sys.executable, "--version"], (3, 10), True,
     "winget install --id Python.Python.3.12 -e", "brew install python"),
    ("Node.js", ["node", "--version"], (18, 0), False, "winget install --id OpenJS.NodeJS.LTS -e", "brew install node"),
    ("VS Code", ["code", "--version"], None, False,
     "winget install --id Microsoft.VisualStudioCode -e", "brew install --cask visual-studio-code"),
]


def version_of(cmd: list[str]) -> str | None:
    exe = cmd[0] if cmd[0] == sys.executable else shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (out.stdout or out.stderr).strip().splitlines()
    return text[0] if text else ""


def parse(v: str) -> tuple[int, ...]:
    m = re.search(r"(\d+)\.(\d+)", v or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


# ---------------------------------------------------------------------------------------------
# Packages: what the tools an agent uses name in `packages:`, per system (story 1.7)
# ---------------------------------------------------------------------------------------------
# A spec is `<kind>:<name>`: brew:<formula> (`!link` after it: brew link --force, for a keg-only formula such as
# ffmpeg-full), cask:<cask> (its installer asks for the password, so it runs in a Terminal window of its own),
# winget:<id>, pip:<requirement> (the user's site), venv:<env>:<requirement> (~/.venvs/<env>, on a Python that the
# package has wheels for, such as faster-whisper's onnxruntime).

FOLLOW = {  # the front matter keys followed from each kind of object, as heim-sync follows them
    "agents": ("workers", "skills", "tools", "apps"),
    "skills": ("workers", "tools", "apps"),
    "workers": ("skills", "tools"),
    "tools": ("tools",),
    "apps": ("tools",),
}
FILES = {"agents": "persona.md", "skills": "SKILL.md", "workers": "worker.md", "tools": "tool.md", "apps": "app.md"}
BREW_DIRS = ["/opt/homebrew/bin", "/usr/local/bin"]
VENV_PYTHONS = ["3.13", "3.12", "3.14", "3.11"]  # onnxruntime had no wheel for 3.15 (a Mac, 2026-12-15)


def front_matter(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.match(r"\A---\r?\n(.*?)\r?\n---", text, re.S)
    return m.group(1) if m else ""


def fm_list(fm: str, key: str) -> list[str]:
    m = re.search(rf"^{key}:\s*\[(.*?)\]", fm, re.M)
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()] if m else []


def fm_packages(fm: str, system: str) -> list[str]:
    """`packages:` with one flow list per system beneath it."""
    m = re.search(r"^packages:[ \t]*\n((?:[ \t]+\S.*(?:\n|$))+)", fm, re.M)
    if not m:
        return []
    line = re.search(rf"^[ \t]+{system}:\s*\[(.*?)\]", m.group(1), re.M)
    return [x.strip().strip("'\"") for x in line.group(1).split(",") if x.strip()] if line else []


def packages_for(agents: list[str], sources: Path, system: str) -> list[str]:
    """Every package the agents' tools name for this system, in order, each once. Only the heim source is followed."""
    root = Path(sources) / "heim"
    seen: set[tuple[str, str]] = set()
    todo = [("agents", a) for a in agents]
    out: list[str] = []
    while todo:
        kind, name = todo.pop(0)
        name = name.removeprefix("heim/")  # `heim/exiftool` is heim's; another source's (`taste/...`) is not followed
        if (kind, name) in seen or "/" in name:
            continue
        seen.add((kind, name))
        fm = front_matter(root / kind / name / FILES[kind])
        for spec in fm_packages(fm, system):
            if spec not in out:
                out.append(spec)
        for key in FOLLOW[kind]:
            todo += [(key, n) for n in fm_list(fm, key)]
    return out


def split(spec: str) -> tuple[str, str, str]:
    """(kind, name, extra): `venv:whisper:av<17` is (venv, av<17, whisper); `brew:ffmpeg-full!link` is (brew, ffmpeg-full, link)."""
    kind, _, rest = spec.partition(":")
    if kind == "venv":
        env, _, req = rest.partition(":")
        return kind, req, env
    name, _, extra = rest.partition("!")
    return kind, name, extra


def label(spec: str) -> str:
    return re.split(r"[<>=!]", split(spec)[1])[0]


def which(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    for d in BREW_DIRS + [os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links")]:
        p = Path(d) / name
        for c in (p, p.with_suffix(".exe")):
            if c.is_file():
                return str(c)
    return None


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    exe = which(cmd[0]) or cmd[0]
    env = {**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1", "NO_COLOR": "1"}
    env["PATH"] = os.pathsep.join([*BREW_DIRS, env.get("PATH", "")])
    try:
        return subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env)
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def venv_dir(env: str) -> Path:
    return Path.home() / ".venvs" / env


def venv_bin(env: str, system: str) -> Path:
    return venv_dir(env) / ("Scripts/python.exe" if system == "windows" else "bin/python")


def venv_python(system: str) -> list[str] | None:
    """A Python the venv's packages have wheels for: the first of VENV_PYTHONS found."""
    for v in VENV_PYTHONS:
        if system == "windows":
            if which("py") and run(["py", f"-{v}", "-c", "pass"]).returncode == 0:
                return ["py", f"-{v}"]
        elif which(f"python{v}"):
            return [which(f"python{v}")]
    return None


def present(spec: str, system: str) -> bool:
    kind, name, extra = split(spec)
    pkg = re.split(r"[<>=!\[]", name)[0]
    if kind == "brew":
        r = run(["brew", "list", "--versions", name])
        return r.returncode == 0 and bool(r.stdout.strip())
    if kind == "cask":
        return run(["brew", "list", "--cask", name]).returncode == 0
    if kind == "winget":
        r = run(["winget", "list", "--id", name, "-e", "--accept-source-agreements"])
        return r.returncode == 0 and name.lower() in r.stdout.lower()
    if kind == "pip":
        return run([sys.executable, "-m", "pip", "show", pkg]).returncode == 0
    if kind == "venv":
        py = venv_bin(extra, system)
        return py.is_file() and run([str(py), "-m", "pip", "show", pkg]).returncode == 0
    raise ValueError(f"no package kind {kind} in {spec}")


def window_command(spec: str) -> str | None:
    """The command for a Terminal window of its own, when the install asks for the computer's password."""
    kind, name, _ = split(spec)
    return f"brew install --cask {name}" if kind == "cask" else None


class Failed(Exception):
    pass


def must(cmd: list[str], what: str) -> None:
    r = run(cmd)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
        raise Failed(f"{what} failed: {' / '.join(tail)}")


def install(spec: str, system: str) -> None:
    kind, name, extra = split(spec)
    if kind == "brew":
        must(["brew", "install", name], name)
        if extra == "link":
            must(["brew", "link", "--force", "--overwrite", name], f"linking {name}")
    elif kind == "cask":
        must(["brew", "install", "--cask", name], name)
    elif kind == "winget":
        must(["winget", "install", "--id", name, "-e", "--accept-source-agreements", "--accept-package-agreements"], name)
    elif kind == "pip":
        cmd = [sys.executable, "-m", "pip", "install", "--user", name]
        r = run(cmd)
        if r.returncode != 0 and "externally" in (r.stderr + r.stdout).lower():  # PEP 668, Homebrew's Python
            must(cmd + ["--break-system-packages"], name)
        elif r.returncode != 0:
            must(cmd, name)
    elif kind == "venv":
        py = venv_bin(extra, system)
        if not py.is_file():
            base = venv_python(system)
            if base is None:
                must(["brew", "install", f"python@{VENV_PYTHONS[0]}"] if system == "mac"
                     else ["winget", "install", "--id", "Python.Python.3.12", "-e", "--scope", "user",
                           "--accept-source-agreements", "--accept-package-agreements"], "a Python for the venv")
                base = venv_python(system)
            if base is None:
                raise Failed(f"no Python among {', '.join(VENV_PYTHONS)} for ~/.venvs/{extra}")
            must([*base, "-m", "venv", str(venv_dir(extra))], f"~/.venvs/{extra}")
        must([str(py), "-m", "pip", "install", name], name)
    else:
        raise Failed(f"no package kind {kind} in {spec}")


def system_name() -> str:
    return {"Windows": "windows", "Darwin": "mac"}.get(platform.system(), "linux")


def default_sources() -> Path:
    """The agents folder this tool lies in: HeimAI's agents/, or HeimAI-Dev's delivery/agents/."""
    return Path(__file__).resolve().parents[3]


def packages_main(a: argparse.Namespace) -> int:
    system = a.system or system_name()
    agents = [x.strip() for x in (a.agents or "").split(",") if x.strip()]
    specs = packages_for(agents, Path(a.sources) if a.sources else default_sources(), system)
    rows = []
    for spec in specs:
        ok = present(spec, system) if a.command == "install" or a.check else None
        if a.command == "install" and not ok and not a.dry:
            print(f"installing {label(spec)} ({spec})", flush=True)
            try:
                install(spec, system)
            except Failed as e:
                print(f"  {e}", flush=True)
                return 1
            ok = present(spec, system)
            if not ok:
                print(f"  {label(spec)} was installed but is not found", flush=True)
                return 1
        rows.append({"package": spec, "ok": ok})
    if a.json:
        print(json.dumps({"schema": "heim-machine/1", "system": system, "agents": agents, "packages": rows}, indent=2))
    else:
        for r in rows:
            state = "" if r["ok"] is None else ("ok" if r["ok"] else "missing")
            print(f"  {r['package']:<40} {state}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Check the programs a Heim needs (see tool.md).")
    ap.add_argument("command", choices=["check", "packages", "install"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--agents", help="packages, install: the agents, comma-separated")
    ap.add_argument("--from", dest="sources", help="packages, install: the agents' sources (HeimAI's agents/)")
    ap.add_argument("--system", choices=["windows", "mac", "linux"], help="packages: another system's packages")
    ap.add_argument("--check", action="store_true", help="packages: say which are on this computer")
    ap.add_argument("--dry", action="store_true", help="install: say what it would install, and install nothing")
    a = ap.parse_args(argv)
    if a.command != "check":
        return packages_main(a)
    system = platform.system()
    mac = system == "Darwin"
    rows = []
    for name, cmd, minimum, required, win, brew in PROGRAMS:
        v = version_of(cmd)
        ok = v is not None and (minimum is None or parse(v) >= minimum)
        rows.append({"program": name, "found": v or "", "ok": ok, "required": required,
                     "minimum": ".".join(map(str, minimum)) if minimum else "",
                     "install": "" if ok else (brew if mac else win if system == "Windows" else "")})
    try:
        import yaml  # type: ignore  # noqa: F401
        rows.append({"program": "PyYAML", "found": "installed", "ok": True, "required": True, "minimum": "", "install": ""})
    except ImportError:
        rows.append({"program": "PyYAML", "found": "", "ok": False, "required": True, "minimum": "",
                     "install": f"{sys.executable} -m pip install pyyaml"})
    if a.json:
        print(json.dumps({"schema": "heim-machine/1", "system": system, "programs": rows}, indent=2))
    else:
        print(f"System: {system} {platform.release()}")
        for r in rows:
            state = "ok" if r["ok"] else ("missing" if not r["found"] else f"too old (needs {r['minimum']})")
            need = "" if r["required"] else "  (optional)"
            print(f"  {r['program']:<11} {state:<20} {r['found'][:40]}{need}")
            if r["install"]:
                print(f"      install, after a yes: {r['install']}")
        if mac and any(r["install"].startswith("brew") for r in rows) and not shutil.which("brew"):
            print("  Homebrew is not installed: ask before installing it first (see tool.md).")
    missing = [r for r in rows if r["required"] and not r["ok"]]
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
