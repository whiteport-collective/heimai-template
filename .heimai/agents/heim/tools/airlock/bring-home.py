"""Bring recordings home from a synced folder into the airlock (or its archive), folder by folder.

Each recording folder is copied file by file. The source is read once, hashed while it is written;
the copy is then read back and hashed again. Only when every file matches, and --delete is given,
is the source folder removed (on Google Drive that puts it in Drive's trash for 30 days).
A manifest, .bring-home.json, is written in each copied folder.

    python bring-home.py --src "G:/My Drive/Recordings" --dest "<archive folder>" --delete

--cache-drive and --min-free-gb watch the disk a cloud client caches on (C: for Google Drive on
Windows): the copy waits while it is too full, since streaming from Drive fills the cache.
Run it again at any time; folders already verified are skipped.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time

CHUNK = 8 * 1024 * 1024


def free_gb(path):
    return shutil.disk_usage(path).free / 1024**3


def wait_for_room(drive, min_gb):
    if not drive:
        return
    warned = False
    while free_gb(drive) < min_gb:
        if not warned:
            print(f"  waiting: {drive} has {free_gb(drive):.1f} GB free, under {min_gb} GB", flush=True)
            warned = True
        time.sleep(20)


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(CHUNK):
            h.update(b)
    return h.hexdigest()


def copy_hashed(src, dst):
    h = hashlib.sha256()
    tmp = dst + ".part"
    with open(src, "rb") as fi, open(tmp, "wb") as fo:
        while b := fi.read(CHUNK):
            h.update(b)
            fo.write(b)
    st = os.stat(src)
    os.utime(tmp, (st.st_atime, st.st_mtime))
    os.replace(tmp, dst)
    return h.hexdigest()


def bring(folder, src_root, dest_root, args):
    src = os.path.join(src_root, folder)
    dst = os.path.join(dest_root, folder)
    manifest = os.path.join(dst, ".bring-home.json")
    if os.path.exists(manifest):
        done = json.load(open(manifest, encoding="utf-8"))
        if done.get("verified") and not os.path.exists(src):
            return "already home"
    files = []
    for root, _, names in os.walk(src):
        for n in names:
            files.append(os.path.relpath(os.path.join(root, n), src))
    files.sort()
    total = sum(os.path.getsize(os.path.join(src, f)) for f in files)
    print(f"{folder}: {len(files)} files, {total / 1024**2:.0f} MB", flush=True)
    record = []
    for rel in files:
        wait_for_room(args.cache_drive, args.min_free_gb)
        s = os.path.join(src, rel)
        d = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        size = os.path.getsize(s)
        h_src = copy_hashed(s, d)
        h_dst = sha_file(d)
        if h_src != h_dst or os.path.getsize(d) != size:
            print(f"  MISMATCH {rel}: the source stays, nothing is deleted in this folder", flush=True)
            return "mismatch"
        record.append({"file": rel.replace(os.sep, "/"), "bytes": size, "sha256": h_src})
    os.makedirs(dst, exist_ok=True)
    json.dump(
        {"from": src.replace(os.sep, "/"), "at": time.strftime("%Y-%m-%dT%H:%M"), "verified": True, "files": record},
        open(manifest, "w", encoding="utf-8"),
        indent=1,
    )
    if args.delete:
        shutil.rmtree(src)
        return f"home, {len(files)} files verified, source removed"
    return f"home, {len(files)} files verified, source kept"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", required=True)
    p.add_argument("--dest", required=True)
    p.add_argument("--delete", action="store_true", help="remove each source folder once it is verified")
    p.add_argument("--cache-drive", default="C:/" if os.name == "nt" else "", help="the disk the cloud client caches on")
    p.add_argument("--min-free-gb", type=float, default=2.0)
    p.add_argument("--only", nargs="*", help="only these folder names")
    args = p.parse_args()
    os.makedirs(args.dest, exist_ok=True)
    folders = sorted(n for n in os.listdir(args.src) if os.path.isdir(os.path.join(args.src, n)))
    if args.only:
        folders = [f for f in folders if f in args.only]
    results = {}
    for i, f in enumerate(folders, 1):
        print(f"[{i}/{len(folders)}] ", end="", flush=True)
        try:
            results[f] = bring(f, args.src, args.dest, args)
        except OSError as e:
            results[f] = f"error: {e}"
        print(f"  -> {results[f]}", flush=True)
    bad = {k: v for k, v in results.items() if not v.startswith(("home", "already"))}
    print(f"\nDone: {len(results) - len(bad)} of {len(results)} folders home.", flush=True)
    for k, v in bad.items():
        print(f"  {k}: {v}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
