#!/usr/bin/env python3
"""Start an organization's policy from the Heim default, before the first question.

Copies templates/governance/ into <governance>/<org>/ with the organization's name and
`Status: in progress (from the Heim default, <date>)`, and creates the reading list
<governance>/policies.md. Shows what it would write and writes nothing without --yes;
never overwrites, and never writes into a folder that has a `.source` (a synced copy).
See tool.md.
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

TEMPLATES = (HERE / ".." / ".." / "templates").resolve()
DEFAULT = TEMPLATES / "governance"
POLICIES = TEMPLATES / "heim" / "governance-compliance" / "policies.md"


def tailor(text: str, org: str, name: str, date: str) -> str:
    text = text.replace("{Org}", name).replace("{org}", org)
    text = text.replace("Status: default (Heim)", f"Status: in progress (from the Heim default, {date})")
    text = re.sub(r"^Level: default$", "Level: organization", text, flags=re.MULTILINE)
    text = text.replace("| 0.1 | {date} |", f"| 0.1 | {date} |")
    return text


def with_governance(text: str, line: str) -> str:
    """The floor plan with its `governance:` line: in place of the template's commented one, else after `inbox:`, else last."""
    m = re.search(r"^#[ \t]*governance:[^\n]*$", text, re.MULTILINE)
    if m:
        return text[:m.start()] + line + text[m.end():]
    m = re.search(r"^inbox:[^\n]*$", text, re.MULTILINE)
    if m:
        return text[:m.end()] + "\n" + line + text[m.end():]
    return text.rstrip("\n") + "\n" + line + "\n"


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description="Start an organization's policy from the Heim default (see tool.md).")
    ap.add_argument("--org", required=True, help="the folder name: the organization's short name in lowercase")
    ap.add_argument("--name", required=True, help="the organization's name as written in text")
    ap.add_argument("--heim", help="the source Heim (default: the nearest at or above here)")
    ap.add_argument("--date", help="default: today")
    ap.add_argument("--yes", action="store_true", help="write (default: only show)")
    a = ap.parse_args()
    org = a.org.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", org) or org in ("heim", "wds"):
        print(f"Refused: '{a.org}' cannot be the folder name (lowercase letters, digits and hyphens; "
              "not heim or wds, which are defaults).", file=sys.stderr)
        return 2
    try:
        f = floor.load(heim=a.heim)
    except floor.FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if str(f.config.get("kind") or "") == "private":
        print("Refused: a private Heim has no governance (decision 15); its soul files are the rules. Nothing written.")
        return 2
    date = a.date or dt.date.today().isoformat()
    gov = f.governance or (f.heimdocs / "governance-compliance")
    target = gov / org
    notes: list[str] = []
    if target.joinpath(".source").is_file():
        print(f"Refused: {f.rel(target)} has a .source file, so it is a synced copy. "
              "The policy is changed in its source Heim, never here. Nothing written.")
        return 3
    gov_key = None
    if f.governance is None:
        if f.format == 2:
            gov_key = f"governance: {f.rel(gov)}/"
        else:
            notes.append(f"{f.plan.name} has no governance: key. Add `governance:` with the folder's path "
                         "relative to heimdocs (heim: 1) in the same commit.")
    if not (gov / "heim").is_dir():
        notes.append("The Heim default (heim/) is not in this Heim yet. heim-sync writes it, after the person's yes; "
                     "until then the organization's copy is complete on its own.")
    for old in ("governance", "ai-governance"):
        o = f.heimdocs / old
        if o.is_dir() and o.resolve() != gov.resolve():
            notes.append(f"An older policy folder exists: {f.rel(o)}. Move it into {f.rel(target)} after a yes, "
                         "with git mv so the history follows, and merge with the default.")
    plan: list[tuple[Path, str]] = []
    kept: list[Path] = []
    for t in sorted(DEFAULT.glob("*.md")):
        dest = target / t.name
        if dest.exists():
            kept.append(dest)
        else:
            plan.append((dest, tailor(t.read_text(encoding="utf-8"), org, a.name, date)))
    pol = gov / "policies.md"
    status = f"in progress (from the Heim default, {date})"
    if pol.exists():
        text = pol.read_text(encoding="utf-8", errors="replace")
        if f"({org}/" not in text and f"`{org}/`" not in text:
            notes.append(f"policies.md exists and does not list {org}/. Add section 2 by hand, from "
                         "templates/heim/governance-compliance/policies.md.")
        kept.append(pol)
    else:
        text = POLICIES.read_text(encoding="utf-8")
        text = text.replace("{Org}", a.name).replace("{org}", org)
        text = text.replace("{source}", "the source is in this Heim").replace("{status}", status)
        plan.append((pol, text))

    print(f"Heim:         {f.name}  ({f.root})")
    print(f"Policy:       {a.name}, in {f.rel(target)}/  (Status: {status})\n")
    for dest, _ in plan:
        print(f"  {'wrote ' if a.yes else 'new   '} {f.rel(dest)}")
    for dest in kept:
        print(f"  kept   {f.rel(dest)}  (exists, not changed)")
    if gov_key:
        print(f"  {'wrote ' if a.yes else 'edit  '} {f.rel(f.plan)}  (`{gov_key}`)")
    for n in notes:
        print(f"  note   {n}")
    if a.yes:
        for dest, text in plan:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8", newline="\n")
        if gov_key:
            f.plan.write_text(with_governance(f.plan.read_text(encoding="utf-8"), gov_key), encoding="utf-8", newline="\n")
        text, changed = floor.add_structure_line(f.plan.read_text(encoding="utf-8"), "governance",
                                                 f"{a.name}'s policy for working with AI, from the Heim default.")
        if changed:
            f.plan.write_text(text, encoding="utf-8", newline="\n")
            print(f"  wrote  {f.rel(f.plan)}  (`structure:` + governance)")
        if plan:
            floor.stamp(gov, "governance-init", "policy")
        print(f"\n{len(plan)} written, {len(kept)} kept. Commit: docs(governance): {org} policy from the Heim default")
    else:
        print(f"\n{len(plan)} new, {len(kept)} kept. Nothing written: run again with --yes to write.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
