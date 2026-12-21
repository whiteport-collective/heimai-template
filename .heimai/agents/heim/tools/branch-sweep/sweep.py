#!/usr/bin/env python3
"""Find, and with `clean` remove, the branches and task worktrees whose work is already on main.

`check` exits 1 while a branch or worktree merged into origin/main is older than a day. `clean` removes
exactly those: a worktree only when it has nothing uncommitted, a branch only when it is an ancestor of
origin/main, so no unpushed work is lost. See tool.md.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
FIXED = re.compile(r"-(pc-(mimir|idun|freya|saga|viska|develop-now)|desk)$")
GRACE = 24 * 3600
DEV_SERVER = re.compile(r"\b(vite|webpack-dev-server|next dev|astro dev)\b", re.I)


def git(args: list[str], cwd: Path) -> tuple[int, str]:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr).strip()


def merged(ref: str, cwd: Path) -> bool:
    return git(["merge-base", "--is-ancestor", ref, "origin/main"], cwd)[0] == 0


def age(ref: str, cwd: Path) -> float:
    code, out = git(["log", "-1", "--format=%ct", ref], cwd)
    return time.time() - int(out) if code == 0 and out.isdigit() else 0.0


def worktrees(cwd: Path) -> list[dict]:
    out, cur = [], {}
    for line in git(["worktree", "list", "--porcelain"], cwd)[1].splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
        else:
            k, _, v = line.partition(" ")
            cur[k] = v
    return out


def find(cwd: Path, fetch: bool = True) -> dict:
    """The leftovers: worktrees, local branches and remote pc/* branches, each merged into origin/main and older than a day."""
    if fetch:
        git(["fetch", "-q", "--prune", "origin"], cwd)
    trees = worktrees(cwd)
    held = {t["branch"].removeprefix("refs/heads/") for t in trees if t.get("branch")}
    res = {"worktrees": [], "branches": [], "remote": []}
    for t in trees[1:]:
        path = Path(t["worktree"])
        if FIXED.search(path.as_posix()):
            continue
        ref = t.get("branch") or t.get("HEAD", "")
        if ref and merged(ref, cwd) and age(ref, cwd) > GRACE:
            res["worktrees"].append({"path": path.as_posix(), "branch": t.get("branch", "").removeprefix("refs/heads/")})
    for b in git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], cwd)[1].splitlines():
        if b != "main" and b not in held and merged(b, cwd) and age(b, cwd) > GRACE:
            res["branches"].append(b)
    for b in git(["for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/pc"], cwd)[1].splitlines():
        if merged(b, cwd) and age(b, cwd) > GRACE:
            res["remote"].append(b.removeprefix("origin/"))
    return res


def unlink_links(root: Path) -> list[Path]:
    """Take away every junction and symlink in a worktree, the links only, before git removes it.

    A worktree's node_modules is often a junction to the main checkout's (mimir.md, step 5); removing the worktree
    with the link still in it emptied the main checkout's node_modules (2026-12-13). Never descends into a link."""
    gone, todo = [], [root]
    while todo:
        with os.scandir(todo.pop()) as it:
            for e in it:
                if e.name == ".git":
                    continue
                if e.is_symlink() or (hasattr(e, "is_junction") and e.is_junction()):
                    try:
                        os.unlink(e.path)       # a file symlink, or any link on POSIX
                    except OSError:
                        os.rmdir(e.path)        # a junction or directory symlink on Windows: the link, never its target
                    gone.append(Path(e.path))
                elif e.is_dir(follow_symlinks=False):
                    todo.append(Path(e.path))
    return gone


def running_servers() -> list[dict]:
    """Every node process that looks like a dev server, with its age in seconds: `{pid, age, cmd}` (story 5.23 AC4)."""
    out = []
    if os.name == "nt":
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | ForEach-Object { "
              "\"$($_.ProcessId)|$([int]((Get-Date) - $_.CreationDate).TotalSeconds)|$($_.CommandLine)\" }")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
        rows = r.stdout.splitlines() if r.returncode == 0 else []
    else:
        r = subprocess.run(["ps", "-eo", "pid=,etimes=,args="], capture_output=True, text=True, timeout=60)
        rows = [re.sub(r"^\s*(\d+)\s+(\d+)\s+", r"\1|\2|", l) for l in r.stdout.splitlines() if "node" in l]
    for row in rows:
        parts = row.strip().split("|", 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            out.append({"pid": int(parts[0]), "age": int(parts[1]), "cmd": parts[2]})
    return out


def leftover_servers(procs: list[dict], live_trees: list[str] = ()) -> list[dict]:
    """Dev servers older than a day that no live task owns: a younger one, or one running from an unmerged task
    worktree, belongs to a running issue or session and is left."""
    mine = os.getpid()
    return [p for p in procs if p["pid"] != mine and DEV_SERVER.search(p["cmd"]) and p["age"] > GRACE
            and not any(t and t.lower() in p["cmd"].lower().replace("\\", "/") for t in live_trees)]


def live_worktrees(cwd: Path, found: dict) -> list[str]:
    gone = {w["path"] for w in found["worktrees"]}
    return [t["worktree"] for t in worktrees(cwd)[1:]
            if Path(t["worktree"]).as_posix() not in gone and not FIXED.search(Path(t["worktree"]).as_posix())]


def stop_servers(servers: list[dict]) -> list[str]:
    done = []
    for p in servers:
        if os.name == "nt":
            r = subprocess.run(["taskkill", "/PID", str(p["pid"]), "/T", "/F"], capture_output=True, text=True)
        else:
            r = subprocess.run(["kill", str(p["pid"])], capture_output=True, text=True)
        done.append(f"stopped dev server {p['pid']} ({p['age'] // 3600} h old)" if r.returncode == 0
                    else f"kept dev server {p['pid']}: {(r.stdout + r.stderr).strip()[:100]}")
    return done


def clean(cwd: Path, found: dict) -> list[str]:
    done = []
    for w in found["worktrees"]:
        if git(["status", "--porcelain"], Path(w["path"]))[1]:
            done.append(f"kept {w['path']}: uncommitted changes")
            continue
        for link in unlink_links(Path(w["path"])):
            done.append(f"unlinked {link} (the link only)")
        code, out = git(["worktree", "remove", w["path"]], cwd)
        done.append(f"removed worktree {w['path']}" if code == 0 else f"kept {w['path']}: {out[:120]}")
        if code == 0 and w["branch"] and w["branch"] not in found["branches"]:
            found["branches"].append(w["branch"])
    for b in found["branches"]:
        code, out = git(["branch", "-D", b], cwd)
        done.append(f"deleted branch {b}" if code == 0 else f"kept {b}: {out[:120]}")
    for b in found["remote"]:
        code, out = git(["push", "-q", "origin", "--delete", b], cwd)
        done.append(f"deleted origin/{b}" if code == 0 else f"kept origin/{b}: {out[:120]}")
    git(["worktree", "prune"], cwd)
    done += stop_servers(found.get("servers", []))
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description="Leftover branches and worktrees whose work is on main (see tool.md).")
    ap.add_argument("cmd", choices=["check", "clean"])
    ap.add_argument("--repo", default=".", help="a checkout of the repo (default: here)")
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args()
    cwd = Path(a.repo).resolve()
    found = find(cwd, not a.no_fetch)
    found["servers"] = leftover_servers(running_servers(), [Path(t).as_posix().lower() for t in live_worktrees(cwd, found)])
    n = sum(len(v) for v in found.values())
    if a.cmd == "clean":
        for line in clean(cwd, found):
            print(line)
        return 0
    for w in found["worktrees"]:
        print(f"worktree {w['path']} ({w['branch'] or 'detached'}) is merged: git worktree remove it")
    for b in found["branches"]:
        print(f"branch {b} is merged: git branch -D it")
    for b in found["remote"]:
        print(f"origin/{b} is merged: git push origin --delete it")
    for p in found["servers"]:
        print(f"dev server {p['pid']} has run {p['age'] // 3600} h and no live task owns it: sweep.py clean stops it")
    print(f"{n} leftovers.")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
