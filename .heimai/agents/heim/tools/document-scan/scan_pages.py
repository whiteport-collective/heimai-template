"""Reads a filmed or photographed document: picks the sharpest frame per page, for the agent to read with its own vision.

A phone pan over a book gives many near-identical frames, about a third of them motion-blurred. This extracts frames,
groups the ones that show the same spread, and keeps the sharpest of each group, so the agent reads one clean frame per
page instead of three blurred ones.

    python scan_pages.py --video book.mov --out pages/                       # extract and pick
    python scan_pages.py --frames photos/ --out pages/                       # pick from photos or frames already made
    python scan_pages.py --video book.mov --out pages/ --fps 2 --change 28 --min-sharp 8 --width 1920

Writes pages/page_NN.jpg (the sharpest frame of each group; from a video at --width pixels wide, from photos as they
are) and pages/manifest.json. Needs ffmpeg (for --video only), Pillow and numpy. Reads the source only; refuses an out
folder under original/ or one that already holds a manifest.json.
Exit codes: 0 done, 2 bad arguments or no frames, 4 refused.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

IMAGES = (".jpg", ".jpeg", ".png")


def extract(video: Path, fps: float, width: int, workdir: Path) -> list[Path]:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"fps={fps},scale='min({width},iw)':-2",
                    "-q:v", "2", str(workdir / "f_%04d.jpg")], check=True)
    return sorted(workdir.glob("f_*.jpg"))


def sharpness(arr) -> float:
    """Variance of a Laplacian: high on crisp edges, low on motion blur."""
    import numpy as np
    lap = (-4 * arr + np.roll(arr, 1, 0) + np.roll(arr, -1, 0) + np.roll(arr, 1, 1) + np.roll(arr, -1, 1))
    return float(lap[1:-1, 1:-1].var())


def load(path: Path):
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(path) as img:
        grey = ImageOps.grayscale(ImageOps.exif_transpose(img))
        g = np.asarray(grey.resize((320, 180)), dtype=np.float32)
        thumb = np.asarray(grey.resize((64, 36)), dtype=np.float32)
    return g, thumb


def pick(frames: list[Path], change: float, min_sharp: float):
    """Walk the frames in order; a big jump from the group's first frame starts a new page. Keep the sharpest frame of
    each group, and drop pages whose sharpest frame is still below the blur floor (a page only seen mid-turn)."""
    import numpy as np
    pages, group_ref, best = [], None, None
    for path in frames:
        g, thumb = load(path)
        s = sharpness(g)
        if group_ref is None or np.abs(thumb - group_ref).mean() > change:
            if best:
                pages.append(best)
            group_ref, best = thumb, (path, s)
        elif s > best[1]:
            best = (path, s)
    if best:
        pages.append(best)
    kept = [p for p in pages if p[1] >= min_sharp]
    dropped = [p for p in pages if p[1] < min_sharp]
    return (kept, dropped) if kept else (pages, [])


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--video", type=Path, help="a video file to extract frames from")
    src.add_argument("--frames", type=Path, help="a folder of photos or frames, in order")
    ap.add_argument("--out", type=Path, required=True, help="the folder for the chosen pages")
    ap.add_argument("--fps", type=float, default=2, help="frames per second sampled from --video (default 2)")
    ap.add_argument("--width", type=int, default=1280, help="width of frames from --video (default 1280)")
    ap.add_argument("--change", type=float, default=10,
                    help="mean grey difference that counts as a new page, 0-255 (default 10; 25-40 for a shaky film)")
    ap.add_argument("--min-sharp", type=float, default=8, help="blur floor; a page below it is dropped (default 8)")
    a = ap.parse_args()

    if "original" in (p.lower() for p in a.out.resolve().parts):
        print(f"refused: {a.out} is under original/; write the pages to a work folder", file=sys.stderr)
        raise SystemExit(4)
    if (a.out / "manifest.json").exists():
        print(f"refused: {a.out} already holds a scan; pick a new folder", file=sys.stderr)
        raise SystemExit(4)
    source = a.video or a.frames
    if not source.exists():
        print(f"no such {'file' if a.video else 'folder'}: {source}", file=sys.stderr)
        raise SystemExit(2)

    tmp = None
    try:
        if a.video:
            tmp = Path(tempfile.mkdtemp(prefix="scan-pages-"))
            frames = extract(a.video, a.fps, a.width, tmp)
        else:
            frames = sorted(p for p in a.frames.iterdir() if p.suffix.lower() in IMAGES)
        if not frames:
            print("no frames to read", file=sys.stderr)
            raise SystemExit(2)
        a.out.mkdir(parents=True, exist_ok=True)
        pages, dropped = pick(frames, a.change, a.min_sharp)
        manifest = []
        for i, (path, s) in enumerate(pages, 1):
            name = f"page_{i:02d}{path.suffix.lower() if a.frames else '.jpg'}"
            shutil.copyfile(path, a.out / name)
            manifest.append({"page": name, "source": path.name, "sharpness": round(s, 1)})
        report = {"source": str(source), "frames": len(frames), "pages": manifest,
                  "dropped_blurred": [{"source": p.name, "sharpness": round(s, 1)} for p, s in dropped]}
        (a.out / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)

    print(f"{len(frames)} frames in, {len(pages)} pages out -> {a.out}")
    for m in manifest:
        print(f"  {m['page']}  sharpness {m['sharpness']:>7}  from {m['source']}")
    for d in report["dropped_blurred"]:
        print(f"  dropped as blurred: {d['source']} (sharpness {d['sharpness']}): a page turn, or a page to film again")


if __name__ == "__main__":
    main()
