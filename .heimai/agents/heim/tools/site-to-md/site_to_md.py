"""Mirror a public site's pages (from its sitemap) to markdown files, one per page.

Usage: python site_to_md.py <site root url> <out folder> [--delay 0.6] [--again]
           [--originals <drive folder>] [--storage <address>] [--repo <owner/repo>] [--staging <folder>] [--dry] [--no-images]
Writes <out>/<slug>.md with front matter (url, title, fetched, lang) and <out>/index.md.
The home page is written as startsida.md, since index.md is the list.
Resumes: pages already written are skipped (--again fetches them anew). Respects robots.txt Disallow lines.
Every image on a page is kept through image-to-glass: the original (the site's full size where the page links it) to
the Heim's drive (--originals, else HEIM_ORIGINALS), the glass version to R2, an image block where it stood.
<out> must be inside the Heim's git repo.
"""
import argparse
import datetime
import pathlib
import re
import sys
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "image-to-glass"))
import image_to_glass as glass  # noqa: E402

HOME_SLUG = "startsida"
IMAGE_EXT = re.compile(r"\.(jpe?g|png|webp|gif|tiff?|bmp|heic|heif)$", re.I)
MARK = "ZZIMG{}ZZ"
MARK_RE = re.compile(r"ZZIMG(\d+)ZZ")


def slug(u):
    path = urllib.parse.urlparse(u).path.strip("/")
    return (path.replace("/", "--") or HOME_SLUG)[:150]


def disallowed(robots_text):
    return [l.split(":", 1)[1].strip() for l in robots_text.splitlines()
            if l.lower().startswith("disallow:") and l.split(":", 1)[1].strip()]


def allowed(path, rules):
    return not any(re.match("^" + re.escape(d).replace(r"\*", ".*"), path) for d in rules)


def best_source(img, url):
    """The addresses to try for the largest version the page offers: a link around the image to an image file, else the
    biggest of srcset, else src. WordPress's resized `-300x200` name goes back to the full-size name, tried first."""
    a = img.find_parent("a")
    if a and a.get("href") and IMAGE_EXT.search(urllib.parse.urlparse(a["href"]).path):
        return [urllib.parse.urljoin(url, a["href"])]
    cands = []
    for part in (img.get("srcset") or img.get("data-srcset") or "").split(","):
        bits = part.split()
        if bits:
            w = re.match(r"(\d+)w", bits[1]) if len(bits) > 1 else None
            cands.append((int(w.group(1)) if w else 0, bits[0]))
    src = img.get("data-src") or img.get("src") or ""
    found = [urllib.parse.urljoin(url, c[1]) for c in sorted(cands, reverse=True)[:1]]
    if src and not src.startswith("data:"):
        found.append(urllib.parse.urljoin(url, src))
    tries = []
    for u in found:
        full = re.sub(r"-\d+x\d+(\.[A-Za-z]+)(\?.*)?$", r"\1", u)
        tries += [full, u]
    return list(dict.fromkeys(tries))


def page_to_md(html, url):
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    lang = ((soup.html.get("lang") if soup.html else "") or "").split("-")[0].lower() or "unknown"
    docs = sorted({urllib.parse.urljoin(url, x["href"]) for x in soup.find_all("a", href=True)
                   if re.search(r"\.(pdf|docx?|pptx?)(\?|$)", x["href"], re.I)})
    for t in soup(["script", "style", "noscript", "nav", "footer", "svg"]):
        t.decompose()
    for t in soup.select(".cart, .cart-popup, .cookie-consent, [class*=cookie], [class*=cart]"):
        t.decompose()
    body = soup.find("main") or soup.body or soup
    imgs = []
    for img in body.find_all("img"):
        urls = best_source(img, url)
        small = [int(v) for v in (img.get("width"), img.get("height")) if v and str(v).isdigit()]
        if not urls or (small and max(small) < 20):
            img.decompose()
            continue
        fig = img.find_parent("figure")
        cap = fig.find("figcaption") if fig else None
        imgs.append((urls, (img.get("alt") or "").strip(), cap.get_text(" ", strip=True) if cap else ""))
        wrap = img.find_parent("a")
        mark = soup.new_tag("p")
        mark.string = MARK.format(len(imgs) - 1)
        (wrap if wrap and not wrap.get_text(strip=True) else img).replace_with(mark)
    text = re.sub(r"\n{3,}", "\n\n", md(str(body), heading_style="ATX", strip=["img"])).strip()
    return title, lang, text, docs, imgs


def place_images(S, text, imgs, target, doc_path, kept, lost, delay):
    """Fetch each image, make it through image-to-glass and put its block where the mark stood; one that fails is listed."""
    def one(m):
        urls, alt, caption = imgs[int(m.group(1))]
        data, used = None, urls[0]
        for u in urls:
            try:
                r = S.get(u, timeout=60)
                time.sleep(delay)
                if r.ok and not r.headers.get("content-type", "").startswith("text/"):
                    data, used = r.content, u
                    break
            except Exception:
                continue
        if data is None:
            lost.append(f"{doc_path.name}: {urls[-1]} could not be fetched")
            return ""
        try:
            block = glass.make(target, doc_path, data, urllib.parse.urlparse(used).path, alt=alt, caption=caption)["block"]
        except glass.ImageError as e:
            lost.append(f"{doc_path.name}: {used} {e}")
            return ""
        kept.append(block)
        return block
    return re.sub(r"\n{3,}", "\n\n", MARK_RE.sub(one, text)).strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("out")
    p.add_argument("--delay", type=float, default=0.6)
    p.add_argument("--again", action="store_true", help="fetch pages already on disk anew (a second run, with images)")
    p.add_argument("--originals", default="", help="the Heim's drive folder on this computer (else HEIM_ORIGINALS)")
    p.add_argument("--storage", default="", help="the storage Worker's address (else storage.previews: in the floor plan)")
    p.add_argument("--repo", default="", help="owner/repo (else the repo's GitHub origin)")
    p.add_argument("--staging", default="", help="where glass versions are kept on this computer")
    p.add_argument("--dry", action="store_true", help="write the markdown, but no original and no glass version, and send nothing")
    p.add_argument("--no-images", action="store_true", help="leave the images out, as before")
    a = p.parse_args()
    root = a.root.rstrip("/")
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    target = None
    if not a.no_images:
        try:
            target = glass.target_for(out, a.originals, a.storage, a.repo, a.staging, a.dry)
            target.need_originals()
        except glass.ImageError as e:
            sys.exit(f"site-to-md: {e}\nTo mirror the text only and lose the images, add --no-images.")
    kept, lost = [], []
    S = requests.Session()
    S.headers["User-Agent"] = "Mozilla/5.0 (site mirror for the site owner)"

    rules = disallowed(S.get(root + "/robots.txt", timeout=30).text)
    sm = S.get(root + "/sitemap.xml", timeout=30).text
    urls = list(dict.fromkeys(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm)))
    today = datetime.date.today().isoformat()
    rows, failed = [], []

    for i, u in enumerate(urls, 1):
        if not allowed(urllib.parse.urlparse(u).path or "/", rules):
            continue
        f = out / (slug(u) + ".md")
        if f.exists() and not a.again:
            head = f.read_text(encoding="utf-8").split("\n", 8)
            t = next((l[7:] for l in head if l.startswith("title: ")), "")
            rows.append((slug(u), t.strip('"'), f.stat().st_size))
            continue
        try:
            r = S.get(u, timeout=40)
            r.raise_for_status()
        except Exception as e:
            failed.append(f"{u} {e}")
            print("FAIL", u, e, flush=True)
            continue
        title, lang, text, docs, imgs = page_to_md(r.text, u)
        if imgs and target:
            text = place_images(S, text, imgs, target, f, kept, lost, a.delay)
        else:
            text = MARK_RE.sub("", text)
        fm = f'---\nurl: {u}\ntitle: "{title.replace(chr(34), chr(39))}"\nfetched: {today}\nlang: {lang}\n---\n\n'
        extra = ("\n\n## Documents the page links to\n\n" + "\n".join(f"- {d}" for d in docs)) if docs else ""
        f.write_text(fm + text + extra + "\n", encoding="utf-8")
        rows.append((slug(u), title, f.stat().st_size))
        print(f"{i}/{len(urls)} {u}", flush=True)
        time.sleep(a.delay)

    idx = [f"---\nlang: en\n---\n\n# {root}\n\nEvery page in the sitemap, fetched {today}: {len(rows)} pages.\n",
           "| Page | Title | Size |", "|---|---|---|"]
    idx += [f"| [{s}]({s}.md) | {t} | {n // 1024} kB |" for s, t, n in rows]
    if failed:
        idx += ["", "## Could not be fetched", ""] + [f"- {x}" for x in failed]
    if kept or lost:
        idx += ["", "## Images", "", f"{len(kept)} image blocks written; {len(lost)} images not kept."]
        idx += [f"- {x}" for x in lost]
    (out / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    print("DONE", len(rows), "pages,", len(failed), "failed;", len(kept), "images kept,", len(lost), "not kept", flush=True)


if __name__ == "__main__":
    main()
