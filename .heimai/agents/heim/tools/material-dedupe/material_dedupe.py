"""Find what in newly fetched material the Heim already has, and what repeats within it.

    python material_dedupe.py --new <root>... [--existing-md <dir>...] [--existing-files <dir>...]
                              --report <out.md> [--json <out.json>] [--duplicate 0.8] [--overlap 0.4]

A new root holds files/ (the originals) and md/ (the markdown docs-to-md made); a root with neither
counts as both. Exact copies: same size, then the same SHA-256. A file under --existing-files is hashed
only when its size matches a new file, so little is read from a cloud drive. Text: 8-word shingles,
hashed with blake2b (stable across runs) and sampled 1 in 4; the share of a new document's shingles found
in another document: >= --duplicate a duplicate, >= --overlap an overlap. Reads only; writes the report
and the JSON. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

SHINGLE = 8
SAMPLE = 4
MIN_SHINGLES = 5
TEXT_EXT = {".md"}
FRONT = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)
WORD = re.compile(r"[^\W_]+")


def norm(p: Path | str) -> str:
    return str(Path(p).resolve()).replace("\\", "/")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def words(text: str) -> list[str]:
    text = FRONT.sub("", text, count=1)
    return WORD.findall(unicodedata.normalize("NFC", text).lower())


def stable_hash(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")


def shingles(ws: list[str]) -> set[int]:
    out = set()
    for i in range(len(ws) - SHINGLE + 1):
        h = stable_hash(" ".join(ws[i:i + SHINGLE]))
        if h % SAMPLE == 0:
            out.add(h)
    return out


def walk(root: str, exts: set[str] | None = None, skip: set[str] | None = None):
    for d, dirs, fs in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != ".git")
        for f in sorted(fs):
            p = norm(os.path.join(d, f))
            if skip and p in skip:
                continue
            if exts is None or os.path.splitext(f)[1].lower() in exts:
                yield p


def new_parts(root: Path) -> tuple[Path | None, Path | None]:
    files, md = root / "files", root / "md"
    if files.is_dir() or md.is_dir():
        return (files if files.is_dir() else None), (md if md.is_dir() else None)
    return root, root


def run(new: list[str], existing_md: list[str], existing_files: list[str], dup: float, ovl: float) -> dict:
    new_files: list[str] = []
    new_md: list[str] = []
    for r in new:
        files, md = new_parts(Path(r))
        if files:
            new_files += [p for p in walk(str(files)) if not (md == files and p.lower().endswith(".md"))]
        if md:
            new_md += [p for p in walk(str(md), TEXT_EXT) if os.path.basename(p) != "index.md"]
    new_set = set(new_files) | set(new_md)

    # 1. Exact copies: among the new, then against existing files of the same size.
    by_size: dict[int, list[str]] = defaultdict(list)
    for p in new_files:
        by_size[os.path.getsize(p)].append(p)
    hashes: dict[str, str] = {}

    def h(p: str) -> str:
        if p not in hashes:
            hashes[p] = sha256(p)
        return hashes[p]

    exact = []
    first: dict[str, str] = {}
    for p in sorted(new_files):
        if len(by_size[os.path.getsize(p)]) > 1:
            if h(p) in first:
                exact.append({"new": p, "same_as": first[h(p)], "where": "new"})
            else:
                first[h(p)] = p
    for root in existing_files:
        for q in walk(root, skip=new_set):
            try:
                s = os.path.getsize(q)
            except OSError:
                continue
            if s > 0 and s in by_size:
                hq = sha256(q)
                for p in by_size[s]:
                    if h(p) == hq:
                        exact.append({"new": p, "same_as": q, "where": "existing"})

    # 2. Text: the new markdown against itself and the existing markdown.
    index: dict[int, set[int]] = defaultdict(set)
    docs: list[tuple[str, str, set[int], int]] = []

    def add(path: str, where: str) -> None:
        try:
            ws = words(Path(path).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return
        sh = shingles(ws)
        docs.append((path, where, sh, len(ws)))
        for s in sh:
            index[s].add(len(docs) - 1)

    for root in existing_md:
        for p in walk(root, TEXT_EXT, skip=new_set):
            add(p, "existing")
    first_new = len(docs)
    for p in sorted(new_md):
        add(p, "new")

    documents = []
    for i in range(first_new, len(docs)):
        path, _, sh, n = docs[i]
        row = {"path": path, "words": n, "status": "unique", "closest": None, "where": None, "share": 0.0}
        if len(sh) < MIN_SHINGLES:
            row["status"] = "too-short"
            documents.append(row)
            continue
        counts: dict[int, int] = defaultdict(int)
        for s in sh:
            for j in index[s]:
                if j != i:
                    counts[j] += 1
        best = None
        for j, c in sorted(counts.items()):
            if docs[j][1] == "new" and j > i:
                continue  # a pair among the new is told once, on the later document
            score = c / len(sh)
            if best is None or score > best[1]:
                best = (j, score)
        if best:
            row["share"] = round(best[1], 2)
            if best[1] >= ovl:
                row.update(status="duplicate" if best[1] >= dup else "overlap",
                           closest=docs[best[0]][0], where=docs[best[0]][1])
        documents.append(row)

    counts = defaultdict(int)
    for d in documents:
        counts[d["status"]] += 1
    return {
        "made": dt.date.today().isoformat(),
        "by": "material-dedupe",
        "new": [norm(r) for r in new],
        "existing_md": [norm(r) for r in existing_md],
        "existing_files": [norm(r) for r in existing_files],
        "thresholds": {"duplicate": dup, "overlap": ovl, "shingle_words": SHINGLE, "sample": f"1 in {SAMPLE}"},
        "counts": {
            "documents": len(documents),
            "unique": counts["unique"], "duplicate": counts["duplicate"],
            "overlap": counts["overlap"], "too_short": counts["too-short"],
            "files": len(new_files), "exact_copies": len(exact),
            "exact_against_existing": sum(1 for e in exact if e["where"] == "existing"),
        },
        "exact": exact,
        "documents": documents,
    }


def report(res: dict) -> str:
    c = res["counts"]
    out = [
        "# Duplicates check", "",
        f"Made {res['made']} by material-dedupe. New: {', '.join(res['new'])}.", "",
        f"New documents: {c['documents']} · unique {c['unique']} · duplicate {c['duplicate']} · "
        f"overlap {c['overlap']} · too short to compare {c['too_short']}", "",
        f"New files: {c['files']} · exact copies {c['exact_copies']} (of which against existing files "
        f"{c['exact_against_existing']})", "",
        "## Exact file copies", "", "| New | Same as | Where |", "|---|---|---|",
    ]
    out += [f"| {e['new']} | {e['same_as']} | {e['where']} |" for e in res["exact"]]
    out += ["", "## Text duplicates and overlaps", "", "| New | Words | Status | Closest | Where | Share |",
            "|---|---|---|---|---|---|"]
    for d in sorted(res["documents"], key=lambda d: (d["status"], d["path"])):
        if d["status"] in ("duplicate", "overlap"):
            out.append(f"| {d['path']} | {d['words']} | {d['status']} | {d['closest']} | {d['where']} | {d['share']:.2f} |")
    short = [d["path"] for d in res["documents"] if d["status"] == "too-short"]
    if short:
        out += ["", "## Too short to compare", ""] + [f"- {p}" for p in short]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Find duplicates of new material in what the Heim has (see tool.md).")
    ap.add_argument("--new", nargs="+", required=True, help="new roots: each with files/ and md/, or a plain folder")
    ap.add_argument("--existing-md", nargs="*", default=[], help="folders of markdown the Heim already has")
    ap.add_argument("--existing-files", nargs="*", default=[], help="folders of files the Heim already has")
    ap.add_argument("--report", required=True, help="the markdown report to write")
    ap.add_argument("--json", help="the JSON to write")
    ap.add_argument("--duplicate", type=float, default=0.8)
    ap.add_argument("--overlap", type=float, default=0.4)
    a = ap.parse_args(argv)
    missing = [r for r in a.new + a.existing_md + a.existing_files if not Path(r).is_dir()]
    if missing:
        print("not a folder: " + ", ".join(missing), file=sys.stderr)
        return 2
    if not 0 < a.overlap <= a.duplicate <= 1:
        print("need 0 < --overlap <= --duplicate <= 1", file=sys.stderr)
        return 2
    res = run(a.new, a.existing_md, a.existing_files, a.duplicate, a.overlap)
    Path(a.report).write_text(report(res), encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    c = res["counts"]
    print(f"documents {c['documents']}: unique {c['unique']}, duplicate {c['duplicate']}, overlap {c['overlap']}, "
          f"too short {c['too_short']}; exact file copies {c['exact_copies']} ({c['exact_against_existing']} against existing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
