---
tool: site-to-md
used_by: [saga]
skills: [images-in-documents]
tools: [image-to-glass]
needs: Python 3.10+, requests, beautifulsoup4, markdownify, pillow (image-to-glass)
version: 0.2.0
copied_from: a script made for a client's research folder on 2026-12-08, made general and in English on 2026-12-09
---

# site-to-md

Mirrors a public site to markdown: it reads the site's `sitemap.xml`, fetches each page, and writes one file per page with front matter and an index. Use it to read a whole site as text (a site analysis, a brief's research, a content inventory) instead of browsing it page by page.

## Command

```bash
python agents/heim/tools/site-to-md/site_to_md.py <site root url> <out folder> [--delay 0.6] [--again]
    [--originals <the Heim's drive folder>] [--storage <address>] [--staging <folder>] [--dry] [--no-images]
```

In HeimAI-Dev, until the release: `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/site-to-md/site_to_md.py`. Install once: `python -m pip install requests beautifulsoup4 markdownify pillow`. `<out folder>` must lie inside the Heim's git repo (the drive and R2 mirror its paths); `--originals` (else `HEIM_ORIGINALS`) is the Heim's drive folder on this computer, and without one the tool stops before fetching, so no image is lost silently (`--no-images` mirrors the text only).

## What it does

- Takes every `<loc>` in `<root>/sitemap.xml` and skips the paths `robots.txt` disallows.
- Writes `<out>/<slug>.md` per page: the slug is the URL path with `/` as `--`. The home page is `startsida.md`, since `index.md` is the list.
- Front matter: `url`, `title`, `fetched` (the date), `lang` (the page's `<html lang>`, `unknown` without one). The body is the page's `<main>` (or `<body>`) as markdown, without scripts, navigation, footer, cookie and cart blocks. Its images are kept (below). Links to `.pdf`, `.doc(x)` and `.ppt(x)` files are listed at the end under "Documents the page links to", so they can be fetched on their own.
- Writes `<out>/index.md`: a table of every page with title and size, and the pages that could not be fetched.
- **Every image in the body is kept** (open-glass story 7.20) through [image-to-glass](../image-to-glass/tool.md): the original to the Heim's drive at `<the page's path without .md>/`, the glass version and thumbnail to R2 (else the staging folder), an image block where the image stood, with its alt text and the caption of its `<figure>`. The tool fetches the largest version the page offers: the image a link points to, else the biggest of `srcset`, with WordPress's `-300x200` resized name tried first as its full-size name. Tracking pixels (under 20 px), `data:` images and SVG are left out; a picture that cannot be fetched or made is listed in `index.md` under Images.
- **Resumes:** a page already on disk is skipped, so a stopped run is started again with the same command. Delete a file, or add `--again`, to fetch pages anew (a second run over text mirrored without images).
- `--delay` seconds between requests (default 0.6): keep it polite.

## What it does not do

- **Pages that need a login, or answer 403,** are listed under "Could not be fetched" and not written. The tool does not log in or pretend to be a person; take those pages by hand or ask the owner for an export.
- **A site without a `sitemap.xml`** gives no pages (a sitemap index that points to other sitemaps is not followed either); give the page list some other way.
- **Pages built by script in the browser** come out empty or thin: it reads the HTML the server sends.
- It keeps no layout, only the text, the links and the images.
- It reads only public pages. A Google Doc is not a page: export it and use [docs-to-md](../docs-to-md/tool.md).

## Side effects

Writes in `<out folder>`, the drive's originals folder and the staging folder; one request every `--delay` seconds to the site, a request per image. No keys of its own (R2 uses the person's GitHub token, as image-to-glass says). Safe to retry.

Tried on 2026-12-09 on a small public site: 84 pages, none failed, and a second run did not fetch anything again.
