---
tool: image-to-glass
used_by: [idun, saga, freya, mimir, viska]
skills: [images-in-documents, media-export]
needs: Python 3.10+, Pillow (python -m pip install pillow; pillow-heif for HEIC), git; the GitHub CLI or GITHUB_TOKEN to put files in R2
version: 0.1.1
---

# image-to-glass

One image of a document, handled the one way every Heim handles it (Mårten via Saga, 2026-12-09, open-glass story 7.20): the **original** to the Heim's drive, the **glass version and thumbnail** to R2, and the **image block** printed for the document. The importers [docs-to-md](../docs-to-md/tool.md) and [site-to-md](../site-to-md/tool.md) call the same code, so an image added by hand and one imported is the same. The judgment (alt text, when to use it) is the [images-in-documents](../../skills/images-in-documents/SKILL.md) skill.

## Command

```bash
python agents/heim/tools/image-to-glass/image_to_glass.py <image> --doc <document.md> [--alt "…"] [--caption "…"] [--name <name>]
    [--originals <folder>] [--storage <address>] [--repo <owner/repo>] [--staging <folder>] [--dry]
```

In HeimAI-Dev, until the release: `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/image-to-glass/image_to_glass.py`. Install once: `python -m pip install pillow`.

- **`--doc`** is the document the image belongs in, inside the Heim's git repo: its repo path decides every address. A document `a/b/x.md` keeps its images at `a/b/x/`; an `index.md` keeps them beside it.
- **`--originals`** is the Heim's drive folder on this computer (`storage.originals:` names it, the person's own Heim maps it per computer); else the environment variable `HEIM_ORIGINALS`. None: the tool stops and says so.
- **`--storage`** is the storage Worker, else `storage.previews:` in the nearest floor plan. None: the glass version stays in the staging folder (default: the temp folder's `heim-glass/`), the block is still written, and the glass shows the link to the original (story 7.8 AC2). Run again with a Worker and the files go up.
- **`--dry`** says what would be made and where, and writes and sends nothing.

## What it does

1. Reads the image (JPEG, PNG, WebP, GIF, TIFF, BMP, and HEIC with `pillow-heif`), turns it as its EXIF orientation says, and takes a hash (12 hex of SHA-256) of the file.
2. **Original:** copies the file, byte for byte, to `<originals>/<the document's image folder>/<name>.<ext>`. An existing file there with the same hash is left; with a different one the new name gets `-<hash>` and the old file is never touched.
3. **Glass version** `<name>.glass.webp` (longest side 2000 px, never enlarged, WebP q82) and **thumbnail** `<name>.thumb.webp` (480 px), made new; the camera's metadata, GPS included, is not carried over.
4. **R2:** both put at the same repo path under the bucket's `<owner>/<repo>/` through the storage Worker (`POST /sign`, the person's GitHub token; write access to the repo is all it asks). Only these two files, only `image/webp`; the original never goes.
5. Prints the block.

## The block

One line, a Pandoc image with attributes (4.9 marks blocks the same way, so an agent and the glass write the same line). Paths are from the document's own folder; the drive and R2 mirror them from the repo's root.

```markdown
![Turbines at the coast](vind/turbines.glass.webp){caption="Taken from the road" original="vind/turbines.jpg" thumb="vind/turbines.thumb.webp" sha="0f3a9c2b17de" size="6000x4000"}
```

`original`, `thumb` and `sha` are always there, and only this tool writes them: `sha` and `original` are what `rule-check` reads to know a tool made the image. Changing the alt text or the caption by hand is fine; the glass does it too.

## Formats for a channel

`export.py` makes the files a channel needs from the same original, the way [media-export](../../skills/media-export/SKILL.md) does for photos:

```bash
python agents/heim/tools/image-to-glass/export.py <document.md> [--image <name>] --channel web --channel social-square [--originals <folder>] [--dry]
```

Channels: `web` (fits 1600 x 1600), `social-square` (1080 x 1080, cropped to fill), `social-portrait` (1080 x 1350, cropped to fill), or `<name>=<W>x<H>[:cover|fit]` for what the client's channels file asks. JPEG q88, no camera metadata. Files go to `<drive>/<the document's image folder>/export/<channel>/<name>-<channel>-<nn>.jpg`, never into git or R2, and never over an earlier export (the next number is taken). It reads the original only; a warning says when the drive's file is no longer the one the block was made from. Publishing is the person's yes.

## What it does not do

- **SVG, video and a corrupt image:** refused for that image (exit 2 from the command; an importer lists it and goes on). A video keeps its original in the drive and a review copy in R2 by the Viska Studio publish script.
- **`storage.originals.placed:`** (a folder whose originals lie elsewhere than its mirrored path) is not read yet; images go to the mirrored path.
- **Does not create the bucket or the Worker.** Without them the files wait in the staging folder.
- **A Google Doc** is not read here: export it and use docs-to-md.

## Side effects

Writes the original (once) and the glass files; sends the two glass files to R2 when a Worker is known, with the person's GitHub token read from `GITHUB_TOKEN` or `gh auth token`, never printed. Safe to retry: the same image gives the same names and the same bytes. Exit 0 done, 2 the image or the setup was refused (the message says which).

## Tests

`python -m unittest discover -s agents/heim/tools/image-to-glass`: the original byte for byte in the drive, the sizes, never over a different original, one file for a repeated image, `index.md`, the dry run, the refusals, the Worker address, the upload of only the two glass files, the export, a `.docx` and a small site through the importers, and the `rule-check` finding.
