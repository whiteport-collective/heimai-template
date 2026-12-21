#!/usr/bin/env python3
"""Start a scenario from its template, numbered in the project's scenarios folder.

    <project> "<Title>" --persona NAME --force NAME [--slug NAME] [--lang CODE] [--heim DIR]

<project> is a folder under the projects folder, a path, or `heim` (as index.py takes it). Writes
07-design/scenarios/NN-<slug>.md with the next number, from templates/scenario.md, with every place
the persona walks `[needed: ...]`. When the project or the Heim has an impact map, persona and force must be
on it. Never overwrites. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index  # noqa: E402
from index import floor  # noqa: E402


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("title")
    ap.add_argument("--persona", required=True, help="as named on the impact map")
    ap.add_argument("--force", required=True, help="the force the scenario ends in, as named on the map")
    ap.add_argument("--slug")
    ap.add_argument("--lang", help="the language the scenario is written in (else the floor plan's `language:`, else en)")
    ap.add_argument("--heim")
    a = ap.parse_args()
    try:
        f = floor.load(heim=a.heim)
        project, _ = index.resolve(f, a.project)
        map_path, _ = index.find_map(project, f)
        persona = a.persona
        if map_path:
            personas = index.load_map(map_path)
            why = index.check_tag(personas, f"{a.persona} / {a.force}")
            if why:
                print(f"Error: {why}; the scenario's persona and force are on {f.rel(map_path)}", file=sys.stderr)
                return 2
            persona = index.match_persona(personas, a.persona).name
        else:
            print("Note: no impact map found; the persona and force are not checked.")
        slug = a.slug or index.slugify(a.title)
        if not slug:
            print("Error: the title has no letters or digits", file=sys.stderr)
            return 2
        sdir = project / index.SCENARIO_DIRS[0]
        old = project / index.SCENARIO_DIRS[1]
        if old.is_dir() and not sdir.is_dir():
            print(f"Error: {f.rel(old)} is the older shape and is only read; move it to 07-design/scenarios/ first", file=sys.stderr)
            return 2
        nums = [int(m.group(1)) for p in sdir.glob("*.md") if (m := re.match(r"(\d+)-", p.name)) and p.name != "00-index.md"]
        path = sdir / f"{max(nums or [0]) + 1:02d}-{slug}.md"
        text = (floor.templates_dir(__file__) / "scenario.md").read_text(encoding="utf-8")
        for k, v in {"slug": slug, "title": a.title, "persona": persona, "force": a.force, "date": dt.date.today().isoformat(),
                     "lang": a.lang or str(f.config.get("language") or "en")}.items():
            text = text.replace("{{" + k + "}}", v)
        if path.exists():
            print(f"  skipped  {f.rel(path)}  (exists, left as it is)")
            return 0
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except (OSError, floor.FloorError, index.Refused) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    print(f"Heim: {f.name} ({f.root})")
    print(f"  wrote    {f.rel(path)}")
    floor.stamp(path, "scenario-index/new.py", "scenario")
    for i, ln in enumerate(text.splitlines(), 1):
        if re.search(r"\[needed", ln) and not ln.lstrip().startswith("<!--"):
            print(f"  {ln.strip()[:90]}  ({f.rel(path)}:{i})")
    print(f"Next: fill the steps, then `index.py check {a.project}`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
