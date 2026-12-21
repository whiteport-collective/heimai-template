"""Convert a Google Drive folder download (a zip of .docx, .pdf, .md) to markdown, one file per document.

Usage: python -I docs_to_md.py <zip> <out folder> [--title "<index heading>"] [--lang xx]
           [--originals <drive folder>] [--storage <address>] [--repo <owner/repo>] [--staging <folder>] [--dry] [--no-images]
Keeps the folder structure (the zip's top folder is dropped), writes front matter
(title, source, modified, lang, kind) and <out>/index.md. The zip itself is never written
to the out folder. Existing output files are overwritten. --lang forces the language.
Every image in a .docx or .pdf is kept through image-to-glass: the original to the Heim's drive (--originals, else
HEIM_ORIGINALS), the glass version to R2, an image block where it stood. <out> must be inside the Heim's git repo.
"""
import argparse
import datetime
import io
import pathlib
import re
import sys
import unicodedata
import zipfile

import docx
import pymupdf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "image-to-glass"))
import image_to_glass as glass  # noqa: E402

MARK = "\x00IMG{}\x00"
MARK_RE = re.compile(r"\x00IMG(\d+)\x00")
MIN_PDF_IMAGE = 120      # pixels; smaller pictures in a PDF are rules, bullets and logos, not content

STOP = {
    "sv": (" och ", " att ", " det ", " är ", " som ", " för "),
    "en": (" the ", " and ", " of ", " is ", " that ", " for "),
    "de": (" und ", " der ", " die ", " nicht ", " ist ", " das "),
    "fr": (" et ", " le ", " les ", " des ", " est ", " pour "),
    "es": (" y ", " el ", " los ", " que ", " es ", " para "),
}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:90] or "document"


def detect_lang(text):
    t = " " + text.lower() + " "
    score = {k: sum(t.count(w) for w in ws) for k, ws in STOP.items()}
    best = max(score, key=score.get)
    return best if score[best] else "unknown"


def docx_marks(d, p, imgs):
    """The marks for the images a paragraph holds, in order; the pictures wait in imgs until the document has its path."""
    marks = []
    alts = p._p.xpath(".//wp:docPr/@descr")
    for i, rid in enumerate(p._p.xpath(".//a:blip/@r:embed")):
        part = d.part.related_parts.get(rid)
        if part is None:
            continue
        imgs.append((part.blob, pathlib.PurePosixPath(str(part.partname)).name, alts[i] if i < len(alts) else ""))
        marks.append(MARK.format(len(imgs) - 1))
    return marks


def docx_md(data, imgs):
    d = docx.Document(io.BytesIO(data))
    lines = []
    for p in d.paragraphs:
        txt = p.text.strip()
        marks = docx_marks(d, p, imgs)
        if not txt:
            for m in marks:
                lines.extend([m, ""])
            if not marks:
                lines.append("")
            continue
        st = (p.style.name or "").lower()
        m = re.match(r"heading (\d)", st)
        if m:
            lines.append("#" * min(int(m.group(1)) + 1, 6) + " " + txt)
        elif st == "title":
            lines.append("# " + txt)
        elif "list" in st:
            lines.append("- " + txt)
            for m in marks:
                lines.extend(["", m, ""])
            continue
        else:
            lines.append(txt)
        lines.append("")
        for m in marks:
            lines.extend([m, ""])
    for t in d.tables:
        for i, r in enumerate(t.rows):
            cells = [c.text.strip().replace("\n", " ").replace("|", "/") for c in r.cells]
            lines.append("| " + " | ".join(cells) + " |")
            if i == 0:
                lines.append("|" + "---|" * len(cells))
        lines.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def pdf_md(data, imgs):
    doc = pymupdf.open(stream=data, filetype="pdf")
    pages, seen = [], set()
    for n, pg in enumerate(doc, 1):
        text = pg.get_text()
        for k, im in enumerate(pg.get_images(full=True), 1):
            if im[0] in seen:
                continue
            seen.add(im[0])
            try:
                x = doc.extract_image(im[0])
            except Exception:
                continue
            if not x or min(x["width"], x["height"]) < MIN_PDF_IMAGE:
                continue
            imgs.append((x["image"], f"page-{n}-{k}.{x['ext']}", ""))
            text += "\n\n" + MARK.format(len(imgs) - 1)
        pages.append(text)
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(pages)).strip()


def place_images(text, imgs, target, doc_path, kept, lost):
    """Swap each mark for its image block, made by image-to-glass; a picture that cannot be made is counted and left out."""
    def one(m):
        blob, name, alt = imgs[int(m.group(1))]
        try:
            block = glass.make(target, doc_path, blob, name, alt=alt)["block"]
        except glass.ImageError as e:
            lost.append(f"{doc_path.name}: {name} {e}")
            return ""
        kept.append(block)
        return block
    return re.sub(r"\n{3,}", "\n\n", MARK_RE.sub(one, text)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("out")
    ap.add_argument("--title", default="Documents")
    ap.add_argument("--lang", default="")
    ap.add_argument("--originals", default="", help="the Heim's drive folder on this computer (else HEIM_ORIGINALS)")
    ap.add_argument("--storage", default="", help="the storage Worker's address (else storage.previews: in the floor plan)")
    ap.add_argument("--repo", default="", help="owner/repo (else the repo's GitHub origin)")
    ap.add_argument("--staging", default="", help="where glass versions are kept on this computer")
    ap.add_argument("--dry", action="store_true", help="write the markdown, but no original and no glass version, and send nothing")
    ap.add_argument("--no-images", action="store_true", help="leave the images out, as before (they are lost from the text)")
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    target = None
    if not a.no_images:
        try:
            target = glass.target_for(out, a.originals, a.storage, a.repo, a.staging, a.dry)
            target.need_originals()
        except glass.ImageError as e:
            sys.exit(f"docs-to-md: {e}\nTo convert the text only and lose the images, add --no-images.")
    kept, lost = [], []
    z = zipfile.ZipFile(a.zip)
    rows, seen = [], set()
    for info in z.infolist():
        name = info.filename
        if name.endswith("/"):
            continue
        parts = name.split("/")
        sub = [slug(p) for p in parts[1:-1]]
        base, ext = (parts[-1].rsplit(".", 1) + [""])[:2]
        ext = ext.lower()
        data = z.read(info)
        imgs = []
        try:
            if ext == "docx":
                text = docx_md(data, imgs)
            elif ext == "pdf":
                text = pdf_md(data, imgs)
            elif ext == "md":
                text = data.decode("utf-8", "replace").strip()
            else:
                rows.append((name, None, ext, 0, ""))
                continue
        except Exception as e:
            rows.append((name, None, ext, 0, f"failed: {e}"))
            continue
        modified = datetime.datetime(*info.date_time).date().isoformat()
        title = base.strip()
        first = next((l.lstrip("# ").strip() for l in MARK_RE.sub("", text).splitlines() if l.strip()), "")
        if title.lower().startswith("untitled document") and first:
            title = first[:120]
        folder = out.joinpath(*sub)
        folder.mkdir(parents=True, exist_ok=True)
        s = slug(title)
        k = 2
        while (folder / f"{s}.md").as_posix() in seen:
            s = f"{slug(title)}-{k}"
            k += 1
        f = folder / f"{s}.md"
        seen.add(f.as_posix())
        lg = a.lang or detect_lang(MARK_RE.sub("", text))
        if imgs and target:
            text = place_images(text, imgs, target, f, kept, lost)
        elif imgs:
            text = MARK_RE.sub("", text)
            lost.append(f"{f.name}: {len(imgs)} image(s) left out (--no-images)")
        fm = (f'---\ntitle: "{title.replace(chr(34), chr(39))}"\nsource: "{name}"\nmodified: {modified}\n'
              f"lang: {lg}\nkind: {ext}\n---\n\n")
        f.write_text(fm + text + "\n", encoding="utf-8")
        rows.append((name, f.relative_to(out).as_posix(), ext, len(re.sub(r"!\[[^\]]*\]\([^)]*\)\{[^}]*\}", "", text).split()), lg))

    ok = [r for r in rows if r[1]]
    idx = ["---", "lang: en", "---", "", f"# {a.title}", "",
           f"Folder download from {datetime.date.today().isoformat()}: {len(ok)} documents as text.", "",
           "| Document | Words | Language |", "|---|---|---|"]
    idx += [f"| [{r[1]}]({r[1]}) | {r[3]} | {r[4]} |" for r in sorted(ok, key=lambda r: r[1])]
    rest = [r for r in rows if not r[1]]
    if rest:
        idx += ["", "## Not converted", ""] + [f"- {r[0]} {r[4]}" for r in rest]
    if kept or lost:
        idx += ["", "## Images", "", f"{len(kept)} image blocks written; {len(lost)} images not kept."]
        idx += [f"- {x}" for x in lost]
    (out / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    print(len(ok), "converted,", len(rest), "not converted;", sum(r[3] for r in ok), "words;", len(kept), "images kept,", len(lost), "not kept")


if __name__ == "__main__":
    main()
