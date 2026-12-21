#!/usr/bin/env python3
"""Run a project's own tests and report pass or fail per suite. See tool.md.

The suites are found, in this order: --command; the `test:` lines in the project's platform
requirements (in brief/solution.md, read as 01-brief/10-solution.md in a Heim not yet moved, and
20-platform-requirements.md before decision 52, else the Heim's); the code's package.json
(`test` and every `test:*` script); a Playwright, Vitest or Jest config when package.json has no
test script; pyproject.toml or a tests/ folder (pytest when installed, else unittest).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
try:
    import floor  # type: ignore
except ImportError:  # heim-floor not beside this tool: fall back to the nearest heim.yaml
    floor = None

NPM_DEFAULT = "no test specified"
# the new name first, then the numbered names of a Heim not yet moved (open-glass story 8.8 AC6) and before decision 52
REQ_NAMES = ("solution.md", "10-solution.md", "20-platform-requirements.md", "04-platform-requirements.md", "platform-requirements.md")
BRIEF_FOLDERS = ("brief", "01-brief")
TEST_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**`?test(?:\s*\(([^)]+)\))?`?\**\s*:\s*`?([^`]+?)`?\s*$", re.I)

# Lines that say what failed; when none match, the last lines are shown instead.
FAIL_LINE = re.compile(r"not ok|FAIL|✖|✗|failed|Error|assert", re.I)

# Count lines of the common runners; the first that matches wins.
COUNTS = [
    ("vitest", re.compile(r"Tests\s+(?:(\d+)\s+failed\s*\|\s*)?(\d+)\s+passed(?:.*?\((\d+)\))?")),
    ("jest", re.compile(r"Tests:\s+(?:(\d+)\s+failed,\s+)?(?:\d+\s+skipped,\s+)?(\d+)\s+passed,\s+(\d+)\s+total")),
    ("pytest", re.compile(r"(?:(\d+)\s+failed)?(?:,\s*)?(?:(\d+)\s+passed)?[^\n]*?\bin\s+[\d.]+s\b")),
    ("playwright", re.compile(r"^\s*(?:(\d+)\s+failed[\s\S]*?)?(\d+)\s+passed\s+\(", re.M)),
    ("node", re.compile(r"[#ℹ]\s*pass\s+(\d+)[\s\S]*?[#ℹ]\s*fail\s+(\d+)")),
    ("unittest", re.compile(r"Ran\s+(\d+)\s+tests?")),
]


def fail(msg: str) -> None:
    print(f"test-run: {msg}", file=sys.stderr)
    sys.exit(2)


def heim_root(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        if (d / "heim.yaml").is_file() or (d / ".heimai" / "heimai.yaml").is_file():
            return d
    return None


def find_project(name: str | None, heim: str | None) -> Path | None:
    """A project folder from a path or a slug, looked up through the Heim's floor plan."""
    if not name:
        return None
    if Path(name).is_dir():
        return Path(name).resolve()
    if floor is not None:
        try:
            f = floor.load(heim=heim)
        except floor.FloorError as e:
            fail(str(e))
        for base in f.projects:
            if (base / name).is_dir():
                return base / name
        fail(f"no project '{name}' in {', '.join(f.rel(p) for p in f.projects)}")
    root = heim_root(Path(heim or ".").resolve())
    if root:
        for card in root.glob(f"**/{name}/feature.yaml"):
            return card.parent
    fail(f"no project '{name}' found")


def requirement_lines(project: Path | None, heim: str | None) -> list[tuple[str, str, str]]:
    """(suite, command, where) from `test:` lines in the platform requirements."""
    folders = []
    if project:
        folders += [project / b for b in BRIEF_FOLDERS]
    if floor is not None:
        try:
            f = floor.load(start=project or ".", heim=heim)
            key = f.config.get("brief")
            if isinstance(key, str) and key.strip():
                folders.append((f.root if f.format == 2 else f.heimdocs) / key.strip())
            folders += [f.heimdocs / b for b in BRIEF_FOLDERS]
        except floor.FloorError:
            pass
    for folder in folders:
        for name in REQ_NAMES:
            p = folder / name
            if p.is_file():
                found = []
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    m = TEST_LINE.match(line)
                    if m and m.group(2).strip():
                        cmd = m.group(2).strip()
                        found.append((m.group(1) or cmd, cmd, p.name))
                if found:
                    return found
    return []


def detect(code: Path) -> list[tuple[str, str, str]]:
    """(suite, command, where) from the code's own files."""
    suites: list[tuple[str, str, str]] = []
    pkg = code / "package.json"
    if pkg.is_file():
        try:
            scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {}) or {}
        except (ValueError, OSError):
            scripts = {}
        if scripts.get("test") and NPM_DEFAULT not in scripts["test"]:
            suites.append(("test", "npm test", "package.json"))
        for key in sorted(k for k in scripts if k.startswith("test:")):
            suites.append((key, f"npm run {key}", "package.json"))
        if not suites:
            for pattern, suite, cmd in (("playwright.config.*", "playwright", "npx playwright test"),
                                        ("vitest.config.*", "vitest", "npx vitest run"),
                                        ("jest.config.*", "jest", "npx jest")):
                if any(code.glob(pattern)):
                    suites.append((suite, cmd, pattern))
    if (code / "pyproject.toml").is_file() or (code / "tests").is_dir():
        try:
            import importlib.util
            has_pytest = importlib.util.find_spec("pytest") is not None
        except Exception:
            has_pytest = False
        py = f'"{sys.executable}"'
        if has_pytest:
            suites.append(("pytest", f"{py} -m pytest -q", "pyproject.toml" if (code / "pyproject.toml").is_file() else "tests/"))
        elif (code / "tests").is_dir():
            suites.append(("unittest", f"{py} -m unittest discover -s tests", "tests/"))
    return suites


def counts(output: str) -> str:
    for runner, rx in COUNTS:
        for m in rx.finditer(output):
            g = m.groups()
            if runner == "node":
                return f"{g[0]} passed, {g[1]} failed"
            if runner == "unittest":
                return f"{g[0]} run"
            failed, passed = g[0], g[1]
            if passed is None and failed is None:
                continue
            return ", ".join(x for x in (f"{failed} failed" if failed else "", f"{passed} passed" if passed else "") if x)
    return "-"


def run_suite(suite: str, cmd: str, code: Path, timeout: int) -> dict:
    start = time.time()
    try:
        r = subprocess.run(cmd, shell=True, cwd=code, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        out, code_ = (r.stdout or "") + (r.stderr or ""), r.returncode
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        out += f"\nTimed out after {timeout} s"
        code_ = 124
    lines = [line for line in out.rstrip().splitlines() if line.strip()]
    hits = [line for line in lines if FAIL_LINE.search(line)]
    tail = (hits or lines)[-20:]
    return {"suite": suite, "command": cmd, "result": "PASS" if code_ == 0 else "FAIL", "exit": code_,
            "tests": counts(out), "seconds": round(time.time() - start, 1),
            "failing_output": tail if code_ != 0 else []}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run a project's own tests (see tool.md).")
    ap.add_argument("--project", help="the project's slug or folder (its platform requirements may name the tests)")
    ap.add_argument("--code", help="the folder the tests run in (default: the project folder, else here)")
    ap.add_argument("--command", action="append", help="run this command as a suite instead of detecting (repeatable)")
    ap.add_argument("--heim", help="the Heim's folder (default: the nearest at or above here)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per suite (default 900)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    project = find_project(a.project, a.heim)
    code = Path(a.code).resolve() if a.code else (project or Path.cwd().resolve())
    if not code.is_dir():
        print(f"test-run: {code} is not a folder", file=sys.stderr)
        return 2
    # vitest on Windows loads itself twice from a path that starts with a small c:
    code = Path(str(code)[0].upper() + str(code)[1:])

    if a.command:
        suites = [(c, c, "--command") for c in a.command]
    else:
        suites = requirement_lines(project, a.heim) or detect(code)

    if not suites:
        result = {"code": str(code), "result": "SKIP", "reason": "no test command found: no `test:` line in the "
                  "platform requirements, no test script in package.json, no test config, no pyproject.toml or tests/",
                  "suites": []}
        print(json.dumps(result, indent=1) if a.json else f"test-run: {code}\nResult: SKIP, {result['reason']}")
        return 3

    results = []
    for suite, cmd, where in suites:
        r = run_suite(suite, cmd, code, a.timeout)
        r["found_in"] = where
        results.append(r)
    overall = "PASS" if all(r["result"] == "PASS" for r in results) else "FAIL"

    if a.json:
        print(json.dumps({"code": str(code), "result": overall, "suites": results}, indent=1))
    else:
        print(f"test-run: {code}\n")
        print("| Suite | Command | Found in | Result | Tests | Time |\n|---|---|---|---|---|---|")
        for r in results:
            print(f"| {r['suite']} | `{r['command']}` | {r['found_in']} | {r['result']} | {r['tests']} | {r['seconds']} s |")
        for r in results:
            if r["failing_output"]:
                print(f"\nFailing output, {r['suite']} (exit {r['exit']}, last {len(r['failing_output'])} lines):")
                print("\n".join("    " + line for line in r["failing_output"]))
        print(f"\nResult: {overall} ({len(results)} suite{'s' if len(results) != 1 else ''})")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
