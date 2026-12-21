---
name: document-scan
source: heim
owner: all
description: "Reads the text and content out of a photo or film of a document: a book, a spread, a whiteboard, a sign, slides on a screen. The person films or photographs it, the agent picks the sharpest frame per page, reads it itself and writes the content out as text. Use when someone has photographed or filmed something written and wants it as text in the repo, or says \"scan this in\" (\"skanna in\"), \"read the book\" (\"läs av boken\"), \"what does it say in the pictures\" (\"vad står det på bilderna\")."
used_by: [viska, saga, freya, mimir, idun]
version: 0.1.1
copied_from: northwind-kommunikation agents/northwind/skills/skanna-dokument (2026-11-20); a shared skill any agent uses, the script a tool of its own
tools: [heim/document-scan]
workers: [heim/page-reader]
---

# Document scan: text out of pictures and film

Turns a photo or a film of something written into text. The tool [document-scan](../../tools/document-scan/tool.md) extracts frames and keeps the sharpest per page; the reading is the agent's own, with its own vision: it reads the chosen frames and writes down what they say.

A film panned over a book gives many near-identical frames, and about a third are motion blur. The tool groups the frames that show the same spread and keeps the sharpest of each, so the agent reads **one clean frame per page** instead of three half-blurred ones.

**Done means:** the content is text in the repo, in reading order, with its source and date, and the person knows which pages may need filming again.

## When

- The person has photographed or filmed a book, a document, a whiteboard or a sign and wants the text.
- A source exists only on paper and is to go into the repo as text.
- Not for screenshots of files that already exist digitally: take the source then.

## How

1. **The material.** A film that pans over the spreads, or stills, one photo per spread. Stills are sharpest; a film should hold each spread still for a couple of seconds, or the frame is blur.
2. **Pick the pages** with the tool: one sharp frame per page into a work folder, with a `manifest.json`. The thresholds depend on how the film was taken and are set per film; the tool says how. Check that the page count matches before reading.
3. **Read.** Read each `page_NN.jpg` and write the text faithfully, in reading order. Pictures, colour plates and headings are noted briefly so the structure shows.
4. **Write out.** Save the text as markdown where it belongs (in the project, or in the person's folder), with a line on the source (the film or photos) and the date. It is a machine reading: names and words can be wrong, so mark the doubtful places.

## Pace and quality

- Extraction is quick. Reading takes about 8 to 12 frames a round, and every frame costs context, so the limit is context, not time.
- **Sharpness is the bottleneck.** Panning blurs; the tool drops the blurred groups, but a page filmed only in the middle of a turn cannot be rescued. Ask the person to film that spread again, or photograph it.
- What is read is the person's material: keep it where they asked, and nothing from it goes outside the repo.
