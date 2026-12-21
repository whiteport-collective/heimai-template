"""The deck's rich parts, written from a slide's script fields: **Figures:**, **Parts:** and **Wireframe:** (see tool.md)."""
from __future__ import annotations

import html
import re
from pathlib import Path

import floor

WIRE_CSS = """  /* A wireframe: boxes in rows, grey lines for text (never written text), numbered notes beside it. */
  .wire { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 36px; align-items: start; }
  .wire .frame { display: grid; gap: 12px; padding: 16px; background: var(--d-surface); border: 1.5px solid var(--d-line); border-radius: var(--d-radius); }
  .wire .row { display: flex; gap: 12px; }
  .wire .box { position: relative; flex: var(--w, 1) 1 0; min-width: 0; display: grid; align-content: start; gap: 9px; min-height: 52px; padding: 10px 12px; border: 1.5px dashed var(--d-ink-3); border-radius: var(--d-radius); }
  .wire .cap { font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: var(--d-ink-3); }
  .wire .box i { display: block; height: 8px; border-radius: 4px; background: color-mix(in srgb, var(--d-line) 80%, var(--d-ink-3)); }
  .wire .box i:nth-of-type(3n) { width: 70%; }
  .wire .no { position: absolute; top: -11px; right: -9px; width: 24px; height: 24px; display: grid; place-items: center; border-radius: 50%; background: var(--d-accent); color: var(--d-paper); font-size: 14px; font-weight: 600; }
  .wire .notes { margin: 0; padding-left: 28px; display: grid; gap: 12px; font-size: 21px; line-height: 1.35; color: var(--d-ink-2); }
  .wire .notes li::marker { color: var(--d-accent-ink); font-weight: 600; }
"""

NUMBER = re.compile(r"[^\d.\-]")
FIGURES = re.compile(r"^`?([^`\s]+)`?\s+(stats|bars)\s*$")
PART_LINE = re.compile(r"^[-*]\s+([A-Za-z]+)\s*:\s*(.*)$")
NOTE_LINE = re.compile(r"^(\d+)[.)]\s+(.*)$")
BOX = re.compile(r"^(.*?)((?:\s+(?:~\d+|\*\d+|#\d+))*)\s*$")


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


def number(shown: str) -> float:
    return float(NUMBER.sub("", shown.replace(",", ".").replace(" ", "")))


def read_figures(folder: Path, spec: str) -> tuple[str, list[tuple[str, float, str]]]:
    """`<data file> <stats|bars>` -> (part, [(label, value, as written)]): a csv (label,value), a json list of {label, value} or map, a yaml map."""
    m = FIGURES.match(spec.strip())
    if not m:
        raise ValueError(f"**Figures:** wants `<data file> <stats|bars>`, got '{spec}'")
    path = folder / m.group(1)
    if not path.is_file():
        raise ValueError(f"**Figures:** the data file {m.group(1)} is not in {folder}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        import csv
        with path.open(encoding="utf-8", newline="") as fh:
            rows = [r for r in csv.reader(fh) if len(r) > 1 and any(c.strip() for c in r)]
        pairs = [(r[0].strip(), r[1].strip()) for r in rows]
    elif suffix == ".json":
        import json
        data = json.loads(path.read_text(encoding="utf-8"))
        pairs = [(str(k), str(v)) for k, v in data.items()] if isinstance(data, dict) else [(str(d["label"]), str(d["value"])) for d in data]
    elif suffix in (".yaml", ".yml"):
        pairs = [(str(k), str(v)) for k, v in floor.read_yaml(path).items()]
    else:
        raise ValueError(f"**Figures:** {path.name} is not a csv, json or yaml file")
    out = []
    for i, (label, shown) in enumerate(pairs):
        try:
            out.append((label, number(shown), shown))
        except ValueError:
            if suffix == ".csv" and i == 0:
                continue
            raise ValueError(f"**Figures:** '{shown}' in {path.name} is not a number") from None
    if not out:
        raise ValueError(f"**Figures:** {path.name} holds no rows")
    return m.group(2), out


def stats(items: list[tuple[str, str, bool]]) -> str:
    return '<div class="stats">' + "".join(
        f'<div class="stat"><div class="n{" accent" if acc else ""}">{inline(v)}</div><div class="l">{inline(l)}</div></div>' for v, l, acc in items) + "</div>"


def bars(items: list[tuple[str, float, str, bool]]) -> str:
    top = max((v for _, v, _, _ in items), default=0) or 1
    return '<div class="bars">' + "".join(
        f'<div class="bar{" accent" if acc else ""}" style="--v:{max(v, 0) / top:.3f}"><span>{inline(l)}</span><span class="track"><i></i></span><span class="v">{inline(sh)}</span></div>'
        for l, v, sh, acc in items) + "</div>"


def cells(item: str) -> list[str]:
    return [c.strip() for c in item.split(" | ")]


def part(name: str, items: list[str]) -> str:
    n = name.lower()
    rows = [cells(i) for i in items]
    if n == "stats":
        return stats([(c[0], c[1] if len(c) > 1 else "", len(c) > 2 and c[2].lower() == "accent") for c in rows])
    if n == "bars":
        out = []
        for c in rows:
            try:
                out.append((c[0], number(c[1]) if len(c) > 1 else float("nan"), c[1], len(c) > 2 and c[2].lower() == "accent"))
            except ValueError:
                raise ValueError(f"**Parts:** a bars item needs `label | number`, got '{' | '.join(c)}'") from None
        return bars(out)
    if n == "steps":
        return '<ol class="steps">' + "".join(f"<li><div>{inline(c[0])}" + (f"<span>{inline(c[1])}</span>" if len(c) > 1 else "") + "</div></li>" for c in rows) + "</ol>"
    if n == "status":
        out = []
        for c in rows:
            if c[0].lower() not in ("agreed", "draft", "open") or len(c) < 2:
                raise ValueError(f"**Parts:** a status item needs `agreed|draft|open | text`, got '{' | '.join(c)}'")
            out.append(f'<div><span class="tag {c[0].lower()}">{html.escape(c[0].capitalize())}</span><span>{inline(c[1])}</span></div>')
        return '<div class="status">' + "".join(out) + "</div>"
    if n == "options":
        out = []
        for c in rows:
            pick = f' data-pick="{html.escape(c[3], quote=True)}"' if len(c) > 3 and c[3] else ""
            out.append(f'<div class="option"{pick}><h3>{inline(c[0])}</h3>' + (f"<p>{inline(c[1])}</p>" if len(c) > 1 and c[1] else "")
                       + (f'<p class="cost">{inline(c[2])}</p>' if len(c) > 2 and c[2] else "") + "</div>")
        return '<div class="options">' + "".join(out) + "</div>"
    if n == "two":
        out = []
        for c in rows:
            pts = [x.strip() for x in (c[1] if len(c) > 1 else "").split(" ; ") if x.strip()]
            out.append(f"<div><h3>{inline(c[0])}</h3>" + ('<ul class="points">' + "".join(f"<li>{inline(x)}</li>" for x in pts) + "</ul>" if pts else "") + "</div>")
        return '<div class="two">' + "".join(out) + "</div>"
    if n == "source":
        return f'<p class="source">{inline(" · ".join(items))}</p>'
    raise ValueError(f"**Parts:** '{name}' is not a part (stats, bars, steps, status, options, two, source)")


def parts(lines: list[str]) -> list[str]:
    out = []
    for ln in lines:
        m = PART_LINE.match(ln)
        if not m:
            raise ValueError(f"**Parts:** a line must be `- <part>: item | item · item`, got '{ln}'")
        out.append(part(m.group(1), [x.strip() for x in re.split(r"\s·\s", m.group(2)) if x.strip()]))
    return out


def wireframe(lines: list[str]) -> str:
    """Rows `- Box ~3 *2 #1 | Box` (~N grey text lines, *N width, #N note number) and notes `1. text`."""
    rows, notes = [], []
    for ln in lines:
        nm = NOTE_LINE.match(ln)
        if nm:
            notes.append((nm.group(1), nm.group(2)))
            continue
        if not re.match(r"^[-*]\s+", ln):
            raise ValueError(f"**Wireframe:** a line must be a row `- Box ~3 | Box` or a note `1. text`, got '{ln}'")
        boxes = []
        for b in re.sub(r"^[-*]\s+", "", ln).split(" | "):
            m = BOX.match(b.strip())
            label, mods = m.group(1).strip(), m.group(2).split()
            width = next((int(x[1:]) for x in mods if x[0] == "*"), 1)
            count = next((int(x[1:]) for x in mods if x[0] == "~"), 0)
            note = next((x[1:] for x in mods if x[0] == "#"), "")
            tag = f'<b class="no">{note}</b>' if note else ""
            cap = f'<span class="cap">{inline(label)}</span>' if label else ""
            boxes.append(f'<div class="box" style="--w:{width}">{tag}{cap}{"<i></i>" * count}</div>')
        rows.append('<div class="row">' + "".join(boxes) + "</div>")
    if not rows:
        raise ValueError("**Wireframe:** has no rows")
    out = '<div class="wire"><div class="frame">' + "".join(rows) + "</div>"
    if notes:
        out += '<ol class="notes">' + "".join(f'<li value="{n}">{inline(t)}</li>' for n, t in notes) + "</ol>"
    return out + "</div>"


def extras(slide: dict, folder: Path) -> list[str]:
    """A slide's figures, parts and wireframe as HTML, in that order."""
    out = []
    for spec in slide.get("figures", []):
        kind, rows = read_figures(folder, spec)
        if kind == "stats":
            out.append(stats([(sh, l, i == 0) for i, (l, v, sh) in enumerate(rows)]))
        else:
            out.append(bars([(l, v, sh, i == 0) for i, (l, v, sh) in enumerate(rows)]))
    out.extend(parts(slide.get("parts", [])))
    if slide.get("wireframe"):
        out.append(wireframe(slide["wireframe"]))
    return out
