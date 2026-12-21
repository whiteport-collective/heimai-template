"""glass-move: moves one Heim to the new glass (open-glass story 8.8, decision 62): its folders into the tree the menu
shows, `glass:` written from the floor plan's role keys, `menu:` and `view.yaml`, and every link to a moved file
rewritten. Run it on a branch of the Heim; the glass then draws the branch for checking against the old glass.

    python move.py plan  --heim <root>     # what it would do, nothing written
    python move.py run   --heim <root> --yes
    python move.py apps  --heim <root> [--yes]   # a moved Heim: each folder its glass: runs by an app gets heimapp.yaml
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

# The role keys, where each folder goes under .heimai/, its label and its order (the old glass's menu: story 7.18
# AC9, AC20, AC22, AC28). A key the floor plan does not have, or whose folder does not exist, is left out.
DOCS = "documentation"
ASSETS = "assets"
PLACES = [
    # key,           new path,                     label (sv, en),                          order, apps,      icon
    ("progress",     f"{DOCS}/progress",           ("Progress", "Progress"),                  0, [],        "progress"),
    ("pitch",        f"{DOCS}/pitch",              ("Pitch", "Pitch"),                        1, ["brief"], "pitch"),
    ("brief",        f"{DOCS}/brief",              ("Brief", "Brief"),                        2, ["brief"], "brief"),
    ("impact_map",   f"{DOCS}/impact-map",         ("Effektkarta", "Impact map"),             3, [],        "impact"),
    ("seo",          f"{DOCS}/seo",                ("SEO", "SEO"),                            4, [],        "seo"),
    ("marketing",    f"{DOCS}/marketing",          ("Marknadsföring", "Marketing"),           5, [],        "marketing"),
    ("content",      f"{DOCS}/content",            ("Innehåll", "Content"),                   6, [],        "doc"),
    ("arguments",    f"{DOCS}/arguments",          ("Argument", "Arguments"),                 7, [],        "arguments"),
    ("brand",        f"{DOCS}/design-system",      ("Designsystem", "Design system"),         8, [],        "brand"),
    ("sessions",     f"{ASSETS}/sessions",         ("Sessions", "Sessions"),                  2, [],        "sessions"),
    ("governance",   f"{ASSETS}/governance-compliance", ("Styrning & regelefterlevnad", "Governance & compliance"), 3, [], "governance"),
    ("users",        f"{ASSETS}/team",             ("Team", "Team"),                          5, [],        "people"),
    ("communication", f"{ASSETS}/communication",   ("Kommunikation", "Communication"),        6, [],        "community"),
]
# Kept in the repo, left out of the menu (Mårten, 2026-12-19, translated: "Governance & compliance we can hide").
HIDE_PLACES = {f"{ASSETS}/governance-compliance"}
# The decisions file goes into Progress, as the old glass drew it (story 7.18 AC28).
DECISIONS = f"{DOCS}/progress/decisions.md"
# What stays where it is: the agents' copy and the tasks, which the tools find by fixed paths; they get a label and a
# place: Agents after Assets, in its group; Tasks on top, under Heim and the queue, before Documentation (Mårten,
# 2026-12-19, translated: "tasks are to lie under Heim normally").
STAYS = [("agents", ("Agenter", "Agents"), 5, "agent"), ("tasks", ("Tasks", "Tasks"), 0, "tasks")]
HIDDEN = ["made.log", "decide.yaml"]
# A number that only orders a fixed set of documents (`01-brief.md`, `02-kravbild.md`), the old method's inheritance; an id or a date
# naming one object among many (`2026-05-14-…`, `001-01-…`) has more digits and stays (story 8.8 AC6).
ORDERING = re.compile(r"^(\d{1,2})-(.+)$")
LINK = re.compile(r"(\]\()([^)\s#]+)(#[^)\s]*)?(\))")
# A deck's slide and its script's line name the document they come from by a relative path, too.
DECK_DOC = re.compile(r'(data-doc=")([^"#<{$]+)()(")')
# A page's own files (a deck's style sheet, its images), by a relative path; an address, an anchor or a placeholder never.
PAGE_REF = re.compile(r'(\b(?:src|href)=")((?![a-z][a-z0-9+.-]*:|/)[^"#?<{$]+)([#?][^"]*)?(")', re.I)
DECK_FILE = re.compile(r'\b(?:src|href)="((?![a-z][a-z0-9+.-]*:|/)[^"#?<{$]+)"', re.I)
# Today's decks, a page beside the documents (story 3.25), each made a deck folder of its name (story 8.2 AC7).
DECKS = ("overview", "presentation")
SCRIPT_DOC = re.compile(r"^(\*\*(?:Document|Dokument):\*\*[ \t]*`?)([^`\s]+)()(`?[ \t]*)$", re.M)
# A folder carries its app (open-glass story 8.2 AC9): `heimapp.yaml` names it and where it is fetched from; Heim's own
# apps from the public HeimAI, at the version tag of the Heim's copy.
HEIMAPP = "heimapp.yaml"
HEIM_APPS_AT = "github:whiteport-collective/HeimAI/agents/heim/apps"
QUARTERS_APPS = Path(__file__).resolve().parents[2] / "apps"


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def label(sv_en: tuple[str, str]) -> dict | str:
    sv, en = sv_en
    return sv if sv == en else {"sv": sv, "en": en}


def heimdocs_of(root: Path, cfg: dict) -> Path:
    return (root / str(cfg.get("heimdocs") or ".heimai/")).resolve()


def plan_of(root: Path) -> tuple[dict, list[tuple[Path, Path]], dict, list[str], list[Path]]:
    """(the floor plan, the moves [(old, new)] as absolute paths, the `glass:` map, notes, the files that go)."""
    text = (root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8")
    cfg = yaml.safe_load(text) or {}
    if cfg.get("heimai") != 2:
        sys.exit("glass-move: only a heimai: 2 floor plan is moved this way")
    if "glass" in cfg:
        sys.exit("glass-move: this Heim already has `glass:`")
    docs = heimdocs_of(root, cfg)
    moves: list[tuple[Path, Path]] = []
    glass: dict = {DOCS: {"label": {"sv": "Dokumentation", "en": "Documentation"}, "form": "heading", "order": 1},
                   "projects": {"label": {"sv": "Projekt", "en": "Projects"}, "form": "heading", "order": 2},
                   ASSETS: {"label": {"sv": "Tillgångar", "en": "Assets"}, "form": "heading", "order": 4}}
    notes = []
    for key, new, lab, order, apps, icon in PLACES:
        if not isinstance(cfg.get(key), str):
            continue
        old = (root / cfg[key]).resolve()
        if not old.exists():
            notes.append(f"{key}: {cfg[key]} does not exist; left out")
            continue
        moves.append((old, docs / new))
        glass[new] = {"label": label(lab), "order": order, **({"apps": apps} if apps else {}), "icon": icon,
                      **({"form": "hidden"} if new in HIDE_PLACES else {})}
    if isinstance(cfg.get("decisions"), str) and (root / cfg["decisions"]).is_file():
        moves.append(((root / cfg["decisions"]).resolve(), docs / DECISIONS))
        # After where things stand, as the old glass listed it last in Progress.
        glass[DECISIONS] = {"label": "Decisions", "order": 2, "icon": "decisions"}
        if any(new == docs / f"{DOCS}/progress" and (old / "vibe.md").is_file() for old, new in moves):
            glass[f"{DOCS}/progress/vibe.md"] = {"order": 1}
    for name, lab, order, icon in STAYS:
        if (docs / name).exists():
            glass[name] = {"label": label(lab), "order": order, "icon": icon}
    for name in HIDDEN:
        glass[name] = {"form": "hidden"}
    # The numbers that only order come off every name the move takes, and their order is kept as `order:` (story 8.8 AC6).
    for old, new, number in unnumbered(moves, notes):
        moves.append((old, new))
        glass.setdefault(new.relative_to(docs).as_posix(), {}).setdefault("order", number)
    # A folder whose view.yaml names the brief's template, or a deck on top, is run by the brief app (story 3.12 AC7).
    for v in docs.rglob("view.yaml"):
        if v.relative_to(docs).parts[0] == "agents":
            continue
        try:
            view = yaml.safe_load(v.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            view = {}
        # A view with a deck on top drew it over its documents as tabs, as the brief does (open-glass story 3.25 AC9).
        if isinstance(view, dict) and (view.get("template") == "brief" or view.get("presentation")):
            glass.setdefault(moved(v.parent, moves).relative_to(docs).as_posix(), {})["apps"] = ["brief"]
    # A folder's deck is its Overview, first (story 3.12 AC8b, 3.25 AC12), made a deck folder run by the presentation app
    # (story 8.2 AC7): `overview.html` becomes `overview/index.html`, with its script and the files only it names inside.
    drop: list[Path] = []
    pages = sorted(p for p in docs.rglob("*.html") if p.relative_to(docs).parts[0] != "agents")
    words = {p: p.read_text(encoding="utf-8", errors="replace") for p in [*pages, *(m for m in docs.rglob("*.md") if m.relative_to(docs).parts[0] != "agents")]}
    for deck in pages:
        if deck.stem not in DECKS:
            continue
        here = moved(deck, moves)
        box = here.with_name(deck.stem)
        after = box.relative_to(docs).as_posix()
        if box.exists() or deck.with_name(deck.stem).exists():
            notes.append(f"{here.relative_to(docs).as_posix()}: {deck.stem}/ is taken, so the deck stays a page")
            continue
        moves.append((here, box / "index.html"))
        glass[after] = {"label": {"sv": "Översikt", "en": "Overview"}, "order": -1, "icon": "presentation", "apps": ["presentation"]}
        # A brief with a deck on top was drawn with the presentation symbol in the old glass (its type), so it keeps it.
        folder = glass.get(after.rsplit("/", 1)[0]) if "/" in after else None
        if folder and (folder.get("icon") == "brief" or ("icon" not in folder and "brief" in folder.get("apps", []))):
            folder["icon"] = "presentation"
        # Its script goes with it under its own name, hidden: the presentation app's Manus, `script.md`, is another kind of
        # script, which the app writes from the slides (story 8.2 AC10).
        for script in dict.fromkeys((deck.with_name(f"{deck.stem}-script.md"), deck.with_name("presentation-script.md"))):
            if script.is_file():
                moves.append((moved(script, moves), box / script.name))
                glass[f"{after}/{script.name}"] = {"form": "hidden"}
        # A file in the deck's folder that only the deck names (its images) goes with it, at the same place inside it.
        for ref in dict.fromkeys(DECK_FILE.findall(words[deck])):
            f = (deck.parent / ref).resolve()
            if deck.parent not in f.parents or not f.is_file() or f.suffix in (".md", ".html"):
                continue
            if any(f.name in t for p, t in words.items() if p != deck):
                notes.append(f"{f.relative_to(docs).as_posix()}: named by more than the deck, so it stays")
                continue
            moves.append((moved(f, moves), box / f.relative_to(deck.parent)))
        # A document beside it that only shows the deck (`show: presentation.html`) was the deck itself in the old glass;
        # the deck folder is that item now, so it goes.
        for doc in deck.parent.glob("*.md"):
            if re.match(rf"^---\s*\n(?:.*\n)*?show:\s*{re.escape(deck.name)}\s*\n(?:.*\n)*?---\s*$", doc.read_text(encoding="utf-8").strip() + "\n"):
                drop.append(doc)
    # `menu: rename:` becomes a label at the moved path; anything else under `menu:` is noted for the person.
    menu = cfg.get("menu") or {}
    for old_path, name in ((menu.get("rename") or {}) if isinstance(menu, dict) else {}).items():
        glass.setdefault(rel_after(root, docs, moves, old_path), {})["label"] = name
    for k in (menu if isinstance(menu, dict) else {}):
        if k != "rename":
            notes.append(f"menu: {k} is not carried over; say how it should show")
    return cfg, moves, glass, notes, drop


def moved(p: Path, moves: list[tuple[Path, Path]]) -> Path:
    """Where a path lies after the moves, each applied in turn (a folder's move, then the renames inside it)."""
    for old, new in moves:
        if p == old or old in p.parents:
            p = new / p.relative_to(old)
    return p


def unnumbered(moves: list[tuple[Path, Path]], notes: list[str]) -> list[tuple[Path, Path, int]]:
    """(the path after the moves, the same without its ordering number, the number), for every numbered name in a moved
    folder, from the top down so a folder's rename comes before what lies in it."""
    out: list[tuple[Path, Path, int]] = []
    for old, _new in list(moves):
        if not old.is_dir():
            continue
        for p in sorted(old.rglob("*"), key=lambda x: (len(x.parts), x.as_posix())):
            if any(part.startswith(".") for part in p.relative_to(old).parts):
                continue
            m = ORDERING.match(p.name)
            if not m:
                continue
            after = moved(p, moves + [(a, b) for a, b, _ in out])
            target = after.with_name(m.group(2))
            if target.exists() or any(b == target for _, b, _ in out) or (p.with_name(m.group(2))).exists():
                notes.append(f"{after.name}: {target.name} is taken; the number stays")
                continue
            out.append((after, target, int(m.group(1))))
    return out


def rel_after(root: Path, docs: Path, moves: list[tuple[Path, Path]], path: str) -> str:
    return moved((root / path).resolve(), moves).relative_to(docs).as_posix()


def rewrite_links(text: str, file_old: Path, file_new: Path, moves: list[tuple[Path, Path]]) -> str:
    """Every relative markdown link of a file, pointed again at where its target lies after the moves."""
    def fix(m: re.Match) -> str:
        target = m.group(2)
        if re.match(r"^[a-z]+:", target) or target.startswith("/"):
            return m.group(0)
        to_old = (file_old.parent / target).resolve()
        to_new = moved(to_old, moves)
        if to_new == to_old and file_new.parent == file_old.parent:
            return m.group(0)
        rel = Path(os.path.relpath(to_new, file_new.parent)).as_posix()
        if target.endswith("/") and not rel.endswith("/"):
            rel += "/"
        return f"{m.group(1)}{rel}{m.group(3) or ''}{m.group(4)}"
    for pattern in (LINK, DECK_DOC, SCRIPT_DOC, *((PAGE_REF,) if file_old.suffix == ".html" else ())):
        text = pattern.sub(fix, text)
    return text


def renamed_names(text: str, here: Path, moves: list[tuple[Path, Path]]) -> str:
    """A renamed document's old name, where a file beside it names it bare in its words (a script's `[needed: … from
    01-brief.md]`), written as its new name; the paths are `rewrite_links`'s."""
    for old, new in moves:
        if old.parent == new.parent == here and old.name != new.name:
            text = re.sub(rf"(?<![\w./-]){re.escape(old.name)}(?![\w-])", new.name, text)
    return text


def version_of(app_md: Path) -> str | None:
    """The `version:` in an app's app.md front matter; None when it has none or there is no such file."""
    if not app_md.is_file():
        return None
    m = re.search(r"^version:\s*([\w.+-]+)\s*$", app_md.read_text(encoding="utf-8").split("\n---", 1)[0], re.M)
    return m.group(1) if m else None


def heimapp_text(app: str, docs: Path) -> str | None:
    """The `heimapp.yaml` for a folder run by `app`: Heim's app by its HeimAI address at the version of the Heim's copy
    (else this tool's); None for an app that is not Heim's, whose address the person gives."""
    version = version_of(docs / "agents" / "heim" / "apps" / app / "app.md") or version_of(QUARTERS_APPS / app / "app.md")
    if not version:
        return None
    return ("# This folder is run by an app (open-glass story 8.2 AC9). heimai.yaml's glass: apps: is its cache, written with it.\n"
            f"app: {app}\nsource: {HEIM_APPS_AT}/{app}@{app}-v{version}\n")


def heimapps(docs: Path, glass: dict) -> tuple[list[tuple[Path, str]], list[str]]:
    """(each folder's heimapp.yaml to write [(path, text)], notes) for the folders `glass:` runs by an app: the first app,
    which owns the folder. A folder that has one already keeps it, noted where it names another app than the cache."""
    out, notes = [], []
    for k, e in glass.items():
        apps = (e or {}).get("apps") or []
        folder = docs / k
        if not apps or not folder.is_dir():
            continue
        f = folder / HEIMAPP
        if f.is_file():
            own = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("app")
            if own != apps[0]:
                notes.append(f"{k}/{HEIMAPP} names {own}, glass: {apps[0]}; the folder's file wins, so rewrite the cache")
            continue
        text = heimapp_text(apps[0], docs)
        if text is None:
            notes.append(f"{k}: {apps[0]} is not one of Heim's apps; write its {HEIMAPP} with its address by hand")
            continue
        out.append((f, text))
    return out, notes


def floor_plan_after(text: str, root: Path, moves: list[tuple[Path, Path]], glass: dict) -> str:
    """The floor plan with each moved path rewritten in place (comments kept), `menu:` taken out and `glass:` added."""
    for old, new in sorted(moves, key=lambda m: -len(str(m[0]))):
        o, n = old.relative_to(root).as_posix(), new.relative_to(root).as_posix()
        text = re.sub(rf"(?<![\w/.-]){re.escape(o)}(?=/|\b)", n, text)
    text = re.sub(r"^menu:.*\n(?:[ \t]+.*\n|\n)*", "", text, flags=re.M)
    block = yaml.safe_dump({"glass": glass}, allow_unicode=True, sort_keys=False, default_flow_style=None, width=200)
    return text.rstrip("\n") + "\n" + "# The glass's menu and pages (open-glass story 8.1, decision 62), written by glass-move (story 8.8).\n" + block


def run(root: Path, write: bool) -> int:
    cfg, moves, glass, notes, drop = plan_of(root)
    docs = heimdocs_of(root, cfg)
    views = [p for p in docs.rglob("view.yaml") if "agents" not in p.relative_to(docs).parts[:1]]
    print(f"glass-move: {root.name}")
    for old, new in moves:
        print(f"  move {old.relative_to(root).as_posix()} -> {new.relative_to(root).as_posix()}")
    for v in views:
        print(f"  remove {v.relative_to(root).as_posix()} (the folder's app draws it now)")
    for d in drop:
        print(f"  remove {d.relative_to(root).as_posix()} (it only showed the deck, which is a deck folder now)")
    for n in notes:
        print(f"  note: {n}")
    if not write:
        print("  (a plan: nothing written; run with --yes)")
        return 0
    tracked = [(root / f) for f in git(root, "ls-files").splitlines()
               if f.endswith((".md", ".html")) and not f.startswith(".heimai/agents/") and not f.startswith(".claude/") and not f.startswith(".agents/")]
    before = {f: f.read_text(encoding="utf-8") for f in tracked if f.is_file()}
    for v in [*views, *drop]:
        git(root, "rm", "-q", v.relative_to(root).as_posix())
    for old, new in moves:
        new.parent.mkdir(parents=True, exist_ok=True)
        git(root, "mv", old.relative_to(root).as_posix(), new.relative_to(root).as_posix())
    for f_old, text in before.items():
        f_new = moved(f_old, moves)
        if f_new.is_file():
            out = renamed_names(rewrite_links(text, f_old, f_new, moves), f_new.parent, moves)
            if out != text:
                f_new.write_text(out, encoding="utf-8", newline="")
    plan = root / ".heimai" / "heimai.yaml"
    plan.write_text(floor_plan_after(plan.read_text(encoding="utf-8"), root, moves, glass), encoding="utf-8", newline="")
    # Each folder run by an app carries it (story 8.2 AC9), written with its cache in `glass:`.
    files, app_notes = heimapps(docs, glass)
    for f, text in files:
        f.write_text(text, encoding="utf-8", newline="")
        print(f"  wrote {f.relative_to(root).as_posix()}")
    for n in app_notes:
        print(f"  note: {n}")
    log = docs / "made.log"
    with log.open("a", encoding="utf-8", newline="") as f:
        f.write(f"{dt.datetime.now().astimezone().isoformat(timespec='minutes')} glass-move {root.name}: moved to the new glass\n")
    print("  done: commit it on the branch, run heim-sync so the apps and pointers follow, and check it in the glass")
    return 0


def apps(root: Path, write: bool) -> int:
    """A Heim already moved: each folder its `glass:` runs by an app gets the `heimapp.yaml` it lacks (story 8.2 AC9); the
    cache in heimai.yaml already says the same, so nothing else changes."""
    cfg = yaml.safe_load((root / ".heimai" / "heimai.yaml").read_text(encoding="utf-8")) or {}
    if not isinstance(cfg.get("glass"), dict):
        sys.exit("glass-move: this Heim has no `glass:`; run `run` first")
    docs = heimdocs_of(root, cfg)
    files, notes = heimapps(docs, cfg["glass"])
    print(f"glass-move apps: {root.name}")
    for f, text in files:
        print(f"  {'wrote' if write else 'write'} {f.relative_to(root).as_posix()}: {text.splitlines()[-1]}")
        if write:
            f.write_text(text, encoding="utf-8", newline="")
    for n in notes:
        print(f"  note: {n}")
    if not write:
        print("  (a plan: nothing written; run with --yes)")
    elif files:
        print("  done: commit them on the branch")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["plan", "run", "apps"])
    ap.add_argument("--heim", required=True)
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    if a.what == "apps":
        return apps(Path(a.heim).resolve(), a.yes)
    return run(Path(a.heim).resolve(), a.what == "run" and a.yes)


if __name__ == "__main__":
    sys.exit(main())
