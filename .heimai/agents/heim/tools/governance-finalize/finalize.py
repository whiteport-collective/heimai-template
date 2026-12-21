#!/usr/bin/env python3
"""Record the approval of an organization's policy, once its approver has said yes.

Sets `Status: approved v<version> <date>, <role>` in every file of <governance>/<org>/,
removes the `Tailor in dialog` lines, fills the approval block and adds a row to the
version history. It needs the approver's name and role: an agent never approves, it only
writes down the approval a person gave. Shows what it would change and writes nothing
without --yes. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
import floor  # type: ignore  # noqa: E402

PLACEHOLDER = re.compile(r"\{[A-Za-z][^{}\n]{0,60}\}")


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description="Record an approved policy (see tool.md).")
    ap.add_argument("--org", required=True)
    ap.add_argument("--version", required=True, help="e.g. 1.0")
    ap.add_argument("--approved-by", required=True, help="the approver's name, as they said yes")
    ap.add_argument("--role", required=True, help="the approver's role, e.g. 'Approver, managing director'")
    ap.add_argument("--heim")
    ap.add_argument("--date")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    if not a.approved_by.strip() or not a.role.strip():
        print("Refused: an approval needs the approver's name and role.", file=sys.stderr)
        return 2
    try:
        f = floor.load(heim=a.heim)
    except floor.FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    gov = f.governance or (f.heimdocs / "governance-compliance")
    target = gov / a.org
    if not target.is_dir():
        print(f"Error: {f.rel(target)} does not exist.", file=sys.stderr)
        return 2
    if (target / ".source").is_file():
        print(f"Refused: {f.rel(target)} is a synced copy (.source). Approve in the source Heim.")
        return 3
    date = a.date or dt.date.today().isoformat()
    status = f"Status: approved v{a.version} {date}, {a.role}"
    changes: list[tuple[Path, str, list[str]]] = []
    open_items: list[str] = []
    for p in sorted(target.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        new, what = text, []
        new2 = re.sub(r"^Status:.*$", status, new, count=1, flags=re.MULTILINE)
        if new2 != new:
            what.append("status")
            new = new2
        new2 = re.sub(r"^Tailor in dialog:.*\n", "", new, flags=re.MULTILINE)
        if new2 != new:
            what.append("tailor line removed")
            new = new2
        if p.name == "framework.md":
            block = (f"**Approved by:** {a.approved_by}\n**Role:** {a.role}\n**Date:** {date}\n")
            new2 = re.sub(r"\*\*Approved by:\*\*.*\n\*\*Role:\*\*.*\n\*\*Date:\*\*.*\n", block, new)
            if new2 != new:
                what.append("approval block")
                new = new2
            row = f"| {a.version} | {date} | Approved | {a.role} |\n"
            if row not in new and "## Version history" in new:
                new = new.rstrip("\n") + "\n" + row
                what.append("version history")
        left = sorted(set(PLACEHOLDER.findall(new)))
        if left:
            open_items.append(f"{p.name}: {', '.join(left[:6])}" + (" …" if len(left) > 6 else ""))
        if what:
            changes.append((p, new, what))
    print(f"Policy: {f.rel(target)}  ->  {status}\n")
    for p, _, what in changes:
        print(f"  {'changed' if a.yes else 'change '} {p.name}: {', '.join(what)}")
    if open_items:
        print("\n  Still unfilled placeholders (approved as they stand unless filled first):")
        for o in open_items:
            print(f"    {o}")
    if a.yes:
        for p, new, _ in changes:
            p.write_text(new, encoding="utf-8", newline="\n")
        print(f"\n{len(changes)} files changed. Commit: docs(governance): {a.org} policy v{a.version}, approved")
    else:
        print(f"\n{len(changes)} files would change. Nothing written: run again with --yes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
