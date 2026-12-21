"""Publication formats from the same original (open-glass story 7.20 AC4, media-export): read a document's image blocks,
find each original in the Heim's drive, and make the files a channel needs, beside the original in the drive.

    python export.py <document.md> [--image <name>] [--channel web|social-square|social-portrait|<name>=<W>x<H>[:cover|fit]] ...
        [--originals <folder>] [--dry]

Files go to <drive>/<the document's image folder>/export/<channel>/<name>-<channel>-<nn>.jpg, never into git and never to
R2, and never over an earlier export (the next number is taken). The original is only read. Nothing is published here:
publishing is the person's yes ([publish-approval](../../guardrails/publish-approval.md)).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import image_to_glass as g  # noqa: E402

# The defaults when the client's channels name nothing (the media-export skill): (width, height, mode); mode `fit` keeps the
# whole image inside the box, `cover` fills the box and crops the rest.
CHANNELS = {"web": (1600, 1600, "fit"), "social-square": (1080, 1080, "cover"), "social-portrait": (1080, 1350, "cover")}
BLOCK = re.compile(r"!\[[^\]]*\]\(([^)]*)\)\{([^}]*)\}")


def blocks(doc: Path) -> list[dict]:
    out = []
    for m in BLOCK.finditer(doc.read_text(encoding="utf-8")):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(2)))
        if "original" in a and "sha" in a:
            out.append(a)
    return out


def channel(spec: str) -> tuple[str, tuple[int, int, str]]:
    if spec in CHANNELS:
        return spec, CHANNELS[spec]
    m = re.fullmatch(r"([a-z0-9-]+)=(\d+)x(\d+)(?::(cover|fit))?", spec)
    if not m:
        raise g.ImageError(f"unknown channel {spec!r}: one of {', '.join(CHANNELS)} or <name>=<W>x<H>[:cover|fit]")
    return m.group(1), (int(m.group(2)), int(m.group(3)), m.group(4) or "fit")


def render(im, w: int, h: int, mode: str):
    from PIL import Image, ImageOps
    if im.mode != "RGB":
        im = im.convert("RGB")
    if mode == "cover":
        return ImageOps.fit(im, (w, h), Image.LANCZOS)
    im = im.copy()
    im.thumbnail((w, h), Image.LANCZOS)
    return im


def next_path(folder: Path, name: str, chan: str) -> Path:
    n = 1
    while (folder / f"{name}-{chan}-{n:02d}.jpg").exists():
        n += 1
    return folder / f"{name}-{chan}-{n:02d}.jpg"


def export(doc: Path, channels: list[str], originals: str = "", only: str = "", dry: bool = False) -> list[str]:
    doc = doc.resolve()
    root = g.repo_root(doc)
    drive = g.target_for(doc, originals).need_originals()
    folder_repo, folder_rel = g.image_folder(root, doc)
    wanted = [channel(c) for c in channels]
    done = []
    for a in blocks(doc):
        src = drive / folder_repo / Path(a["original"]).name
        name = src.stem
        if only and only not in (name, src.name):
            continue
        if not src.exists():
            raise g.ImageError(f"the original {src.name} is not in the drive at {src.parent}: map the Heim's originals folder, or let the drive finish syncing")
        data = src.read_bytes()
        if hashlib.sha256(data).hexdigest()[:12] != a["sha"]:
            print(f"warning: {src.name} in the drive is not the file the block was made from (hash differs); exporting from the drive's file", file=sys.stderr)
        im = g.open_image(data)
        for chan, (w, h, mode) in wanted:
            dest_dir = drive / folder_repo / "export" / chan
            dest = next_path(dest_dir, name, chan)
            if not dry:
                dest_dir.mkdir(parents=True, exist_ok=True)
                render(im, w, h, mode).save(dest, "JPEG", quality=88, optimize=True)   # no EXIF carried over: no GPS goes out
            done.append(str(dest))
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("doc", type=Path)
    ap.add_argument("--image", default="", help="only this image (its name in the block, with or without the extension)")
    ap.add_argument("--channel", action="append", default=[], help=f"{', '.join(CHANNELS)}, or <name>=<W>x<H>[:cover|fit]; may be repeated")
    ap.add_argument("--originals", default=os.environ.get("HEIM_ORIGINALS", ""))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    try:
        files = export(a.doc, a.channel or ["web"], a.originals, a.image, a.dry)
    except g.ImageError as e:
        print(f"export: {e}", file=sys.stderr)
        return 2
    print(f"{'Dry run: would make' if a.dry else 'Made'} {len(files)} file(s)")
    for f in files:
        print(" ", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
