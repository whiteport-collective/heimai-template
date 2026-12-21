#!/usr/bin/env python3
"""Start a brief from the suite templates, and check what is still open in one.

    new   <brief-folder> [--docs 01,10,11,20,21,22] [--project NAME] [--contact NAME] [--lang sv|en]
          [--brand-folder PATH] [--brand] [--extra "Title" --level why|what|how] [--heim DIR]
    new   <pitch-folder> --quick [--project NAME] [--contact NAME] [--lang sv|en] [--heim DIR]   (pitch.md and term-sheet.md only)
    input <brief-folder> --title "The call" [--file FILE | stdin] [--date D] [--participants "A (role), B"] [--original WHERE] [--lang L]
    decide <brief-folder> --doc brief.md --quote "the passage" [--note "..."]
    deck  <brief-folder> [--lang L]
    check <brief-folder>

The suite's codes follow decision 26: why 00-09, what 10-19, how 20-29. A code is the document's `order:` in the Heim's
`glass:`, never part of its name (`brief.md`, not `01-brief.md`; open-glass story 8.8 AC6): `new` writes the new names
and, in a Heim with `glass:`, their order there; every command also reads the old numbered names of a Heim not yet
moved (`shape.find_doc`). `new` writes the script first (overview-script.md: a slide per topic of the brief, then a section per other document) and view.yaml, builds overview.html from it with ../presentation/presentation.py, and writes inputs/sources.md. Language and brand path come from the floor plan. Folders are found through the Heim's floor plan
(../heim-floor/floor.py); templates in <tool dir>/../../templates/brief/. Never
overwrites a document; an existing presentation only gets slides added. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "decide"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "presentation"))
import decide  # noqa: E402
import floor  # noqa: E402
import presentation  # noqa: E402
import shape  # noqa: E402

SUITE = shape.SUITE          # code -> name: brief.md, solution.md, design-system.md, marketing.md, keyword-analysis.md, term-sheet.md
BRIEF = shape.BRIEF          # brief.md; 01-brief.md in a Heim not yet moved
PRESENTATION = "overview.html"
SCRIPT = "overview-script.md"
VIEW = "view.yaml"
SOURCES = "inputs/sources.md"
SCRIPT_SECTION = ("\n## Slide {n}: {title}\n**Document:** {name}\n**Text:** [needed: what the slide says, from {name}]\n"
                  '**Moves:** [needed: what moves on the slide, or "nothing"]\n')
TOPIC_SECTION = ("\n## Slide {n}: {title}\n**Document:** {name}\n**Text:** [needed: what the slide says about {title}, from {name}]\n"
                 '**Moves:** [needed: what moves on the slide, or "nothing"]\n')
SCRIPT_DOC = re.compile(r"^\*\*(?:Document|Dokument):\*\*\s*`?([^`\s]+?)`?\s*$", re.MULTILINE)
SCRIPT_SLIDE = re.compile(r"^## Slide \d+", re.MULTILINE)
SCRIPT_TEXT = re.compile(r"^(\*\*Text:\*\*)[ \t]*(.*)$", re.MULTILINE)
SCRIPT_MOVES = re.compile(r"^(\*\*(?:Moves|Rörelser|Rörelse):\*\*)[ \t]*(.*)$", re.MULTILINE)
BOLD_LINE = re.compile(r"^\s*\*\*(.+?)\*\*\s*$")
# a slide of brief.md (01-brief.md in a Heim not yet moved) as presentation.py renders it: the topic's name as <h2>,
# its point as the list
BRIEF_SLIDE = re.compile(r'(<section class="slide" data-title="[^"]*" data-doc="(?:\d\d-)?brief\.md">\n)'
                         r'  <h2>(.*?)</h2>\n  <ul class="points">(.*?)</ul>\n')
DECIDE = ".heimai/decide.yaml"
DECK_SLIDE = re.compile(r'<section[^>]*class="[^"]*slide', re.IGNORECASE)
BRAND_FILES = {"brand-tone-of-voice.md": "tone-of-voice.md",
               "brand-visual-identity.md": "design-system/visual-identity.md"}
LEVELS = {"why": (0, 9), "what": (10, 19), "how": (20, 29)}
RESERVED = {"why": [0, 1], "what": [10, 11], "how": [20, 21, 22]}   # the intake and the suite's codes

NEEDED = re.compile(r"\[needed(?::[^\]]*)?\]")
LEGEND = re.compile(r"\[needed:\s*(…|\.\.\.)\s*\]")
NEEDED_LINE =re.compile(r"^\s*`?\[needed(?::[^\]]*)?\]`?\s*$")
PLACEHOLDER = re.compile(r"\{\{[^{}]+\}\}")
DRAFT = re.compile(r"\*\(draft[):]", re.IGNORECASE)
HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
WORD = re.compile(r"[^\W_]+")
BRAND_REF = re.compile(r"`([^`\s]*brand[^`\s]*)`|\]\(([^)\s]*brand[^)\s]*)\)", re.IGNORECASE)


def existing_ancestor(p: Path) -> Path:
    p = p.resolve()
    while not p.exists():
        p = p.parent
    return p


def load_floor(folder: Path, heim: str | None):
    try:
        return floor.load(start=existing_ancestor(folder), heim=heim)
    except floor.FloorError as e:
        print(f"Note: {e}; going on without the Heim's floor plan.")
        return None


def slugify(title: str) -> str:
    t = unicodedata.normalize("NFKD", title.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def write_new(path: Path, text: str, written: list, skipped: list) -> None:
    if path.exists():
        skipped.append(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    written.append(path)


def brief_docs(folder: Path, orders: dict[str, int] | None = None) -> list[str]:
    """The brief's documents in the folder, in their order (`glass:`'s, else the suite code or old number); the intake
    is not one."""
    return shape.suite_docs(folder, orders)


def brief_name(folder: Path) -> str:
    """The brief's file name in the folder: brief.md, or 01-brief.md in a Heim not yet moved."""
    return shape.doc_path(folder, BRIEF).name


def doc_title(folder: Path, name: str) -> str:
    """A document's title for its slide: its first heading, else its file name without the number."""
    try:
        for line in (folder / name).read_text(encoding="utf-8").splitlines():
            m = HEADING.match(line)
            if m:
                return m.group(2).replace("<", "&lt;")
    except OSError:
        pass
    return shape.unnumbered(name)[:-3].replace("-", " ").capitalize()


def topic_points(folder: Path, name: str) -> list[tuple[str, str]]:
    """(heading, its bold opening line or "") per `##` heading of a document, outside its front matter and code
    fences: the brief's topics, each with the point the section opens with. A section with no bold line gets its
    `###` headings joined (the personas under Target Users), or, under Open Questions, how many there are."""
    try:
        lines = (folder / name).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out, fence, front, looking = [], False, bool(lines) and lines[0].strip() == "---", False
    for i, ln in enumerate(lines):
        if front:
            front = i == 0 or ln.strip() != "---"
            continue
        if ln.strip().startswith(("```", "~~~")):
            fence = not fence
            looking = False
        m = None if fence else re.match(r"^(#{2,3})\s+(.*\S)\s*$", ln)
        if m and m.group(1) == "##":
            out.append({"head": m.group(2).replace("<", "&lt;"), "point": "", "subs": [], "items": 0})
            looking = True
            continue
        if not out or fence:
            continue
        if m:
            out[-1]["subs"].append(m.group(2))
        elif re.match(r"^\s*(?:[-*]|\d+[.)])\s+\S", ln) and not NEEDED.search(ln):
            out[-1]["items"] += 1
        if looking and ln.strip():
            b = BOLD_LINE.match(ln)
            if b:
                out[-1]["point"] = b.group(1).strip()
            looking = False
    open_heads = open_headings()
    res = []
    for s in out:
        point = s["point"]
        if not point and s["subs"]:
            point = ", ".join(s["subs"])
        elif not point and s["items"] and s["head"].lower() in open_heads:
            point = f"{s['items']} {s['head'].lower()}"
        res.append((s["head"], point))
    return res


def topics(folder: Path, name: str) -> list[str]:
    """The `##` headings of a document, outside its front matter and code fences: the brief's topics."""
    return [h for h, _ in topic_points(folder, name)]


def fill_slide(body: str, point: str, tr) -> str:
    """A topic slide's script body with its Text taken from the section's bold opening line, and its Moves set to
    "nothing" in the brief's language, where they are still open. A Text someone wrote is kept."""
    if not point:
        return body
    m = SCRIPT_TEXT.search(body)
    if m is None:
        body = body.rstrip("\n") + f"\n**Text:** {point}\n"
    elif not m.group(2).strip() or m.group(2).lstrip("`").startswith("[needed"):
        body = body[:m.start()] + f"{m.group(1)} {point}" + body[m.end():]
    m = SCRIPT_MOVES.search(body)
    if m and (not m.group(2).strip() or m.group(2).lstrip("`").startswith("[needed")):
        body = body[:m.start()] + f"{m.group(1)} {tr.word('nothing')}" + body[m.end():]
    return body


def text_drift(folder: Path) -> list[tuple[str, str, str]]:
    """(topic, the slide's Text, the section's bold opening line) for each slide of brief.md whose Text is written
    and says something else than the opening line it was made from: the deck then says what the brief no longer says."""
    try:
        text = (folder / SCRIPT).read_text(encoding="utf-8")
    except OSError:
        return []
    now = {h: p for h, p in topic_points(folder, brief_name(folder)) if p}
    norm = lambda x: re.sub(r"\s+", " ", x.strip().strip("`")).strip()
    out = []
    for sl in re.split(r"(?m)^(?=## Slide \d+)", text)[1:]:
        d, t, m = SCRIPT_DOC.search(sl), re.match(r"## Slide \d+:\s*(.*)", sl), SCRIPT_TEXT.search(sl)
        title = t.group(1).strip() if t else ""
        if not (d and shape.is_doc(d.group(1), BRIEF) and m and title in now):
            continue
        written = m.group(2).strip()
        if written and not written.lstrip("`").startswith("[needed") and norm(written) != norm(now[title]):
            out.append((title, written, now[title]))
    return out


def topic_section(n: int, title: str, name: str, point: str, tr) -> str:
    """The script section for a topic of brief.md, in the brief's language, filled from its bold line."""
    return fill_slide(tr(TOPIC_SECTION.format(n=n, title=title, name=name)), point, tr)


def script_sections(folder: Path, names: list[str], first: int, tr) -> str:
    """A slide per topic of brief.md, then a slide per other document, numbered from `first`, in the brief's language."""
    out, n = [], first
    for name in names:
        heads = topic_points(folder, name) if shape.is_doc(name, BRIEF) else []
        if heads:
            for t, point in heads:
                out.append(topic_section(n, t, name, point, tr))
                n += 1
        else:
            out.append(tr(SCRIPT_SECTION.format(n=n, title=doc_title(folder, name), name=name)))
            n += 1
    return "".join(out)


def brief_layout(folder: Path) -> int:
    """In the deck, each slide of brief.md gets its topic's name as the kicker and its point as the heading.
    presentation.py renders a slide as heading and list; this turns that into kicker and heading. Returns the
    number of slides changed; a slide whose point is still open keeps the topic's name as its heading."""
    deck = folder / PRESENTATION
    if not deck.is_file():
        return 0
    text = deck.read_text(encoding="utf-8")
    count = 0

    def lay(m: re.Match) -> str:
        nonlocal count
        points = re.findall(r"<li>(.*?)</li>", m.group(3))
        if not points or points[0].startswith("[needed"):
            return m.group(0)
        count += 1
        out = f'{m.group(1)}  <p class="kicker">{m.group(2)}</p>\n  <h2>{points[0]}</h2>\n'
        if points[1:]:
            out += '  <ul class="points">' + "".join(f"<li>{p}</li>" for p in points[1:]) + "</ul>\n"
        return out

    new = BRIEF_SLIDE.sub(lay, text)
    if new != text:
        with deck.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)
    return count


def build_deck(folder: Path, tr) -> list[str]:
    """The deck built from the script by presentation.py, then laid out as a brief's (kicker and heading per topic)."""
    _, log = presentation.build(folder, kicker=tr("Brief"))
    laid = brief_layout(folder)
    out = [x.strip() for x in log]
    if laid:
        out.append(f"{laid} slides of {brief_name(folder)}: the topic as the kicker, its point as the heading")
    return out


def with_lang(text: str, lang: str) -> str:
    """The text with `lang:` front matter, added to the front matter it has or as a new one."""
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1 and not re.search(r"(?m)^lang:", text[4:end]):
            return f"---\nlang: {lang}\n" + text[4:]
        return text
    return front_matter(lang, None) + text


def front_matter(lang: str, contact: str | None) -> str:
    """The front matter every brief document starts with: its language (session lines) and the client's person."""
    lines = ["---", f"lang: {lang}"]
    if contact:
        lines.append(f"contact: {json.dumps(contact, ensure_ascii=False)}")
    return "\n".join(lines) + "\n---\n\n"


def translator(tpl: Path, lang: str):
    """A function that puts a template's headings and script labels into `lang` from `templates/brief/lang/<lang>.txt`
    (`English => Translated`, one per line; a key is a heading's text, a `**Label:**`'s label or a whole line).
    Returns (function, whether a table was found); English needs no table."""
    table: dict[str, str] = {}
    path = tpl / "lang" / f"{lang}.txt"
    if path.is_file():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if "=>" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=>", 1)
                table[k.strip()] = v.strip()

    def tr(text: str) -> str:
        if not table:
            return text
        out = []
        for ln in text.split("\n"):
            if ln.strip() in table:
                ln = ln.replace(ln.strip(), table[ln.strip()])
            else:
                m = re.match(r"^(#{1,6}\s+)(.*?)(\s*)$", ln)
                if m and m.group(2) in table:
                    ln = m.group(1) + table[m.group(2)] + m.group(3)
                else:
                    m = re.match(r"^## Slide (\d+): (.*)$", ln)
                    if m and m.group(2) in table:
                        ln = f"## Slide {m.group(1)}: {table[m.group(2)]}"
                    m = re.match(r"^\*\*(\w+):\*\*(.*)$", ln)
                    if m and m.group(1) in table:
                        ln = f"**{table[m.group(1)]}:**{m.group(2)}"
            out.append(ln)
        return "\n".join(out)
    tr.word = lambda key: table.get(key, key)   # a fixed label the tool writes inside a line
    return tr, bool(table)


def open_headings() -> set[str]:
    """The Open Questions heading in every language the templates have a table for, lower case."""
    out = {"open questions"}
    for path in (floor.templates_dir(__file__) / "brief" / "lang").glob("*.txt"):
        for ln in path.read_text(encoding="utf-8").splitlines():
            if "=>" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=>", 1)
                if k.strip().lower() == "open questions":
                    out.add(v.strip().lower())
    return out


def write_presentation(folder: Path, tpl: Path, values: dict, new_docs: list[Path], tr,
                       written: list, skipped: list, extended: list, built: list, orders: dict | None = None) -> None:
    """The script first, then the deck made from it. A new brief gets a script with a section per document in the
    folder; an existing script gets a section for each document written now that none names yet. The deck is
    always built from the script (presentation.py build), never written by hand."""
    path, script = folder / PRESENTATION, folder / SCRIPT
    if not script.exists() and path.exists():
        skipped.append(path)
        built.append(f"{PRESENTATION} has no {SCRIPT}: write the script from its slides, then run presentation.py build")
        return
    if not script.exists():
        names = brief_docs(folder, orders)
        # translated before it is filled, so a line holding a placeholder is found in the language table
        write_new(script, front_matter(values["lang"], None) + fill(tr((tpl / SCRIPT).read_text(encoding="utf-8")),
                  {**values, "sections": script_sections(folder, names, 2, tr)}), written, skipped)
        write_new(folder / VIEW, (tpl / VIEW).read_text(encoding="utf-8"), written, skipped)
    else:
        stext = script.read_text(encoding="utf-8")
        named = {m.group(1) for m in SCRIPT_DOC.finditer(stext)}
        missing = [p.name for p in new_docs if p.name not in named and not shape.is_doc(p.name, shape.INTAKE)]
        if missing:
            n = len(SCRIPT_SLIDE.findall(stext)) + 1
            with script.open("w", encoding="utf-8", newline="\n") as f:
                f.write(with_lang(stext.rstrip(), values["lang"]) + "\n" + script_sections(folder, missing, n, tr))
            extended.append((script, missing))
        elif path.exists():
            skipped.append(path)
            return
    try:
        built.extend(build_deck(folder, tr))
    except ValueError as e:
        built.append(f"the deck was not built: {e}")


def sources_page(tpl: Path, lang: str, tr, values: dict) -> str:
    """inputs/sources.md in the brief's language, with its `lang:` front matter."""
    return front_matter(lang, None) + tr(fill((tpl / SOURCES).read_text(encoding="utf-8"), values))


def project_name(folder: Path, f) -> str:
    """The feature: of the project the brief folder is in, else the Heim's name, else the folder above."""
    for d in [folder.parent, folder.parent.parent]:
        card = d / "feature.yaml"
        if card.is_file():
            try:
                name = floor.read_card(card)[0].get("feature")
                if name:
                    return str(name)
            except floor.FloorError:
                pass
    return f.name if f else folder.parent.name


def next_number(folder: Path, level: str, planned: list[str], orders: dict[str, int] | None = None) -> int:
    """The next free place at a level for an --extra document: above the suite's codes, the old numbers in the folder
    and the orders `glass:` gives its documents. It is the document's order, never part of its name."""
    lo, hi = LEVELS[level]
    used = set(RESERVED[level])
    names = [p.name for p in folder.glob("*")] if folder.is_dir() else []
    places = [shape.code_of(n) for n in names + planned] + list((orders or {}).values())
    used |= {int(o) for o in places if o is not None and lo <= o <= hi}
    n = max(used) + 1
    if n > hi:
        raise ValueError(f"no free place left at the {level} level ({lo:02d}-{hi:02d})")
    return n


def write_doc(folder: Path, name: str, text: str, written: list, skipped: list) -> None:
    """A suite document under its new name, unless the folder has it already, under either name (never overwritten)."""
    have = shape.find_doc(folder, name)
    if have:
        skipped.append(have)
        return
    write_new(folder / name, text, written, skipped)


def write_orders(orders: dict[Path, int], heim) -> list[str]:
    """`order:` in the Heim's `glass:` for each document written, when the Heim has `glass:` (story 8.8 AC6)."""
    try:
        return shape.glass_orders(orders, heim)
    except (OSError, ValueError) as e:
        return [f"glass: not written ({e})"]


def cmd_quick(a) -> int:
    """`new <folder> --quick`: the quick pitch (HEI-22): `pitch.md` and `term-sheet.md` and nothing else, valid with no
    brief beside it. The same folder is `pitch/` of a Heim or of a project; their order goes in `glass:`."""
    folder = Path(a.folder)
    tpl = floor.templates_dir(__file__) / "pitch"
    if not tpl.is_dir():
        print(f"Error: no templates at {tpl}", file=sys.stderr)
        return 2
    if a.docs or a.extra or a.brand or a.brand_folder:
        print("Error: --quick writes the pitch and its term sheet only; leave out --docs, --extra, --brand and --brand-folder", file=sys.stderr)
        return 2
    f = load_floor(folder, a.heim)
    lang = a.lang or (str(f.config.get("language")) if f and f.config.get("language") else "en")
    tr, has_table = translator(floor.templates_dir(__file__) / "brief", lang)
    values = {
        "project": a.project or project_name(folder.resolve(), f),
        "date": dt.date.today().isoformat(),
        "person": a.contact or "[needed: the client's person]",
        "pitch_for": tr.word("Pitch for"),
        "lang": lang,
    }
    head = front_matter(lang, a.contact)
    written, skipped = [], []
    for code, name in shape.PITCH.items():
        write_doc(folder, name, head + tr(fill((tpl / name).read_text(encoding="utf-8"), values)), written, skipped)
    glass = write_orders({p: int(c) for c, n in shape.PITCH.items() for p in written if p.name == n}, a.heim)
    if written:
        floor.stamp(folder, "brief.py new --quick", "pitch")
    print(f"Pitch folder: {folder.resolve()}")
    if f:
        print(f"Heim: {f.name} ({f.root})")
    print(f"Language: {lang}" + ("" if lang == "en" or has_table else f"  (no heading table at templates/brief/lang/{lang}.txt: the headings stay in English)"))
    show = f.rel if f else str
    for p in written:
        print(f"  wrote    {show(p)}")
    for p in skipped:
        print(f"  skipped  {show(p)}  (exists, left as it is)")
    for line in glass:
        print(f"  {line}")
    return 0


def cmd_new(a) -> int:
    if a.quick:
        return cmd_quick(a)
    folder = Path(a.folder)
    tpl = floor.templates_dir(__file__) / "brief"
    if not tpl.is_dir():
        print(f"Error: no templates at {tpl}", file=sys.stderr)
        return 2
    docs = []
    for d in (a.docs or "01").split(","):
        d = d.strip().zfill(2)
        if d not in SUITE:
            print(f"Error: no suite document {d}; choose from {', '.join(SUITE)}", file=sys.stderr)
            return 2
        docs.append(d)
    if a.extra and not a.level:
        print("Error: --extra needs --level why|what|how", file=sys.stderr)
        return 2

    f = load_floor(folder, a.heim)
    if a.brand and not f:
        print("Error: --brand needs a Heim (its name: fills the brand documents)", file=sys.stderr)
        return 2

    # the brand folder: --brand-folder; with --brand the Heim's own (a sub-Heim makes its own, not its parent's);
    # else the floor plan's (its own, its parent's, or the one it names), else ../03-brand/
    if a.brand_folder:
        brand = Path(a.brand_folder).resolve()
    elif f and a.brand:
        brand = floor.own_brand_target(f)
    elif f:
        brand = floor.brand_target(f)
    else:
        brand = None
    brand_rel = (Path(os.path.relpath(brand, folder.resolve())).as_posix() + "/") if brand else "../03-brand/"

    lang = a.lang or (str(f.config.get("language")) if f and f.config.get("language") else "en")
    values = {
        "project": a.project or project_name(folder.resolve(), f),
        "date": dt.date.today().isoformat(),
        "person": a.contact or "[needed: the client's person]",
        "lang": lang,
        "brand": brand_rel,
        "organization": f.name if f else "[needed: the organization]",
    }
    tr, has_table = translator(tpl, lang)

    head = front_matter(lang, a.contact)
    written, skipped, extended, built = [], [], [], []
    # the order of the documents: glass:'s where it gives one, else the suite's codes (story 8.8 AC6)
    orders = {**{SUITE[d]: int(d) for d in docs}, **shape.glass_children(folder, a.heim)}
    for d in docs:
        write_doc(folder, SUITE[d], head + tr(fill((tpl / SUITE[d]).read_text(encoding="utf-8"), values)), written, skipped)
    if a.extra:
        try:
            n = next_number(folder, a.level, [SUITE[d] for d in docs], orders)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        slug = slugify(a.extra)
        if not slug:
            print("Error: the --extra title has no letters or digits", file=sys.stderr)
            return 2
        body = (f"{head}# {a.extra}\n{values['date']} · {tr.word('Draft, Saga with')} {values['person']}\n\n"
                f"[needed: what this document says]\n")
        orders.setdefault(f"{slug}.md", n)
        write_doc(folder, f"{slug}.md", body, written, skipped)
    new_docs = [p for p in written if p.parent == folder]
    glass = write_orders({p: orders[p.name] for p in new_docs if p.name in orders}, a.heim)
    write_new(folder / SOURCES, sources_page(tpl, lang, tr, values), written, skipped)
    write_presentation(folder, tpl, values, new_docs, tr, written, skipped, extended, built, orders)
    if a.brand:
        for src, dest in BRAND_FILES.items():
            write_new(brand / dest, front_matter(lang, None) + tr(fill((tpl / src).read_text(encoding="utf-8"), values)),
                      written, skipped)

    if written:
        floor.stamp(folder, "brief.py new", "brief")
        if a.brand:
            floor.stamp(brand, "brief.py new --brand", "brand")
    print(f"Brief folder: {folder.resolve()}")
    if f:
        print(f"Heim: {f.name} ({f.root})")
    print(f"Brand: {brand_rel}{'' if brand and brand.is_dir() else '  (does not exist yet)'}")
    print(f"Language: {lang}" + ("" if lang == "en" or has_table else f"  (no heading table at templates/brief/lang/{lang}.txt: the headings stay in English)"))
    show = f.rel if f else str
    for p in written:
        print(f"  wrote    {show(p)}")
    for p, names in extended:
        print(f"  added    {show(p)}: a section for {', '.join(names)}")
    for line in built:
        print(f"  deck     {line}")
    for p in skipped:
        print(f"  skipped  {show(p)}  (exists, left as it is)")
    for line in glass:
        print(f"  {line}")
    return 0


def cmd_deck(a) -> int:
    """The script's slides for brief.md made to match its topics (one each), then the deck rebuilt from the script."""
    folder = Path(a.folder)
    script, brief = folder / SCRIPT, shape.find_doc(folder, BRIEF)
    if not script.is_file() or not brief:
        print(f"Error: {folder} needs {SCRIPT} and {BRIEF}; run `brief.py new` first", file=sys.stderr)
        return 2
    bname = brief.name
    tpl = floor.templates_dir(__file__) / "brief"
    f = load_floor(folder, a.heim)
    lang = a.lang or (str(f.config.get("language")) if f and f.config.get("language") else "en")
    tr, _ = translator(tpl, lang)
    text = with_lang(script.read_text(encoding="utf-8"), lang)
    parts = re.split(r"(?m)^(?=## Slide \d+)", text)
    head, slides = parts[0], parts[1:]
    points = topic_points(folder, bname)
    heads = [h for h, _ in points]
    if not heads:
        print(f"Error: {bname} has no `##` topics to make slides from", file=sys.stderr)
        return 2
    on_brief = lambda sl: bool((m := SCRIPT_DOC.search(sl)) and shape.is_doc(m.group(1), BRIEF))  # noqa: E731
    old = {}
    for sl in slides:
        t = re.match(r"## Slide \d+:\s*(.*)", sl)
        if on_brief(sl):
            old[t.group(1).strip() if t else ""] = sl.split("\n", 1)[1] if "\n" in sl else ""
    rest = [sl for sl in slides if not on_brief(sl)]
    at = next((i for i, sl in enumerate(slides) if on_brief(sl)), min(1, len(slides)))
    made, filled, unfilled = [], 0, []
    for t, point in points:
        body = old.get(t)
        if body is None:
            body = tr(TOPIC_SECTION.format(n=0, title=t, name=bname)).split("\n", 2)[2]
        new_body = fill_slide(body, point, tr)
        filled += new_body != body
        m = SCRIPT_TEXT.search(new_body)
        if not m or not m.group(2).strip() or m.group(2).lstrip("`").startswith("[needed"):
            unfilled.append(t)
        made.append(f"## Slide 0: {t}\n{new_body.rstrip()}\n")
    ordered = rest[:at] + made + rest[at:]
    out = head
    for i, sl in enumerate(ordered, 1):
        out += re.sub(r"^## Slide \d+", f"## Slide {i}", sl.strip("\n"), count=1) + "\n\n"
    script.write_text(out.rstrip() + "\n", encoding="utf-8", newline="\n")
    print(f"{script}: {len(heads)} slides for {bname}'s topics, {len(ordered)} slides in all, "
          f"{filled} filled from the sections' bold opening lines")
    if unfilled:
        print(f"  no bold opening line, so the slide's text stays open: {', '.join(unfilled)}")
    for t, written, point in text_drift(folder):
        print(f"  kept, but not the brief's opening line: {t}: the slide says {short(written, 60)!r}, the brief {short(point, 60)!r}; "
              f"edit the slide's Text in {SCRIPT} (a Text someone wrote is kept), then run deck again")
    try:
        log = build_deck(folder, tr)
    except ValueError as e:
        print(f"the deck was not built: {e}")
        return 1
    for x in log:
        print("  deck     " + x)
    return 0


# ---------- input: a pasted call filed as the brief's own copy ----------

def call_body(report: str, tr) -> str:
    """The meeting-report template's first five sections, every <guidance> made a [needed: …] marker."""
    body = report.split("\n---\n", 1)[1] if report.startswith("---") else report
    keep = [p for p in re.split(r"(?m)^(?=## )", body) if p.startswith("## ")][:5]
    return tr(re.sub(r"<([^<>\n]+)>", r"[needed: \1]", "".join(p.rstrip() + "\n\n" for p in keep)))


def split_people(text: str) -> list[str]:
    """The participants, split on the commas outside parentheses: "A (role, org), B" is two people."""
    out, cur, depth = [], "", 0
    for c in text:
        if c in "([":
            depth += 1
        elif c in ")]" and depth:
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += c
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def cmd_input(a) -> int:
    folder = Path(a.folder)
    root = floor.templates_dir(__file__)
    tpl, report = root / "brief", root / "meeting-report.md"
    if not tpl.is_dir() or not report.is_file():
        print(f"Error: no templates at {tpl} or {report}", file=sys.stderr)
        return 2
    if a.file and a.file != "-":
        text = Path(a.file).read_text(encoding="utf-8")
    else:
        sys.stdin.reconfigure(encoding="utf-8")
        text = sys.stdin.read()
    if not text.strip():
        print("Error: the call's text is empty (give --file, or pipe it in)", file=sys.stderr)
        return 2
    slug = slugify(a.title)
    if not slug:
        print("Error: the --title has no letters or digits", file=sys.stderr)
        return 2
    f = load_floor(folder, a.heim)
    lang = a.lang or (str(f.config.get("language")) if f and f.config.get("language") else "en")
    date = a.date or dt.date.today().isoformat()
    project = a.project or project_name(folder.resolve(), f)
    tr, has_table = translator(tpl, lang)
    q = lambda s: json.dumps(s, ensure_ascii=False)  # noqa: E731
    people = split_people(a.participants or "")
    recording = q(a.recording) if a.recording else q(tr("[needed: the recording id; the media stays private]"))
    # no participants given: the line is left out, never guessed (the call's holder is not known from the text)
    head = ["---", f"lang: {lang}", f"title: {q(a.title)}", f"date: {date}", f"project: {q(project)}"]
    if people:
        head.append("participants: [" + ", ".join(q(x) for x in people) + "]")
    if a.held_by:
        head.append(f"held_by: {q(a.held_by)}")
    head += [f"recording: {recording}", "---", ""]
    doc = "\n".join(head) + "\n" + call_body(report.read_text(encoding="utf-8"), tr) + tr("## Transcript") + "\n\n" + text.strip() + "\n"
    name = f"{date}-{slug}.md"
    written, skipped = [], []
    write_new(folder / "inputs" / name, doc, written, skipped)
    sources = folder / SOURCES
    write_new(sources, sources_page(tpl, lang, tr, {}), written, skipped)
    stext = sources.read_text(encoding="utf-8")
    if f"]({name})" not in stext:
        original = a.original or "[needed: where the original lives, and when it was fetched]"
        row = f"| {a.title} ({tr.word('call')}, {date}) | [{name}]({name}) | {original} |\n"
        first = re.search(r"(?m)^\| \[needed: the first source\][^\n]*\n", stext)
        stext = stext[:first.start()] + row + stext[first.end():] if first else stext.rstrip("\n") + "\n" + row
        sources.write_text(stext, encoding="utf-8", newline="\n")
        if sources in skipped:
            skipped.remove(sources)
        if sources not in written:
            written.append(sources)
    show = f.rel if f else str
    print(f"Brief folder: {folder.resolve()}")
    print(f"Language: {lang}" + ("" if lang == "en" or has_table else f"  (no heading table at templates/brief/lang/{lang}.txt)"))
    for p in written:
        print(f"  wrote    {show(p)}")
    for p in skipped:
        print(f"  skipped  {show(p)}  (exists, left as it is)")
    print("Fill the [needed: …] markers in the call's summary, decisions, actions and open questions from its transcript.")
    return 0


# ---------- decide: what the person is to take a position on, beside the document ----------

def cmd_decide(a) -> int:
    """The document as named, else the same document under its other name: `brief.md` finds `01-brief.md` in a Heim not
    yet moved, and `01-brief.md` finds `brief.md` in one that is."""
    folder = Path(a.folder)
    doc = folder / a.doc
    if not doc.is_file():
        doc = shape.find_doc(folder, shape.unnumbered(Path(a.doc).name)) or doc
    return decide.add(doc, a.quote, a.note, name=doc.name)


# ---------- check ----------

def scan_doc(path: Path, open_heads: set[str] | None = None) -> dict:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    res = {"empty": [], "needed": [], "placeholders": [], "drafts": 0, "inline": [], "questions": []}
    is_brief = shape.is_doc(path.name, BRIEF)
    open_heads = open_heads if open_heads is not None else open_headings()
    in_open = False
    for i, line in enumerate(lines, 1):
        hm = HEADING.match(line)
        if hm:
            in_open = hm.group(2).strip().lower() in open_heads
        elif in_open and re.match(r"^\s*(?:[-*]|\d+[.)])\s+\S", line) and not NEEDED.search(line):
            # a question under Open Questions: listed, and left open on purpose, so not a failure
            res["questions"].append((i, line.strip()))
        if LEGEND.search(line):   # the line that explains the marks, not a mark itself
            continue
        for m in NEEDED.finditer(line):
            res["needed"].append((i, m.group(0)))
            if is_brief and not NEEDED_LINE.match(line):
                res["inline"].append((i, m.group(0)))
        for m in PLACEHOLDER.finditer(line):
            res["placeholders"].append((i, m.group(0)))
        res["drafts"] += len(DRAFT.findall(line))
    if path.suffix.lower() != ".md":
        return res

    # sections: a heading whose body (up to the next heading) is empty or only [needed] lines,
    # and which has no deeper heading under it
    start = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                start = j + 1
                break
    heads, fence = [], False
    for i in range(start, len(lines)):
        s = lines[i].strip()
        if s.startswith("```") or s.startswith("~~~"):
            fence = not fence
            continue
        m = None if fence else HEADING.match(lines[i])
        if m:
            heads.append((i, len(m.group(1)), m.group(2)))
    for k, (i, level, title) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        has_child = k + 1 < len(heads) and heads[k + 1][1] > level
        body = [ln for ln in lines[i + 1:end] if ln.strip() and ln.strip() not in ("---", "***")
                and not ln.strip().startswith("<!--")]
        if not has_child and all(NEEDED_LINE.match(ln) for ln in body):
            res["empty"].append((i + 1, title))
    return res


def input_stems(folder: Path) -> set[str] | None:
    """The word stems (first five letters, lower case) of everything filed in inputs/ beside the sources table, or None
    when nothing but the table is there: with no call or material filed there is nothing to compare a brief with."""
    files = [p for p in sorted((folder / "inputs").glob("*.md")) if p.name != "sources.md"] if (folder / "inputs").is_dir() else []
    if not files:
        return None
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in files)
    return {w[:5] for w in WORD.findall(text.lower())}


def unsupported_lines(folder: Path) -> list[tuple[int, str]]:
    """(line, text) of each statement of brief.md that no input supports: fewer than half of the line's longer words
    (and numbers) are found in inputs/. A line beyond the call, invented, stands out before a second round (test 1 gap G)."""
    stems = input_stems(folder)
    path = shape.find_doc(folder, BRIEF)
    if stems is None or not path:
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        start = next((j + 1 for j in range(1, len(lines)) if lines[j].strip() == "---"), 0)
    heads, in_open, fence, out = open_headings(), False, False, []
    for i in range(start, len(lines)):
        raw = lines[i].strip()
        if raw.startswith("```") or raw.startswith("~~~"):
            fence = not fence
            continue
        hm = HEADING.match(lines[i])
        if hm:
            in_open = hm.group(2).strip().lower() in heads
            continue
        if fence or in_open or not raw or raw.startswith("<!--") or raw in ("---", "***") or NEEDED.search(raw) or LEGEND.search(raw):
            continue
        words = [w for w in WORD.findall(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw).lower()) if len(w) >= 5 or w.isdigit()]
        if len(words) < 2:
            continue
        found = sum(1 for w in words if w[:5] in stems)
        if found * 2 < len(words):
            out.append((i + 1, re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", raw)))
    return out


def brand_refs(folder: Path, path: Path) -> list[tuple[str, bool]]:
    """(the brand folder the design-system or marketing document points to, whether it exists)."""
    out, seen = [], set()
    text = path.read_text(encoding="utf-8", errors="replace")
    for m in BRAND_REF.finditer(text):
        ref = (m.group(1) or m.group(2)).split("#")[0]
        if "{{" in ref or "://" in ref:
            continue
        parts = ref.replace("\\", "/").split("/")
        idx = next(i for i, p in enumerate(parts) if "brand" in p.lower())
        target = "/".join(parts[:idx + 1]) + "/"
        if target in seen:
            continue
        seen.add(target)
        out.append((target, (folder / target).is_dir()))
    return out


def short(s: str, n: int = 90) -> str:
    return s if len(s) <= n else s[:n - 1] + "…"


def cmd_check(a) -> int:
    folder = Path(a.folder)
    if not folder.is_dir():
        print(f"Error: {folder} is not a folder", file=sys.stderr)
        return 2
    pitch = shape.kind_of(folder) == "pitch"
    off = shape.pitch_shape(folder) if pitch else shape.brief_shape(folder)
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".md", ".yaml", ".yml"))
    drafts_skipped = [p for p in files if ".draft-" in p.name]
    files = [p for p in files if p not in drafts_skipped]
    if not files and not off:
        print(f"Error: no markdown or YAML documents in {folder}", file=sys.stderr)
        return 2

    what = "pitch" if pitch else "brief"
    print(f"{what.capitalize()}: {folder.resolve()}")
    if off:
        print(f"\nShape: not the {what} template's")
        for line in off:
            print(f"  {line}")
    else:
        print(f"\nShape: the {what} template's")
    totals = {"empty": 0, "needed": 0, "placeholders": 0, "drafts": 0, "brand": 0, "script": 0, "questions": 0, "unsupported": 0}
    heads = open_headings()
    for p in files:
        try:
            r = scan_doc(p, heads)
        except OSError as e:
            print(f"Error: cannot read {p}: {e}", file=sys.stderr)
            return 2
        open_here = r["empty"] or r["needed"] or r["placeholders"] or r["drafts"]
        print(f"\n{p.name}: " + ("open" if open_here else "nothing open")
              + (f", {r['drafts']} *(draft)* marks: take them out and point at the passage with `brief.py decide` instead (proposals-are-marked)" if r["drafts"] else ""))
        if r["empty"]:
            print("  empty sections: " + ", ".join(f"{t} (l.{i})" for i, t in r["empty"]))
        for i, t in r["needed"]:
            print(f"  l.{i:<4} {short(t)}")
        for i, t in r["placeholders"]:
            print(f"  l.{i:<4} placeholder {t}")
        for i, t in r["inline"]:
            print(f"  l.{i:<4} inline marker in the text: an open question is one line under Open Questions, never inside a sentence ({short(t, 50)})")
        if r["questions"]:
            print(f"  open questions: {len(r['questions'])} (left open for the person, not a failure)")
            for i, t in r["questions"]:
                print(f"  l.{i:<4} {short(t)}")
        for k in ("empty", "needed", "placeholders", "questions"):
            totals[k] += len(r[k])
        totals["drafts"] += r["drafts"]

    deck, script = folder / PRESENTATION, folder / SCRIPT
    if deck.is_file() and not script.is_file():
        print(f"\nScript: {PRESENTATION} has no {SCRIPT}; write the script from the deck's slides")
        totals["script"] = 1
    if deck.is_file() and script.is_file():
        slides = len(DECK_SLIDE.findall(deck.read_text(encoding="utf-8", errors="replace")))
        sections = len(SCRIPT_SLIDE.findall(script.read_text(encoding="utf-8", errors="replace")))
        bname = brief_name(folder)
        on_brief = sum(1 for m in SCRIPT_DOC.finditer(script.read_text(encoding="utf-8", errors="replace")) if shape.is_doc(m.group(1), BRIEF))
        want = len(topics(folder, bname))
        if want > 1 and on_brief < want:
            print(f"\nScript: {bname} has {want} topics but the script gives it {on_brief} slide(s); the deck says the brief at a glance, "
                  f"a slide per topic: run `brief.py deck {folder}`")
            totals["script"] = 1
        drift = text_drift(folder)
        if drift:
            print(f"\nScript: {len(drift)} slide(s) of {bname} say something else than the section's bold opening line; "
                  f"edit the slide's Text in {SCRIPT}, then run `brief.py deck {folder}`")
            for t, written, point in drift:
                print(f"  {t}: the slide says {short(written, 60)!r}, the brief {short(point, 60)!r}")
            totals["script"] = 1
        if slides == sections:
            print(f"\nScript: {SCRIPT} and {PRESENTATION} both have {slides} slides")
        else:
            print(f"\nScript: {PRESENTATION} has {slides} slides but {SCRIPT} has {sections} sections; "
                  f"change the script, then rebuild the deck from it")
            totals["script"] = 1
    if not pitch:
        beyond = unsupported_lines(folder)
        if beyond:
            print(f"\nInputs: {len(beyond)} line(s) of {brief_name(folder)} that no input in inputs/ supports; file the call or material "
                  f"each comes from with `brief.py input`, or take the line out (a line beyond the call is the brief's own invention)")
            for i, t in beyond:
                print(f"  l.{i:<4} {short(t)}")
            totals["unsupported"] = len(beyond)
    print()
    # the documents that point to the brand: the design system and marketing (decision 52); content-language.md is
    # marketing's name before it; any 11- document of a Heim not yet moved is at the design system's place
    pointers = [p for p in files if p.suffix.lower() == ".md" and (
        shape.unnumbered(p.name) in (SUITE["11"], SUITE["20"], "content-language.md") or p.name.startswith("11-"))]
    if not pointers and not pitch:
        print("Brand: no design-system or marketing document")
    for p in pointers:
        refs = brand_refs(folder, p)
        if not refs:
            print(f"Brand: {p.name} points to no brand folder")
        for target, ok in refs:
            print(f"Brand: {p.name} -> {target} " + ("(exists)" if ok else "(MISSING)"))
            totals["brand"] += 0 if ok else 1
    if drafts_skipped:
        print(f"Skipped personal drafts: {', '.join(p.name for p in drafts_skipped)}")

    is_open = off or totals["empty"] or totals["needed"] or totals["placeholders"] or totals["brand"] or totals["script"] or totals["unsupported"]
    print(f"\n{len(files)} documents: {totals['empty']} empty sections, {totals['needed']} [needed] markers, "
          f"{totals['placeholders']} placeholders, {totals['drafts']} draft marks, "
          f"{totals['brand']} missing brand folders, {totals['unsupported']} lines no input supports, {len(off)} off the template's shape, "
          f"{totals['questions']} open questions. " + ("Open." if is_open else "Nothing open."))
    return 1 if is_open else 0


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description="Start a brief from the templates, or check what is open (see tool.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="write suite documents into a brief folder, never overwriting")
    n.add_argument("folder")
    n.add_argument("--docs", help="comma-separated suite numbers: 01,10,11,20,21,22 (default 01)")
    n.add_argument("--project")
    n.add_argument("--contact", help="the client's person: written as contact: in each document's front matter")
    n.add_argument("--lang")
    n.add_argument("--brand-folder", help="the brand folder, if not 03-brand/ or brand/ under heimdocs")
    n.add_argument("--brand", action="store_true", help="also write the brand's tone of voice and visual identity")
    n.add_argument("--extra", help="an extra document's title")
    n.add_argument("--level", choices=list(LEVELS), help="the extra document's level")
    n.add_argument("--quick", action="store_true", help="a quick pitch: pitch.md and term-sheet.md only, no brief needed")
    n.add_argument("--heim")
    i = sub.add_parser("input", help="file a pasted call under inputs/ from the meeting-report template, with its sources.md row")
    i.add_argument("folder")
    i.add_argument("--title", required=True, help="the call's name")
    i.add_argument("--file", help="the pasted text; omit or - to read stdin")
    i.add_argument("--date", help="the call's date, YYYY-MM-DD (default today)")
    i.add_argument("--participants", help='comma-separated, e.g. "Åsa (owner), Nora (Example AB)"')
    i.add_argument("--held-by", dest="held_by", help="who held the call; left out when not given, never guessed")
    i.add_argument("--recording", help="the recording id; the media stays private")
    i.add_argument("--original", help="where the original lives, for the sources table")
    i.add_argument("--project")
    i.add_argument("--lang", help="the call's language (default: the floor plan's)")
    i.add_argument("--heim")
    d = sub.add_parser("decide", help="point at a passage the person is to take a position on, in .heimai/decide.yaml")
    d.add_argument("folder")
    d.add_argument("--doc", required=True, help="the document in the folder, e.g. brief.md (01-brief.md is found as well)")
    d.add_argument("--quote", required=True, help="the passage as the person reads it; found once in the document")
    d.add_argument("--note", help="a line from the agent")
    k = sub.add_parser("deck", help="make the script's slides match brief.md's topics (one slide each) and rebuild the deck")
    k.add_argument("folder")
    k.add_argument("--lang")
    k.add_argument("--heim")
    c = sub.add_parser("check", help="list the shape off the template, empty sections, [needed] markers, placeholders and draft marks")
    c.add_argument("folder")
    a = ap.parse_args()
    try:
        return {"new": cmd_new, "input": cmd_input, "decide": cmd_decide, "deck": cmd_deck, "check": cmd_check}[a.cmd](a)
    except (OSError, floor.FloorError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
