#!/usr/bin/env python3
"""Check every agent and capability in an agents folder against Heim's conventions.

Errors: no front matter, missing keys, a guardrail without evals, a path into the old agents
folder, something that looks like a secret, a reference to an object that does not exist.
Warnings: a skill description without trigger phrases, size above the guidance, BMad
markers, shouted rules, dead links, a passed review date, links that disagree in the two
directions. It never requires XML or a fixed step format. Reads only; fixes nothing.
See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import unicodedata
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "capability-catalog"))
import catalog  # type: ignore  # noqa: E402
sys.path.insert(0, str(HERE.parent / "worker-scaffold"))
try:
    import worker as worker_scaffold  # type: ignore  # the order form's parser lives with the tool that writes it
except Exception:  # noqa: BLE001
    worker_scaffold = None

REQUIRED = {
    "workers": ("worker", "description", "model", "effort", "tools", "test", "used_by"),
    "skills": ("name", "description", "used_by", "version"),
    "tools": ("used_by", "skills"),
    "guardrails": ("name", "applies_to"),
    "agents": ("name", "description", "skills", "guardrails"),
    "dependencies": ("name", "for"),
    "apps": ("name",),
}
VERSIONED = ("agents", "workers", "skills", "tools", "apps", "guardrails")
SIZE = {"skills": 150, "agents": 80}          # lines in the main file before a warning
WORKER_LINK = re.compile(r"workers/([a-z0-9-]+)/(?:worker|prompt|order)\.md")   # a link to a worker from a persona or skill
WORKER_FILES = ("prompt.md", "order.md", "test.md")   # beside worker.md: its fixed prompt, its order form, what counts as failing
REFERENCE_SIZE = 250
TRIGGER = re.compile(r"\bUse (when|whenever|at|for|after|before|if)\b|[\"“(][^\"”)]{3,}[\"”)]", re.IGNORECASE)
BMAD = re.compile(r"<workflow\b|<step\b|<activation\b|<constraints>|\{output_folder\}|\{project-root\}")
SHOUT = re.compile(r"\b(MUST|CRITICAL|MANDATORY|NEVER|ALWAYS)\b|No exceptions")
SECRET = re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|\bsk-[A-Za-z0-9-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}"
                    r"|AKIA[0-9A-Z]{16}|-----BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY-----")
PERSONAL_PATH = re.compile(r"[A-Za-z]:[/\\]+(?:Users|dev|home)[/\\]+(?!(?i:me|you|alex|name|user|username|example\w*|acme\w*|nora|x|someone)\b)[^\s<>{}`'\")|]+|(?<![\w.])/(?:Users|home)/(?!(?i:me|you|alex|name|user|username|example\w*|acme\w*|nora|x|someone)\b)[A-Za-z][^\s<>{}`'\")|/]*")
ORIGIN = re.compile(r"\([^()]{0,40}\d{4}-\d{2}-\d{2}[^()]*\)|\w+,? \d{4}-\d{2}-\d{2}|\(\s*\w+(?:[:,]|'s\b)[^)]*\)?")
ORIGIN_KEYS = re.compile(r"^\s*(decided|source|copied_from|origin|asked_by|from|to|user)\s*:", re.IGNORECASE)
LINK = re.compile(r"\]\(([^)\s]+)\)")
LISTS = ("skills", "guardrails")  # an empty list says "none yet" and counts as present
CATALOG_KINDS = {"missing-reference": "error", "guardrail-without-evals": None, "mentions-old-agents-path": None,
                 "asymmetric": "warning", "front-matter-not-yaml": "warning", "used-by-names-a-skill": "warning",
                 "no-front-matter": None, "unknown-agent": None}


def fold(text: str) -> str:
    """Lowercase ASCII: Sommarkaféet and sommarkafeet are the same name."""
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")


def test_names(folder: Path) -> dict[str, str]:
    """The fictional names of the capability tests near this agents folder: each test's `names:` in its front matter, folded,
    to the test's file name. A capability that carries them shows the test its answer (test 1's third run, gap 2)."""
    out: dict[str, str] = {}
    for up in [folder, *folder.parents][:6]:
        tests = up / "capability-tests"
        if not tests.is_dir():
            continue
        for t in sorted(tests.glob("*.md")):
            m = re.match(r"^---\r?\n(.*?)\r?\n---", t.read_text(encoding="utf-8", errors="replace"), re.DOTALL)
            if not m:
                continue
            nm = re.search(r"^names:\s*\[(.*?)\]", m.group(1), re.MULTILINE)
            for n in (nm.group(1).split(",") if nm else []):
                n = fold(n.strip().strip("\"'"))
                if len(n) >= 4:
                    out[n] = t.name
        break
    return out


def test_leaks(folder: Path, names: dict[str, str]) -> list[dict]:
    """Every text file under the agents folder that holds a test's name."""
    out: list[dict] = []
    if not names:
        return out
    for f in sorted(folder.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in (".md", ".py", ".mjs", ".js", ".yaml", ".yml", ".html", ".txt", ".css") \
                or "__pycache__" in f.parts:
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            low = fold(line)
            for n, test in names.items():
                if n in low:
                    out.append({"object": "", "level": "error", "rule": "test-leak", "line": i,
                                "path": f.relative_to(folder).as_posix(),
                                "message": f"a name from the capability test {test} ({n}): use a neutral example, so the test does not carry its answer"})
    return out


def personal_values() -> list[str]:
    """What names one person in `~/.heimai/me.md`: their name, handles, mail, ids and paths (values of 6+ characters)."""
    me = Path.home() / ".heimai" / "me.md"
    vals: list[str] = []
    try:
        text = me.read_text(encoding="utf-8")
    except OSError:
        return vals
    for line in text.splitlines():
        m = re.match(r"^\s*([a-z_]+)\s*:\s*(.+?)\s*$", line)
        if not m or m.group(1) in ("computer", "keys_hello"):
            continue
        v = m.group(2).strip("`\"'")
        if len(v) >= 6 and v.lower() not in ("true", "false") and not v.startswith("http"):
            vals.append(v)
            if m.group(1) == "name":
                vals += [w for w in v.split() if len(w) >= 5]
        elif len(v) >= 6 and m.group(1) == "lighthouse_repo":
            vals.append(v)
    return sorted(set(vals), key=len, reverse=True)


def personal_hits(line: str, values: list[str]) -> list[str]:
    """What in this line ties a general capability to one person: their values from me.md, a personal path."""
    if ORIGIN_KEYS.match(line):
        return []
    line = ORIGIN.sub("", line)
    low = line.lower()
    hits = [v for v in values if v.lower() in low]
    hits += PERSONAL_PATH.findall(line)
    return hits


def check(c: catalog.Catalog, only: str | None) -> list[dict]:
    today = dt.date.today()
    out: list[dict] = []
    values = personal_values()

    def add(o, level, rule, msg, path: Path | None = None, line: int = 0):
        p = path or o.main or o.path
        out.append({"object": o.id, "level": level, "rule": rule, "message": msg, "line": line,
                    "path": p.relative_to(c.folder).as_posix() if p.is_relative_to(c.folder) else str(p)})

    for oid in sorted(c.objects):
        o = c.objects[oid]
        if only and only not in oid:
            continue
        fm, layer = o.fm, o.layer
        if layer in REQUIRED and o.main is not None:
            if not fm and not o.fm_error:
                add(o, "error", "front-matter", "no front matter")
            else:
                miss = [k for k in REQUIRED[layer]
                        if not (fm.get(k) or (k in LISTS and isinstance(fm.get(k), list))) and not (k == "used_by" and fm.get("owner"))
                        and not (layer == "tools" and k == "used_by" and fm.get("tool"))]
                if layer == "tools" and not (fm.get("tool") or fm.get("name")):
                    miss.insert(0, "tool")
                if miss:
                    add(o, "error" if layer != "tools" else "warning", "required-keys", "missing: " + ", ".join(miss))
            if layer in VERSIONED and fm and not fm.get("version"):
                # every object carries its version, so heim-sync status can tell a Heim's copy behind the source (Mårten, 2026-12-15)
                add(o, "error" if oid.split("/", 1)[0] == "heim" else "warning", "version-missing",
                    "no version: in its front matter; start at 0.1.0 and bump it with each change (front-matter.md, Versions)")
            nm = fm.get("name") or fm.get("tool") or fm.get("worker")
            if nm and layer in ("skills", "workers", "tools", "agents", "guardrails") and str(nm) != o.name:
                add(o, "warning", "name-matches-folder", f"name: {nm}, but the object is {o.name}")
        if layer == "workers" and o.path.is_dir():
            for need in WORKER_FILES:
                if not (o.path / need).is_file():
                    add(o, "error", "worker-files", f"no {need} beside worker.md: a worker has its fixed prompt, its order form and its test")
            form = o.path / "order.md"
            if form.is_file() and worker_scaffold is not None:
                for e in worker_scaffold.parse_form(catalog.read(form), o.name)[1]:
                    add(o, "error", "worker-files", f"order.md not in the documented shape: {e} (worker-scaffold's tool.md)", form)
        if layer in ("agents", "skills") and o.text:
            # a worker it orders in its text but does not name in workers: heim-sync follows the front matter alone
            named = {str(w).split("/")[-1] for w in (fm.get("workers") or [])} if isinstance(fm.get("workers"), list) else set()
            for w in sorted(set(WORKER_LINK.findall(o.text)) - named):
                add(o, "warning", "worker-unnamed", f"links the worker {w} but its workers: does not name it, so heim-sync never takes it")
        if layer == "guardrails" and not catalog.has_evals(o.text):
            add(o, "error", "guardrail-evals", "a guardrail without evals is a wish: add ## Evals with at least one case")
        if layer == "skills":
            desc = str(fm.get("description") or "")
            if desc and not TRIGGER.search(desc):
                add(o, "warning", "trigger-phrases", "the description says what, but not when (\"Use when …\", or the words people say)")
        if layer in SIZE and o.text:
            n = o.text.count("\n") + 1
            if n > SIZE[layer]:
                add(o, "warning", "size", f"{n} lines; guidance is about {SIZE[layer]}: move detail to references/ or a tool")
        def review_by(meta: dict, path: Path | None) -> None:
            rb = meta.get("review_by")
            if not rb:
                return
            try:
                d = rb if isinstance(rb, dt.date) else dt.date.fromisoformat(str(rb))
                if d < today:
                    add(o, "warning", "review-by-passed", f"review_by {d} has passed: the content may be out of date", path)
            except ValueError:
                add(o, "warning", "review-by-passed", f"review_by '{rb}' is not a date (YYYY-MM-DD)", path)

        review_by(fm, None)
        for f in o.files:
            if f.suffix.lower() not in catalog.TEXT:
                continue
            text = catalog.read(f)
            if f.suffix == ".md":
                if f != o.main and layer != "templates":
                    review_by(catalog.front_matter(text)[0], f)
                if f != o.main and f.name.lower() not in ("tool.md",):
                    n = text.count("\n") + 1
                    if n > REFERENCE_SIZE and layer in ("skills", "agents"):
                        add(o, "warning", "size", f"{n} lines in a reference; guidance is under {REFERENCE_SIZE}", f)
                prose_lines, fenced = [], False
                for line in text.splitlines():
                    if line.strip().startswith("```"):
                        fenced = not fenced
                    prose_lines.append("" if fenced else re.sub(r"`[^`]*`", "", line))
                for i, line in enumerate(prose_lines, 1):
                    if BMAD.search(line):
                        add(o, "warning", "bmad-markers", f"BMad workflow marker: {BMAD.search(line).group(0)}", f, i)
                shouts = SHOUT.findall(" ".join(prose_lines))
                if len(shouts) >= 3:
                    add(o, "warning", "calm-rules", f"{len(shouts)} shouted words (MUST, NEVER, ALWAYS …): write the rule and its reason", f)
                in_code = False
                for i, line in enumerate(text.splitlines(), 1):
                    if line.strip().startswith("```"):
                        in_code = not in_code
                    if in_code:
                        continue
                    for target in LINK.findall(line):
                        t = target.split("#", 1)[0]
                        if not t or re.match(r"^[a-z]+:", t) or t.startswith(("<", "{")):
                            continue
                        if not (f.parent / t).exists():
                            add(o, "warning", "dead-link", f"link to {target} leads nowhere", f, i)
            for i, line in enumerate(text.splitlines(), 1):
                if o.source == "heim" and not f.name.startswith("test_") and f.suffix.lower() in (".md", ".py", ".yaml", ".yml", ".json", ".html")                         and (hits := personal_hits(line, values)):
                    add(o, "warning", "personal-detail", f"a general capability names {hits[0]!r}: move it to the person's soul file, customization or ~/.heimai/me.md", f, i)
                if SECRET.search(line):
                    add(o, "error", "secret", "this looks like a secret: burn it and name the Bitwarden item instead", f, i)
                if catalog.OLD_AGENTS_PATH in line:
                    add(o, "error", "old-agents-path", "points into the old agents folder; point into the Heim instead", f, i)
    for fd in c.findings:
        level = CATALOG_KINDS.get(fd["kind"])
        if fd["kind"] == "mentions-old-agents-path" and not fd["object"]:
            level = "error"                      # a source file that belongs to no object
        if level and (not only or only in fd["object"]):
            out.append({"object": fd["object"], "level": level, "rule": fd["kind"], "message": fd["detail"],
                        "line": 0, "path": fd["path"]})
    if not only:
        try:
            sys.path.insert(0, str(HERE.parent / "branch-sweep"))
            import sweep  # type: ignore
            found = sweep.find(Path(c.folder).resolve(), fetch=False)
            for kind, items in found.items():
                for it in items:
                    name = it["path"] if isinstance(it, dict) else it
                    out.append({"object": "", "level": "error", "rule": "merged-leftover", "line": 0, "path": name,
                                "message": f"a merged {kind[:-1] if kind != 'remote' else 'remote branch'} older than a day: remove it (branch-sweep clean)"})
        except Exception:
            pass
    if not only:
        out += test_leaks(Path(c.folder), test_names(Path(c.folder)))
    out.sort(key=lambda x: (x["object"], 0 if x["level"] == "error" else 1, x["rule"], x["path"], x["line"]))
    return out


def main() -> int:
    catalog.utf8()
    ap = argparse.ArgumentParser(description="Check agents and capabilities against Heim's conventions (see tool.md).")
    ap.add_argument("folder", nargs="?", help="an agents folder, or one source in it (default: the Heim's)")
    ap.add_argument("--heim")
    ap.add_argument("--only", help="check only objects whose id contains this (e.g. heim/skills/governance)")
    ap.add_argument("--errors", action="store_true", help="show only errors")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        folder = Path(a.folder).resolve() if a.folder else catalog.default_folder(a.heim)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    c = catalog.scan(folder)
    res = check(c, a.only)
    if a.errors:
        res = [r for r in res if r["level"] == "error"]
    errors = sum(1 for r in res if r["level"] == "error")
    if a.json:
        print(json.dumps({"schema": "heim-capability-lint/1", "folder": folder.as_posix(),
                          "errors": errors, "warnings": len(res) - errors, "results": res},
                         ensure_ascii=False, indent=2))
        return 1 if errors else 0
    current = None
    for r in res:
        if r["object"] != current:
            current = r["object"]
            print(f"\n{current or '(source files)'}")
        loc = r["path"] + (f":{r['line']}" if r["line"] else "")
        print(f"  {r['level']:<7} {r['rule']:<20} {r['message']}  ({loc})")
    checked = sum(1 for oid in c.objects if not a.only or a.only in oid)
    print(f"\n{checked} objects checked: {errors} errors, {len(res) - errors} warnings.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
