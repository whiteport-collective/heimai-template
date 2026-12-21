#!/usr/bin/env python3
"""List what changed between two versions of a policy, rule by rule.

The input to the conflict check: which rules the new default added, removed or changed,
per file, and (with --org) whether the organization's policy has a rule under the same
name. It only lists; deciding whether a change is a conflict is judgment (the governance
skill). Reads only. See tool.md.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HEADING = re.compile(r"^(#{2,3})\s+(.*)$")
BOLD_LEAD = re.compile(r"^(?:[-*]\s+)?\*\*(.+?)\*\*")
ROW = re.compile(r"^\|(.*)\|\s*$")
SEP = re.compile(r"^\|[\s:|-]+\|\s*$")


def utf8() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def clean(s: str) -> str:
    s = re.sub(r"[*`_]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip().rstrip(".:").strip()


def units(text: str) -> dict[str, str]:
    """Rules in one policy file: `heading > key` -> text. A key is a bold lead (`**P2. ...**`), a
    table row's first cell, or `(text)` for the other prose of a section."""
    out: dict[str, str] = {}
    h2 = h3 = ""
    current: str | None = None
    header_row = False

    def put(key: str, line: str) -> None:
        path = " > ".join(x for x in (h2, h3) if x) or "(top)"
        k = f"{path} > {key}"
        out[k] = (out.get(k, "") + " " + line.strip()).strip()

    for line in text.splitlines():
        m = HEADING.match(line)
        if m:
            if len(m.group(1)) == 2:
                h2, h3 = clean(m.group(2)), ""
            else:
                h3 = clean(m.group(2))
            current, header_row = None, False
            continue
        if not line.strip():
            current, header_row = None, False
            continue
        if line.startswith(("Status:", "Level:", "Tailor in dialog:")):
            continue                                       # differ in every copy by design
        if SEP.match(line):
            header_row = False
            continue
        r = ROW.match(line)
        if r:
            cells = [clean(c) for c in r.group(1).split("|")]
            if not header_row and current != "(table)":
                current, header_row = "(table)", True       # the first row of a table is its header
                continue
            if cells and cells[0]:
                put(cells[0], line)
            continue
        b = BOLD_LEAD.match(line)
        if b:
            current = clean(b.group(1))[:80]
            put(current, line)
            continue
        if line.startswith(("- ", "* ")):
            current = None
            put("(text)", line)
            continue
        put(current or "(text)", line)
    return out


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def read_folder(folder: Path) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8", errors="replace") for p in sorted(folder.glob("*.md"))}


def read_rev(folder: Path, rev: str) -> dict[str, str]:
    top = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True, check=True).stdout.strip()
    rel = folder.resolve().relative_to(Path(top).resolve()).as_posix()
    names = subprocess.run(["git", "-C", top, "ls-tree", "--name-only", f"{rev}:{rel}"],
                           capture_output=True, text=True, check=True).stdout.split()
    out = {}
    for n in names:
        if n.endswith(".md"):
            out[n] = subprocess.run(["git", "-C", top, "show", f"{rev}:{rel}/{n}"], capture_output=True,
                                    check=True).stdout.decode("utf-8", errors="replace")
    return out


def compare(old: dict[str, str], new: dict[str, str]) -> list[dict]:
    changes = []
    for name in sorted(set(old) | set(new)):
        if name not in old:
            changes.append({"file": name, "change": "file added", "rule": "", "old": "", "new": ""})
            continue
        if name not in new:
            changes.append({"file": name, "change": "file removed", "rule": "", "old": "", "new": ""})
            continue
        a, b = units(old[name]), units(new[name])
        for k in b:
            if k not in a:
                changes.append({"file": name, "change": "added", "rule": k, "old": "", "new": b[k]})
            elif norm(a[k]) != norm(b[k]):
                changes.append({"file": name, "change": "changed", "rule": k, "old": a[k], "new": b[k]})
        for k in a:
            if k not in b:
                changes.append({"file": name, "change": "removed", "rule": k, "old": a[k], "new": ""})
    return changes


def against_org(changes: list[dict], org: Path) -> None:
    org_units: dict[str, str] = {}
    framework = ""
    for name, text in read_folder(org).items():
        for k, v in units(text).items():
            org_units[k.split(" > ")[-1]] = v
        if name == "framework.md" or name.startswith(("ramverk", "framework")):
            framework = text
    for c in changes:
        key = c["rule"].split(" > ")[-1] if c["rule"] else ""
        c["org_has_rule"] = bool(key) and key not in ("(text)",) and key in org_units
        c["org_records_difference"] = bool(key) and len(key) > 3 and key.lower() in framework.lower()


def main() -> int:
    utf8()
    ap = argparse.ArgumentParser(description="Rule-by-rule changes between two versions of a policy (see tool.md).")
    ap.add_argument("new", help="the new version: a policy folder")
    ap.add_argument("--old", help="the old version: another folder")
    ap.add_argument("--rev", help="the old version: the same folder at this git revision (e.g. HEAD~1)")
    ap.add_argument("--org", help="the organization's policy folder, to see which changed rules it names")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    new_dir = Path(a.new)
    if not new_dir.is_dir() or bool(a.old) == bool(a.rev):
        print("Error: give a folder, and exactly one of --old <folder> or --rev <git revision>.", file=sys.stderr)
        return 2
    try:
        old = read_folder(Path(a.old)) if a.old else read_rev(new_dir, a.rev)
    except (subprocess.CalledProcessError, ValueError) as e:
        print(f"Error: cannot read the old version: {e}", file=sys.stderr)
        return 2
    changes = compare(old, read_folder(new_dir))
    if a.org:
        against_org(changes, Path(a.org))
    if a.json:
        print(json.dumps({"schema": "heim-governance-diff/1", "old": a.old or f"{a.new}@{a.rev}", "new": a.new,
                          "org": a.org or "", "changes": changes}, ensure_ascii=False, indent=2))
        return 0
    sign = {"added": "+", "removed": "-", "changed": "~", "file added": "+", "file removed": "-"}
    current = None
    for c in changes:
        if c["file"] != current:
            current = c["file"]
            print(f"\n{current}")
        if c["change"].startswith("file"):
            print(f"  {sign[c['change']]} {c['change']}")
            continue
        org = ""
        if a.org:
            org = "  [org: " + ("names it" if c["org_has_rule"] else "not named") + \
                  ("; in framework" if c["org_records_difference"] else "") + "]"
        print(f"  {sign[c['change']]} {c['rule']}{org}")
        if c["change"] == "changed":
            o, n = norm(c["old"]), norm(c["new"])
            i = next((k for k in range(min(len(o), len(n))) if o[k] != n[k]), min(len(o), len(n)))
            start = max(0, i - 30)
            lead = "…" if start else ""
            print(f"      was: {lead}{o[start:start + 100]}")
            print(f"      now: {lead}{n[start:start + 100]}")
        elif c["change"] == "added":
            print(f"      {norm(c['new'])[:120]}")
    counts = {k: sum(1 for c in changes if c["change"] == k) for k in ("added", "changed", "removed")}
    print(f"\n{counts['added']} added, {counts['changed']} changed, {counts['removed']} removed"
          + (f", {sum(1 for c in changes if c['change'].startswith('file'))} files added or removed" if any(c['change'].startswith('file') for c in changes) else "")
          + ". The conflict check decides what each means for the organization.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
