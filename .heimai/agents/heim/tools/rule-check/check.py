"""rule-check: does what an agent wrote in this change follow the agents' rules? Reads only; exit 1 on a finding."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "capability-catalog"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "capability-lint"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brief"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "heim-floor"))

# Folders whose markdown the glass and the agents parse, so it carries no `lang:` (the session lines' language rule).
EXEMPT = re.compile(r"(^|/)(\.heimai/tasks|agents|sessions|users|06-sessions|\.claude|\.github|\.agents|node_modules)/|(^|/)(AGENTS|CLAUDE|CHANGELOG|README)\.md$")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def has_lang(text: str) -> bool:
    m = re.match(r"\A---\r?\n(.*?)\r?\n---", text, re.S)
    return bool(m and re.search(r"^lang:\s*\S", m.group(1), re.M))


NEGATED = re.compile(r"(never|not)", re.I)


# A sign-in link (`open`) opens in the person's own browser, where their passwords are, never in the built-in one (HEI-138).
OPEN_IN_PANE = re.compile(r"`open`[^.;,()]{0,20}(beside the page|in the built-in browser)", re.I)


def open_in_pane(text: str) -> bool:
    return any(OPEN_IN_PANE.search(l) and not NEGATED.search(l) for l in text.splitlines())


# An image in a document is made by image-to-glass (Mårten via Saga, 2026-12-09, open-glass story 7.20): its block carries
# the original's address and the original's hash, which only the tool writes. Any other image line, a web address, a file
# beside the document or an <img>, is an image no tool made.
IMAGE_LINE = re.compile(r"!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?|<img[\s>]", re.I)
CODE_SPAN = re.compile(r"`[^`]*`")


def unmade_image(text: str) -> bool:
    for l in text.splitlines():
        for m in IMAGE_LINE.finditer(CODE_SPAN.sub("", l)):
            if not (m.group(1) and 'original="' in m.group(1) and 'sha="' in m.group(1)):
                return True
    return False


# A general capability is `agents/heim/`; a person's own Heim keeps what is only theirs in `customizations/` (soul review).
GENERAL = re.compile(r"(^|/)agents/heim/(?!customizations/)")


def personal_lines(path: str, lines: list[str]) -> list[str]:
    if not GENERAL.search(path) or "/capability-lint/" in path or "/rule-check/" in path or not path.endswith((".md", ".py", ".json", ".yaml", ".html")):
        return []
    import lint  # type: ignore
    values = lint.personal_values()
    return [h for l in lines for h in lint.personal_hits(l, values)][:1]


def start_screen_missing() -> list[str]:
    """The session lines keep a start screen step, and every persona has an icon for it."""
    root = Path(__file__).resolve().parents[2]
    bad = []
    lines = (root / "templates/handover/session-lines.md").read_text(encoding="utf-8")
    if "**The start screen**" not in lines:
        bad.append("templates/handover/session-lines.md")
    for p in sorted((root / "agents").glob("*/persona.md")):
        head = p.read_text(encoding="utf-8").split("\n---", 2)[0]
        if not re.search(r"^icon:\s*\S", head, re.M):
            bad.append(str(p.relative_to(root)))
    return bad


SESSION_RULES = {"**Then name your session**": "step 6 names the session `<Agent> <code> · <task>` (story 5.23 AC2)",
                 "`Synced into <Heim>": "During says which Heims a sync reached (story 5.23 AC5)",
                 "**An unattended run** (Paperclip": "the unattended run's form: handovers, the person, the start screen, folders, browser, push (story 5.21 AC17)",
                 "**The glass has one address, `https://heim.heimai.org`**": "the glass has one address, `glass_url:` in ~/.heimai/me.md (test 1 gap E)",
                 "**between the commit and the push**": "rule-check runs between the commit and the push (test 1 gap E)",
                 "`thread.py history <field>": "a thread's history row is made with `thread.py history` (test 1 gap E)",
                 "`presentation.py overview <progress folder>`": "the overview's script is made from vibe.md with `presentation.py overview` (test 1 gap E)",
                 "`brief.py decide <folder> --doc overview-script.md": "a title-slide line outside the brief's sections is marked with `brief.py decide --doc` (test 1 gap E)",
                 "`--continues <the handover's file name>`, which keeps its glass window": "a task that comes as a prompt continues a handover with `--continues`, not `take` (test 1 gap F)",
                 "`Står under Öppna frågor.`": "a section that leaves something open points to Öppna frågor in one form (test 1 gap F)",
                 "only through a bridge registered for the repo the run works in": "a driven browser only through a bridge of the run's own repo (test 1 gap F)",
                 "**Work you repeat becomes a worker, in this repo**": "an action done a second time becomes a worker in the Heim's own source (Mårten, 2026-12-17)",
                 "`offline:` in your session file": "a heavy job lists the cloud folders it keeps on the computer under `offline:` and frees them at the wrap (HEI-52)",
                 "**Build every interface from the kit**": "every interface is built from the kit's tested parts (decision 64)",
                 "**A command the person runs is one tap**": "a command the person must run is one line they run with a tap (Mårten, 2026-12-18)"}


def session_rules_missing(lines: str) -> list[str]:
    """What the session lines lost of the rules every agent follows without opening a skill."""
    return [what for marker, what in SESSION_RULES.items() if marker not in lines]


def fm_value(text: str, key: str) -> str:
    m = re.match(r"\A---\r?\n(.*?)\r?\n---", text, re.S)
    v = re.search(rf"^{key}:[ \t]*(.*)$", m.group(1), re.M) if m else None
    return v.group(1).strip() if v else ""


def glass_lost(added: list[str]) -> list[str]:
    """A session file started in this change that continues a handover linked to a glass window names that window too
    (Mårten, 2026-12-09: the new agent links itself to the same glass; `handover.py new --active --continues` does it)."""
    tree = git("ls-tree", "-r", "--name-only", "HEAD").splitlines()
    bad = []
    for path in added:
        if not path.endswith("-active.md"):
            continue
        text = git("show", f"HEAD:{path}")
        took = fm_value(text, "continues")
        src = next((t for t in tree if took and t.endswith("/" + took)), None)
        if src and fm_value(git("show", f"HEAD:{src}"), "glass") and not fm_value(text, "glass"):
            bad.append(path)
    return bad


# Output the glass shows: a document outside the folders the agents parse. A session file's `## Marks` with a `new` or
# `changed` line, a `glass:` address in the session or a `decide.yaml` entry in the same change is its mark (story 5.19).
SESSION = re.compile(r"(^|/)(06-sessions|sessions)/.+\.md$")
MARK = re.compile(r"^\+- (new|changed) · ", re.M)


def unmarked(base: str) -> tuple[list[str], list[str]]:
    """Output (added, and changed old files as a warning) in this change with no mark and no glass address."""
    st = [l.split("	", 1) for l in git("diff", "--name-status", "--diff-filter=AM", f"{base}...HEAD").splitlines()]
    out = [(s, p) for s, p in st if p.endswith(".md") and not EXEMPT.search(p) and not SESSION.search(p) and "/templates/" not in p]
    if not out:
        return [], []
    marked = any(MARK.search(git("diff", "-U0", f"{base}...HEAD", "--", p)) or ("decide.yaml" in p and s in "AM") for s, p in st
                 if SESSION.search(p) or "decide.yaml" in p)
    if marked:
        return [], []
    return [p for s, p in out if s == "A"], [p for s, p in out if s == "M"]


# A presentation is an HTML deck with its script beside it, never a PowerPoint unless the person asks for the file
# (Mårten, 2026-12-09, story 5.19 AC4b, kept by AC8). A client's own deck kept as material (`inputs/`) is no finding.
PPTX = re.compile(r"\.pptx?$", re.I)
MATERIAL = re.compile(r"(^|/)(inputs|material|sources)/", re.I)
SLIDE = re.compile(r"<section\b[^>]*\bclass=\"[^\"]*\bslide\b", re.I)


WDS = re.compile(r"\.wds\b|\bWDS\b|whiteport-design-studio", re.I)
HISTORY = re.compile(r"(^|/)(06-sessions|sessions|dry-runs|threads)/|(^|/)00-decisions\.md$|design-log\.md$|(^|/)\.heimai/tasks/|inventory|skill-review|/rule-check/|/heim-sync/|/heim-upgrader/")


def wds_in_force(path: str, line: str) -> bool:
    """A line naming WDS in what is in force (decision 61); the history keeps the name, and so do the two tools that name the old file and the worker that removes it."""
    return bool(WDS.search(line)) and not HISTORY.search(path)


def pptx_made(path: str) -> bool:
    return bool(PPTX.search(path)) and not EXEMPT.search(path) and not MATERIAL.search(path) and "/templates/" not in path


def script_beside(path: str, has) -> bool:
    """A deck's script lies beside it: `<deck name>-script.md`, `presentation-script.md`, or in a pitch folder `pitch.md`
    (`01-pitch.md` in a Heim not yet moved, open-glass story 8.8 AC6)."""
    folder, name = path.rsplit("/", 1) if "/" in path else ("", path)
    at = f"{folder}/" if folder else ""
    names = [f"{name.rsplit('.', 1)[0]}-script.md", "presentation-script.md"]
    if re.match(r"(\d+-)?pitch$", folder.rsplit("/", 1)[-1], re.I):
        names += ["pitch.md", "01-pitch.md"]
    return any(has(at + n) for n in names)


def decks(base: str) -> tuple[list[str], list[str]]:
    """PowerPoints (`deck-pptx`) and HTML decks with no script beside them (`deck-unscripted`) this change adds or changes."""
    st = [l.split("\t")[-1] for l in git("diff", "--name-only", "--diff-filter=AMR", f"{base}...HEAD").splitlines()]
    tree = set(git("ls-tree", "-r", "--name-only", "HEAD").splitlines())
    pptx = [p for p in st if pptx_made(p)]
    bare = [p for p in st if p.lower().endswith((".html", ".htm")) and not EXEMPT.search(p) and "/templates/" not in p
            and SLIDE.search(git("show", f"HEAD:{p}")) and not script_beside(p, tree.__contains__)]
    return pptx, bare


def skills_missing() -> list[str]:
    """Every persona lists the open-glass and folder-presentation skills (story 5.19 AC1)."""
    root = Path(__file__).resolve().parents[2]
    bad = []
    for p in sorted((root / "agents").glob("*/persona.md")):
        m = re.search(r"^skills:\s*\[(.*?)\]", p.read_text(encoding="utf-8"), re.M)
        have = {s.strip() for s in m.group(1).split(",")} if m else set()
        if not {"open-glass", "folder-presentation"} <= have:
            bad.append(str(p.relative_to(root)))
    return bad


# The agents that build for the person and so build apps in the glass (issue #125, decision 63).
APP_BUILDERS = {"idun", "saga", "freya", "mimir", "viska"}


def app_skill_missing(root: Path | None = None) -> list[str]:
    """Every agent that builds for the person lists the glass-app skill (issue #125; Mårten, 2026-12-20: Saga did not
    know there is a new way to build apps in the glass)."""
    root = root or Path(__file__).resolve().parents[2]
    bad = []
    for p in sorted((root / "agents").glob("*/persona.md")):
        if p.parent.name not in APP_BUILDERS:
            continue
        m = re.search(r"^skills:\s*\[(.*?)\]", p.read_text(encoding="utf-8"), re.M)
        have = {s.strip() for s in m.group(1).split(",")} if m else set()
        if "glass-app" not in have:
            bad.append(str(p.relative_to(root)))
    return bad


def imports_not_given(sources: Path | None = None) -> list[str]:
    """Every skill an imported source holds is in the `skills:` of each agent its recipe's `used_by:` names; heim-sync
    takes only what a persona names, so a skill given to nobody never reaches a Heim (story 5.24 AC1)."""
    sources = sources or Path(__file__).resolve().parents[3]
    bad = []
    for recipe in sorted(sources.glob("*/import.yaml")):
        root = recipe.parent
        m = re.search(r"^used_by:\s*\[(.*?)\]", recipe.read_text(encoding="utf-8"), re.M)
        users = [u.strip() for u in m.group(1).split(",") if u.strip()] if m else []
        skills = sorted(f"{root.name}/{f.parent.name}" for f in (root / "skills").glob("*/SKILL.md"))
        for agent in users:
            persona = sources / "heim" / "agents" / agent / "persona.md"
            text = persona.read_text(encoding="utf-8") if persona.is_file() else ""
            s = re.search(r"^skills:\s*\[(.*?)\]", text, re.M)
            have = {x.strip() for x in s.group(1).split(",")} if s else set()
            bad += [f"{agent} lacks {sk}" for sk in skills if sk not in have]
    return bad


def workers_for_all_missing() -> list[str]:
    """A worker whose `used_by:` says `all` is taken into every Heim by heim-sync (HEI-48); a worker it would leave out is a finding."""
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "tools" / "heim-sync"))
    import sync  # noqa: E402
    want = sorted(f.parent.name for f in (root / "workers").glob("*/worker.md")
                  if "all" in sync.as_list(sync.front_matter(f)[0].get("used_by")))
    class Probe(sync.Closure):
        def __init__(self):
            self.sources, self.own_dir, self.sources_dir = ["heim"], root / "_none", root.parent
            self.heim = type("H", (), {"own": "_own"})()
        def src_dir(self, source):
            return root
    got = sorted(o.name for o in Probe().for_everyone())
    return [w for w in want if w not in got]


# The programs the installer can install for what Heim is for (warm-welcome story 1.7); a tool naming one in `needs:`
# carries `packages:` beside it, per system, so `machine.py install --agents` finds it.
PROGRAMS = re.compile(r"\b(ffmpeg|ffprobe|exiftool|dng converter|faster-whisper)\b", re.I)


def packages_missing() -> list[str]:
    root = Path(__file__).resolve().parents[2]
    bad = []
    for p in sorted((root / "tools").glob("*/tool.md")):
        m = re.match(r"\A---\r?\n(.*?)\r?\n---", p.read_text(encoding="utf-8"), re.S)
        fm = m.group(1) if m else ""
        needs = re.search(r"^needs:(.*)$", fm, re.M)
        if needs and PROGRAMS.search(needs.group(1)) and not re.search(r"^packages:", fm, re.M):
            bad.append(str(p.relative_to(root)).replace("\\", "/"))
    return bad


def worktree_pointers() -> list[str]:
    """User-level pointers in ~/.claude naming a task worktree as their Heim (HEI-171): they break when the worktree is removed."""
    out = []
    for d in (Path.home() / ".claude" / "commands", Path.home() / ".claude" / "skills"):
        for f in d.rglob("*.md") if d.exists() else []:
            m = re.search(r"For the Heim at (.+?)\. -->", f.read_text(encoding="utf-8", errors="replace"))
            if not m or not Path(m.group(1)).exists():
                continue
            r = subprocess.run(["git", "-C", m.group(1), "rev-parse", "--absolute-git-dir", "--git-common-dir"], capture_output=True, text=True)
            parts = r.stdout.split()
            if r.returncode == 0 and len(parts) == 2 and Path(parts[0]).resolve() != (Path(m.group(1)) / parts[1]).resolve():
                out.append(f"{f.as_posix()} -> {m.group(1)}")
    return out


def off_template(base: str, top: Path) -> tuple[list[str], list[str]]:
    """Template folders this change adds (a finding) or only touches (a warning) whose shape is off (story 5.18)."""
    import shape  # type: ignore
    added, touched, seen = [], [], set()
    for l in git("diff", "--name-only", "--diff-filter=AMR", f"{base}...HEAD").splitlines():
        for d in (top / l).parents:
            if d == top or top not in d.parents:
                break
            if "templates" in d.parts or not d.is_dir() or not shape.kind_of(d):
                continue
            if d not in seen:
                seen.add(d)
                rel = d.relative_to(top).as_posix()
                off = shape.shape(d)
                if off:
                    new = not git("ls-tree", "-r", "--name-only", base, "--", rel).strip()
                    (added if new else touched).append(f"{rel}: {off[0]}" + (f" (+{len(off) - 1} more)" if len(off) > 1 else ""))
            break
    return added, touched


STRUCTURE_FILES = {"feature.yaml": "project", "view.yaml": "deck", "impact-map.yaml": "impact map"}
THREAD = re.compile(r"(^|/)tasks/[^/]+/[^/]+\.md$")
SCENARIO = re.compile(r"(^|/)scenarios/(?!00-)\d+-[^/]+\.md$")
NOT_MADE = re.compile(r"(^|/)(templates|node_modules|tools|tests?|examples?)/")


def made(log: str) -> list[str]:
    """The paths in `.heimai/made.log`, each line `<date> <script> <kind> <path>`. The script may hold a space
    (`brief.py new`, `heim-scaffold sub-heim`), so the path is the line's last field (test 1's third run, gap 20)."""
    return [l.rstrip().rsplit(" ", 1)[1] for l in log.splitlines() if l.strip().count(" ") >= 3]


def by_hand(added: list[str], ledger: list[str]) -> list[str]:
    """Structures this change adds that no script stamped in `.heimai/made.log` (decision 60): the file or folder and what it is."""
    out, seen = [], set()
    for path in added:
        if NOT_MADE.search(path):
            continue
        parts = path.split("/")
        name = parts[-1]
        if name in STRUCTURE_FILES and len(parts) > 1:
            where, what = "/".join(parts[:-1]), STRUCTURE_FILES[name]
        elif name == "heimai.yaml" and len(parts) > 2 and parts[-2] == ".heimai":
            where, what = "/".join(parts[:-2]), "sub-Heim"
        elif THREAD.search(path) and name not in ("field.md", "inbox.md"):
            where, what = path, "thread"
        elif name == "field.md" and THREAD.search(path):
            where, what = path, "field"
        elif SCENARIO.search(path):
            where, what = path, "scenario"
        elif name == "policies.md" and len(parts) > 1:
            where, what = "/".join(parts[:-1]), "policy"
        else:
            continue
        if where in seen or any(l == where or (l != "." and where.startswith(l + "/")) for l in ledger):
            continue
        seen.add(where)
        out.append(f"{where} ({what})")
    return out


# The person's structure guides where a document goes (Mårten, 2026-12-09, story 5.20 AC1b): `structure:` in the floor plan,
# one line per folder, keyed by a folder key or a path. A Heim with no `structure:` is not checked.
STRUCTURED = (".md", ".html", ".pdf", ".docx", ".pptx", ".xlsx")
NOT_PLACED = re.compile(r"(^|/)(templates|node_modules|tools|tests?|examples?|skills|agents|\.claude|\.github|\.agents)/")


def plan_values(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """(folder key -> path, structure key -> line) from a floor plan's text, read line by line (PyYAML is not required)."""
    keys, lines, in_structure = {}, {}, False
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[0] not in " \t":
            in_structure = raw.split(":", 1)[0].strip() == "structure"
            m = re.match(r"([\w-]+):[ \t]+([^\s#\[{][^#]*?)[ \t]*(#.*)?$", raw)
            if m and not in_structure:
                keys[m.group(1)] = m.group(2).strip().strip("\"'")
        elif in_structure:
            m = re.match(r"[ \t]+([^\s:][^:]*?):[ \t]+(.+?)[ \t]*$", raw)
            if m:
                lines[m.group(1).strip().strip("\"'")] = m.group(2)
    return keys, lines


def unplaced_files(files: list[str], keys: dict[str, str], lines: dict[str, str]) -> list[str]:
    """Files (paths from the Heim's root) that no `structure:` line covers: a line's folder is its key's path, else `.heimai/<key>/`."""
    if not lines:
        return []
    folders = []
    for k in lines:
        if k == "_":
            continue
        folders.append((keys.get(k) or (k if "/" in k or k.startswith(".") else f".heimai/{k}/")).strip("/") + "/")
    # a file a floor-plan key names is placed where the plan says (decisions: .heimai/00-decisions.md; found making Harbourline a Heim)
    named = {v.strip().strip("/") for v in keys.values() if v and not v.endswith("/") and "." in v.rsplit("/", 1)[-1]}
    return [f for f in files if "/" in f and f.lower().endswith(STRUCTURED) and not EXEMPT.search(f) and not NOT_PLACED.search(f)
            and not SESSION.search(f) and f not in named and not any(f.startswith(d) for d in folders)]


def unplaced(added: list[str]) -> list[str]:
    """Added documents outside every folder the nearest floor plan's `structure:` names."""
    tree = git("ls-tree", "-r", "--name-only", "HEAD").splitlines()
    plans = {p.rsplit(".heimai/heimai.yaml", 1)[0] for p in tree if p.endswith(".heimai/heimai.yaml")}
    out = []
    for path in added:
        root = next((r for r in sorted(plans, key=len, reverse=True) if path.startswith(r)), None)
        if root is None:
            continue
        keys, lines = plan_values(git("show", f"HEAD:{root}.heimai/heimai.yaml"))
        out += [root + f for f in unplaced_files([path[len(root):]], keys, lines)]
    return out


# A stale face (story 5.20 AC5): the Heim's overview deck is older than its vibe.md, which every wrap rewrites, and a to-do
# line in vibe.md or the overview's script names a point its thread has closed.
SECTION = re.compile(r"^##\s+(.*?)\s*$")
TODO_SECTIONS = {"in progress", "next", "pipeline", "to do", "to-do", "open questions"}
POINT_MIN = 25


def point_key(title: str, cut: int | None = 50) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", title)).strip().lower()[:cut]


def closed_points(thread_text: str) -> list[str]:
    """Keys of the points a thread's table marks done: the first bold words of the row, lower-cased, cut at 50 characters."""
    out = []
    for l in thread_text.splitlines():
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if l.startswith("|") and len(cells) >= 4 and cells[-1].lower() in ("done", "closed"):
            m = re.match(r"\*\*(.+?)\*\*", cells[0])
            k = point_key(m.group(1) if m else cells[0])
            if len(k) >= POINT_MIN:
                out.append(k)
    return out


def todo_closed(text: str, closed: list[str]) -> list[str]:
    """To-do lines (bullets under In progress, Next, Pipeline, To do) that name a closed point."""
    out, on = [], False
    for l in text.splitlines():
        m = SECTION.match(l)
        if m:
            on = m.group(1).lower() in TODO_SECTIONS
        elif on and re.match(r"\s*[-*]\s", l) and any(k in point_key(l, None) for k in closed):
            out.append(l.strip()[:90])
    return out


def commit_time(path: str) -> int:
    out = git("log", "-1", "--format=%ct", "HEAD", "--", path).strip()
    return int(out) if out else 0


def stale_face() -> tuple[list[str], list[str]]:
    """(overview findings, to-do findings) for the Heim at HEAD's root; nothing where it has no vibe.md or no overview deck."""
    tree = set(git("ls-tree", "-r", "--name-only", "HEAD").splitlines())
    if ".heimai/heimai.yaml" not in tree:
        return [], []
    keys, _ = plan_values(git("show", "HEAD:.heimai/heimai.yaml"))
    progress = (keys.get("progress") or ".heimai/progress/").strip("/") + "/"
    vibe = progress + "vibe.md"
    if vibe not in tree:
        return [], []
    view = progress + "view.yaml"
    m = re.search(r"^presentation:\s*(\S+)", git("show", f"HEAD:{view}"), re.M) if view in tree else None
    deck = progress + m.group(1) if m else ""
    old = []
    if deck in tree:
        script = deck.rsplit(".", 1)[0] + "-script.md"
        made = max(commit_time(deck), commit_time(script) if script in tree else 0)
        if made < commit_time(vibe):
            old.append(f"{deck} was last changed before {vibe}; the wrap that rewrote vibe.md left the overview as it was")
    closed = []
    for p in sorted(tree):
        if THREAD.search(p) and p.endswith(".md") and not p.endswith(("field.md", "inbox.md")):
            closed += closed_points(git("show", f"HEAD:{p}"))
    todo = []
    for f in (vibe, deck.rsplit(".", 1)[0] + "-script.md" if deck else ""):
        if f in tree:
            todo += [f"{f}: {l}" for l in todo_closed(git("show", f"HEAD:{f}"), closed)]
    return old, todo



def meeting_unplanned(text: str) -> bool:
    """A meeting report (front matter with `recording:` and an `## Actions` section) without `## The plan updated` (record-anything, after a meeting, step 5b; Mårten, 2026-12-11)."""
    head = text.split("\n---", 2)[0] if text.startswith("---") else ""
    return bool(re.search(r"^recording:", head, re.M)) and bool(re.search(r"^## Actions\b", text, re.M)) and not re.search(r"^## The plan updated\b", text, re.M)

POST_RECORD = re.compile(r"(^|/)marketing/posts/(\d{4})/(\d{2})/(\d{4})-(\d{2})-\d{2}-[a-z0-9][a-z0-9-]*\.md$")
POST_CSV_HEADER = "seen,at,kind,by,name,profile,id,count,state,text,link"


def response_unlinked(path: str, text: str) -> bool:
    """A response post (where-things-lie, A response; open-glass story 3.40; Mårten, 2026-12-15) names the post it answers
    and the channel that answered: a post record in `posts/<yyyy>/<mm>/` with `kind: response` lacks `reply_to:` or `channel:`."""
    if not POST_RECORD.search(path):
        return False
    bare = lambda k: fm_value(text, k).strip("\"'").strip()
    return bare("kind") == "response" and not (bare("reply_to") and bare("channel"))


def post_misplaced(path: str) -> str:
    """The post format (where-things-lie, The format; Mårten, 2026-12-21, #137). Returns what is wrong with a path under a
    project's `marketing/`, else "": a post is two files `posts/<yyyy>/<mm>/<yyyy-mm-dd>-<platform>-<slug>.md` and `.csv`, its year and
    month the date's (anything may lie in a folder named like the stem); content is `actions/<yyyy>/<mm>/<file>.md`; a campaign
    `campaigns/<yyyy>/<file>.md` (`ideas/` and `closed/<yyyy>/` apart)."""
    m = re.search(r"(^|/)marketing/(posts|actions|campaigns)/(?P<rest>.+)$", path)
    if not m:
        return ""
    kind, rest = m.group(2), m.group("rest")
    if kind == "posts":
        if re.fullmatch(r"\d{4}/\d{2}/[^/]+/.+", rest):
            return ""
        name = re.fullmatch(r"(\d{4})/(\d{2})/(\d{4})-(\d{2})-\d{2}-[a-z0-9][a-z0-9-]*\.(md|csv)", rest)
        if not name:
            return "a post is two files, `posts/<yyyy>/<mm>/<yyyy-mm-dd>-<platform>-<slug>.md` and `.csv`; no post folder with post.md, numbers.csv or comments/"
        if (name.group(1), name.group(2)) != (name.group(3), name.group(4)):
            return "its year and month folders are not the date in its name"
        return ""
    if kind == "actions":
        return "" if re.fullmatch(r"\d{4}/\d{2}/[^/]+\.md", rest) or rest.endswith("index.md") else "content lies in `actions/<yyyy>/<mm>/`"
    ok = re.fullmatch(r"(\d{4}|closed/\d{4})/[^/]+\.md", rest) or re.fullmatch(r"(ideas|closed)/[^/]+\.md", rest) or rest == "index.md"
    return "" if ok else "a campaign lies in `campaigns/<yyyy>/`"


def post_csv_bad(path: str, text: str, has_record) -> str:
    """A post's CSV starts with the exact header and has a record with its stem beside it; `has_record(path)` says whether it does."""
    if not re.search(r"(^|/)marketing/posts/\d{4}/\d{2}/[^/]+\.csv$", path):
        return ""
    first = text.lstrip("﻿").splitlines()[0].strip() if text.strip() else ""
    if first != POST_CSV_HEADER:
        return f"its header is not `{POST_CSV_HEADER}`"
    return "" if has_record(path[:-4] + ".md") else "it has no record `.md` with its stem beside it"


SENTENCE_END = re.compile(r"[.!?](?=\s+[A-ZÅÄÖ0-9\"“(])")

def tour_wordy(path: str, text: str) -> list[str]:
    """A tour step says one sentence and at most one comment line (open-glass tool, A tour; Mårten, 2026-12-15:
    "The explanation in the tour is to be one sentence and possibly a comment"). Returns the steps with more."""
    if not re.search(r"(^|/)tours/[^/]+\.md$", path):
        return []
    wordy, title, body = [], None, []
    def judge():
        if title is not None and (len(body) > 2 or (body and len(SENTENCE_END.findall(body[0])) > 0)):
            wordy.append(title)
    for line in text.splitlines():
        if line.startswith("## "):
            judge()
            title, body = line[3:].strip(), []
        elif title is not None and line.strip() and not re.match(r"(Go|Show):|>", line.strip()):
            body.append(line.strip())
    judge()
    return wordy


OWN_CAPABILITY = re.compile(r"(^|/)agents/(?P<src>[^/]+)/(skills/[^/]+/SKILL|tools/[^/]+/tool|workers/[^/]+/worker)\.md$")
SYNCED_SOURCES = {"heim", "taste", "bmad"}


def offer_unasked(path: str, text: str, synced=lambda folder: Path(folder, ".source").exists()) -> bool:
    """A new skill, tool or worker in a Heim's own source without `offer:`, the person's answer to whether it goes to
    every Heim (manage-capabilities, contribute.md; Mårten, 2026-12-15). A synced source (its folder has `.source`) and
    Heim's own sources in HeimAI-Dev's delivery folder are no finding."""
    m = OWN_CAPABILITY.search(path)
    if not m or m.group("src") in SYNCED_SOURCES or "/delivery/agents/" in path:
        return False
    if synced(path[: m.start("src")] + m.group("src")):
        return False
    return not fm_value(text, "offer")


WORKER_FILE = re.compile(r"(^|/)agents/(?P<src>[^/]+)/workers/[^/]+/worker\.md$")


def worker_misplaced(path: str, synced=lambda folder: Path(folder, ".source").exists()) -> bool:
    """A worker added in a Heim's synced copy (`heim`, `taste`, `bmad`, or a folder with `.source`) instead of the Heim's
    own source, where the next sync would remove it (session lines, Work you repeat becomes a worker; Mårten, 2026-12-17).
    HeimAI-Dev's delivery folder, where Heim's own workers are made, and a customization are no finding."""
    m = WORKER_FILE.search(path)
    if not m or "/delivery/agents/" in path or "/customizations/" in path:
        return False
    return m.group("src") in SYNCED_SOURCES or synced(path[: m.start("src")] + m.group("src"))


APP_FOLDER = re.compile(r"^(?P<app>(?:.*/)?agents/[^/]+/apps/(?P<name>[^/_][^/]*))/")


def kit_unused(app_md: str, files: dict[str, str]) -> bool:
    """An app on the runtime (`entry:` in its `app.md`, decision 62) whose code never imports the kit, `heim-parts.js`
    (decision 64; Mårten, 2026-12-18, after four workers drew four unusable interfaces). `files` its .js and .html texts."""
    return bool(fm_value(app_md, "entry")) and not any("heim-parts.js" in text for text in files.values())


def kit_unused_apps(paths: list[str]) -> list[str]:
    """The apps this change adds to or changes that draw without the kit."""
    out = []
    for app in sorted({m.group("app") for p in paths if (m := APP_FOLDER.match(p))}):
        try:
            md = git("show", f"HEAD:{app}/app.md")
        except subprocess.CalledProcessError:
            continue
        code = [f for f in git("-C", str(Path(git("rev-parse", "--show-toplevel").strip())), "ls-tree", "-r", "--name-only", "--full-name", "HEAD", f"{app}/").splitlines() if f.endswith((".js", ".html", ".mjs"))]
        if kit_unused(md, {f: git("show", f"HEAD:{f}") for f in code}):
            out.append(app)
    return out


HEIMAPP_GIT = re.compile(r"^github:[\w.-]+/[\w.-]+/(?:[^@\s]+/)?[^@\s/]+/apps/[^@\s/]+/?(?:@\S+)?$")


def heimapp_problems(path: str, text: str, glass_apps: list[str] | None) -> list[str]:
    """What is wrong with a folder's `heimapp.yaml` (open-glass story 8.2 AC9, decision 62 amended 2026-12-19): it names no
    app; an app not distributed through git has no `contact:`; heimai.yaml's `apps:` for the folder, its cache, does not
    start with that app (`glass_apps` the cache's list, None when the floor plan has no `glass:`)."""
    import yaml

    try:
        h = yaml.safe_load(text)
    except yaml.YAMLError:
        h = None
    if not isinstance(h, dict) or not isinstance(h.get("app"), str) or not h["app"].strip():
        return [f"heimapp-bad: {path} names no app (`app: <id>`)"]
    out = []
    source = h.get("source")
    if isinstance(source, str) and source.strip() and not HEIMAPP_GIT.match(source.strip()) and not h.get("contact"):
        out.append(f"heimapp-bad: {path} names an app not distributed through git without a contact e-mail (`contact:`)")
    if glass_apps is not None and (not glass_apps or glass_apps[0] != h["app"].strip()):
        out.append(f"heimapp-cache: {path} names `{h['app'].strip()}`, but heimai.yaml's `apps:` for its folder, the cache, says {glass_apps or 'nothing'}; write the cache in the same commit")
    return out


def heimapp_findings(paths: list[str]) -> list[str]:
    """The `heimapp.yaml` files this change adds or changes, each checked against its Heim's heimai.yaml `glass:`."""
    import yaml

    out = []
    for p in sorted(set(paths)):
        if not p.endswith("/heimapp.yaml") or "/.heimai/" not in f"/{p}":
            continue
        try:
            text = git("show", f"HEAD:{p}")
        except subprocess.CalledProcessError:
            continue
        home = p[: p.rindex(".heimai/") + len(".heimai/")]
        key = p[len(home):-len("/heimapp.yaml")]
        try:
            plan = yaml.safe_load(git("show", f"HEAD:{home}heimai.yaml")) or {}
        except (subprocess.CalledProcessError, yaml.YAMLError):
            plan = {}
        glass = plan.get("glass") if isinstance(plan, dict) else None
        cache = None if not isinstance(glass, dict) else list((glass.get(key) or {}).get("apps") or [])
        out += heimapp_problems(p, text, cache)
    return out


OBJECT_FILE = re.compile(r"^(?P<src>(?:.*/)?agents/[^/]+)/(?:(?P<kind>agents|workers|skills|tools|apps)/(?P<name>[^/]+)/|guardrails/(?P<guard>[^/]+)\.md$)")
MAIN_OF = {"agents": "persona.md", "workers": "worker.md", "skills": "SKILL.md", "tools": "tool.md", "apps": "app.md"}


def changed_objects(paths: list[str], synced=lambda folder: Path(folder, ".source").exists(),
                    exists=lambda path: Path(path).is_file()) -> dict[str, str]:
    """The objects the changed paths belong to, as {object folder or guardrail file: its main file}; a synced copy
    (its source folder has `.source`), a customization and a compiled file are left out."""
    out = {}
    for p in paths:
        m = OBJECT_FILE.match(p)
        if not m or "/customizations/" in p or "__pycache__" in p or synced(m.group("src")):
            continue
        if m.group("kind") == "apps" and m.group("name").startswith("_"):
            continue    # the apps' shared runtime (`_runtime`) is no app and has no app.md (open-glass story 8.4a)
        if m.group("guard"):
            out[p] = p
        else:
            obj = f"{m.group('src')}/{m.group('kind')}/{m.group('name')}"
            main_file = f"{obj}/{MAIN_OF[m.group('kind')]}"
            if not exists(main_file) and p.endswith(".md") and p.count("/") == obj.count("/") + 1:
                out[p] = p      # an older skill kept as a file in an area folder (skills/<area>/<name>.md) is its own object
            else:
                out[obj] = main_file
    return out


def version_bumped(diff: str) -> bool:
    """Whether a main file's diff adds a `version:` line in its front matter."""
    return bool(re.search(r"^\+version:", diff, re.M))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="origin/main", help="compare HEAD with the merge base of this ref")
    args = ap.parse_args()
    added = [l.split("\t", 1)[1] for l in git("diff", "--name-status", "--diff-filter=A", f"{args.base}...HEAD").splitlines()]
    bad = []
    for path in added:
        if not path.endswith(".md") or EXEMPT.search(path):
            continue
        text = git("show", f"HEAD:{path}")
        if not has_lang(text):
            bad.append(path)
    # Only the lines this change adds, so a history that records the old command is no finding.
    pane, path, per, unmade, wds = [], "", {}, [], []
    for line in git("diff", "-U0", f"{args.base}...HEAD", "--", "*.md", "*.py", "*.ts", "*.tsx", "*.mjs", "*.json", "*.yaml", "*.html").splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("+") and path:
            per.setdefault(path, []).append(line[1:])
            if "/rule-check/" not in path and open_in_pane(line[1:]) and path not in pane:
                pane.append(path)
            if path.endswith(".md") and not EXEMPT.search(path) and "/image-to-glass/" not in path and unmade_image(line[1:]) and path not in unmade:
                unmade.append(path)
            if wds_in_force(path, line[1:]) and path not in wds:
                wds.append(path)
    personal = {p: h[0] for p, ls in per.items() if (h := personal_lines(p, ls))}
    for p in bad:
        print(f"lang-missing: {p} was started in this change without `lang:` in its front matter")
    for p in pane:
        print(f"open-in-pane: {p} sends an `open` link to the built-in browser; sign-in opens in the person's own browser")
    for p in unmade:
        print(f"image-unmade: {p} adds an image no tool made; put it through image-to-glass (original to the drive, glass version to R2, an image block)")
    for p in wds:
        print(f"wds-in-force: {p} adds a line naming WDS; Heim's material in force does not (decision 61), the per-computer file is ~/.heimai/me.md")
    for p, h in personal.items():
        print(f"personal-detail: {p} adds {h!r} to a general capability; it belongs in a soul file, a customization or ~/.heimai/me.md")
    wt = worktree_pointers()
    for w in wt[:5]:
        print(f"pointer-in-worktree: {w} names a task worktree; run heim-sync from the person's own Heim's main checkout")
    if len(wt) > 5:
        print(f"pointer-in-worktree: … {len(wt) - 5} more")
    for what in session_rules_missing((Path(__file__).resolve().parents[2] / "templates/handover/session-lines.md").read_text(encoding="utf-8")):
        print(f"session-lines-missing: the session lines no longer say that {what}")
    lost = len(session_rules_missing((Path(__file__).resolve().parents[2] / "templates/handover/session-lines.md").read_text(encoding="utf-8")))
    screen = start_screen_missing() + glass_lost(added)
    for p in screen:
        print(f"start-screen-missing: {p} has no start screen step or no `icon:`" if not p.endswith("-active.md")
              else f"glass-lost: {p} continues a handover linked to a glass window but names no `glass:`")
    unm_new, unm_old = unmarked(args.base)
    for p in unm_new:
        print(f"output-unmarked: {p} was made in this change with no `new` or `changed` mark in a session's `## Marks` and no `decide.yaml` entry")
    for p in unm_old:
        print(f"warning output-unmarked (an old file, not counted): {p}")
    miss = skills_missing()
    for p in miss:
        print(f"skills-missing: {p} lacks the open-glass or folder-presentation skill")
    noapp = app_skill_missing()
    for p in noapp:
        print(f"skills-missing: {p} builds for the person but lacks the glass-app skill (issue #125)")
    nopkg = packages_missing()
    for p in nopkg:
        print(f"packages-missing: {p} names a program in `needs:` but has no `packages:` beside it, so the installer cannot install it (machine tool, Packages)")
    nowork = workers_for_all_missing()
    for w in nowork:
        print(f"worker-not-synced: worker {w} says `used_by: [all]` but heim-sync would not take it into every Heim")
    notgiven = imports_not_given()
    for g in notgiven:
        print(f"import-not-given: {g}, though its import's `used_by:` names it; run `source_import.py give <its import.yaml>`")
    miss = miss + nopkg + nowork + notgiven
    pptx, bare = decks(args.base)
    for p in pptx:
        print(f"deck-pptx: {p} is a PowerPoint; a presentation is an HTML deck with its script beside it (folder-presentation), a PowerPoint only when the person asks for the file")
    for p in bare:
        print(f"deck-unscripted: {p} is a deck with no script beside it (`presentation-script.md` or `<deck>-script.md`); write the script, then build the deck from it")
    top = Path(git("rev-parse", "--show-toplevel").strip())
    try:
        log = git("show", "HEAD:.heimai/made.log")
    except subprocess.CalledProcessError:
        log = ""
    ledger = made(log)
    hand = by_hand(added, ledger)
    for h in hand:
        print(f"by-hand: {h} is a structure no script made (no line in .heimai/made.log); make it with its script (the catalog: script-catalog.md), or say in the handover which script is missing")
    place = unplaced(added)
    for u in place:
        print(f"unplaced: {u} lies in no folder the floor plan's `structure:` names; put it where a line says, or propose a place and add the line on the person's yes")
    unplanned = [p for p in added if p.endswith(".md") and not EXEMPT.search(p) and meeting_unplanned(git("show", f"HEAD:{p}"))]
    for u in unplanned:
        print(f"meeting-unplanned: {u} is a meeting report without `## The plan updated`; update the plan from what was said and list each change there (record-anything, after a meeting, step 5b)")
    unlinked = [p for p in added if response_unlinked(p, git("show", f"HEAD:{p}") if POST_RECORD.search(p) else "")]
    for u in unlinked:
        print(f"response-unlinked: {u} is a response post without `reply_to:` or `channel:`; a response names the post it answers and our channel that answered (where-things-lie, A response)")
    in_tree = lambda p: bool(git("ls-tree", "--name-only", "HEAD", "--", p).strip())
    badpost = [f"{p}: {why}" for p in added for why in [post_misplaced(p) or post_csv_bad(p, git("show", f"HEAD:{p}") if p.endswith(".csv") else "", in_tree)] if why]
    for b in badpost:
        print(f"post-format: {b} (where-things-lie, The format)")
    wordy = [f"{p}: {t}" for p in added if p.endswith(".md") for t in tour_wordy(p, git("show", f"HEAD:{p}"))]
    modified = [l.split("\t", 1)[1] for l in git("diff", "--name-status", "--diff-filter=M", f"{args.base}...HEAD").splitlines()]
    new_main = set(added)
    unbumped = [obj for obj, main_file in changed_objects(modified).items()
                if main_file not in new_main and not version_bumped(git("diff", "-U0", f"{args.base}...HEAD", "--", main_file))]
    for u in unbumped:
        print(f"version-unbumped: {u} changed without a new version: in its front matter; bump it, patch for a fix, minor for something new, major for a change that breaks (front-matter.md, Versions)")
    unoffered = [p for p in added if offer_unasked(p, git("show", f"HEAD:{p}") if OWN_CAPABILITY.search(p) else "")]
    for u in unoffered:
        print(f"offer-unasked: {u} is a new capability in the Heim's own source without `offer:`; ask the person once whether to offer it to HeimAI and write the answer (manage-capabilities, contribute.md)")
    misplaced = [p for p in added if worker_misplaced(p)]
    for u in misplaced:
        print(f"worker-misplaced: {u} is a worker added in a synced copy, which the next sync replaces; make it in the Heim's own source (`worker.py new` does from a synced copy)")
    nokit = kit_unused_apps(added + modified)
    heimapp = heimapp_findings(added + modified)
    for h in heimapp:
        print(h)
    for k in nokit:
        print(f"kit-unused: {k} runs on the apps' runtime but never imports the kit, `_runtime/heim-parts.js`; draw it with the kit's parts (decision 64, design-system story 1.8)")
    for w in wordy:
        print(f"tour-wordy: {w} says more than one sentence and one comment line; the rest belongs in the demo file (open-glass tool, A tour)")
    old_face, todo_face = stale_face()
    for o in old_face:
        print(f"overview-stale: {o}")
    for o in todo_face:
        print(f"todo-closed: {o} names a point its thread has closed")
    off_new, off_old = off_template(args.base, top)
    for o in off_new:
        print(f"off-template: {o}; a folder made from a template keeps its shape (`brief.py check` says what to move)")
    for o in off_old:
        print(f"warning off-template (an old folder, not counted): {o}")
    print(f"rule-check: {len(place) + len(old_face) + len(todo_face) + len(hand) + len(bad) + len(pane) + len(unmade) + len(personal) + len(screen) + len(wt) + len(off_new) + len(unm_new) + len(miss) + len(noapp) + len(pptx) + len(bare) + len(unplanned) + len(wds) + len(unlinked) + len(badpost) + len(wordy) + len(unoffered) + len(unbumped) + len(misplaced) + len(nokit) + len(heimapp) + lost} finding(s) in {len(added)} added file(s) and the lines the change adds")
    return 1 if place or old_face or todo_face or hand or bad or pane or unmade or personal or screen or wt or off_new or unm_new or miss or noapp or pptx or bare or unplanned or wds or unlinked or badpost or wordy or unoffered or unbumped or misplaced or nokit or heimapp or lost else 0


if __name__ == "__main__":
    sys.exit(main())
