---
tool: docs-to-md
used_by: [saga]
skills: [images-in-documents]
tools: [image-to-glass]
needs: Python 3.10+, python-docx, pymupdf, pillow (image-to-glass)
version: 0.2.0
copied_from: a script made for a client's research folder on 2026-12-08, made general and in English on 2026-12-09
---

# docs-to-md

Turns a Google Drive folder download (a zip of `.docx`, `.pdf` and `.md` files) into markdown: one file per document, the folder structure kept, front matter and an index. Use it to read what a person keeps in a Drive folder (articles, notes, minutes) as text.

## Command

```bash
python -I agents/heim/tools/docs-to-md/docs_to_md.py <zip> <out folder> [--title "<index heading>"] [--lang xx]
    [--originals <the Heim's drive folder>] [--storage <address>] [--staging <folder>] [--dry] [--no-images]
```

In HeimAI-Dev, until the release: `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/docs-to-md/docs_to_md.py`. Install once: `python -m pip install python-docx pymupdf pillow`. `<out folder>` must lie inside the Heim's git repo, since the drive and R2 mirror the repo's paths. `--originals` (else `HEIM_ORIGINALS`) is the Heim's drive folder on this computer; without one the tool stops before writing, so no image is lost silently (`--no-images` converts the text only).

How to get the zip: in Google Drive, right-click the folder and choose Download. Drive converts each Google Doc to `.docx` and zips the folder.

## What it does

- Reads each file in the zip: `.docx` (headings, lists and tables become markdown), `.pdf` (the text of each page), `.md` (as it is).
- Writes `<out>/<folders as slugs>/<title slug>.md`, dropping the zip's top folder. Two documents with one title get `-2`, `-3`.
- Front matter: `title` (the file name; for an "Untitled document" its first line), `source` (the path in the zip), `modified` (the date in the zip), `lang` (guessed from common words in Swedish, English, German, French and Spanish, `unknown` when none fits; `--lang` sets it for all), `kind` (`docx`, `pdf` or `md`).
- Writes `<out>/index.md`: a table of every document with words and language, and the files that were not converted. `--title` is its heading.
- **Every image is kept** (open-glass story 7.20): each picture in a `.docx` (where its paragraph stood, with its alt text) and each picture of 120 px or more in a `.pdf` (after its page, once per picture) goes through [image-to-glass](../image-to-glass/tool.md): the original to the Heim's drive at `<the document's path without .md>/`, the glass version and thumbnail to R2 (else the staging folder), an image block in the text. A picture that cannot be made is listed in `index.md` under Images. The word count leaves the blocks out.
- Existing output files are overwritten, so a second run is the same as the first; a run over text imported without images fills them in.

## What it does not do

- **A Google Doc must be exported, not downloaded as a link:** a Doc is not a file. Download the folder (it exports Docs to `.docx`), or in a Doc choose File, Download, Microsoft Word. A shortcut or a `.gdoc` file in the zip is listed as not converted.
- **Sheets, slides, loose image files and every other file type** are listed under "Not converted" and not read.
- **A scanned PDF** has no text layer, so it comes out empty; read it as pages with [document-scan](../document-scan/tool.md).
- **A document that needs a login** never gets here: the person downloads the zip.
- Comments, tracked changes and footnotes in a `.docx` are not kept, and neither is a picture inside a table cell.

## Side effects

Reads the zip, writes only in `<out folder>`; the zip itself is never copied there. No network, no keys. Safe to retry. The `-I` flag keeps a stray `docx.py` or `fitz.py` in the current folder from being imported instead of the package.

Tried with images on 2026-12-09 in the tests of image-to-glass (a `.docx` with a picture between two paragraphs: the block stands between them, the original in the drive, the glass files staged). Tried on 2026-12-09 on a small zip (a `.docx` in a subfolder, a `.md` and a `.png`): two documents converted, the `.png` listed as not converted, the subfolder kept.
