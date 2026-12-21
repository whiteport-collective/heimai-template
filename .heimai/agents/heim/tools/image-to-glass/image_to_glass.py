"""image-to-glass: a high-resolution image in, its original in the Heim's drive, its glass version and thumbnail in R2,
and the image block for the document out (open-glass story 7.20, Agents Quarters).

    python image_to_glass.py <image> --doc <document.md> [--alt "..."] [--caption "..."] [--name <name>]
        [--originals <folder>] [--storage <address>] [--repo <owner/repo>] [--staging <folder>] [--dry]

The same module is what docs-to-md and site-to-md import, so every image is handled one way.
Never touches the original: it is copied into the drive's folder (never over a different file there), the glass
version and the thumbnail are made new. Nothing but the glass version and the thumbnail goes to R2.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
import json
from dataclasses import dataclass, field
from pathlib import Path

GLASS_EDGE = 2000       # longest side of the glass version, in pixels; never enlarged
THUMB_EDGE = 480
GLASS_SUFFIX = ".glass.webp"
THUMB_SUFFIX = ".thumb.webp"
READABLE = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".tif", ".tiff", ".bmp", ".heic", ".heif"}


class ImageError(Exception):
    """An image the tool cannot make a glass version of; the caller reports it and goes on."""


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80] or "image"


# ---------- where things go: the repo, the drive, R2 ----------

def git_out(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else ""


def repo_root(start: Path) -> Path:
    top = git_out(start if start.is_dir() else start.parent, "rev-parse", "--show-toplevel")
    if not top:
        raise ImageError(f"{start} is not in a git repo: the drive and R2 mirror the repo's paths, so the document must be in one")
    return Path(top).resolve()


def repo_name(root: Path) -> str:
    m = re.search(r"github\.com[:/]([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$", git_out(root, "remote", "get-url", "origin"))
    return f"{m.group(1)}/{m.group(2)}" if m else ""


def floor_plan_storage(root: Path, doc: Path) -> str:
    """storage.previews: from the nearest floor plan at or above the document, else the repo's."""
    for d in [doc.parent, *doc.parents]:
        for f in (d / ".heimai" / "heimai.yaml", d / ".heimai" / "heim.yaml", d / "heim.yaml"):
            if f.is_file():
                m = re.search(r"^[ \t]+previews:[ \t]*(https?://[^\s#]+)", f.read_text(encoding="utf-8", errors="replace"), re.M)
                if m:
                    return m.group(1)
        if d == root:
            break
    return ""


def github_token() -> str:
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        raise ImageError("No GitHub token for the storage Worker: set GITHUB_TOKEN, or sign in with the GitHub CLI (gh auth login)")


@dataclass
class Target:
    """Where the images of documents in one repo go. Made once per run."""
    root: Path
    repo: str
    originals: Path | None
    storage: str
    staging: Path
    dry: bool = False
    token: str = ""
    made: dict = field(default_factory=dict)   # (doc folder, sha) -> block, so a repeat in one document is one file

    def need_originals(self) -> Path:
        if not self.originals:
            raise ImageError("No originals folder: give --originals <the Heim's drive folder on this computer> or set HEIM_ORIGINALS "
                             "(storage.originals: names it, the person's own Heim maps it per computer)")
        return self.originals


def target_for(path: Path, originals: str = "", storage: str = "", repo: str = "", staging: str = "", dry: bool = False) -> Target:
    """The target for documents written at or under `path` (a folder that exists, or will, inside a git repo)."""
    start = path
    while not start.exists():
        start = start.parent
    root = repo_root(start)
    orig = originals or os.environ.get("HEIM_ORIGINALS", "")
    name = repo or repo_name(root)
    store = storage or floor_plan_storage(root, path)
    if store and not (store.startswith("https://") or re.match(r"http://(localhost|127\.0\.0\.1)\b", store)):
        raise ImageError(f"The storage Worker's address must be https: {store}")
    stage = Path(staging) if staging else Path(tempfile.gettempdir()) / "heim-glass" / (name or root.name).replace("/", "__")
    return Target(root, name, Path(orig).expanduser().resolve() if orig else None, store, stage, dry)


def image_folder(root: Path, doc: Path) -> tuple[str, str]:
    """(the repo path of the folder that holds the document's images, that folder relative to the document's own folder).
    A document `a/b/x.md` keeps its images in `a/b/x/`; an `index.md` keeps them beside it."""
    rel = doc.resolve().relative_to(root).with_suffix("")
    if rel.name == "index":
        return rel.parent.as_posix().strip("."), ""
    return rel.as_posix(), rel.name + "/"


# ---------- the glass version ----------

def open_image(data: bytes):
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception as e:  # corrupt, truncated, a format Pillow lacks (HEIC without pillow-heif), too large
        raise ImageError(f"cannot be read as an image ({type(e).__name__})") from e
    return ImageOps.exif_transpose(im)


def webp(im, edge: int, quality: int) -> bytes:
    from PIL import Image
    im = im.copy()
    if im.mode in ("P", "LA", "PA"):
        im = im.convert("RGBA")
    elif im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    im.thumbnail((edge, edge), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "WEBP", quality=quality, method=4)
    return out.getvalue()


# ---------- the storage Worker and R2 ----------

# The storage Worker answers 403 to Python-urllib's own User-Agent.
USER_AGENT = "heim-image-to-glass/1.0"


def sign_push(t: Target, path: str) -> str:
    if not t.token:
        t.token = github_token()
    req = urllib.request.Request(f"{t.storage.rstrip('/')}/sign", method="POST",
                                 data=json.dumps({"repo": t.repo, "op": "push", "path": path, "type": "image/webp"}).encode(),
                                 headers={"Authorization": f"Bearer {t.token}", "Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["url"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ImageError(f"The storage Worker gives nothing for {t.repo}: is the repo in its bucket, and can you write to it?")
        raise ImageError(f"The storage Worker answered {e.code}")


def put_r2(t: Target, path: str, data: bytes) -> None:
    url = sign_push(t, path)
    req = urllib.request.Request(url, data=data, method="PUT", headers={"Content-Type": "image/webp", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as r:
        if r.status not in (200, 201):
            raise ImageError(f"R2 answered {r.status}")


# ---------- the block ----------

def attr(v: str) -> str:
    return re.sub(r"\s+", " ", v.replace('"', "'").replace("}", ")").replace("{", "(")).strip()


def block(src: str, alt: str, caption: str, original: str, thumb: str, sha: str, size: str) -> str:
    """The image block: a Pandoc image with attributes, one line, written the same by every agent and the glass.
    Paths are from the document's own folder; the drive and R2 mirror them from the repo's root."""
    alt = attr(alt).replace("[", "(").replace("]", ")")
    attrs = [f'original="{original}"', f'thumb="{thumb}"', f'sha="{sha}"', f'size="{size}"']
    if caption:
        attrs.insert(0, f'caption="{attr(caption)}"')
    return f"![{alt}]({src}){{{' '.join(attrs)}}}"


def make(t: Target, doc: Path, data: bytes, filename: str, alt: str = "", caption: str = "") -> dict:
    """One image of one document. Returns {block, sha, original, glass, uploaded}; raises ImageError for this image only."""
    stem, ext = os.path.splitext(filename.split("?")[0].rsplit("/", 1)[-1])
    ext = ext.lower()
    if ext not in READABLE:
        raise ImageError(f"{ext or 'no extension'} is not an image type the tool makes a glass version of")
    sha = hashlib.sha256(data).hexdigest()[:12]
    folder_repo, folder_rel = image_folder(t.root, doc)
    memo = (folder_repo, sha)
    if memo in t.made:
        return t.made[memo]
    im = open_image(data)
    name = slug(stem)
    originals = t.need_originals()
    dest_dir = originals / folder_repo
    existing = dest_dir / (name + ext)
    if existing.exists() and hashlib.sha256(existing.read_bytes()).hexdigest()[:12] != sha:
        name = f"{name}-{sha[:6]}"
    glass_b, thumb_b = webp(im, GLASS_EDGE, 82), webp(im, THUMB_EDGE, 75)
    files = {name + ext: None, name + GLASS_SUFFIX: glass_b, name + THUMB_SUFFIX: thumb_b}
    uploaded = False
    if not t.dry:
        dest_dir.mkdir(parents=True, exist_ok=True)
        if not (dest_dir / (name + ext)).exists():
            (dest_dir / (name + ext)).write_bytes(data)   # the original, once; never over a different file
        stage_dir = t.staging / folder_repo
        stage_dir.mkdir(parents=True, exist_ok=True)
        for fn, b in files.items():
            if b is not None:
                (stage_dir / fn).write_bytes(b)
        if t.storage:
            for fn, b in files.items():
                if b is not None:
                    put_r2(t, f"{folder_repo}/{fn}" if folder_repo else fn, b)
            uploaded = True
    line = block(folder_rel + name + GLASS_SUFFIX, alt, caption, folder_rel + name + ext, folder_rel + name + THUMB_SUFFIX, sha, f"{im.width}x{im.height}")
    out = {"block": line, "sha": sha, "original": str(dest_dir / (name + ext)), "uploaded": uploaded}
    t.made[memo] = out
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--doc", type=Path, required=True, help="the document the image belongs in (its repo path decides every address)")
    ap.add_argument("--alt", default="")
    ap.add_argument("--caption", default="")
    ap.add_argument("--name", default="", help="a name for the image, else the file's")
    ap.add_argument("--originals", default="", help="the Heim's drive folder on this computer (else HEIM_ORIGINALS)")
    ap.add_argument("--storage", default="", help="the storage Worker's address (else storage.previews: in the floor plan)")
    ap.add_argument("--repo", default="", help="owner/repo (else the repo's GitHub origin)")
    ap.add_argument("--staging", default="", help="where glass versions are kept on this computer (default: the temp folder)")
    ap.add_argument("--dry", action="store_true", help="say what would be made and where; write and send nothing")
    a = ap.parse_args()
    try:
        t = target_for(a.doc.resolve(), a.originals, a.storage, a.repo, a.staging, a.dry)
        r = make(t, a.doc.resolve(), a.image.read_bytes(), (a.name + a.image.suffix) if a.name else a.image.name, a.alt, a.caption)
    except ImageError as e:
        print(f"image-to-glass: {a.image.name}: {e}", file=sys.stderr)
        return 2
    where = "R2 (through the storage Worker)" if r["uploaded"] else ("R2 (dry run: nothing sent)" if t.storage and a.dry else f"the staging folder {t.staging} (no storage Worker: the glass shows the link to the original)")
    print(f"{'Dry run: ' if a.dry else ''}original: {r['original']}\nglass version and thumbnail: {where}")
    print(r["block"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
