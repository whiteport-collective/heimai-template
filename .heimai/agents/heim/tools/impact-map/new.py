#!/usr/bin/env python3
"""Start an impact map from its template folder, then check it.

    [folder] [--project NAME] [--person NAME] [--workshop "topic"] [--heim DIR]

Writes impact-map.yaml (every place `[needed: ...]`) in the folder: the one given, else the Heim's impact map
folder (an old 02-impact-map/ is found too), else impact-map/ under heimdocs (no number in the name, open-glass
story 8.8 AC6). --workshop adds the next workshop-<n>-<topic>.md note. Never
overwrites. Ends with validate.py on the result. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor  # noqa: E402

HERE = Path(__file__).resolve().parent


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in t if not unicodedata.combining(c))).strip("-")


def fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def write_new(path: Path, text: str, f) -> None:
    if path.exists():
        print(f"  skipped  {f.rel(path)}  (exists, left as it is)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"  wrote    {f.rel(path)}")
    floor.stamp(path.parent, "impact-map/new.py", "impact-map")


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", help="the impact map's folder (default: the Heim's, else impact-map/ under heimdocs)")
    ap.add_argument("--project", help="the product's name, else the Heim's")
    ap.add_argument("--person", help="the person the workshops are with")
    ap.add_argument("--workshop", help="also write the next workshop note, on this topic")
    ap.add_argument("--heim")
    a = ap.parse_args()
    try:
        start = Path(a.folder).resolve() if a.folder else Path.cwd()
        while not start.exists():
            start = start.parent
        f = floor.load(start=start, heim=a.heim)
    except floor.FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    folder = Path(a.folder).resolve() if a.folder else (floor.impact_map_folder(f) or f.heimdocs / "impact-map")
    tpl = floor.templates_dir(__file__) / "impact-map"
    values = {"project": a.project or f.name, "person": a.person or "[needed: the person's name]",
              "date": dt.date.today().isoformat()}
    print(f"Heim: {f.name} ({f.root})")
    write_new(folder / "impact-map.yaml", fill((tpl / "impact-map.yaml").read_text(encoding="utf-8"), values), f)
    if a.workshop:
        n = 1 + max([int(m.group(1)) for p in folder.glob("workshop-*.md") if (m := re.match(r"workshop-(\d+)-", p.name))] or [0])
        write_new(folder / f"workshop-{n}-{slugify(a.workshop)}.md",
                  fill((tpl / "workshop.md").read_text(encoding="utf-8"), {**values, "n": str(n), "topic": a.workshop}), f)
    if floor.impact_map_folder(f) != folder.resolve():
        print(f"Note: the floor plan does not point at {f.rel(folder)}; add `impact_map: {f.rel(folder)}` to it, "
              "or the glass and scenario-index will not find the map.")
    print(flush=True)
    return subprocess.run([sys.executable, str(HERE / "validate.py"), str(folder)]).returncode


if __name__ == "__main__":
    sys.exit(main())
