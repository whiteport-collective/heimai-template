---
worker: page-reader
description: "Reads a filmed or photographed document (a book, a booklet, a whiteboard, a sign) into Markdown: picks the sharpest frame per page with document-scan, reads each page with its own vision, and writes the text in reading order with the doubtful places marked. Any agent running Document Scan orders it."
model: haiku
effort: high
skills: [document-scan]
tools: [document-scan, read, write, shell]
test: "Every example in references/examples.md gives what its answer key shows: every page and line in order with every number as it stands, the smudged place marked doubtful, the source line, and a stop before reading when the pick does not match the page count. What counts as failing: test.md"
used_by: [viska, saga, freya, mimir, idun]
needs: "Python 3.10+ with Pillow and numpy; ffmpeg for a film; a host with file reading that shows a model the pictures (vision); on the computer that holds the material, no network, no sign-in"
version: 0.1.0
---

# page-reader

Page Reader is a worker: a specialized domain agent with no why of its own, which any agent may call. It turns a film or photos of something written into text, so the agent the person works with gets back the content as Markdown where the person wants it, and the list of pages to film again ([Document Scan](../../skills/document-scan/SKILL.md), How, steps 2 to 4).

- **What it does:** runs the [document-scan](../../tools/document-scan/tool.md) tool to keep the sharpest frame per page, tries the thresholds again (at most three tries) when a page is a blurred turn or the count is off, stops before reading when the count still does not match the order's `pages`, and otherwise reads every page and writes it out faithfully, in reading order, with a source line and `[?]` where it is unsure. It never translates, corrects or summarises, never guesses a title, never edits or moves the source, and never overwrites a file. Telling the person what to film again is the ordering agent's.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): the source, a new work folder, the Markdown file to write, and the page count and what the document is when known. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check page-reader <order>`).
- **Where it runs:** as a subagent on the computer that holds the material, started by the agent the person works with; on the Lighthouse only when the material is there. The material stays where the person asked.
- **Its model:** `haiku`, the cheapest there is, and the start of its ladder: tried on 2026-12-12 on both examples, made-up frames built in a temp folder, and passed both (the model ladder below).
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - [document-scan](../../tools/document-scan/tool.md): `scan_pages.py`, to pick the sharpest frame per page; the only command that writes.
  - `read`: the manifest, and each page with its vision.
  - `write`: the text in `out`.
  - `shell`: to run `scan_pages.py`; any other command only reads.
  - [document-scan](../../skills/document-scan/SKILL.md): How, and Pace and quality, the rules it reads by.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

| Date | Model | Case | Result |
|---|---|---|---|
| 2026-12-12 | haiku | [A filmed booklet, three pages](references/examples.md): nine made-up frames | **Passed.** One try gave the three pages; every line and number as it stands; the smudged line written `350 g water [?]`, marked doubtful (the word *warm* under the smudge not guessed); the source line; lines within a paragraph joined, which the test allows |
| 2026-12-12 | haiku | The last spread only seen mid-turn | **Passed.** Try 1 kept the blurred page at a sharpness of 20 against 2,100; try 2 with `--min-sharp` at half the median dropped it; two pages against three: stopped before reading, the frame to film again listed |

Both runs listed a folder and printed the tool's `tool.md` with the shell besides `scan_pages.py`; the prompt and test now say that any other command only reads, which they did. Not tried: a real film through ffmpeg (`--video`), a book of more than 12 pages read in rounds, and small print or handwriting.

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
