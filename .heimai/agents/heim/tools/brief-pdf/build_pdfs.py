"""PDFs of a brief folder, for a client who wants to read, not edit.

python build_pdfs.py <brief folder> <out folder> [--only FILE ...] [--name NAME] [--shrink] [--chrome PATH]

- Default: the HTML presentation first (presentation.html, else a brief's overview.html), then every document of
  the brief in its order: `order:` in the Heim's `glass:`, else the suite's codes (brief.md, solution.md, ...), else
  an old number (01-brief.md in a Heim not yet moved); the deck's script and README.md are left out (../brief/shape.py).
- --only: these files, in this order (a .md document or presentation.html).
- Files are numbered in the order they are made: "<n> <title> - <name>.pdf". The title is the document's
  first "# " heading ("Presentation" for the deck); the name is the presentation's <title>, or --name.
- --shrink: every page drawn as a JPEG, as shrink.py does, so the set fits a mail (1.0 72 for the deck,
  1.6 72 for a document). The text in a shrunk PDF can no longer be selected.
"""
import argparse, os, pathlib, re, shutil, subprocess, sys, tempfile

import markdown

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "brief"))
import shape  # noqa: E402

CSS = """
@page{size:A4;margin:22mm 20mm 22mm 20mm}
body{font-family:var(--font-body);color:var(--ink);background:#fff;font-size:11pt;line-height:1.5}
h1{font-family:var(--font-headline);font-weight:900;font-size:30pt;line-height:1.05;margin:0 0 14pt}
h2{font-family:var(--font-headline-sans);font-weight:800;text-transform:uppercase;font-size:17pt;margin:22pt 0 8pt;break-after:avoid}
h3{font-size:12.5pt;margin:14pt 0 6pt;break-after:avoid}
p,li{orphans:3;widows:3}
ul,ol{padding-left:18pt}
li{margin:3pt 0}
img{max-width:100%;height:auto;display:block;margin:10pt 0;break-inside:avoid}
table{border-collapse:collapse;width:100%;margin:8pt 0;font-size:10pt;break-inside:avoid}
th{text-align:left;border-bottom:2px solid var(--ink);padding:4pt 6pt 4pt 0}
td{border-bottom:1px solid #ccc;padding:4pt 6pt 4pt 0;vertical-align:top}
blockquote{margin:8pt 0;padding-left:12pt;border-left:3px solid var(--red)}
a{color:inherit;text-decoration:none}
"""

# The deck on paper: every slide its own 1280x720 page, every slide visible, no navigation.
PRINT = """<style>
@page{size:1280px 720px;margin:0}
html,body{height:auto!important;overflow:visible!important;background:#fff!important}
#stage{position:static!important;transform:none!important;width:1280px!important;height:auto!important;top:auto!important;left:auto!important}
.slide{position:relative!important;visibility:visible!important;inset:auto!important;width:1280px!important;height:720px!important;break-after:page;page-break-after:always}
#nav{display:none!important}
</style>"""

CHROMES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
]


def find_chrome(given):
    for c in ([given] if given else []) + CHROMES:
        if c and (os.path.exists(c) or shutil.which(c)):
            return c
    sys.exit("Google Chrome not found: pass --chrome <path>")


def clean_md(text):
    text = re.sub(r"</?mark>", "", text)
    text = re.sub(r"^\s*\[needed:[^\]]*\]\s*$", "", text, flags=re.M)
    text = re.sub(r"\[needed:[^\]]*\]", "", text)
    # Relative links become plain text; images and web links stay.
    return re.sub(r"(?<!!)\[([^\]]+)\]\((?!https?:)[^)]+\)", r"\1", text)


def title_of(md, fallback):
    m = re.search(r"^#\s+(.+?)\s*$", md, flags=re.M)
    return m.group(1).strip() if m else fallback


def print_pdf(chrome, html_path, pdf_path):
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--allow-file-access-from-files", "--virtual-time-budget=8000",
                    f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
                   check=True, capture_output=True)


def shrink(pdf_path, zoom, quality=72):
    import fitz
    doc = fitz.open(pdf_path)
    out = fitz.open()
    for page in doc:
        img = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).tobytes("jpeg", jpg_quality=quality)
        p = out.new_page(width=page.rect.width, height=page.rect.height)
        p.insert_image(p.rect, stream=img)
    doc.close()
    tmp = pdf_path.with_suffix(".shrunk.pdf")
    out.save(tmp, deflate=True)
    tmp.replace(pdf_path)


def main():
    ap = argparse.ArgumentParser(description="PDFs of a brief folder")
    ap.add_argument("brief", type=pathlib.Path)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--only", nargs="+", metavar="FILE")
    ap.add_argument("--name")
    ap.add_argument("--shrink", action="store_true")
    ap.add_argument("--chrome")
    a = ap.parse_args()

    brief, out = a.brief.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    chrome = find_chrome(a.chrome)
    base = brief.as_uri() + "/"
    deck = brief / "presentation.html"
    if not deck.exists() and (brief / "overview.html").exists():
        deck = brief / "overview.html"
    # the design system's tokens: design-system/ beside the brief folder, 03-design-system/ in a Heim not yet moved
    tokens = next((f"../{d}/tokens.css" for d in ("design-system", "03-design-system") if (brief.parent / d / "tokens.css").is_file()),
                  "../design-system/tokens.css")

    files = a.only or ([deck.name] if deck.exists() else []) + shape.suite_docs(brief, shape.glass_children(brief))
    name = a.name
    if not name and deck.exists():
        m = re.search(r"<title>(.*?)</title>", deck.read_text(encoding="utf-8"), flags=re.S)
        name = m.group(1).strip() if m else None

    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for n, f in enumerate(files, 1):
            src = brief / f
            if not src.exists():
                sys.exit(f"not found: {src}")
            if src.suffix == ".html":
                html = src.read_text(encoding="utf-8")
                html = html.replace("<head>", f'<head><base href="{base}">', 1)
                html = html.replace("</head>", PRINT + "</head>", 1)
                title, zoom = "Presentation", 1.0
            else:
                md = clean_md(src.read_text(encoding="utf-8"))
                title, zoom = title_of(md, src.stem), 1.6
                body = markdown.markdown(md, extensions=["tables", "sane_lists"])
                html = (f'<!DOCTYPE html><html lang="sv"><head><meta charset="UTF-8"><base href="{base}">'
                        f'<title>{title}</title><link rel="stylesheet" href="{tokens}">'
                        f"<style>{CSS}</style></head><body>{body}</body></html>")
            page = tmp / f"{n}.html"
            page.write_text(html, encoding="utf-8")
            pdf = out / (f"{n} {title}" + (f" - {name}" if name else "") + ".pdf")
            print_pdf(chrome, page, pdf)
            if a.shrink:
                shrink(pdf, zoom)
            print(f"ok  {pdf}  {pdf.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
