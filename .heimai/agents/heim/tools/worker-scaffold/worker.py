#!/usr/bin/env python3
"""Make a worker from the template, and check a filled order against a worker's order form.

    new   <name> --model <m> [--max-turns N] [--skills a,b] [--tools a,b] [--used-by a,b]
          [--source <agents source>|own] [--heim DIR] [--yes]
    order <worker> [--source ...] [--heim DIR] [--yes]
    check <worker> <filled order file> [--source ...] [--heim DIR]

A worker is workers/<name>/ with worker.md, prompt.md, order.md, test.md and references/examples.md,
made from templates/worker/. Without --yes, new and order only print what they would write. They never
overwrite, write one line in .heimai/made.log, and end with capability-lint on the worker. check refuses
an order with a field not in the form, a required field missing, or a value beyond a limit.
The order form's shape is documented in tool.md. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HEIM_SOURCE = HERE.parent.parent               # the agents source this tool lives in (agents/heim)
sys.path.insert(0, str(HERE.parent / "heim-floor"))
import floor  # noqa: E402

NAME = re.compile(r"^[a-z]+(?:-[a-z0-9]+)+$")  # kebab-case, domain or channel plus action: resolve-editor
MODEL = re.compile(r"^[a-z0-9][a-z0-9.\-]*(\[[a-z0-9]+\])?$")
EXPENSIVE = ("opus", "fable")                  # a worker on these gets a max_turns ceiling
FILES = ("worker.md", "prompt.md", "order.md", "test.md", "references/examples.md")
NEEDED = re.compile(r"\[needed: ([^\]]*)\]")

# ---------- the order form's shape ----------

FIELD_KEYS = {"what", "required", "source", "date"}
LIMITS = ("max_chars", "max_minutes", "max_mb", "format", "one_of")
FIELD_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
KEY = re.compile(r"^([A-Za-z_][\w-]*)\s*:(?:\s+(.*))?$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MB = 1024 * 1024


class ShapeError(Exception):
    pass


def _uncomment(s: str) -> str:
    """s without a trailing ` # comment`, leaving a # inside quotes alone."""
    quote = None
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'" and (i == 0 or s[i - 1] in " [,:"):
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def _split_flow(s: str) -> list[str]:
    parts, cur, quote = [], "", None
    for ch in s:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur += ch
        elif ch == ",":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def scalar(raw: str):
    """A value as the documented YAML subset reads it: quoted text, a flow list, true/false, a number, or text."""
    s = _uncomment(raw.strip())
    if s == "" or s in ("~", "null"):
        return None
    if s[0] in "\"'":
        q = s[0]
        if len(s) < 2 or not s.endswith(q):
            raise ShapeError(f"unclosed quote in {raw.strip()!r}")
        body = s[1:-1]
        if q == '"':
            body = re.sub(r'\\(["\\nt])', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), body)
        else:
            body = body.replace("''", "'")
        return body
    if s.startswith("["):
        if not s.endswith("]"):
            raise ShapeError(f"unclosed list in {raw.strip()!r}")
        return [scalar(p) for p in _split_flow(s[1:-1])]
    low = s.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def parse_block(text: str) -> dict:
    """A block of YAML in the documented subset: nested maps by indentation, `- ` lists, flow lists,
    quoted and plain scalars, `|` and `>` block text, and comments. Raises ShapeError with the line."""
    lines = text.splitlines()
    pos = 0

    def indent(line: str) -> int:
        return len(line) - len(line.lstrip(" "))

    def skip() -> None:
        nonlocal pos
        while pos < len(lines) and (not lines[pos].strip() or lines[pos].lstrip().startswith("#")):
            pos += 1

    def block_text(ind: int, style: str) -> str:
        nonlocal pos
        raw = []
        while pos < len(lines) and (not lines[pos].strip() or indent(lines[pos]) > ind):
            raw.append(lines[pos])
            pos += 1
        while raw and not raw[-1].strip():
            raw.pop()
        cut = min((indent(r) for r in raw if r.strip()), default=0)
        body = [r[cut:] for r in raw]
        if style.startswith(">"):
            out, para = [], []
            for b in body:
                if b.strip():
                    para.append(b.strip())
                else:
                    out.append(" ".join(para))
                    para = []
            out.append(" ".join(para))
            return "\n".join(out).strip("\n")
        return "\n".join(body)

    def parse_list(ind: int) -> list:
        nonlocal pos
        items = []
        while True:
            skip()
            if pos >= len(lines) or indent(lines[pos]) != ind or not (lines[pos].strip() + " ").startswith("- "):
                return items
            items.append(scalar(lines[pos].strip()[2:]))
            pos += 1

    def parse_map(ind: int) -> dict:
        nonlocal pos
        out: dict = {}
        while True:
            skip()
            if pos >= len(lines):
                return out
            line = lines[pos]
            if "\t" in line[: indent(line) + 1]:
                raise ShapeError(f"line {pos + 1}: a tab in the indentation; indent with spaces")
            i = indent(line)
            if i < ind:
                return out
            if i > ind:
                raise ShapeError(f"line {pos + 1}: indented more than the line above allows")
            m = KEY.match(_uncomment(line.strip()))
            if not m:
                raise ShapeError(f"line {pos + 1}: expected 'key: value', found {line.strip()!r}")
            key, rest = m.group(1), (m.group(2) or "").strip()
            if key in out:
                raise ShapeError(f"line {pos + 1}: {key} is given twice")
            pos += 1
            if rest in ("|", "|-", ">", ">-"):
                out[key] = block_text(i, rest)
            elif rest == "":
                skip()
                if pos < len(lines) and indent(lines[pos]) > i:
                    nxt = indent(lines[pos])
                    out[key] = parse_list(nxt) if (lines[pos].strip() + " ").startswith("- ") else parse_map(nxt)
                else:
                    out[key] = None
            else:
                out[key] = scalar(rest)

    data = parse_map(0)
    skip()
    if pos < len(lines):
        raise ShapeError(f"line {pos + 1}: could not be read: {lines[pos].strip()!r}")
    return data


def front_matter_block(text: str) -> str | None:
    """The text between the opening and closing `---`, or None when there is none."""
    text = text.lstrip("﻿")
    if not text.startswith("---"):
        return None
    m = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(\r?\n|$)", text, re.DOTALL)
    return m.group(1) if m else None


def parse_form(text: str, name: str | None = None) -> tuple[dict, list[str]]:
    """(the fields, the errors) of an order.md. The fields map each field name to its keys."""
    errors: list[str] = []
    block = front_matter_block(text)
    if block is None:
        return {}, ["order.md has no front matter between --- lines"]
    try:
        data = parse_block(block)
    except ShapeError as e:
        return {}, [f"order.md's front matter cannot be read: {e}"]
    if name and data.get("worker") not in (None, name):
        errors.append(f"worker: {data.get('worker')}, but the worker is {name}")
    fields = data.get("fields")
    if not isinstance(fields, dict) or not fields:
        return {}, errors + ["order.md has no fields: map with at least one field"]
    for fname, spec in fields.items():
        where = f"field {fname}"
        if not FIELD_NAME.match(fname):
            errors.append(f"{where}: a field name is lowercase letters, digits and _ (e.g. done_means)")
        if not isinstance(spec, dict):
            errors.append(f"{where}: is not a map of what, required and its limits")
            continue
        unknown = sorted(set(spec) - FIELD_KEYS - set(LIMITS))
        if unknown:
            errors.append(f"{where}: unknown key {', '.join(unknown)}; a field has what, required, "
                          f"{', '.join(LIMITS)}, source and date")
        what = spec.get("what")
        if not isinstance(what, str) or not what.strip():
            errors.append(f"{where}: no what, the one line the agent reads")
        elif "\n" in what.strip():
            errors.append(f"{where}: what is one line")
        if not isinstance(spec.get("required"), bool):
            errors.append(f"{where}: required is true or false")
        for lim in ("max_chars",):
            if lim in spec and not (isinstance(spec[lim], int) and not isinstance(spec[lim], bool) and spec[lim] > 0):
                errors.append(f"{where}: {lim} is a whole number above 0")
        for lim in ("max_minutes", "max_mb"):
            if lim in spec and not (isinstance(spec[lim], (int, float)) and not isinstance(spec[lim], bool) and spec[lim] > 0):
                errors.append(f"{where}: {lim} is a number above 0")
        if "format" in spec:
            fm = spec["format"]
            items = fm if isinstance(fm, list) else [fm]
            if not items or not all(isinstance(x, str) and re.fullmatch(r"\.?[A-Za-z0-9]+", x) for x in items):
                errors.append(f"{where}: format is a list of file extensions, e.g. [mp4, mov]")
        if "one_of" in spec and not (isinstance(spec["one_of"], list) and spec["one_of"]):
            errors.append(f"{where}: one_of is a list of the values allowed")
        if any(lim in spec for lim in LIMITS):
            if not (isinstance(spec.get("source"), str) and spec["source"].strip()):
                errors.append(f"{where}: a limit needs its source, where it comes from")
            d = spec.get("date")
            d = d.isoformat() if isinstance(d, dt.date) else str(d or "")
            ok = bool(DATE.match(d))
            if ok:
                try:
                    dt.date.fromisoformat(d)
                except ValueError:
                    ok = False
            if not ok:
                errors.append(f"{where}: a limit needs its date, YYYY-MM-DD, when it was read at its source")
    return fields, errors


# ---------- check a filled order ----------

def read_order(path: Path) -> dict:
    """The `order:` map of a filled order: from its front matter, or from the whole file for a .yaml.
    Only the order: block is read, so a handover's other front matter keys are left to the handover."""
    text = path.read_text(encoding="utf-8")
    block = front_matter_block(text)
    if block is None:
        if path.suffix.lower() not in (".yaml", ".yml"):
            raise ShapeError("no front matter between --- lines, so no order: map")
        block = text
    lines = block.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"^order\s*:", l)), None)
    if start is None:
        raise ShapeError("no order: map in the front matter")
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip() and not lines[i].startswith((" ", "\t")) and not lines[i].startswith("#")), len(lines))
    data = parse_block("\n".join(lines[start:end]))
    order = data.get("order")
    if order is None:
        return {}
    if not isinstance(order, dict):
        raise ShapeError("order: is not a map of field: value")
    return order


def empty(v) -> bool:
    return v is None or (isinstance(v, (str, list)) and not (v.strip() if isinstance(v, str) else v))


def as_paths(v) -> list[str]:
    return [str(x) for x in (v if isinstance(v, list) else [v]) if x is not None]


def extension(s: str) -> str:
    s = re.sub(r"[?#].*$", "", s.strip())
    return Path(s).suffix.lower().lstrip(".")


def find_file(s: str, base: Path) -> Path | None:
    s = s.strip()
    if not s or re.match(r"^[a-z]+://", s):
        return None
    for p in (Path(s), base / s):
        try:
            if p.is_file():
                return p
        except OSError:
            pass
    return None


def minutes_of(p: Path) -> float | None:
    """A recording's length in minutes: a .wav by Python itself, anything else by ffprobe when it is installed."""
    if p.suffix.lower() == ".wav":
        try:
            with wave.open(str(p), "rb") as w:
                return w.getnframes() / float(w.getframerate()) / 60
        except (wave.Error, EOFError, OSError):
            pass
    probe = shutil.which("ffprobe")
    if probe:
        out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                             capture_output=True, text=True)
        try:
            return float(out.stdout.strip()) / 60
        except ValueError:
            return None
    return None


def number(v) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    return None


def check_order(fields: dict, order: dict, base: Path) -> tuple[list[str], list[str]]:
    """(the reasons the order is refused, the limits that could not be checked)."""
    refused, unchecked = [], []
    for k in order:
        if k not in fields:
            refused.append(f"{k}: not a field in the form; the ordering agent adds nothing")
    for k, spec in fields.items():
        v = order.get(k)
        if empty(v):
            if spec.get("required"):
                refused.append(f"{k}: required, and missing ({spec.get('what', '')})")
            continue
        if "max_chars" in spec:
            n = len(v if isinstance(v, str) else (", ".join(map(str, v)) if isinstance(v, list) else str(v)))
            if n > spec["max_chars"]:
                refused.append(f"{k}: {n} characters, the most is {spec['max_chars']} ({spec.get('source')}, {spec.get('date')})")
        if "one_of" in spec:
            allowed = [str(x) for x in spec["one_of"]]
            for x in (v if isinstance(v, list) else [v]):
                if str(x) not in allowed:
                    refused.append(f"{k}: {x!r} is not one of {', '.join(allowed)}")
        if "format" in spec:
            fm = spec["format"]
            allowed = [str(x).lower().lstrip(".") for x in (fm if isinstance(fm, list) else [fm])]
            for s in as_paths(v):
                ext = extension(s)
                if ext not in allowed:
                    refused.append(f"{k}: {s!r} is {('.' + ext) if ext else 'without an extension'}, "
                                   f"the form allows {', '.join(allowed)}")
        for lim, unit in (("max_mb", "MB"), ("max_minutes", "minutes")):
            if lim not in spec:
                continue
            for s in (v if isinstance(v, list) else [v]):
                n = number(s)
                if n is None:
                    p = find_file(str(s), base)
                    if p is None:
                        unchecked.append(f"{k}: {lim} not checked, {str(s)!r} is not a file found here")
                        continue
                    n = p.stat().st_size / MB if lim == "max_mb" else minutes_of(p)
                    if n is None:
                        unchecked.append(f"{k}: {lim} not checked, the length of {p.name} cannot be read here "
                                         "(a .wav is read by Python; anything else needs ffprobe)")
                        continue
                if n > spec[lim]:
                    refused.append(f"{k}: {n:.1f} {unit}, the most is {spec[lim]} ({spec.get('source')}, {spec.get('date')})")
    return refused, unchecked


# ---------- where ----------

def pick_source(arg: str | None, heim: str | None, here: Path = HEIM_SOURCE) -> Path:
    """The agents source to work in: this tool's own (agents/heim) by default; `own` is the Heim's own source
    (the floor plan's agents folder and own_source, default local); else the folder given. Run from a synced copy
    (its folder has `.source`, so it is a Heim and not HeimAI-Dev), the default is `own`: a worker an agent writes
    for work it repeats lands in the repo it works in, never in the copy the next sync replaces (Mårten, 2026-12-17)."""
    if not arg and (here / ".source").exists():
        arg = "own"
    if not arg:
        return here
    if arg == "own":
        f = floor.load(heim=heim)
        own = str(f.config.get("own_source") or "local").strip("/")
        if f.agents is None:
            raise floor.FloorError("the floor plan names no agents folder")
        return f.agents / own
    p = Path(arg).resolve()
    if not p.is_dir() and not p.parent.is_dir():
        raise floor.FloorError(f"{arg}: neither it nor its parent is a folder")
    return p


def template_dir(source: Path) -> Path:
    own = source / "templates" / "worker"
    return own if (own / "worker.md").is_file() else floor.templates_dir(__file__) / "worker"


def worker_dir(worker: str, source: Path) -> Path:
    p = Path(worker)
    if (p / "worker.md").is_file():
        return p.resolve()
    return source / "workers" / worker


def as_list(s: str | None) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def yaml_list(items: list[str]) -> str:
    return "[" + ", ".join(items) + "]"


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def lint(source: Path, name: str) -> int:
    """The structure check: capability-lint on the worker. Prints its findings; returns the error count."""
    sys.path.insert(0, str(HERE.parent / "capability-lint"))
    try:
        import lint as capability_lint  # type: ignore
    except Exception as e:  # noqa: BLE001
        print(f"Structure check skipped: capability-lint could not be loaded ({e}).")
        return 0
    c = capability_lint.catalog.scan(source.parent)
    res = capability_lint.check(c, f"{source.name}/workers/{name}")
    errors = sum(1 for r in res if r["level"] == "error")
    print(f"Structure check (capability-lint --only {source.name}/workers/{name}): "
          f"{errors} errors, {len(res) - errors} warnings.")
    for r in res:
        print(f"  {r['level']:<7} {r['rule']:<20} {r['message']}  ({r['path']}{':' + str(r['line']) if r['line'] else ''})")
    return errors


def print_needed(texts: dict[str, str]) -> None:
    left = [(f, m) for f, t in texts.items() for m in NEEDED.findall(t)]
    if left:
        print(f"Still [needed] ({len(left)}):")
        for f, m in left:
            print(f"  {f}: {m}")


# ---------- commands ----------

def fill(text: str, values: dict[str, str]) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def cmd_new(a) -> int:
    if not NAME.match(a.name):
        print(f"Error: {a.name!r} is not a worker name: kebab-case English, the domain or channel and the action "
              "(resolve-editor, instagram-reader, develop-now)", file=sys.stderr)
        return 2
    if not MODEL.match(a.model):
        print(f"Error: {a.model!r} is not a model name (haiku, sonnet, opus, fable, or a full model id)", file=sys.stderr)
        return 2
    if a.max_turns is not None and a.max_turns < 1:
        print("Error: --max-turns is a whole number above 0", file=sys.stderr)
        return 2
    source = pick_source(a.source, a.heim)
    tpl = template_dir(source)
    missing = [n for n in FILES if not (tpl / n).is_file()]
    if missing:
        print(f"Error: the worker template at {tpl} lacks {', '.join(missing)}", file=sys.stderr)
        return 2
    target = source / "workers" / a.name
    if target.exists():
        inside = sorted(c.name + ("/" if c.is_dir() else "") for c in target.iterdir()) if target.is_dir() else []
        print(f"Refused: {rel(target)} already exists; nothing written.")
        print("  It holds: " + (", ".join(inside) if inside else "(empty)"))
        return 1

    expensive = any(x in a.model.lower() for x in EXPENSIVE)
    if a.max_turns is not None:
        turns = f"max_turns: {a.max_turns}\n"
    elif expensive:
        turns = 'max_turns: "[needed: a ceiling on its steps, since it runs on an expensive model]"\n'
    else:
        turns = ""
    tools, used_by = as_list(a.tools), as_list(a.used_by)
    values = {"name": a.name, "title": " ".join(w.capitalize() for w in a.name.split("-")), "model": a.model,
              "max_turns": turns, "skills": yaml_list(as_list(a.skills)),
              "tools": yaml_list(tools) + ("" if tools else "  # [needed: its tools: Heim tools, or read, edit, write, shell, git, web-search, web-fetch]"),
              "used_by": yaml_list(used_by) + ("" if used_by else "  # [needed: the agents that send it orders]"),
              "date": dt.date.today().isoformat()}
    texts = {n: fill((tpl / n).read_text(encoding="utf-8"), values) for n in FILES}
    _, form_errors = parse_form(texts["order.md"], a.name)
    if form_errors:
        print("Error: the template's order.md does not parse: " + "; ".join(form_errors), file=sys.stderr)
        return 2

    print(f"Source:   {source}")
    print(f"Template: {tpl}")
    print(f"{'Writing' if a.yes else 'Would write'} {rel(target)}/:")
    for n in FILES:
        print(f"  {n}")
    if not a.yes:
        print("\n--- worker.md ---\n" + texts["worker.md"].split("\n---", 2)[0].rstrip() + "\n---")
        print_needed(texts)
        print("\nNothing written: add --yes to write it.")
        return 0

    target.mkdir(parents=True)
    for n in FILES:
        p = target / n
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("x", encoding="utf-8", newline="\n") as fh:
            fh.write(texts[n])
        print(f"  wrote    {rel(p)}")
    floor.stamp(target, "worker.py new", "worker")
    print_needed(texts)
    lint(source, a.name)
    return 0


def cmd_order(a) -> int:
    source = pick_source(a.source, a.heim)
    wd = worker_dir(a.worker, source)
    if not (wd / "worker.md").is_file():
        print(f"Error: no worker at {rel(wd)} (no worker.md)", file=sys.stderr)
        return 2
    target = wd / "order.md"
    if target.exists():
        print(f"Refused: {rel(target)} already exists; nothing written.")
        return 1
    tpl = template_dir(source) / "order.md"
    name = wd.name
    text = fill(tpl.read_text(encoding="utf-8"),
                {"name": name, "title": " ".join(w.capitalize() for w in name.split("-")), "date": dt.date.today().isoformat()})
    print(f"{'Writing' if a.yes else 'Would write'} {rel(target)} from {rel(tpl)}")
    if not a.yes:
        print_needed({"order.md": text})
        print("\nNothing written: add --yes to write it.")
        return 0
    with target.open("x", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"  wrote    {rel(target)}")
    floor.stamp(target, "worker.py order", "order form")
    print_needed({"order.md": text})
    lint(wd.parent.parent, name)
    return 0


def cmd_check(a) -> int:
    source = pick_source(a.source, a.heim)
    wd = worker_dir(a.worker, source)
    form = wd / "order.md"
    if not form.is_file():
        print(f"Error: {rel(form)} does not exist: the worker has no order form (worker.py order {wd.name})", file=sys.stderr)
        return 2
    fields, errors = parse_form(form.read_text(encoding="utf-8"), wd.name)
    if errors:
        print(f"Error: {rel(form)} is not in the documented shape:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 2
    path = Path(a.order)
    if not path.is_file():
        print(f"Error: {a.order} is not a file", file=sys.stderr)
        return 2
    try:
        order = read_order(path)
    except (ShapeError, UnicodeDecodeError) as e:
        print(f"Refused: the order cannot be read: {e}")
        return 1
    refused, unchecked = check_order(fields, order, path.resolve().parent)
    if refused:
        print(f"Refused: the order does not fit {wd.name}'s form ({rel(form)}):")
        for r in refused:
            print(f"  - {r}")
        for u in unchecked:
            print(f"  ? {u}")
        return 1
    filled = sum(1 for k in fields if not empty(order.get(k)))
    print(f"Passes: the order fits {wd.name}'s form ({filled} of {len(fields)} fields filled).")
    for u in unchecked:
        print(f"  ? {u}")
    return 0


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description="Make a worker from the template, or check an order against its form (see tool.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="print, or with --yes write, a new worker from templates/worker/")
    n.add_argument("name")
    n.add_argument("--model", required=True)
    n.add_argument("--max-turns", type=int)
    n.add_argument("--skills")
    n.add_argument("--tools")
    n.add_argument("--used-by")
    o = sub.add_parser("order", help="print, or with --yes write, order.md from the template into a worker that has none")
    o.add_argument("worker")
    c = sub.add_parser("check", help="check a filled order against the worker's order.md")
    c.add_argument("worker")
    c.add_argument("order")
    for p in (n, o, c):
        p.add_argument("--source", help="the agents source (default: the one this tool lives in, or the Heim's own when run from a synced copy; own: the Heim's own)")
        p.add_argument("--heim", help="the Heim, for --source own (default: the nearest at or above here)")
    for p in (n, o):
        p.add_argument("--yes", action="store_true", help="write")
    a = ap.parse_args()
    try:
        return {"new": cmd_new, "order": cmd_order, "check": cmd_check}[a.cmd](a)
    except (OSError, floor.FloorError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
