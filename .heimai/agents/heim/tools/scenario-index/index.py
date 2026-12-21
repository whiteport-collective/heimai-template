#!/usr/bin/env python3
"""List a project's scenarios and their steps with their usage-goal tags, check every tag
against the impact map and every step against the page and state it calls, and write the index.

    list  [<project>] [--heim DIR] [--json]
    check [<project>] [--heim DIR]
    write <project> [--heim DIR]

<project> is a folder name under the Heim's projects folder(s), a path, or `heim` for
the Heim's own heimdocs. Without it, list and check every project that has scenarios.
Scenarios are <project>/07-design/scenarios/NN-*.md (decision 26); an older project's
C-UX-Scenarios/ is read, never written. A step calls a page and a state: the page is
07-design/pages/<path>/<page>.md (templates/page.md), the state a `#### Name {#id}` in its
`.states` block, which links back to the step (`../scenarios/NN-x.md#sN`). A tag is `Persona / Force` as named in
impact-map/impact-map.yaml (02-impact-map/ in a Heim not yet moved; the project's own, else the Heim's). Folders come from
the floor plan (../heim-floor/floor.py). See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor  # noqa: E402

try:
    import yaml  # type: ignore
except ImportError:
    yaml = None

MARKER = "<!-- Written by tools/scenario-index (index.py write). Change the scenarios, not this file. -->"
SCENARIO_DIRS = ("07-design/scenarios", "C-UX-Scenarios")   # the first is written, the second only read
TOO_MANY_SCREENS = 15


class Refused(Exception):
    pass


@dataclass
class Screen:
    """A step of a scenario: a page in one of its states. The older Screens table has no state."""
    n: str
    name: str
    page: str           # the page's path under 07-design/pages/, without .md (`impact-map/persona`)
    does: str
    tags: list[str]
    line: int
    state: str = ""     # the state's id in the page; empty in the older form
    stepped: bool = False   # read from a ## Steps table (the playlist form)


@dataclass
class PageState:
    id: str
    name: str
    marker: str         # the object id the marker is on, or ""
    steps: list[tuple[str, str]]    # (scenario file name, step number) from the Steps line
    shows: list[str]    # the sketch blocks its show marks place
    letter: str = ""    # the marker's letter, A
    when: str = ""      # when the page is in this state


@dataclass
class Page:
    path: str           # under 07-design/pages/, without .md
    file: Path
    title: str
    states: dict[str, PageState]
    objects: set[str]
    blocks: set[str]    # the ids of the sketch blocks at the end


@dataclass
class Scenario:
    file: Path
    title: str
    persona: str
    goal: str
    status: str
    screens: list[Screen] = field(default_factory=list)


@dataclass
class Problem:
    level: str      # error | warning
    where: str
    text: str


# ---------- reading ----------

def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def front_matter(text: str) -> tuple[dict, str, int]:
    """(front matter, body, the line number where the body starts)."""
    if not text.startswith("---"):
        return {}, text, 1
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text, 1
    raw = text[3:end]
    body_start = text.count("\n", 0, end + 4) + 2
    data: dict = {}
    if yaml is not None:
        try:
            loaded = yaml.safe_load(raw)
            data = loaded if isinstance(loaded, dict) else {}
        except yaml.YAMLError:
            data = floor.parse_flat_yaml(raw)
    else:
        data = floor.parse_flat_yaml(raw)
    nl = text.find("\n", end + 4)
    return data, text[nl + 1:] if nl >= 0 else "", body_start


def cells(line: str) -> list[str]:
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", inner)]


LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def page_of(target: str) -> str | None:
    """`../pages/impact-map/persona.md#x` -> `impact-map/persona`; the older `../pages/<page>/spec.md` -> `<page>`."""
    target = target.split("#", 1)[0]
    m = re.search(r"pages/(.+?)/spec\.md$", target)
    if m:
        return m.group(1)
    m = re.search(r"pages/(.+?)\.md$", target)
    return m.group(1) if m else None


def screen_name_and_page(cell: str) -> tuple[str, str]:
    m = LINK.search(cell)
    if m:
        name, target = m.group(1).strip(), m.group(2)
        return name, page_of(target) or slugify(name)
    name = re.sub(r"[*_`]", "", cell).replace("✓", "").strip()
    name = re.sub(r"\s*\(?success\)?\s*$", "", name, flags=re.IGNORECASE).strip()
    return name, slugify(name)


def split_tags(cell: str) -> list[str]:
    cell = re.sub(r"[`*]", "", cell).strip()
    if not cell or re.fullmatch(r"\[needed[^\]]*\]|-|—|none", cell, re.IGNORECASE):
        return []
    return [t.strip() for t in cell.split(";") if t.strip()]


def read_scenario(path: Path) -> Scenario:
    text = path.read_text(encoding="utf-8")
    fm, body, first = front_matter(text)
    lines = body.splitlines()
    title = str(fm.get("title") or "")
    persona = str(fm.get("persona") or "")
    for ln in lines:
        if not title and ln.startswith("# "):
            title = ln[2:].strip()
        m = re.match(r"\*\*(Persona|Archetype):\*\*\s*(.+)", ln)
        if m and not persona:
            persona = m.group(2).strip()
    sc = Scenario(file=path, title=title or path.stem, persona=persona,
                  goal=str(fm.get("goal") or ""), status=str(fm.get("status") or ""))

    in_screens = False
    stepped = False
    header: list[str] | None = None
    for i, ln in enumerate(lines):
        lineno = first + i
        if ln.startswith("## "):
            head = ln[3:].strip().lower()
            in_screens = head.startswith("screens") or head.startswith("steps")
            stepped = head.startswith("steps")
            header = None
            continue
        if not in_screens:
            continue
        if ln.strip().startswith("|"):
            row = cells(ln)
            if header is None:
                header = [h.lower() for h in row]
                continue
            if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in row):
                continue
            col = {h: k for k, h in enumerate(header)}
            i_name = next((k for h, k in col.items() if "screen" in h or "page" in h), 1 if len(row) > 1 else 0)
            i_state = next((k for h, k in col.items() if h == "state"), None)
            i_tag = next((k for h, k in col.items() if "serves" in h or "goal" in h), None)
            i_n = next((k for h, k in col.items() if h in ("#", "n", "no", "nr", "step")), None)
            i_does = next((k for h, k in col.items() if k not in (i_name, i_state, i_tag, i_n)), None)
            name, page = screen_name_and_page(row[i_name] if i_name < len(row) else "")
            if not name or name.lower().startswith("[needed"):
                continue
            state = ""
            if i_state is not None and i_state < len(row):
                sm = LINK.search(row[i_state])
                if sm and "#" in sm.group(2):
                    state = sm.group(2).split("#", 1)[1]
                    page = page_of(sm.group(2)) or page
                else:
                    state = slugify(re.sub(r"[*_`]", "", row[i_state]))
            tags = split_tags(row[i_tag]) if i_tag is not None and i_tag < len(row) else []
            sc.screens.append(Screen(n=row[i_n] if i_n is not None and i_n < len(row) else str(len(sc.screens) + 1),
                                     name=name, page=page, tags=tags, line=lineno, state=state, stepped=stepped,
                                     does=row[i_does] if i_does is not None and i_does < len(row) else ""))
        else:
            m = re.match(r"^\s*(\d+)\.\s+\*\*(.+?)\*\*(.*)$", ln)     # the older numbered list form
            if m:
                name, page = screen_name_and_page(m.group(2))
                sc.screens.append(Screen(n=m.group(1), name=name, page=page, does=m.group(3).strip(" —-"),
                                         tags=[], line=lineno))
    return sc


DIV_OPEN = re.compile(r"^(:{3,})\s*\{([^}]*)\}\s*$")
DIV_CLOSE = re.compile(r"^:{3,}\s*$")
ITEM = re.compile(r"^####\s+(.+?)\s*\{#([^}\s]+)[^}]*\}\s*$")
STEP_LINK = re.compile(r"\(([^)#\s]*?([^/)#\s]+\.md))#s(\d+)\)")


def read_page(path: Path, rel: str) -> Page:
    """A page file: its states (marker, steps, show marks), its objects and its sketch blocks."""
    text = path.read_text(encoding="utf-8")
    fm, body, _ = front_matter(text)
    title = str(fm.get("title") or "")
    pg = Page(path=rel, file=path, title=title, states={}, objects=set(), blocks=set())
    stack: list[str] = []          # the classes of the open divs, innermost last
    item: PageState | None = None
    for ln in body.splitlines():
        if not title and ln.startswith("# "):
            pg.title = title = ln[2:].strip()
        m = DIV_OPEN.match(ln)
        if m:
            attrs = m.group(2)
            show = re.search(r"show=#([^\s}]+)", attrs)
            if show and item and "states" in stack:
                item.shows.append(show.group(1))
            ident = re.search(r"#([^\s}.]+)", attrs.replace(f"show=#{show.group(1)}", "") if show else attrs)
            classes = re.findall(r"\.([\w-]+)", attrs)
            if ident and "block" in classes:
                pg.blocks.add(ident.group(1))
            stack.append(classes[0] if classes else "")
            continue
        if DIV_CLOSE.match(ln):
            if stack:
                stack.pop()
            continue
        im = ITEM.match(ln)
        if im and stack and stack[-1] == "states":
            item = PageState(id=im.group(2), name=im.group(1).strip(), marker="", steps=[], shows=[])
            pg.states[item.id] = item
            continue
        if im and stack and stack[-1] == "objects":
            pg.objects.add(im.group(2))
            continue
        if ln.startswith("## "):
            item = None
        if item and ln.strip().startswith("|"):
            row = cells(ln)
            key = re.sub(r"[*_]", "", row[0]).strip().lower() if row else ""
            val = row[1] if len(row) > 1 else ""
            if key == "marker":
                om = re.search(r"`([^`]+)`", val)
                item.marker = om.group(1) if om else ""
                lm = re.match(r"\s*([A-Z])\b", val)
                item.letter = lm.group(1) if lm and om else ""
            elif key == "when":
                item.when = val
            elif key == "steps":
                item.steps = [(sm.group(2), sm.group(3)) for sm in STEP_LINK.finditer(val)]
        oid = re.match(r"^\|\s*Object id\s*\|\s*`([^`]+)`", ln)      # the older spec.md
        if oid:
            pg.objects.add(oid.group(1))
    return pg


def read_pages(project: Path) -> dict[str, Page]:
    root = project / "07-design" / "pages"
    pages: dict[str, Page] = {}
    if not root.is_dir():
        return pages
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).with_suffix("").as_posix()
        if p.name == "spec.md":                     # the older pages/<page>/spec.md
            rel = p.parent.relative_to(root).as_posix()
        try:
            pages[rel] = read_page(p, rel)
        except OSError:
            continue
    return pages


# ---------- the Heim, the project, the map ----------

def resolve(f, arg: str) -> tuple[Path, str]:
    if arg == "heim":
        return f.heimdocs, f.name
    for pf in f.projects:
        if (pf / arg).is_dir():
            folder = (pf / arg).resolve()
            break
    else:
        p = Path(arg)
        if not p.is_dir():
            raise Refused(f"no project {arg!r} in {', '.join(f.rel(p) for p in f.projects)}, and no such folder")
        folder = p.resolve()
    name = folder.name
    card = folder / "feature.yaml"
    if card.is_file():
        try:
            name = str(floor.read_yaml(card).get("feature") or name)
        except floor.FloorError:
            pass
    return folder, name


def scenario_dir(project: Path) -> Path | None:
    for d in SCENARIO_DIRS:
        if (project / d).is_dir():
            return project / d
    return None


def all_projects(f) -> list[tuple[Path, str]]:
    found = []
    if scenario_dir(f.heimdocs):
        found.append((f.heimdocs, f.name))
    for pf in f.projects:
        if pf.is_dir():
            for d in sorted(pf.iterdir()):
                if d.is_dir() and scenario_dir(d):
                    found.append(resolve(f, str(d)))
    return found


def find_map(project: Path, f) -> tuple[Path | None, str]:
    """The project's own map, else the Heim's (the floor plan's `impact_map:`, see heim-floor)."""
    own = "the Heim's" if project.resolve() == f.heimdocs.resolve() else "the project's"
    hits = sorted(project.glob("*impact-map/impact-map.yaml"))
    if hits:
        return hits[0], own
    heims = floor.impact_map_folder(f)
    if heims and (heims / "impact-map.yaml").is_file():
        return heims / "impact-map.yaml", "the Heim's"
    return None, ""


@dataclass
class Persona:
    name: str
    forces: dict[str, dict]     # casefolded name -> force


def load_map(path: Path) -> list[Persona]:
    if yaml is None:
        raise floor.FloorError("PyYAML is needed to read the impact map: python -m pip install pyyaml")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise floor.FloorError(f"cannot read {path}: {e}") from e
    out = []
    for p in data.get("personas") or []:
        if isinstance(p, dict) and p.get("name"):
            forces = {str(fo.get("name", "")).strip().casefold(): fo
                      for fo in p.get("forces") or [] if isinstance(fo, dict) and fo.get("name")}
            out.append(Persona(name=str(p["name"]).strip(), forces=forces))
    return out


def match_persona(personas: list[Persona], who: str) -> Persona | None:
    w = who.strip().casefold()
    for p in personas:
        if p.name.casefold() == w:
            return p
    first = [p for p in personas if p.name.split()[0].casefold() == w]
    return first[0] if len(first) == 1 else None


def check_tag(personas: list[Persona], tag: str) -> str | None:
    """None when the tag is on the map, else the reason."""
    if "/" not in tag:
        return f"'{tag}' is not `Persona / Force`"
    who, force = (s.strip() for s in tag.split("/", 1))
    p = match_persona(personas, who)
    if not p:
        names = [q.name for q in personas]
        near = difflib.get_close_matches(who, names + [n.split()[0] for n in names], n=1, cutoff=0.5)
        return f"no persona '{who}' on the map" + (f" (did you mean {near[0]}?)" if near else "")
    if force.casefold() not in p.forces:
        names = [fo.get("name") for fo in p.forces.values()]
        near = difflib.get_close_matches(force, names, n=1, cutoff=0.5)
        return f"{p.name} has no force '{force}'" + (f" (did you mean '{near[0]}'?)" if near else "")
    return None


# ---------- one project ----------

@dataclass
class Report:
    project: Path
    name: str
    sdir: Path | None
    map_path: Path | None
    map_whose: str
    personas: list[Persona]
    scenarios: list[Scenario]
    problems: list[Problem]
    pages: dict[str, Page] = field(default_factory=dict)


def build(f, project: Path, name: str) -> Report:
    sdir = scenario_dir(project)
    map_path, whose = find_map(project, f)
    personas = load_map(map_path) if map_path else []
    scenarios = [read_scenario(p) for p in sorted(sdir.glob("*.md")) if not p.name.startswith("00-")] if sdir else []
    pages = read_pages(project)
    problems: list[Problem] = []
    if not sdir:
        problems.append(Problem("error", f.rel(project), "no 07-design/scenarios/ (or C-UX-Scenarios/)"))
    if not map_path:
        problems.append(Problem("error", f.rel(project), "no impact map (impact-map/impact-map.yaml) in the project or the Heim: the tags cannot be checked"))
    for sc in scenarios:
        where = sc.file.name
        if not sc.screens:
            problems.append(Problem("warning", where, "no screens found under ## Screens"))
        if len(sc.screens) > TOO_MANY_SCREENS:
            problems.append(Problem("warning", where, f"{len(sc.screens)} screens: consider splitting it"))
        if personas and sc.persona and not match_persona(personas, sc.persona):
            problems.append(Problem("error", where, f"the persona '{sc.persona}' is not on the map"))
        if personas and sc.goal:
            reason = check_tag(personas, sc.goal)
            if reason:
                problems.append(Problem("error", f"{where} goal", reason))
            else:
                who, force = (s.strip() for s in sc.goal.split("/", 1))
                fo = match_persona(personas, who).forces[force.casefold()]
                if str(fo.get("dir")) == "-":
                    problems.append(Problem("warning", f"{where} goal", f"'{force}' is a force away; a scenario's goal is usually a force toward"))
        seen = set()
        for s in sc.screens:
            at = f"{where}:{s.line} {'step' if s.stepped else 'screen'} {s.n} ({s.name})"
            if not s.stepped and s.page in seen:
                problems.append(Problem("warning", at, "the same screen twice in one scenario"))
            seen.add(s.page)
            if s.stepped:
                pg = pages.get(s.page)
                if not pg:
                    problems.append(Problem("warning", at, f"the page pages/{s.page}.md is not designed yet"))
                elif not s.state:
                    problems.append(Problem("error", at, "no state: a step calls a page and one of its states"))
                elif s.state not in pg.states:
                    near = difflib.get_close_matches(s.state, list(pg.states), n=1, cutoff=0.5)
                    problems.append(Problem("error", at, f"pages/{s.page}.md has no state #{s.state}"
                                            + (f" (did you mean #{near[0]}?)" if near else "")))
                elif (sc.file.name, s.n) not in pg.states[s.state].steps:
                    problems.append(Problem("warning", at, f"the state #{s.state} in pages/{s.page}.md does not link back to this step "
                                            f"(its Steps line: ../scenarios/{sc.file.name}#s{s.n})"))
            if not s.tags:
                problems.append(Problem("warning", at, "no usage goal tagged"))
            for t in s.tags:
                reason = check_tag(personas, t) if personas else None
                if reason:
                    problems.append(Problem("error", at, reason))
    # the pages, from their side: steps that point back, markers on objects, sketches shown
    calls = {(sc.file.name, s.n): (s.page, s.state) for sc in scenarios for s in sc.screens if s.stepped}
    for pg in pages.values():
        if pg.file.name == "spec.md":
            continue
        for st in pg.states.values():
            at = f"pages/{pg.path}.md #{st.id}"
            for (scen, n) in st.steps:
                if (scen, n) not in calls:
                    problems.append(Problem("warning", at, f"links to step {n} of {scen}, which does not exist"))
                elif calls[(scen, n)] != (pg.path, st.id):
                    page, state = calls[(scen, n)]
                    problems.append(Problem("warning", at, f"links to step {n} of {scen}, which calls pages/{page}.md #{state}"))
            if st.marker and st.marker not in pg.objects:
                problems.append(Problem("warning", at, f"the marker is on `{st.marker}`, which is not in the page's Objects"))
            for b in st.shows:
                if b not in pg.blocks:
                    problems.append(Problem("warning", at, f"shows #{b}, a sketch block the file does not have"))
            if st.steps and not st.shows:
                problems.append(Problem("warning", at, "a step calls it, and it has no sketch"))
        shown = {b for st in pg.states.values() for b in st.shows}
        for b in sorted(pg.blocks - shown):
            problems.append(Problem("warning", f"pages/{pg.path}.md", f"the sketch block #{b} is shown by no state"))
    return Report(project, name, sdir, map_path, whose, personas, scenarios, problems, pages)


def has_spec(r: Report, page: str) -> bool:
    return page in r.pages


def page_link(r: Report, page: str) -> str:
    """The page's file, relative to the scenarios folder."""
    pg = r.pages.get(page)
    if pg and pg.file.name == "spec.md":
        return f"../pages/{page}/spec.md"
    return f"../pages/{page}.md"


# ---------- output ----------

def print_report(f, r: Report, only_problems: bool) -> None:
    print(f"Project: {r.name}  ({f.rel(r.project)})")
    print(f"  scenarios:  {f.rel(r.sdir) if r.sdir else '(none)'}")
    print(f"  impact map: {f.rel(r.map_path) + '  (' + r.map_whose + ')' if r.map_path else '(none)'}")
    if not only_problems:
        for sc in r.scenarios:
            meta = " · ".join(x for x in (sc.persona, f"goal: {sc.goal}" if sc.goal else "", sc.status) if x)
            print(f"\n  {sc.file.name}  {sc.title}" + (f"  ({meta})" if meta else ""))
            for s in sc.screens:
                tags = "; ".join(s.tags) or "-"
                where = f"{s.page}#{s.state}" if s.stepped else s.name
                print(f"    {s.n:>3}  {where[:44]:44}  {tags[:56]:56}  {'page' if has_spec(r, s.page) else ''}".rstrip())
        if r.pages:
            print("\n  Pages:")
            for path, pg in sorted(r.pages.items()):
                depth = path.count("/")
                states = ", ".join(pg.states) or "-"
                print(f"    {'  ' * depth}{path.rsplit('/', 1)[-1]}  ({states})")
    errors = [p for p in r.problems if p.level == "error"]
    warnings = [p for p in r.problems if p.level == "warning"]
    if r.problems:
        print("\n  Problems:")
        for p in errors + warnings:
            print(f"    {p.level:7}  {p.where}: {p.text}")
    screens = sum(len(sc.screens) for sc in r.scenarios)
    tagged = sum(1 for sc in r.scenarios for s in sc.screens if s.tags)
    print(f"\n  {plural(len(r.scenarios), 'scenario')}, {plural(screens, 'step')}, {tagged} tagged, "
          f"{plural(len(r.pages), 'page')}, "
          f"{plural(len(errors), 'error')}, {plural(len(warnings), 'warning')}. "
          f"{'Not on the map.' if errors else 'Every tag is on the map.'}")


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def as_json(f, r: Report) -> dict:
    return {
        "project": f.rel(r.project), "name": r.name,
        "scenarios_folder": f.rel(r.sdir) if r.sdir else None,
        "impact_map": f.rel(r.map_path) if r.map_path else None,
        "scenarios": [{"file": sc.file.name, "title": sc.title, "persona": sc.persona, "goal": sc.goal,
                       "status": sc.status,
                       "steps": [{"n": s.n, "name": s.name, "page": s.page, "state": s.state, "does": s.does,
                                  "serves": s.tags, "designed": has_spec(r, s.page)} for s in sc.screens]}
                      for sc in r.scenarios],
        "pages": [{"page": path, "title": pg.title, "file": f.rel(pg.file),
                   "states": [{"id": st.id, "name": st.name, "marker": st.marker,
                               "steps": [f"{a}#s{n}" for a, n in st.steps], "sketches": st.shows}
                              for st in pg.states.values()],
                   "objects": sorted(pg.objects)} for path, pg in sorted(r.pages.items())],
        "problems": [p.__dict__ for p in r.problems],
    }


def index_text(r: Report) -> str:
    today = dt.date.today().isoformat()
    screens = sum(len(sc.screens) for sc in r.scenarios)
    out = [MARKER, "", f"# Scenarios: {r.name}", "",
           f"{today} · {len(r.scenarios)} scenarios · {screens} steps · {len(r.pages)} pages designed", "",
           "| # | Scenario | Persona | Goal | Steps | Status |", "|---|---|---|---|---|---|"]
    for sc in r.scenarios:
        num = re.match(r"(\d+)", sc.file.name)
        goal = sc.goal.split("/", 1)[1].strip() if "/" in sc.goal else sc.goal
        out.append(f"| {num.group(1) if num else ''} | [{sc.title}]({sc.file.name}) | {sc.persona} | {goal} | "
                   f"{len(sc.screens)} | {sc.status} |")
    pages: dict[str, dict] = {}
    for sc in r.scenarios:
        num = re.match(r"(\d+)", sc.file.name)
        for s in sc.screens:
            e = pages.setdefault(s.page, {"name": s.name, "where": [], "tags": [], "states": {}})
            ref = f"{num.group(1) if num else sc.file.stem} ({s.n})"
            e["where"].append(ref)
            e["tags"] += [t for t in s.tags if t not in e["tags"]]
            if s.state:
                e["states"].setdefault(s.state, []).append(ref)
    for path, pg in r.pages.items():
        e = pages.setdefault(path, {"name": pg.title or path, "where": [], "tags": [], "states": {}})
        if pg.title:
            e["name"] = pg.title
        for sid in pg.states:
            e["states"].setdefault(sid, [])
    out += ["", "## Pages", "",
            "The pages as a tree, each with its states and the steps that call them, as scenario (step).", "",
            "| Page | States, and the steps that call them | Serves | Designed |", "|---|---|---|---|"]
    for path in sorted(pages):
        e = pages[path]
        depth = path.count("/")
        indent = "&emsp;" * depth
        states = "; ".join(f"{sid}: {', '.join(refs) or '-'}" for sid, refs in e["states"].items())
        if not states:
            states = ", ".join(e["where"]) or "-"
        link = f"[{e['name']}]({page_link(r, path)})" if has_spec(r, path) else e["name"]
        out.append(f"| {indent}{link} | {states} | {'; '.join(e['tags']) or '-'} | {'yes' if has_spec(r, path) else 'not yet'} |")
    out += ["", "## By usage goal", "",
            "Every force on the map and the pages that answer it; a force with none is not designed for yet.", "",
            "| Persona / Force | Pages |", "|---|---|"]
    for p in r.personas:
        for fo in p.forces.values():
            fname = str(fo.get("name"))
            hits = [e["name"] for e in pages.values()
                    if any(check_tag([p], t) is None and t.split("/", 1)[1].strip().casefold() == fname.casefold()
                           for t in e["tags"] if "/" in t)]
            out.append(f"| {p.name} / {fname} ({fo.get('dir', '')}) | {', '.join(hits) or '-'} |")
    return "\n".join(out) + "\n"


# ---------- commands ----------

def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description="Scenarios and screens with their usage goals (see tool.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "check"):
        s = sub.add_parser(name)
        s.add_argument("project", nargs="?", help="a folder under projects, a path, or heim (default: every project with scenarios)")
        s.add_argument("--heim", help="the Heim's folder (default: the nearest at or above here)")
        if name == "list":
            s.add_argument("--json", action="store_true")
    s = sub.add_parser("write")
    s.add_argument("project", help="a folder under projects, a path, or heim")
    s.add_argument("--heim")
    a = ap.parse_args()

    try:
        f = floor.load(start=Path(a.project) if a.project and Path(a.project).is_dir() else None, heim=a.heim)
        targets = [resolve(f, a.project)] if a.project else all_projects(f)
        if not targets:
            raise Refused(f"no project with 07-design/scenarios/ in {', '.join(f.rel(p) for p in f.projects)}")
        reports = [build(f, folder, name) for folder, name in targets]
    except Refused as e:
        print(f"Refused: {e}", file=sys.stderr)
        return 1
    except (floor.FloorError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    failed = any(p.level == "error" for r in reports for p in r.problems)
    if a.cmd == "list" and a.json:
        print(json.dumps([as_json(f, r) for r in reports], ensure_ascii=False, indent=2))
        return 1 if failed else 0
    if a.cmd in ("list", "check"):
        for i, r in enumerate(reports):
            if i:
                print()
            print_report(f, r, only_problems=a.cmd == "check")
        return 1 if failed else 0

    r = reports[0]
    print_report(f, r, only_problems=True)
    if failed:
        print("\nRefused: the index is not written while there is an error; fix the scenarios and pages first.", file=sys.stderr)
        return 1
    if not r.sdir or r.sdir.as_posix().endswith("C-UX-Scenarios"):
        print("\nRefused: the index is written only in 07-design/scenarios/, not in an older C-UX-Scenarios/.", file=sys.stderr)
        return 1
    target = r.sdir / "00-index.md"
    if target.exists() and MARKER not in target.read_text(encoding="utf-8"):
        print(f"\nRefused: {f.rel(target)} exists and was not written by this tool; it is left as it is.", file=sys.stderr)
        return 1
    existed = target.exists()
    target.write_text(index_text(r), encoding="utf-8")
    print(f"\n{'updated' if existed else 'wrote'} {f.rel(target)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
