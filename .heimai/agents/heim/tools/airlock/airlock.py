#!/usr/bin/env python3
"""
airlock.py: the door in to the airlock, where every recording lives on this computer (tool.md beside this file).

    python airlock.py where           # the recordings folder after the check, or why it is refused
    python airlock.py new <title>     # makes <date>_<time>-<title>/ in it and prints its path

Built so far: `where` and `new`. `list`, `release`, `clean` and `forget` are specified in tool.md, not built.
The folder is `recordings:` in ~/.heimai/me.md, else `Heim Recordings` in the person's Videos folder. It is checked at
every start: refused when it, or a folder above it, is synced by a cloud client, a network drive, inside a git repo,
or on removable media.
"""

import argparse
import datetime
import os
import re
import sys
import unicodedata
from pathlib import Path

ME = Path.home() / ".heimai" / "me.md"
NAME = "Heim Recordings"
# Folder names a cloud client syncs. A part of the path equal to one of these (case-insensitive) refuses it.
SYNCED = ("onedrive", "google drive", "googledrive", "my drive", "dropbox", "icloud drive", "iclouddrive", "box", "box sync")


def front_matter(text):
    """The keys of a me.md's front matter. A value is a string; an indented block under an empty key is a dict
    (`name: value` lines), a list (`- item` lines) or, for plain lines, their text joined. No YAML library needed."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out, key, block = {}, None, []

    def close():
        if key is None:
            return
        items = [b.strip() for b in block if b.strip() and not b.strip().startswith("#")]
        if not items:
            out[key] = out.get(key, "")
        elif all(i.startswith("- ") or i == "-" for i in items):
            out[key] = [unquote(i[1:].strip()) for i in items]
        elif all(re.match(r"[^:]+:\s", i + " ") for i in items):
            out[key] = {unquote(k.strip()): unquote(v.strip()) for k, v in (i.split(":", 1) for i in items)}
        else:
            out[key] = " ".join(unquote(i) for i in items)

    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line[:1] not in (" ", "\t") and ":" in line and not line.lstrip().startswith("#"):
            close()
            k, v = line.split(":", 1)
            key, block = k.strip(), []
            v = v.strip()
            if v and v not in ("|", ">", "|-", ">-"):
                out[key] = unquote(v)
                key = None
        elif key is not None:
            block.append(line)
    close()
    return out


def strip_comment(v):
    """A value without its trailing YAML comment (` #` after whitespace, or after the closing quote)."""
    v = v.strip()
    if v[:1] in ("\"", "'"):
        end = v.find(v[0], 1)
        if end > 0:
            return v[:end + 1]
    return re.split(r"\s#", v, maxsplit=1)[0].strip() if not v.startswith("#") else ""


def unquote(v):
    v = strip_comment(v)
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def read_me(path=None):
    p = Path(path) if path else ME
    try:
        return front_matter(p.read_text(encoding="utf-8"))
    except OSError:
        return {}


def videos_folder():
    """The person's Videos folder, from the known folder on Windows."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        import uuid
        guid = uuid.UUID("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}")  # FOLDERID_Videos
        buf = ctypes.c_wchar_p()
        g = (ctypes.c_byte * 16).from_buffer_copy(guid.bytes_le)
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(buf)) == 0:
            try:
                return Path(buf.value)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(buf)
        return Path.home() / "Videos"
    if sys.platform == "darwin":
        return Path.home() / "Movies"
    xdg = os.environ.get("XDG_VIDEOS_DIR")
    return Path(xdg) if xdg else Path.home() / "Videos"


def recordings_folder(me=None):
    """(folder, where it came from): `recordings:` in me.md, else the default."""
    me = read_me() if me is None else me
    if me.get("recordings"):
        return Path(os.path.expanduser(me["recordings"])), "recordings: in ~/.heimai/me.md"
    return videos_folder() / NAME, "no recordings: in ~/.heimai/me.md, the default in Videos"


def _drive_kind(path):
    """'removable', 'network', a synced volume's label, or None, for the drive the path is on (Windows)."""
    if sys.platform != "win32":
        return None
    import ctypes
    root = os.path.splitdrive(str(path))[0] + "\\"
    if root.startswith("\\\\"):
        return "network"
    kind = ctypes.windll.kernel32.GetDriveTypeW(root)
    if kind == 2:
        return "removable"
    if kind == 4:
        return "network"
    label = ctypes.create_unicode_buffer(261)
    if ctypes.windll.kernel32.GetVolumeInformationW(root, label, 261, None, None, None, None, 0):
        if any(s in label.value.lower() for s in ("google drive", "onedrive", "dropbox")):
            return label.value
    return None


def refused(folder, synced_roots=None, drive_kind=_drive_kind):
    """Why the folder may not hold recordings, or None when it may."""
    folder = Path(os.path.abspath(folder))
    roots = synced_roots if synced_roots is not None else [
        os.environ[k] for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(k)]
    for r in roots:
        try:
            folder.relative_to(Path(os.path.abspath(r)))
            return f"it is inside {r}, which OneDrive syncs"
        except ValueError:
            pass
    for part in folder.parts:
        if part.lower() in SYNCED or part.lower().startswith("onedrive -"):
            return f"it is inside a folder a cloud client syncs ({part})"
    for p in [folder, *folder.parents]:
        if (p / ".git").exists():
            return f"it is inside a git repo ({p})"
    kind = drive_kind(folder)
    if kind == "removable":
        return "it is on removable media"
    if kind == "network":
        return "it is on a network drive"
    if kind:
        return f"it is on a synced drive ({kind})"
    return None


def slug(title):
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "recording"


def new(title, folder, now=None):
    """Makes <date>_<time>-<title>/ in the folder and returns it; -2, -3 … when it exists already."""
    now = now or datetime.datetime.now()
    base = f"{now:%Y-%m-%d_%H-%M}-{slug(title)}"
    folder.mkdir(parents=True, exist_ok=True)
    d, n = folder / base, 2
    while d.exists():
        d, n = folder / f"{base}-{n}", n + 1
    d.mkdir()
    return d


def checked_folder(me=None):
    """(folder, where it came from, why refused or None)."""
    folder, source = recordings_folder(me)
    return folder, source, refused(folder)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="The airlock: where recordings live on this computer.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("where", help="the recordings folder after the check")
    n = sub.add_parser("new", help="a new recording folder")
    n.add_argument("title")
    a = ap.parse_args()
    folder, source, why = checked_folder()
    if why:
        print(f"Refused: {folder} ({source}): {why}. Use {Path.home() / NAME} instead (recordings: in ~/.heimai/me.md).")
        sys.exit(1)
    if a.cmd == "where":
        print(f"{folder} ({source})")
    else:
        print(new(a.title, folder))


if __name__ == "__main__":
    main()
