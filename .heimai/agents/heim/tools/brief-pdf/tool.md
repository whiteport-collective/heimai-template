---
tool: brief-pdf
source: heim
owner: idun
used_by: [saga]
skills: [brief]
needs: Python 3.9+ with `markdown` and `PyMuPDF` (fitz), Google Chrome
version: 0.2.1
---

# Brief PDF

Makes PDFs of a brief folder to send to a client who wants to read, not edit (a client, 2026-12-05, translated: "PDF is great, so I can just read"). Built in a Saga session for one client; since 0.2.0 it works on any brief folder.

```
python build_pdfs.py <brief folder> <out folder> [--only FILE ...] [--name NAME] [--shrink] [--chrome PATH]
python shrink.py <in.pdf> <out.pdf> <zoom> <quality>   every page as a JPEG, for a PDF made some other way
python bullets.py <file.md> [...]                      every bullet with a capital letter and a full stop, in place
```

Examples, from the Heim's root:

```
python <tools>/brief-pdf/build_pdfs.py .heimai/brief ~/Downloads --only presentation.html --shrink
python <tools>/brief-pdf/build_pdfs.py .heimai/brief ~/Downloads --shrink
python <tools>/brief-pdf/build_pdfs.py .heimai/brief ~/Downloads --only projektplan.md term-sheet.md presentation.html --shrink
```

- **What it makes:** with no `--only`, the HTML presentation first (`presentation.html`, else the brief's `overview.html`) and then every document of the brief in its order: its `order:` in the Heim's `glass:`, else the suite's order (`brief.md`, `solution.md`, `design-system.md`, `marketing.md`, `keyword-analysis.md`, `term-sheet.md`), else an old number (`01-brief.md` … in a Heim not yet moved; no numbers in names, open-glass story 8.8 AC6), the deck's script and `README.md` left out. With `--only`, those files in that order. Each PDF is named `<n> <title> - <name>.pdf`: the number is its place in the set, the title the document's first `# ` heading ("Presentation" for the deck), the name the presentation's `<title>` or `--name`.
- **The documents:** `<mark>` and `[needed: …]` are dropped, relative links become plain text, and the Heim's `design-system/tokens.css` beside the brief folder (`03-design-system/` in a Heim not yet moved) gives the look. A4, printed through headless Chrome (`--print-to-pdf`).
- **The presentation:** print CSS makes every slide its own 1280×720 page, every slide visible and the navigation hidden.
- **`--shrink`:** every page drawn as a JPEG (zoom 1.0 for the deck, 1.6 for a document, quality 72), since the paper grain makes the raw deck about 50 MB. One client deck went from 52 MB to 0.9 MB, the whole brief of seven files to 4.6 MB (2026-12-05). The text in a shrunk PDF can no longer be selected.
- **Chrome** is looked for in the usual places on Windows, macOS and Linux; `--chrome` gives another.
- `bullets.py` leaves a line ending in a colon (a sub-list's intro) and table rows alone. It should also leave a line ending in a URL alone; today it adds a full stop after it.

## History

- 0.2.0 (2026-12-05): the document list, the order and the name as arguments instead of one client's; `--only` for one file, such as the deck alone; `--shrink` in the same run. Asked for when the owner wanted the updated deck as a PDF for a client.
- 0.1.0 (2026-12-05): moved from a Saga session's scratchpad.
