#!/usr/bin/env python3
"""Find a Heim and its folders through its floor plan, never through a fixed path.

The Heim root is the nearest folder at or above a start folder that holds
`.heimai/heimai.yaml` (decision 34) or `heim.yaml` (today); when both lie in
the same folder, `.heimai/heimai.yaml` wins. A `heimai.yaml` directly in a
folder that is not named `.heimai` is a nested Heim with that folder as root.

Folder keys:
- `heim: 1` (heim.yaml): `heimdocs:` is relative to the root (default `.`);
  `projects:` (default `projects/`, may be a list), `sessions:` (default
  `sessions/`) and `governance:` are relative to `heimdocs:`.
- `heimai: 2` (heimai.yaml): every path is relative to the root, and a missing
  key means `.heimai/<key>/` (`heimdocs:` defaults to `.heimai/`).

Imported by the tools beside it; run on its own it prints the floor plan. See tool.md.
"""
from __future__ import annotations

import argparse
from datetime import date
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml  # type: ignore
except ImportError:  # the fallback below reads the flat keys a floor plan and feature.yaml use
    yaml = None


class FloorError(Exception):
    """No Heim found, or its floor plan cannot be read."""


# ---------- small YAML: PyYAML when installed, else flat keys ----------

def strip_comment(text: str) -> str:
    """The value part of a YAML line without a trailing ` # comment`, respecting quotes."""
    quote = ""
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].rstrip()
    return text.rstrip()


def _scalar(v: str):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        inner = v[1:-1]
        return inner.replace('\\"', '"').replace("\\\\", "\\") if v[0] == '"' else inner.replace("''", "'")
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_scalar(p) for p in inner.split(",")] if inner else []
    if v in ("", "~", "null"):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def parse_flat_yaml(text: str) -> dict:
    """Top-level `key: value` lines, inline lists `[a, b]` and block lists `- item`. Enough for
    heim.yaml's folder keys and feature.yaml; nested maps are kept as None."""
    out: dict = {}
    current = None
    for raw in text.splitlines():
        line = strip_comment(raw)
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            m = re.match(r"^([A-Za-z0-9_.-]+)\s*:(.*)$", line)
            if not m:
                current = None
                continue
            key, value = m.group(1), m.group(2).strip()
            out[key] = _scalar(value) if value else None
            current = key if not value else None
        elif current is not None:
            m = re.match(r"^\s+-\s+(.*)$", line)
            if m:
                if not isinstance(out[current], list):
                    out[current] = []
                out[current].append(_scalar(m.group(1)))
    return out


def read_yaml(path: Path) -> dict:
    """A YAML file as a dict: PyYAML if installed, else parse_flat_yaml. Raises FloorError."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise FloorError(f"cannot read {path}: {e}") from e
    if yaml is not None:
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as e:
            raise FloorError(f"{path} is not valid YAML: {e}") from e
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise FloorError(f"{path} is not a map of keys")
        return data
    return parse_flat_yaml(text)


def read_card(path: Path) -> tuple[dict, str]:
    """A project's feature.yaml, even when it is not valid YAML (an unquoted `next:` holding `: `):
    (its keys, a note saying it is not valid YAML, else ""). Raises FloorError when it cannot be read."""
    try:
        return read_yaml(path), ""
    except FloorError:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            raise FloorError(f"cannot read {path}: {e}") from e
        return parse_flat_yaml(text), "not valid YAML, read line by line"


# ---------- the Heim ----------

@dataclass
class Floor:
    root: Path
    plan: Path                 # the floor plan file that was read
    format: int                # 1 for heim.yaml, 2 for heimai.yaml
    name: str
    config: dict
    heimdocs: Path
    projects: list[Path] = field(default_factory=list)
    sessions: Path | None = None
    governance: Path | None = None
    agents: Path | None = None             # the agents' folder (decision 24)
    woken: list[str] = field(default_factory=list)   # the agents woken here (decision 32)

    def rel(self, p: Path) -> str:
        """p relative to the Heim root, with forward slashes, for printing."""
        try:
            return Path(p).resolve().relative_to(self.root).as_posix() or "."
        except ValueError:
            return str(p)


def find_root(start: Path) -> tuple[Path, Path] | None:
    """(root, floor plan file) of the nearest Heim at or above start."""
    start = start.resolve()
    if start.is_file():
        start = start.parent
    for d in [start, *start.parents]:
        if (d / ".heimai" / "heimai.yaml").is_file():
            return d, d / ".heimai" / "heimai.yaml"
        if d.name != ".heimai" and (d / "heimai.yaml").is_file():
            return d, d / "heimai.yaml"
        if (d / "heim.yaml").is_file():
            return d, d / "heim.yaml"
    return None


def _paths(value, default: str) -> list[str]:
    if value is None or value == "":
        return [default]
    if isinstance(value, list):
        return [str(v) for v in value if v] or [default]
    return [str(value)]


def _names(value) -> list[str]:
    """A list of names from `[a, b]`, a block list, or one name."""
    if isinstance(value, list):
        return [str(v).strip() for v in value if v is not None and str(v).strip()]
    return [str(value).strip()] if isinstance(value, str) and value.strip() else []


def agents_of(config: dict, fmt: int) -> tuple[str | None, list[str]]:
    """(the agents' folder from the root or None for the default, the woken agents).

    `heimai: 2`: `agents:` is the folder and `agents_woken:` the list (heimai-yaml.md, Renamed keys).
    `heim: 1`: `agents:` is the list (decision 32), and the folder is `agents_folder:` when given.
    A list under `agents:` in a format 2 file not yet renamed is still read as the woken list."""
    value = config.get("agents")
    if fmt == 2:
        if isinstance(value, list):
            return config.get("agents_folder") or None, _names(value)
        return (str(value) if isinstance(value, str) and value.strip() else None), _names(config.get("agents_woken"))
    folder = config.get("agents_folder") or (value if isinstance(value, str) and value.strip() else None)
    return folder, _names(value) if isinstance(value, list) else []


def load(start: str | Path | None = None, heim: str | Path | None = None) -> Floor:
    """The Heim at --heim, or the nearest one at or above start (default: the current folder)."""
    where = Path(heim or start or ".")
    if not where.exists():
        raise FloorError(f"{where} does not exist")
    found = find_root(where)
    if not found:
        raise FloorError(f"no .heimai/heimai.yaml or heim.yaml at or above {where.resolve()}")
    root, plan = found
    config = read_yaml(plan)
    fmt = 2 if plan.name == "heimai.yaml" else 1
    if fmt == 2:
        heimdocs = (root / str(config.get("heimdocs") or ".heimai/")).resolve()
        base, dflt = root, lambda k: f".heimai/{k}/"
    else:
        heimdocs = (root / str(config.get("heimdocs") or ".")).resolve()
        base, dflt = heimdocs, lambda k: f"{k}/"
    projects = [(base / p).resolve() for p in _paths(config.get("projects"), dflt("projects"))]
    sessions = (base / _paths(config.get("sessions"), dflt("sessions"))[0]).resolve()
    gov = config.get("governance")
    governance = (base / str(gov)).resolve() if gov else None
    folder, woken = agents_of(config, fmt)
    agents = (root / (folder or (".heimai/agents/" if fmt == 2 else "agents/"))).resolve()
    return Floor(root=root, plan=plan, format=fmt, name=str(config.get("name") or root.name),
                 config=config, heimdocs=heimdocs, projects=projects,
                 sessions=sessions, governance=governance, agents=agents, woken=woken)


def brand_folder(floor: Floor) -> Path | None:
    """The Heim's brand folder that exists: the floor plan's `brand:` key, else 03-brand/ or brand/ under heimdocs."""
    key = floor.config.get("brand")
    if isinstance(key, str) and key.strip():
        p = (floor.root / key.strip()).resolve()
        if p.is_dir():
            return p
    for name in ("03-brand", "brand"):
        if (floor.heimdocs / name).is_dir():
            return floor.heimdocs / name
    return None


def own_brand_target(floor: Floor) -> Path:
    """Where this Heim's own brand folder is, or is to be made, never its parent's: the one that exists, else
    03-brand/ under heimdocs (the `brand:` key only for a Heim with no parent: a sub-Heim's key names the root's)."""
    own = brand_folder(floor)
    if own:
        return own
    key = floor.config.get("brand")
    if isinstance(key, str) and key.strip() and not floor.config.get("parent"):
        return (floor.root / key.strip()).resolve()
    return floor.heimdocs / "03-brand"


def brand_target(floor: Floor) -> Path:
    """Where this Heim's brand folder is, or is to be made: the one that exists (its own, then its parent's
    when the floor plan has `parent:`), else the floor plan's `brand:` key, else 03-brand/ under heimdocs."""
    own = brand_folder(floor)
    if own:
        return own
    parent = floor.config.get("parent")
    if isinstance(parent, str) and parent.strip():
        try:
            up = load(heim=(floor.root / parent.strip()).resolve())
        except FloorError:
            up = None
        if up and up.root != floor.root:
            found = brand_folder(up)
            if found:
                return found
    key = floor.config.get("brand")
    if isinstance(key, str) and key.strip():
        return (floor.root / key.strip()).resolve()
    return floor.heimdocs / "03-brand"


# ---------- the glass: apps run folders (open-glass story 8.2, decision 62) ----------

def glass_of(floor: Floor) -> dict | None:
    """The floor plan's `glass:` map, by path under `.heimai/`, each entry a dict; None when the Heim has no `glass:`
    (it keeps the old menu). Needs PyYAML for the nested map; without it a Heim with `glass:` gives {}."""
    if "glass" not in floor.config:
        return None
    g = floor.config.get("glass")
    if not isinstance(g, dict):
        return {} if g is None else None
    return {str(k).strip().strip("/"): v for k, v in g.items() if isinstance(v, dict) and str(k).strip().strip("/")}


def _apps(entry) -> list[str]:
    a = entry.get("apps") if isinstance(entry, dict) else None
    a = [a] if isinstance(a, str) else a if isinstance(a, list) else []
    return [x.strip() for x in a if isinstance(x, str) and x.strip()]


def _home(floor: Floor) -> Path:
    return floor.root if floor.root.name == ".heimai" else floor.root / ".heimai"


def owner_of(floor: Floor, key: str) -> str:
    """The app that owns a folder, by its path under `.heimai/`: the first app of the nearest entry at or above it
    that sets apps, else the folder app."""
    g = glass_of(floor) or {}
    k = key.strip().strip("/")
    while True:
        apps = _apps(g.get(k))
        if apps:
            return apps[0]
        if not k:
            return "folder"
        k = k.rsplit("/", 1)[0] if "/" in k else ""


def app_folders(floor: Floor, app: str) -> list[Path]:
    """Every folder `glass:` sets the app on, in the map's order: several impact maps or briefs in one Heim."""
    g = glass_of(floor) or {}
    return [(_home(floor) / k).resolve() for k, e in g.items() if app in _apps(e)]


def app_folder(floor: Floor, app: str, near: str | Path | None = None) -> Path | None:
    """The folder an app runs, found by the app and never by the folder's name: the one nearest `near` (a path, default
    the Heim's root) by the longest shared stretch of their paths; None when none runs it or two are equally near
    (then the tool asks)."""
    folders = app_folders(floor, app)
    if not folders:
        return None
    at = Path(near).resolve().parts if near else _home(floor).resolve().parts

    def shared(p: Path) -> int:
        n = 0
        for x, y in zip(p.parts, at):
            if x != y:
                break
            n += 1
        return n

    best = max(shared(p) for p in folders)
    hits = [p for p in folders if shared(p) == best]
    return hits[0] if len(hits) == 1 else None


def impact_map_folder(floor: Floor) -> Path | None:
    """The Heim's impact map folder: in a Heim with `glass:`, the one the impact map app runs (`app_folder`); else
    the floor plan's `impact_map:` when it is there, else the first `*impact-map/` under heimdocs; None when there is
    neither. The impact-map skill's first workshop writes the key. In `heimai: 2` the path is from the root, in `heim: 1`
    from heimdocs."""
    if glass_of(floor) is not None:
        by_app = app_folder(floor, "impact-map")
        if by_app is not None:
            return by_app
    key = floor.config.get("impact_map")
    if isinstance(key, str) and key.strip():
        base = floor.root if floor.format == 2 else floor.heimdocs
        p = (base / key.strip()).resolve()
        if p.is_dir():
            return p
    hits = sorted(d for d in floor.heimdocs.glob("*impact-map") if d.is_dir())
    return hits[0] if hits else None


def templates_dir(tool_file: str | Path) -> Path:
    """<tool dir>/../../templates/, the same in HeimAI-Dev's delivery folder and in a Heim's agents/heim/."""
    return (Path(tool_file).resolve().parent / ".." / ".." / "templates").resolve()


def ledger_root(path: str | Path) -> Path | None:
    """The outermost Heim at or above path that lies inside the same git checkout: where `.heimai/made.log` is kept."""
    p = Path(path).resolve()
    here, found = (p if p.is_dir() else p.parent), None
    while True:
        if (here / ".heimai" / "heimai.yaml").is_file() or (here / "heim.yaml").is_file():
            found = here
        if (here / ".git").exists() or here.parent == here:
            return found
        here = here.parent


def stamp(path: str | Path, script: str, kind: str) -> None:
    """One line in the ledger for a structure a script made: `<date> <script> <kind> <path>`, the path relative to the Heim root."""
    p = Path(path).resolve()
    root = ledger_root(p)
    if root is None:
        return
    try:
        rel = p.relative_to(root).as_posix()
    except ValueError:
        return
    if rel == ".":
        rel = ".heimai/heimai.yaml" if (root / ".heimai" / "heimai.yaml").is_file() else "heim.yaml"
    log = root / ".heimai" / "made.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    line = f"{date.today().isoformat()} {script} {kind} {rel}\n"
    old = log.read_text(encoding="utf-8") if log.is_file() else ""
    if line in old.splitlines(keepends=True):
        return
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(("" if not old or old.endswith("\n") else "\n") + line)


def _structure_block(lines: list[str]) -> tuple[int, int] | None:
    """(index of `structure:`, index after its last indented line); None when the floor plan has no `structure:` block."""
    for i, line in enumerate(lines):
        if re.match(r"^structure:\s*(#.*)?$", line):
            end = i + 1
            for j in range(i + 1, len(lines)):
                if re.match(r"^[ \t]+\S", lines[j]) and not lines[j].lstrip().startswith("#"):
                    end = j + 1
                elif lines[j].strip() and not lines[j].lstrip().startswith("#"):
                    break
            return i, end
    return None


def add_structure_line(text: str, key: str, line: str) -> tuple[str, bool]:
    """The floor plan with `  key: line` last under `structure:`. (text, changed): unchanged when the plan has no
    `structure:` (a Heim without one is not checked, so none is started for it) or already has the key."""
    lines = text.split("\n")
    block = _structure_block(lines)
    if block is None:
        return text, False
    start, end = block
    if any(re.match(rf"^[ \t]+{re.escape(key)}:", l) for l in lines[start + 1:end]):
        return text, False
    lines.insert(end, f"  {key}: {line}")
    return "\n".join(lines), True


def remove_structure_line(text: str, key: str) -> str:
    """The floor plan without the `  key:` line under `structure:`."""
    lines = text.split("\n")
    block = _structure_block(lines)
    if block is None:
        return text
    start, end = block
    keep = [l for k, l in enumerate(lines) if not (start < k < end and re.match(rf"^[ \t]+{re.escape(key)}:", l))]
    return "\n".join(keep)


def made(root: str | Path) -> list[str]:
    """The structure paths the ledger names, relative to the Heim root."""
    log = Path(root) / ".heimai" / "made.log"
    if not log.is_file():
        return []
    return [l.rstrip().rsplit(" ", 1)[1] for l in log.read_text(encoding="utf-8").splitlines() if l.count(" ") >= 3]


def utf8_stdout() -> None:
    """Print å ä ö on a Windows console too."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def main() -> int:
    utf8_stdout()
    ap = argparse.ArgumentParser(description="Print a Heim's floor plan (see tool.md).")
    ap.add_argument("--heim", help="the Heim's folder (default: the nearest at or above here)")
    a = ap.parse_args()
    try:
        f = load(heim=a.heim)
    except FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    print(f"Heim:       {f.name}  ({f.root})")
    print(f"Floor plan: {f.rel(f.plan)}  (format {f.format})")
    print(f"heimdocs:   {f.rel(f.heimdocs)}")
    for p in f.projects:
        print(f"projects:   {f.rel(p)}{'' if p.is_dir() else '  (missing)'}")
    if f.sessions:
        print(f"sessions:   {f.rel(f.sessions)}{'' if f.sessions.is_dir() else '  (missing)'}")
    if f.governance:
        print(f"governance: {f.rel(f.governance)}{'' if f.governance.is_dir() else '  (missing)'}")
    b = brand_folder(f)
    print(f"brand:      {f.rel(b) if b else '(none)'}")
    m = impact_map_folder(f)
    print(f"impact map: {f.rel(m) if m else '(none)'}")
    if f.agents:
        print(f"agents:     {f.rel(f.agents)}{'' if f.agents.is_dir() else '  (missing)'}")
    print(f"woken:      {', '.join(f.woken) if f.woken else '(none)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
