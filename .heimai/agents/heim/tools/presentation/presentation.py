#!/usr/bin/env python3
"""Build a folder's deck from its script: the script is the text a person edits, the deck is always rebuilt from it.

    build <folder> [--script FILE] [--deck FILE] [--kind KIND] [--kicker TEXT] [--tokens PATH] [--heim DIR]

The script is `presentation-script.md` (or `overview-script.md`, a brief's): `## Slide N: Title`, then
**Text:**, **Moves:** and **Document:**. The deck is the one the folder's view.yaml names; a new one is made from
the deck shell (`deck.html` beside this tool, or the brief's `templates/brief/overview.html`), an
existing one keeps everything but its slides. Same slides in the same order as the script. See tool.md.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor  # noqa: E402
import parts  # noqa: E402

SCRIPTS = ("presentation-script.md", "overview-script.md")
SLIDES_END = "<!-- slides end -->"
SLIDE_HEAD = re.compile(r"^##\s+(?:Slide|Bild)\s+(\d+)\s*:?\s*(.*?)\s*$")
FIELD = re.compile(r"^\*\*(Text|Moves|Document|Figures|Parts|Wireframe|Rörelser|Rörelse|Dokument|Siffror|Delar|Skiss):\*\*\s*(.*)$")
FIELD_KEY = {"text": "text", "moves": "moves", "rörelser": "moves", "rörelse": "moves", "document": "document", "dokument": "document",
             "figures": "figures", "siffror": "figures", "parts": "parts", "delar": "parts", "wireframe": "wireframe", "skiss": "wireframe"}
FIELDS = ("text", "moves", "document", "figures", "parts", "wireframe")
FIRST_SLIDE = re.compile(r'<section[^>]*class="[^"]*slide')
TITLE_TAG = re.compile(r"<title>.*?</title>", re.DOTALL)
TOKENS_LINK = re.compile(r'^[ \t]*<link rel="stylesheet" href="\{\{tokens\}\}">\n', re.MULTILINE)
KIND_LINE = re.compile(r"^\S.*?·\s*\*([^*]+)\*")
KINDS = {"folder": "Where a folder stands", "decision": "A decision to take", "research": "Research findings",
         "demo": "A demo of something built", "comparison": "A comparison", "figures": "Figures from a dataset",
         "tour": "A tour", "pitch": "A pitch", "overview": "The Heim's overview"}
# The kicker in the deck's language (test 1's third run: "The Heim's overview" stood in a Swedish deck).
KINDS_BY_LANG = {"sv": {"folder": "Var en mapp står", "decision": "Ett beslut att ta", "research": "Det vi har hittat",
                        "demo": "En demo av det som är byggt", "comparison": "En jämförelse", "figures": "Siffror ur ett underlag",
                        "tour": "En rundtur", "pitch": "En pitch", "overview": "Heimets översikt"}}


def kind_label(label: str, lang: str) -> str:
    """A kind's English kicker in the deck's language, when this tool knows the language; any other text as it is."""
    own = KINDS_BY_LANG.get((lang or "").split("-")[0].lower())
    if not own:
        return label
    return next((own[k] for k, v in KINDS.items() if v == label and k in own), label)


def parse_script(text: str) -> dict:
    """{'title', 'lang', 'kind', 'slides': [{'n', 'title', 'text', 'moves', 'document'}]}"""
    lines = text.splitlines()
    out = {"title": "", "lang": "", "kind": "", "slides": []}
    i = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                for ln in lines[1:j]:
                    if ln.startswith("lang:"):
                        out["lang"] = ln.split(":", 1)[1].strip()
                i = j + 1
                break
    cur = None
    field = None
    for ln in lines[i:]:
        m = SLIDE_HEAD.match(ln)
        if m:
            cur = {"n": int(m.group(1)), "title": m.group(2), **{k: [] for k in FIELDS}}
            out["slides"].append(cur)
            field = None
            continue
        if cur is None:
            if ln.startswith("# ") and not out["title"]:
                out["title"] = re.sub(r"^(Script|Manus)(\s+(for|för))?:?\s*", "", ln[2:].strip())
            else:
                k = KIND_LINE.match(ln)
                if k and not out["kind"]:
                    out["kind"] = k.group(1).strip()
            continue
        f = FIELD.match(ln)
        if f:
            field = FIELD_KEY[f.group(1).lower()]
            cur[field].append(f.group(2))
        elif field and ln.strip():
            cur[field].append(ln)
        elif ln.strip() == "":
            field = None
    for s in out["slides"]:
        for k in FIELDS:
            s[k] = [x.strip() for x in s[k] if x.strip()]
    return out


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


def segments(lines: list[str]) -> list[str]:
    out = []
    for ln in lines:
        ln = re.sub(r"^[-*]\s+", "", ln)
        out.extend(p.strip() for p in ln.split(" · ") if p.strip())
    return out


def doc_name(slide: dict) -> str:
    v = " ".join(slide["document"]).strip().strip("`")
    if not v or v.startswith("[needed") or v.lower() == "nothing":
        return ""
    return re.sub(r"\]\(.*$", "", v).lstrip("[")


def render_slide(s: dict, first: bool, deck_title: str, kicker: str, folder: Path = Path(".")) -> str:
    doc = doc_name(s)
    attr = f' data-title="{html.escape(deck_title, quote=True)}"' if first else f' data-title="{html.escape(s["title"], quote=True)}"'
    if doc:
        attr += f' data-doc="{html.escape(doc, quote=True)}"'
    out = [f'<section class="slide"{attr}>']
    segs = segments(s["text"])
    if first:
        out.append(f'  <p class="kicker">{inline(kicker)}</p>')
        out.append(f"  <h1>{inline(s['title'] or deck_title)}</h1>")
        if segs:
            out.append(f'  <p class="lead">{inline(" ".join(segs))}</p>')
    else:
        out.append(f"  <h2>{inline(s['title'])}</h2>")
        if segs:
            out.append('  <ul class="points">' + "".join(f"<li>{inline(x)}</li>" for x in segs) + "</ul>")
    for extra in parts.extras(s, folder):
        out.append("  " + extra)
    moves = " ".join(s["moves"]).replace("--", "- -")
    if moves and moves.lower().rstrip(".") not in ("nothing", "inget", "ingenting"):
        out.append(f"  <!-- moves: {moves} -->")
    out.append("</section>")
    return "\n".join(out) + "\n"


def find_script(folder: Path, given: str | None) -> Path | None:
    if given:
        return Path(given)
    for n in SCRIPTS:
        if (folder / n).is_file():
            return folder / n
    return None


def is_brief(script: Path, kind: str) -> bool:
    """A brief's `overview-script.md` names no kind on its second line; a made presentation's does."""
    known = set(KINDS.values()) | {v for own in KINDS_BY_LANG.values() for v in own.values()}
    return script.name == "overview-script.md" and kind not in known


def deck_for(folder: Path, script: Path, given: str | None) -> Path:
    if given:
        return Path(given)
    view = folder / "view.yaml"
    if view.is_file():
        try:
            name = floor.read_yaml(view).get("presentation")
            if name:
                return folder / str(name)
        except floor.FloorError:
            pass
    return folder / ("overview.html" if script.name == "overview-script.md" else "presentation.html")


def tokens_path(folder: Path, given: str | None, f) -> str | None:
    if given:
        return given
    if f:
        brand = floor.brand_target(f)
        for rel in ("design-system/tokens.css", "tokens.css"):
            p = brand / rel
            if p.is_file():
                return Path(os.path.relpath(p, folder.resolve())).as_posix()
    return None


def build(folder: Path, script_arg=None, deck_arg=None, kind=None, kicker=None, tokens=None, heim=None) -> tuple[int, list[str]]:
    """Build the deck; returns (slides, lines to print)."""
    log: list[str] = []
    script = find_script(folder, script_arg)
    if not script or not script.is_file():
        raise ValueError(f"no script in {folder}: expected {' or '.join(SCRIPTS)}")
    data = parse_script(script.read_text(encoding="utf-8"))
    if not data["slides"]:
        raise ValueError(f"{script.name} has no '## Slide N: …' sections")
    brief = is_brief(script, data["kind"])
    deck = deck_for(folder, script, deck_arg)
    try:
        f = floor.load(start=folder.resolve(), heim=heim)
    except floor.FloorError:
        f = None
    title = data["title"] or (f.name if f else folder.resolve().name)
    lang = data["lang"] or (str(f.config.get("language")) if f and f.config.get("language") else "en")
    shown = kicker or kind_label((KINDS[kind] if kind in KINDS else None) or data["kind"] or ("Brief" if brief else ""), lang)
    slides = "\n".join(render_slide(s, i == 0, title, shown, folder) for i, s in enumerate(data["slides"]))
    if deck.is_file():
        text = TITLE_TAG.sub(lambda m: f"<title>{html.escape(title, quote=True)}</title>", deck.read_text(encoding="utf-8"), count=1)
        verb = "rebuilt"
    else:
        tpl = floor.templates_dir(__file__) / "brief/overview.html" if brief else Path(__file__).resolve().parent / "deck.html"
        text = tpl.read_text(encoding="utf-8")
        tok = tokens_path(folder, tokens, f)
        if tok:
            text = text.replace("{{tokens}}", tok)
            log.append(f"  tokens   {tok}")
        else:
            text = TOKENS_LINK.sub("", text).replace("{{tokens}}", "tokens.css")
            log.append("  tokens   none found: the deck uses the neutral fallbacks")
        lang = data["lang"] or (str(f.config.get("language")) if f and f.config.get("language") else "en")
        for k, v in {"lang": lang, "title": title, "project": title, "kind": shown, "slides": ""}.items():
            text = text.replace("{{" + k + "}}", html.escape(v, quote=True) if k in ("title", "project") else v)
        verb = "wrote"
    body = text.find('<div id="stage">')
    start = FIRST_SLIDE.search(text, max(body, 0))
    if not start:
        raise ValueError(f"{deck.name} has no slides to replace")
    if SLIDES_END in text:
        end = text.index(SLIDES_END)
    else:
        end = text.rindex("</section>") + len("</section>")
    new = text[:start.start()] + slides + "\n" + text[end:] if SLIDES_END in text else text[:start.start()] + slides + text[end:]
    if 'class="wire"' in slides and ".wire {" not in new:
        new = new.replace("</style>", parts.WIRE_CSS + "</style>", 1)
    if deck.is_file() and new == deck.read_text(encoding="utf-8"):
        verb = "unchanged"
    else:
        deck.parent.mkdir(parents=True, exist_ok=True)
        with deck.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)
    needed = new.count("[needed")
    log.insert(0, f"  {verb:<8} {deck.name}: {len(data['slides'])} slides from {script.name}"
               + (f", {needed} [needed] still standing" if needed else ""))
    return len(data["slides"]), log


def overview_script(vibe: str) -> tuple[str, int]:
    """(the overview's script, its slide count) from a vibe.md: slide 1 is the Heim's name with how it feels, then one
    slide per other section that has lines, titled and worded as the vibe has them, so the script is in the vibe's language."""
    lang, body = "", vibe
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", vibe, re.S)
    if m:
        lang = next((ln.split(":", 1)[1].strip() for ln in m.group(1).splitlines() if ln.startswith("lang:")), "")
        body = vibe[m.end():]
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    name = (re.search(r"^#\s+\S+?:\s*(.+?)\s*$", body, re.M) or re.search(r"^#\s+(.+?)\s*$", body, re.M))
    name = name.group(1) if name else "Overview"
    updated = re.search(r"(\d{4}-\d{2}-\d{2})", body)
    sections, cur = [], None
    for ln in body.splitlines():
        h = re.match(r"^##\s+(.+?)\s*$", ln)
        if h:
            cur = (h.group(1), [])
            sections.append(cur)
        elif cur and ln.strip() and not ln.startswith("#"):
            line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", ln.strip())
            line = re.sub(r"^[-*]\s+", "", line)
            if not re.search(r"<[^>]+>", line):
                cur[1].append(line)
    out = ([f"---\nlang: {lang}\n---"] if lang else []) + [f"# Script: {name}", f"{updated.group(1) if updated else ''} · *{KINDS['overview']}*".strip(), ""]
    n = 0
    for i, (title, lines) in enumerate(s for s in sections if s[1]):
        n += 1
        out += [f"## Slide {n}: {name if i == 0 else title}", "**Text:** " + "\n".join(lines), "**Moves:** nothing", ""]
    return "\n".join(out), n


def cmd_overview(a) -> int:
    folder = Path(a.folder)
    vibe = Path(a.vibe) if a.vibe else folder / "vibe.md"
    if not vibe.is_file():
        print(f"Error: no vibe.md at {vibe}; the wrap writes it first", file=sys.stderr)
        return 2
    text, n = overview_script(vibe.read_text(encoding="utf-8"))
    if not n:
        print(f"Error: {vibe} has no section with lines to make a slide from", file=sys.stderr)
        return 2
    target = folder / "overview-script.md"
    print(text)
    if not a.yes:
        print(f"Not written: {n} slides for {target}. Show it to the person, then run again with --yes.")
        return 0
    same = target.is_file() and target.read_text(encoding="utf-8") == text
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"{'unchanged' if same else 'wrote'}  {target} ({n} slides); build the deck with: presentation.py build {folder}")
    return 0


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description="Build a folder's deck from its script (see tool.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("overview", help="write a Heim's overview-script.md from its vibe.md (shows it; writes with --yes)")
    o.add_argument("folder", help="the folder with vibe.md and the overview's script, e.g. .heimai/05-progress")
    o.add_argument("--vibe", help="the vibe file, else vibe.md in the folder")
    o.add_argument("--yes", action="store_true", help="write the script after showing it")
    b = sub.add_parser("build", help="make the deck from the script, slide for slide")
    b.add_argument("folder")
    b.add_argument("--script")
    b.add_argument("--deck")
    b.add_argument("--kind", choices=list(KINDS), help="the kind, for the first slide's kicker when the script's second line does not say")
    b.add_argument("--kicker")
    b.add_argument("--tokens", help="the path from the folder to the design system's tokens.css")
    b.add_argument("--heim")
    a = ap.parse_args()
    if a.cmd == "overview":
        return cmd_overview(a)
    try:
        n, log = build(Path(a.folder), a.script, a.deck, a.kind, a.kicker, a.tokens, a.heim)
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    print(f"Folder: {Path(a.folder).resolve()}")
    print("\n".join(log))
    return 0


if __name__ == "__main__":
    sys.exit(main())
