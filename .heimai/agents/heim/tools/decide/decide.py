#!/usr/bin/env python3
"""Point at a passage the person is to take a position on, beside the document, in .heimai/decide.yaml.

    add <document> --quote "the passage" [--note "a line from the agent"]

The entry holds the document's path from the repo's root (the nearest folder with .git, else the Heim's root)
and the passage as the person reads it. The quote must be found once in the document; the same passage twice
is skipped. Never edits the document. See tool.md and the guardrail proposals-are-marked.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor  # noqa: E402

DECIDE = ".heimai/decide.yaml"


def plain(text: str) -> str:
    """The text as the person reads it: no ** or #, links as their words (what the glass searches in)."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    return text.replace("**", "").replace("__", "").replace("`", "")


def repo_root(folder: Path) -> Path:
    for d in [folder.resolve(), *folder.resolve().parents]:
        if (d / ".git").exists():
            return d
    return floor.load(start=folder).root


def read_decide(path: Path) -> list[tuple[str, str]]:
    out, cur = [], {}
    if path.is_file():
        for ln in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r'^\s*-?\s*(path|quote):\s*("(?:[^"\\]|\\.)*"|.*?)\s*(?:\s#.*)?$', ln)
            if m:
                v = m.group(2)
                try:
                    v = json.loads(v) if v[:1] == '"' else v.strip("'")
                except ValueError:
                    pass
                if m.group(1) == "path" and ln.lstrip().startswith("-"):
                    cur = {"path": v}
                elif m.group(1) == "path":
                    cur["path"] = v
                else:
                    cur["quote"] = v
                    out.append((cur.get("path", ""), v))
    return out


def short(s: str, n: int = 60) -> str:
    return s if len(s) <= n else s[:n - 1] + "…"


def add(doc: Path, quote: str, note: str | None = None, name: str | None = None) -> int:
    if not doc.is_file():
        print(f"Error: {doc} is not a file", file=sys.stderr)
        return 2
    text = plain(doc.read_text(encoding="utf-8"))
    quote = " ".join(plain(quote).split())
    hits = " ".join(text.split()).count(quote)
    if not quote or hits != 1:
        print(f"Error: the quote must be found once in {name or doc.name}, as the person reads it (no **, # or link addresses); "
              f"found {hits} times", file=sys.stderr)
        return 2
    root = repo_root(doc.parent)
    rel = Path(os.path.relpath(doc.resolve(), root.resolve())).as_posix()
    target = root / DECIDE
    if (rel, quote) in read_decide(target):
        print(f"  skipped  {DECIDE}: {rel} already holds this passage")
        return 0
    entry = f"  - path: {rel}\n    quote: {json.dumps(quote, ensure_ascii=False)}\n"
    if note:
        entry += f"    note: {json.dumps(note, ensure_ascii=False)}\n"
    old = target.read_text(encoding="utf-8") if target.is_file() else ""
    lines = old.splitlines()
    if old:
        heads = [i for i, ln in enumerate(lines) if re.match(r"^passages:\s*$", ln)]
        if not heads:
            print(f"Error: {target} has no block 'passages:' list to add to", file=sys.stderr)
            return 2
        end = heads[0] + 1
        for i in range(heads[0] + 1, len(lines)):
            if lines[i].strip() and not lines[i][0].isspace() and not lines[i].startswith("-"):
                break
            if lines[i].strip():
                end = i + 1
        lines[end:end] = entry.rstrip("\n").split("\n")
        out = "\n".join(lines) + "\n"
    else:
        out = "passages:\n" + entry
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print(f"  wrote    {DECIDE}: {rel}, \"{short(quote)}\"")
    return 0


def main() -> int:
    floor.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("add", help="point at a passage the person is to take a position on")
    a_.add_argument("document", help="the document the passage is in")
    a_.add_argument("--quote", required=True, help="the passage as the person reads it; found once in the document")
    a_.add_argument("--note", help="a line from the agent")
    a = ap.parse_args()
    try:
        return add(Path(a.document), a.quote, a.note)
    except (OSError, floor.FloorError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
