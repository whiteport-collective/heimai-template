"""Does a folder made from a template still have the template's shape? Reads only (story 5.18), except `glass_orders`,
which writes the order of what a tool made into the Heim's `glass:` (open-glass story 8.8 AC6).

The brief's shape is written here (decision 26's levels, the glass's view.yaml); the shape of the impact map and of a
project is read from the template folder itself, so it cannot drift from it.

No numbers in names (open-glass story 8.8 AC6): a number that only orders a fixed set of documents is not part of a
name (`brief.md`, not `01-brief.md`; `brief/`, not `01-brief/`); the order is `order:` in `glass:`, from the overarching
to the detailed. Today's Heims still have the numbered names until they are moved, so every lookup reads the new name
first and the numbered one as a fallback (`find_doc`), and every tool writes only the new one.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
OLD_FOLDER = re.compile(r"^([A-D])-[A-Za-z][\w-]*$")
OLD_FOLDER_TO = {"A": "brief/", "B": "impact-map/"}
# The brief's suite by code: decision 26's level (why 00-09, what 10-19, how 20-29), which is now the document's
# `order:` in `glass:` and never part of its name. The code is also what `brief.py new --docs` takes.
SUITE = {"01": "brief.md", "10": "solution.md", "11": "design-system.md", "20": "marketing.md",
         "21": "keyword-analysis.md", "22": "term-sheet.md"}
BRIEF = SUITE["01"]
INTAKE = "intake.md"          # the project's intake, the first thing at the why level (order 0)
PITCH = {"01": "pitch.md", "10": "term-sheet.md"}
PITCH_DOCS = tuple(PITCH.values())
# A number that only orders: two digits and a dash. A date (`2026-05-14-…`) or an id (`001-01-…`) is not one.
NUMBERED = re.compile(r"^(\d\d)-(.+)$")
DOC = NUMBERED
KNOWN = {*SUITE.values(), INTAKE, "view.yaml", "overview.html", "overview-script.md", "inputs", "README.md"}
NOT_DOCS = {"overview-script.md", "presentation-script.md", "README.md"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__"}


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def unnumbered(name: str) -> str:
    """The name without a number that only orders: `01-brief.md` is `brief.md`; a date or an id stays."""
    m = NUMBERED.match(name)
    return m.group(2) if m else name


def is_doc(name: str, role: str) -> bool:
    """Whether a file name is the document `role` (`brief.md`), under its new name or its old numbered one."""
    return unnumbered(name) == role


def find_doc(folder: Path, role: str) -> Path | None:
    """The document `role` (`brief.md`) in the folder: the new name, else the old numbered one (`01-brief.md`) in a
    Heim not yet moved; None when neither is there."""
    folder = Path(folder)
    if (folder / role).is_file():
        return folder / role
    if folder.is_dir():
        old = sorted(p for p in folder.glob(f"[0-9][0-9]-{role}") if p.is_file())
        if old:
            return old[0]
    return None


def doc_path(folder: Path, role: str) -> Path:
    """The document `role` as it is in the folder, else where it is written: always under the new name."""
    return find_doc(folder, role) or Path(folder) / role


def code_of(name: str) -> int | None:
    """A document's place at its level: its old number, else its suite code; None for a document of no known place."""
    m = NUMBERED.match(name)
    if m:
        return int(m.group(1))
    for table in (SUITE, PITCH):
        for code, n in table.items():
            if n == name:
                return int(code)
    return 0 if name == INTAKE else None


def suite_docs(folder: Path, orders: dict[str, int] | None = None, intake: bool = False) -> list[str]:
    """The brief's documents in the folder, in their order: `glass:`'s `order:` when given (`orders`, by name), else the
    old number or the suite code, else after those by name. The intake is not one unless asked for; drafts never."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    orders = orders or {}
    names = [p.name for p in folder.glob("*.md") if p.is_file() and p.name not in NOT_DOCS and ".draft-" not in p.name
             and (intake or not is_doc(p.name, INTAKE))]

    def key(n: str):
        o = orders.get(n)
        if o is None:
            o = code_of(n)
        return (o is None, o if o is not None else 0, unnumbered(n))
    return sorted(names, key=key)


# ---------- the order in `glass:` (open-glass story 8.8 AC6) ----------

def _floor():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "heim-floor"))
    import floor  # type: ignore
    return floor


def _existing(p: Path) -> Path:
    p = Path(p).resolve()
    while not p.exists():
        p = p.parent
    return p


def _heim(path: Path, heim=None):
    """The Heim with `glass:` that path lies in, as (floor module, Floor, its `.heimai/`); None without one."""
    fl = _floor()
    try:
        f = fl.load(start=_existing(path), heim=heim)
    except fl.FloorError:
        return None
    if f.format != 2 or fl.glass_of(f) is None:
        return None
    return fl, f, (f.root if f.root.name == ".heimai" else f.root / ".heimai")


def glass_key(home: Path, path: Path) -> str | None:
    """A path's key in `glass:`: its path under `.heimai/`, forward slashes, no trailing slash; None outside it."""
    try:
        return Path(path).resolve().relative_to(home.resolve()).as_posix().strip("/") or None
    except ValueError:
        return None


def glass_children(folder: Path, heim=None) -> dict[str, int]:
    """The `order:` that `glass:` gives each thing directly in the folder, by name; {} in a Heim without `glass:`."""
    found = _heim(folder, heim)
    if not found:
        return {}
    fl, f, home = found
    key = glass_key(home, folder)
    if key is None:
        return {}
    out = {}
    for k, v in (fl.glass_of(f) or {}).items():
        parent, _, name = k.rpartition("/")
        if parent == key and isinstance(v.get("order"), (int, float)) and not isinstance(v.get("order"), bool):
            out[name] = v["order"]
    return out


def _yaml_key(k: str) -> str:
    return k if re.fullmatch(r"[A-Za-z0-9_][\w./-]*", k) else json.dumps(k, ensure_ascii=False)


def _indent(line: str) -> str:
    return re.match(r"^[ \t]*", line).group(0)


def _content(line: str) -> bool:
    return bool(line.strip()) and not line.lstrip().startswith("#")


def _set_order(text: str, key: str, order: int) -> tuple[str, str]:
    """The floor plan's text with `order: <order>` on `key` under `glass:`, comments kept: (text, what was done), where
    what was done is "added", "kept" (the entry already has an order: the person's is never changed) or why not."""
    fl = _floor()
    lines = text.split("\n")
    g = next((i for i, ln in enumerate(lines) if re.match(r"^glass\s*:", ln)), None)
    if g is None:
        return text, "the floor plan has no `glass:`"
    head, _, after = lines[g].partition(":")
    rest = fl.strip_comment(after).strip()
    entry = f"{_yaml_key(key)}: {{ order: {order} }}"
    if rest == "{}":
        lines[g] = head + ":" + after.replace("{}", "", 1).rstrip()
        lines.insert(g + 1, "  " + entry)
        return "\n".join(lines), "added"
    if rest:
        return text, "`glass:` is written inline; make it a block, then run again"
    block = []
    for j in range(g + 1, len(lines)):
        if _content(lines[j]):
            if not lines[j][0] in " \t":
                break
            block.append(j)
    if not block:
        lines.insert(g + 1, "  " + entry)
        return "\n".join(lines), "added"
    indent = _indent(lines[block[0]])
    for j in block:
        if _indent(lines[j]) != indent:
            continue
        m = re.match(r"^[ \t]*(\"[^\"]*\"|'[^']*'|[^\s#:][^:]*?)\s*:(?:\s|$)(.*)$", lines[j])
        if not m or m.group(1).strip("\"'").strip("/") != key:
            continue
        value = fl.strip_comment(m.group(2)).strip()
        if value.startswith("{") and value.endswith("}"):
            if re.search(r"(^|[{,\s])order\s*:", value):
                return text, "kept"
            inner = value[1:-1].strip()
            at = lines[j].index(value, m.start(2))
            lines[j] = lines[j][:at] + "{ " + (inner + ", " if inner else "") + f"order: {order} }}" + lines[j][at + len(value):]
            return "\n".join(lines), "added"
        if value:
            return text, f"`{key}` in `glass:` is not a map"
        children = [k for k in block if k > j and len(_indent(lines[k])) > len(indent)]
        children = [k for k in children if all(len(_indent(lines[x])) > len(indent) for x in block if j < x <= k)]
        child = _indent(lines[children[0]]) if children else indent + "  "
        if any(_indent(lines[k]) == child and re.match(r"^[ \t]*order\s*:", lines[k]) for k in children):
            return text, "kept"
        lines.insert(j + 1, child + f"order: {order}")
        return "\n".join(lines), "added"
    lines.insert(block[-1] + 1, indent + entry)
    return "\n".join(lines), "added"


def glass_orders(orders: dict[Path, int], heim=None) -> list[str]:
    """Writes `order:` under `glass:` in the Heim's floor plan for each path (the key: its path under `.heimai/`), so a
    document or folder a tool made keeps its place among its siblings without a number in its name (story 8.8 AC6). Only
    in a Heim that has `glass:`; an entry with an order already keeps it; comments are kept. Returns one line per path."""
    if not orders:
        return []
    found = _heim(next(iter(orders)), heim)
    if not found:
        return []
    fl, f, home = found
    try:
        import yaml  # type: ignore
    except ImportError:
        return ["glass: not written (needs PyYAML to check the floor plan after the edit)"]
    text = f.plan.read_text(encoding="utf-8")
    before = yaml.safe_load(text) or {}
    out, changed = [], False
    for path, order in orders.items():
        key = glass_key(home, path)
        if key is None:
            continue
        new, done = _set_order(text, key, int(order))
        if done == "added":
            try:
                after = yaml.safe_load(new) or {}
            except yaml.YAMLError:
                after = None
            entry = ((after or {}).get("glass") or {}).get(key) if isinstance(after, dict) else None
            same = isinstance(after, dict) and {k: v for k, v in after.items() if k != "glass"} == \
                {k: v for k, v in before.items() if k != "glass"}
            if not (same and isinstance(entry, dict) and entry.get("order") == int(order)):
                out.append(f"glass: {key}: not written (the edit did not read back as `order: {order}`); add it by hand")
                continue
            text, before, changed = new, after, True
            out.append(f"glass: {key}: order {order}")
        elif done != "kept":
            out.append(f"glass: {key}: not written ({done})")
    if changed:
        f.plan.write_text(text, encoding="utf-8", newline="\n")
    return out


# ---------- the shapes ----------

def brief_shape(folder: Path) -> list[str]:
    """What is off the brief template in this folder, each with where to move what is there."""
    folder = Path(folder)
    m = OLD_FOLDER.match(folder.name)
    if m:
        to = OLD_FOLDER_TO.get(m.group(1))
        if not to:
            return [f"{folder.name} is the old lettered shape; move its documents to the template's folder for them"]
        return [f"{folder.name} is the old lettered shape; move its documents to {to}"
                + (f" ({BRIEF}, view.yaml, inputs/)" if m.group(1) == "A" else " (the impact map template)")]
    out = []
    names = {p.name for p in folder.iterdir()}
    if not find_doc(folder, BRIEF):
        found = ", ".join(sorted(n for n in names if not n.startswith("."))[:4]) or "nothing"
        out.append(f"{BRIEF} is missing (here: {found}); the brief is written there by `brief.py new`")
    if "input" in names:
        out.append("input/ should be inputs/ (inputs/sources.md lists what the brief builds on)")
    view = folder / "view.yaml"
    if not view.is_file():
        out.append("view.yaml is missing; it names the presentation: `presentation: overview.html`")
    else:
        m = re.search(r"^presentation:[ \t]*(\S+)", _read(view), re.M)
        if not m:
            out.append("view.yaml names no presentation (`presentation: overview.html`)")
        elif not (folder / m.group(1)).is_file():
            out.append(f"view.yaml names {m.group(1)} but the folder has no such file")
    for n in sorted(n for n in names if DOC.match(n) and ".draft-" not in n):
        if not 0 <= int(DOC.match(n).group(1)) <= 29:
            out.append(f"{n} is numbered outside 00-29; the levels are why 00-09, what 10-19, how 20-29 (decision 26)")
    reason = _read(folder / "README.md") + _read(view)
    for n in sorted(names):
        if n.startswith(".") or n in KNOWN or n.endswith(".md") or ".draft-" in n:
            continue
        if n in ("input",) or n in reason:
            continue
        out.append(f"{n} is not in the brief template; a document is a .md file in the folder (its place is `order:` in "
                   "`glass:`), other material in inputs/ (or the README says why it is here)")
    return out


PITCH_KNOWN = {*PITCH_DOCS, "view.yaml", "overview.html", "overview-script.md", "presentation.html", "presentation-script.md",
               "inputs", "README.md"}


def pitch_shape(folder: Path) -> list[str]:
    """What is off a pitch folder (`pitch/`, the Heim's or a project's; `00-pitch/` in a Heim not yet moved). It stands
    alone: no brief, no deck and no inputs are asked for; `pitch.md` is the pitch and the deck's script, the other
    documents are .md files beside it (HEI-22)."""
    folder = Path(folder)
    names = {p.name for p in folder.iterdir()}
    out = []
    if not find_doc(folder, PITCH["01"]):
        out.append(f"{PITCH['01']} is missing; the pitch is written there (`brief.py new <folder> --quick`)")
    view = folder / "view.yaml"
    if view.is_file():
        m = re.search(r"^presentation:[ \t]*(\S+)", _read(view), re.M)
        if m and not (folder / m.group(1)).is_file():
            out.append(f"view.yaml names {m.group(1)} but the folder has no such file")
    reason = _read(folder / "README.md") + _read(view)
    for n in sorted(names):
        if n.startswith(".") or n in PITCH_KNOWN or ".draft-" in n:
            continue
        if DOC.match(n) and not 0 <= int(DOC.match(n).group(1)) <= 29:
            out.append(f"{n} is numbered outside 00-29; the levels are why 00-09, what 10-19, how 20-29 (decision 26)")
            continue
        if n.endswith(".md"):
            continue
        if n not in reason:
            out.append(f"{n} is not in the pitch template; a document is a .md file in the folder, other material in inputs/ "
                       "(or the README says why it is here)")
    return out


def template_shape(folder: Path, kind: str) -> list[str]:
    """A folder made from a template folder holds every file and folder the template has, read from the template itself;
    a template's name is also found under its old numbered name (`00-intake.md` for `intake.md`) in a Heim not yet moved."""
    tpl = TEMPLATES / kind
    have = {p.name for p in Path(folder).iterdir()}
    have |= {unnumbered(n) for n in have}
    return [f"{n} is missing; the {kind} template has it" for n in sorted(p.name for p in tpl.iterdir()) if n not in have]


SUB_HEIM_MACHINERY = ("AGENTS.md", "CLAUDE.md", ".heimai/users", ".heimai/06-sessions", ".heimai/sessions", ".heimai/tasks/inbox.md")


def _plan(folder: Path) -> Path:
    return Path(folder) / ".heimai" / "heimai.yaml"


def sub_heim_shape(folder: Path) -> list[str]:
    """A sub-Heim (heim-scaffold sub-heim): its own floor plan with `parent:`, named by the parent's `sections:`, and none of a
    Heim's machinery unless its floor plan asks for its own users (HEI-233, story 5.21 AC4)."""
    folder = Path(folder).resolve()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "heim-floor"))
    import floor  # type: ignore
    try:
        cfg = floor.read_yaml(_plan(folder))
    except floor.FloorError as e:
        return [f"the floor plan cannot be read: {e}"]
    out = []
    for key in ("name", "parent"):
        if not cfg.get(key):
            out.append(f"`{key}:` is missing in the floor plan")
    parent = (folder / str(cfg["parent"])).resolve() if cfg.get("parent") else None
    pplan = _plan(parent) if parent else None
    if parent and not (pplan.is_file() or (parent / "heim.yaml").is_file()):
        out.append(f"`parent: {cfg['parent']}` does not reach a Heim (no floor plan there)")
    elif parent:
        pcfg = floor.read_yaml(pplan if pplan.is_file() else parent / "heim.yaml")
        named = [(parent / str(x if isinstance(x, str) else (x or {}).get("path", ""))).resolve()
                 for key in ("sections", "brands") for x in (pcfg.get(key) or []) if x]
        if folder not in named:
            out.append("the parent's floor plan does not name this folder under `sections:` (the glass finds a sub-Heim only there)")
    own = bool(cfg.get("users"))
    for rel in SUB_HEIM_MACHINERY:
        if (folder / rel).exists() and not own:
            out.append(f"{rel} is a Heim's machinery; a sub-Heim uses its parent's (`--own-users` keeps its own)")
    return out


def kind_of(folder: Path):
    """Which template a folder was made from: by its marker file, the folder's name for the old lettered shape."""
    folder = Path(folder)
    if re.search(r"^parent:[ \t]*\S", _read(_plan(folder)), re.M):
        return "sub-heim"
    if OLD_FOLDER.match(folder.name) and folder.name[0] in "AB":
        return "brief"
    # a brief folder: `01-brief/` or `01-brief.md` (a Heim not yet moved), or `brief.md`, `view.yaml`, the deck's script
    # or `inputs/` in a folder named `brief`, or `brief.md` beside one of the others (`brief.md` alone, or a folder
    # named `brief` alone, such as a skill's, is too common to tell a brief folder by)
    marks = sum((folder / n).exists() for n in ("view.yaml", "overview-script.md", "inputs"))
    if folder.name == "01-brief" or (folder / "01-brief.md").is_file() or (
            (folder / BRIEF).is_file() and (marks or folder.name == "brief")) or (folder.name == "brief" and marks):
        return "brief"
    if re.match(r"^(\d+-)?pitch$", folder.name, re.I) and find_doc(folder, PITCH["01"]):
        return "pitch"
    if (folder / "impact-map.yaml").is_file():
        return "impact-map"
    if (folder / "feature.yaml").is_file() and find_doc(folder, INTAKE):
        return "project"
    return None


def shape(folder: Path, kind: str | None = None) -> list[str]:
    folder = Path(folder)
    kind = kind or kind_of(folder)
    if kind == "brief":
        return brief_shape(folder)
    if kind == "pitch":
        return pitch_shape(folder)
    if kind == "sub-heim":
        return sub_heim_shape(folder)
    if kind in ("impact-map", "project"):
        return template_shape(folder, kind)
    return []


def find(root: Path) -> list[Path]:
    """Every template folder under root: a brief folder, an impact map, a project."""
    out = []
    def walk(d: Path, depth: int) -> None:
        try:
            entries = sorted(d.iterdir())
        except OSError:
            return
        if depth and kind_of(d) and not (d.parent.name == "templates" or "templates" in d.parts):
            out.append(d)
            if kind_of(d) == "brief":
                return
        if depth < 9:
            for e in entries:
                if e.is_dir() and e.name not in SKIP_DIRS and not (e.name.startswith(".") and e.name not in (".heimai",)):
                    walk(e, depth + 1)
    walk(Path(root), 0)
    return out
