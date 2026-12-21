---
tool: material-dedupe
source: heim
owner: all
used_by: [viska, saga]
skills: []
needs: Python 3.10+ (standard library only)
version: 0.1.0
copied_from: a script written for a client's Drive rescue on 2026-12-15 (it found real duplicates of research the Heim already had), made general with a stable hash and UTF-8 output
---

# material-dedupe

Finds what in newly fetched material the Heim already has, and what repeats within the new material itself, before anything is sorted or moved in. Run it after [drive-rescuer](../../workers/drive-rescuer/worker.md) (or any download with markdown beside it) and before [material-sorter](../../workers/material-sorter/worker.md), which reads its JSON. Reads only; it moves and deletes nothing.

## Command

```bash
python -P agents/heim/tools/material-dedupe/material_dedupe.py --new <root>... \
    [--existing-md <dir>...] [--existing-files <dir>...] \
    --report <out.md> [--json <out.json>] [--duplicate 0.8] [--overlap 0.4]
```

In HeimAI-Dev, until the release: `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/material-dedupe/material_dedupe.py`.

- **`--new`:** each root holds `files/` (the originals) and `md/` (the markdown from [docs-to-md](../docs-to-md/tool.md)), as drive-rescuer leaves them; a root with neither counts as both (its `.md` files as text, every other file as a file). docs-to-md's own `index.md` is never compared.
- **`--existing-md`:** folders of markdown the Heim already has (the brief's research, the site's content, the arguments).
- **`--existing-files`:** folders of files the Heim already has, a cloud drive's folder too.
- `.git` folders are skipped, and a path under a new root is never compared with itself, so an existing folder may hold the new roots.

## What it does

1. **Exact copies.** New files of the same size are hashed with SHA-256; two that match are one copy (`where: new`). A file under `--existing-files` is hashed only when its size matches a new file, so little is read from a cloud drive that streams on demand (`where: existing`).
2. **Text.** Each document's words (front matter left out, lowercased, Unicode letters and digits) are cut into 8-word shingles, hashed with BLAKE2b (the same on every run and machine, unlike Python's own `hash()`) and sampled 1 in 4. A new document's share is the part of its shingles found in its closest other document, existing or new: `--duplicate` (0.8) or more is a **duplicate**, `--overlap` (0.4) or more an **overlap**, below that **unique**; fewer than 5 sampled shingles (about 20 words) is **too-short**. A pair among the new is told once, on the later document by path, so the earlier stays unique.
3. Writes the report, prints one line of counts (UTF-8 on Windows too), and writes the JSON when `--json` is given.

## The JSON

```json
{"made": "2026-12-15", "by": "material-dedupe", "new": [...], "existing_md": [...], "existing_files": [...],
 "thresholds": {"duplicate": 0.8, "overlap": 0.4, "shingle_words": 8, "sample": "1 in 4"},
 "counts": {"documents": 0, "unique": 0, "duplicate": 0, "overlap": 0, "too_short": 0,
            "files": 0, "exact_copies": 0, "exact_against_existing": 0},
 "exact": [{"new": "<path>", "same_as": "<path>", "where": "new | existing"}],
 "documents": [{"path": "<path>", "words": 0, "status": "unique | duplicate | overlap | too-short",
                "closest": "<path> | null", "where": "new | existing | null", "share": 0.0}]}
```

Paths are absolute with `/`. Every new document has a row in `documents`; material-sorter reads `status`, `closest` and `share` for its duplicate-of column.

## The report

A markdown page: the counts, the exact copies (`| New | Same as | Where |`), the duplicates and overlaps (`| New | Words | Status | Closest | Where | Share |`), and the documents too short to compare. The ordering agent shows it to the person with the placement proposal; a duplicate is a proposal to leave the new copy out, never a deletion.

## What it does not do

It reads no PDF or Word file as text (that is docs-to-md's work first), sees no near-copy of a picture or a film, and judges no meaning: two documents that say the same in different words are unique to it. An overlap is a pointer for the person, not a finding.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Written |
| 2 | A folder given does not exist, or the thresholds are not `0 < overlap <= duplicate <= 1` |

## Tests

`python -m unittest test_material_dedupe.py` in this folder: small made-up fixtures built in a temp folder (Swedish words, front matter, a docs-to-md `index.md`). They cover a duplicate of existing research, an overlap, a pair among the new told once, a document too short, exact copies among the new and against existing files, an existing folder that holds the new root, a plain folder as a root, the CLI's report and JSON in UTF-8, the same result under two different `PYTHONHASHSEED`s, and the refusal of a missing folder. Run on 2026-12-15: 6 tests, all pass.
