#!/usr/bin/env python3
"""Make a field: a folder under the Heim's tasks folder with its field.md.

    new <field> [--title "Name"] [--about "one line"] [--owner ID] [--heim DIR]

The tasks folder is read from the floor plan like thread.py does. field.md comes from templates/thread/field.md
and never overwrites. Threads are added with thread.py new. See tool.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor  # noqa: E402
import thread  # noqa: E402


def cmd_new(a) -> int:
    f = floor.load(start=Path.cwd(), heim=a.heim)
    slug = thread.slugify(a.field)
    if not slug:
        print("Error: the field's name has no letters or digits", file=sys.stderr)
        return 2
    path = thread.tasks_folder(f) / slug / "field.md"
    values = {"title": a.title or a.field.strip().capitalize(), "owner": a.owner or "[needed: the owner's id]",
              "about": a.about or "[needed: one line: what this field is for]"}
    tpl = floor.templates_dir(__file__) / "thread" / "field.md"
    if not thread.write_new(path, thread.fill(tpl.read_text(encoding="utf-8"), values)):
        print(f"  skipped  {f.rel(path)}  (exists, left as it is)")
        return 0
    print(f"Heim: {f.name} ({f.root})")
    print(f"  wrote    {f.rel(path)}")
    floor.stamp(path, "field.py", "field")
    thread.print_needed(f, path)
    return 0


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="make a field")
    n.add_argument("field", help="the folder's name under the tasks folder")
    n.add_argument("--title", help="the field's name as shown, else the folder's name capitalised")
    n.add_argument("--about", help="one line: what the field is for")
    n.add_argument("--owner", help="the owner's id, as in relations")
    n.add_argument("--heim")
    a = ap.parse_args()
    try:
        return cmd_new(a)
    except (OSError, floor.FloorError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
