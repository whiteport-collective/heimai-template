#!/usr/bin/env python3
"""Make a thread: a process file in a field's folder under the Heim's tasks folder.

    new <field> "<Title>" [--about "one line"] [--point "text | who" ...] [--owner NAME]  (else the field's owner) [--due YYYY-MM-DD]
        [--by NAME] [--slug NAME] [--heim DIR]
    new --field <field> "<Title>" ...     (the field as an option; the same)

    history <field> <thread> "<What>" [--note "..."] [--date YYYY-MM-DD] [--heim DIR]
        adds a dated row, `| date | What | Note |`, at the end of the thread's History table

A point is `text`, `text | who` or `text | when | who`; without a who the row says [needed: who].

The tasks folder is read from the floor plan (`tasks:`; else .heimai/tasks/ or tasks/). The field must have a
field.md (field.py new). The file is named <field>/<slug>.md from the template in templates/thread/, a link to
it is added under the field's `## Threads`, and it never overwrites. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor  # noqa: E402

GLOB = re.compile(r"[*?\[]")


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def tasks_folder(f: "floor.Floor") -> Path:
    """The processes folder: the first `tasks:` entry that is a folder, else the folder the entries share, else the default."""
    default = f.root / (".heimai/tasks" if f.format == 2 else "tasks")
    entries = f.config.get("tasks")
    entries = [entries] if isinstance(entries, str) else [str(e) for e in (entries or []) if e]
    for e in entries:
        if not GLOB.search(e) and (f.root / e).is_dir():
            return (f.root / e).resolve()
    dirs = []
    for e in entries:
        m = GLOB.search(e)
        parts = Path(e[:m.start()] if m else e).parts
        dirs.append(parts if m else parts[:-1])
    if dirs:
        common = []
        for level in zip(*dirs):
            if len(set(level)) != 1:
                break
            common.append(level[0])
        if common:
            return (f.root / Path(*common)).resolve()
    return default.resolve()


def field_owner(field_md: Path) -> str:
    """The owner a field's card names (`{who: "x", as: owner}`); empty when it has none or still says [needed]."""
    m = re.search(r"\{\s*who:\s*\"?([^\",}]+?)\"?\s*,\s*as:\s*owner\s*\}", field_md.read_text(encoding="utf-8"))
    return m.group(1).strip() if m and not m.group(1).startswith("[") else ""


def write_new(path: Path, text: str) -> bool:
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def add_link(field_md: Path, title: str, slug: str) -> bool:
    """A line under `## Threads` in field.md, at the end of that section; False when it is there already."""
    text = field_md.read_text(encoding="utf-8")
    link = f"- [{title}]({slug}.md)"
    if f"]({slug}.md)" in text:
        return False
    lines = text.rstrip("\n").split("\n")
    heads = [i for i, ln in enumerate(lines) if re.match(r"^##\s+Threads\s*$", ln)]
    if not heads:
        lines += ["", "## Threads", link]
    else:
        end = heads[0] + 1
        for i in range(heads[0] + 1, len(lines)):
            if lines[i].startswith("#"):
                break
            if lines[i].strip():
                end = i + 1
        lines.insert(end, link)
    field_md.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return True


def print_needed(f: "floor.Floor", path: Path) -> None:
    for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for m in re.findall(r"\[needed[^\]]*\]", ln):
            print(f"  {m}  ({f.rel(path)}:{i})")


def point_row(p: str) -> str:
    parts = [x.strip() for x in p.split("|")]
    if len(parts) > 3 or not parts[0]:
        raise floor.FloorError(f"a point is 'text', 'text | who' or 'text | when | who': {p!r}")
    text, when, who = parts[0], "", ""
    if len(parts) == 2:
        who = parts[1]
    elif len(parts) == 3:
        when, who = parts[1], parts[2]
    return f"| {text} | {when} | {who or '[needed: who]'} | open |".replace("|  |", "| |")


def cmd_new(a) -> int:
    f = floor.load(start=Path.cwd(), heim=a.heim)
    if a.title is None:
        a.title, a.field = a.field, a.field_opt
    if not a.field or not a.title:
        print('Error: give the field and the title: new <field> "<Title>" or new --field <field> "<Title>"', file=sys.stderr)
        return 2
    folder = tasks_folder(f) / slugify(a.field)
    if not (folder / "field.md").is_file():
        print(f"Error: the field '{slugify(a.field)}' has no field.md in {f.rel(folder)}; make it first: "
              f"field.py new {slugify(a.field)} --title \"<the field's name>\"", file=sys.stderr)
        return 2
    slug = a.slug or slugify(a.title)
    if not slug:
        print("Error: the title has no letters or digits", file=sys.stderr)
        return 2
    owner = a.owner or field_owner(folder / "field.md")
    if not owner:
        print(f"Error: no owner: give --owner NAME (the field '{slugify(a.field)}' names none).", file=sys.stderr)
        return 2
    tpl = floor.templates_dir(__file__) / "thread" / "thread.md"
    points = a.point or ["[needed: the first point]"]
    values = {
        "title": a.title,
        "when": f"Due by {a.due}" if a.due else "Ongoing",
        "field": slugify(a.field),
        "owner": owner,
        "about": a.about or "[needed: one paragraph: what this is and why]",
        "points": chr(10).join(point_row(p) for p in points),
        "date": dt.date.today().isoformat(),
        "by": a.by or "an agent",
    }
    path = folder / f"{slug}.md"
    if not write_new(path, fill(tpl.read_text(encoding="utf-8"), values)):
        print(f"  skipped  {f.rel(path)}  (exists, left as it is)")
        return 0
    print(f"Heim: {f.name} ({f.root})")
    print(f"  wrote    {f.rel(path)}")
    floor.stamp(path, "thread.py", "thread")
    if add_link(folder / "field.md", a.title, slug):
        print(f"  added    a link under ## Threads in {f.rel(folder / 'field.md')}")
    print_needed(f, path)
    return 0


def add_history_row(text: str, row: str) -> str:
    """The row after the last row of the History table; a thread with no History gets one at its end."""
    lines = text.rstrip("\n").split("\n")
    heads = [i for i, ln in enumerate(lines) if re.match(r"^##\s+History\s*$", ln)]
    if not heads:
        return "\n".join(lines + ["", "## History", "| Date | What | Note |", "|---|---|---|", row]) + "\n"
    at = heads[0] + 1
    for i in range(heads[0] + 1, len(lines)):
        if lines[i].startswith("#"):
            break
        if lines[i].lstrip().startswith("|"):
            at = i + 1
    lines.insert(at, row)
    return "\n".join(lines) + "\n"


def cmd_history(a) -> int:
    f = floor.load(start=Path.cwd(), heim=a.heim)
    path = tasks_folder(f) / slugify(a.field) / f"{slugify(a.thread.removesuffix('.md'))}.md"
    if not path.is_file():
        print(f"Error: no thread {f.rel(path)}; make it first: thread.py new {slugify(a.field)} \"<Title>\"", file=sys.stderr)
        return 2
    def cell(x: str) -> str:
        return " ".join(x.replace("|", "/").split())
    if not cell(a.what):
        print("Error: say what happened", file=sys.stderr)
        return 2
    row = f"| {a.date or dt.date.today().isoformat()} | {cell(a.what)} | {cell(a.note or '')} |".replace("|  |", "| |")
    path.write_text(add_history_row(path.read_text(encoding="utf-8"), row), encoding="utf-8", newline="\n")
    print(f"  added    a history row to {f.rel(path)}")
    return 0


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="make a thread in a field")
    n.add_argument("field", help="the field's folder name under the tasks folder (or give --field and only the title)")
    n.add_argument("title", nargs="?")
    n.add_argument("--field", dest="field_opt", help="the field as an option")
    n.add_argument("--about", help="one paragraph: what this is and why")
    n.add_argument("--point", action="append", help="a point, 'text', 'text | who' or 'text | when | who', in the person's language; repeat for more")
    n.add_argument("--owner", help="who owns the thread; without it the field's owner, and with neither the script asks for it")
    n.add_argument("--due", help="YYYY-MM-DD; without it the thread is ongoing")
    n.add_argument("--by", help="who made it, for the history row")
    n.add_argument("--slug", help="the file's name, else made from the title")
    n.add_argument("--heim")
    h = sub.add_parser("history", help="add a dated row to a thread's History table")
    h.add_argument("field", help="the field's folder name")
    h.add_argument("thread", help="the thread's file name, with or without .md")
    h.add_argument("what", help="what happened, one line")
    h.add_argument("--note", help="the Note column: who, or why")
    h.add_argument("--date", help="YYYY-MM-DD; without it today")
    h.add_argument("--heim")
    a = ap.parse_args()
    try:
        return cmd_history(a) if a.cmd == "history" else cmd_new(a)
    except (OSError, floor.FloorError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
