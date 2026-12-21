"""heimapp: the apps a Heim's folders carry (open-glass story 8.2 AC9, decision 62 amended 2026-12-19).

A folder holding `heimapp.yaml` is run by the app it names, fetched from its `source:` when the Heim has no copy. This
tool copies such an app into the Heim's source in one commit, with heimai.yaml's `glass:` `apps:` (the cache) written
from the files; it offers a newer version of an app the Heim has, and takes it only when asked.

    python heimapp.py status [--heim <root>]                          # each folder's app, its copy, the cache, what is newer
    python heimapp.py copy   [--heim <root>] [--update] [--yes]       # copy the apps the Heim lacks (--update: take the newer)
    python heimapp.py cache  [--heim <root>] [--yes]                  # rewrite the cache from the heimapp.yaml files
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml  # type: ignore
except ImportError:
    sys.exit("heimapp needs PyYAML: python -m pip install pyyaml")

if __name__ == "__main__" and hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
import floor as heim_floor  # type: ignore  # noqa: E402

HEIMAPP = "heimapp.yaml"
# The same addresses as the glass's `gitSourceOf` (shared/heimapp.ts): github:<owner>/<repo>/<path>/<source>/apps/<id>[@<ref>].
GIT_SOURCE = re.compile(r"^github:([\w.-]+)/([\w.-]+)/((?:[^@\s]+/)?([^@\s/]+)/apps/([^@\s/]+))/?(?:@(\S+))?$")
APP_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# What an app's files name of the runtime beside it (`../_runtime/heim-app.js`), and the runtime's files of each other.
RUNTIME_REF = re.compile(r"""["'(]\.\./_runtime/([\w.-]+)["')]""")
RUNTIME_OWN = re.compile(r"""["']\./([\w.-]+\.(?:js|css))["']""")
VERSION = re.compile(r"^version:\s*([\w.+-]+)\s*$", re.M)


# ---------- what the folders say ----------

@dataclass
class Source:
    owner: str
    repo: str
    dir: str          # the app's folder in the repo, no trailing "/"
    name: str         # the source it belongs to: the folder before `apps/` (`heim`)
    app: str
    ref: str | None

    @property
    def url(self) -> str:
        base = os.environ.get("HEIMAPP_GIT_BASE", "https://github.com").rstrip("/")
        return f"{base}/{self.owner}/{self.repo}.git"

    def at(self, ref: str) -> str:
        return f"github:{self.owner}/{self.repo}/{self.dir}@{ref}"


def source_of(text: str | None) -> Source | None:
    m = GIT_SOURCE.match((text or "").strip())
    return Source(m[1], m[2], m[3], m[4], m[5], m[6]) if m else None


@dataclass
class Folder:
    key: str          # its path under the Heim's documents, as `glass:` names it
    file: Path
    app: str
    source: str | None
    contact: str | None


def folders_of(docs: Path) -> list[Folder]:
    """Every folder under the Heim's documents that carries `heimapp.yaml` naming an app; the agents' copy left out."""
    out = []
    for f in sorted(docs.rglob(HEIMAPP)):
        rel = f.parent.relative_to(docs)
        if rel.parts[:1] == ("agents",) or any(p.startswith(".") for p in rel.parts):
            continue
        try:
            h = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue
        if not isinstance(h, dict) or not isinstance(h.get("app"), str) or not APP_ID.match(h["app"].strip()):
            continue
        s = lambda k: h[k].strip() if isinstance(h.get(k), str) and h[k].strip() else None  # noqa: E731
        out.append(Folder(rel.as_posix(), f, h["app"].strip(), s("source"), s("contact")))
    return out


def version_of(app_md: Path | str | None) -> str | None:
    """The `version:` in an app's app.md front matter."""
    if app_md is None:
        return None
    text = app_md.read_text(encoding="utf-8") if isinstance(app_md, Path) else app_md
    m = VERSION.search(text.split("\n---", 1)[0])
    return m.group(1) if m else None


def copies_of(agents: Path, own: str = "local") -> dict[str, Path]:
    """The Heim's copy of each app, by id: `<agents>/<source>/apps/<id>/`, its own source over Heim's over the rest, as the
    glass's `appIndex` picks (shared/apps.ts)."""
    rank = lambda s: 0 if s == own else 1 if s == "heim" else 2  # noqa: E731
    found: dict[str, Path] = {}
    for md in sorted(agents.glob("*/apps/*/app.md")) if agents.is_dir() else []:
        src, app = md.parts[-4], md.parts[-2]
        if app.startswith("_"):
            continue
        had = found.get(app)
        if had is None or rank(src) < rank(had.parts[-3]):
            found[app] = md.parent
    return found


def newer(a: str, b: str | None) -> bool:
    """Whether version `a` is newer than `b` (none is older than any)."""
    num = lambda v: tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.+-]", v))  # noqa: E731
    return b is None or num(a) > num(b)


# ---------- the cache in heimai.yaml ----------

def cache_wanted(glass: dict, folders: list[Folder]) -> dict[str, list[str]]:
    """Each folder's `apps:` as its `heimapp.yaml` makes it: its app first, the views the cache adds after it."""
    out = {}
    for f in folders:
        now = list(((glass.get(f.key) or {}) if isinstance(glass, dict) else {}).get("apps") or [])
        want = [f.app] + [a for a in now if a != f.app]
        if now != want:
            out[f.key] = want
    return out


def flow(value: dict) -> str:
    return yaml.safe_dump(value, default_flow_style=True, allow_unicode=True, sort_keys=False, width=10_000).strip()


def with_cache(text: str, want: dict[str, list[str]]) -> str:
    """heimai.yaml with `glass:`'s `apps:` set for each folder in `want`, every other line as it was (comments kept)."""
    if not want:
        return text
    lines = text.splitlines(keepends=True)
    start = next((i for i, l in enumerate(lines) if re.match(r"^glass:\s*(#.*)?$", l)), None)
    if start is None:
        raise ValueError("heimai.yaml has no `glass:` block")
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end].startswith((" ", "\t", "#"))):
        end += 1
    last = end
    while last > start + 1 and (not lines[last - 1].strip() or lines[last - 1].lstrip().startswith("#")):
        last -= 1
    nl = "\r\n" if lines[start].endswith("\r\n") else "\n"
    block = lines[start + 1:last]
    for key, apps in want.items():
        pat = re.compile(rf"^(  )(['\"]?){re.escape(key)}\2:(.*?)(\r?\n)?$")
        at = next((i for i, l in enumerate(block) if pat.match(l)), None)
        if at is None:
            block.append(f"  {key}: {flow({'apps': apps})}{nl}")
            continue
        m = pat.match(block[at])
        rest = m.group(3).strip()
        if rest.startswith("{"):
            value = yaml.safe_load(rest) or {}
            value["apps"] = apps
            block[at] = f"  {m.group(2)}{key}{m.group(2)}: {flow(value)}{nl}"
            continue
        # A block mapping: its own `apps:` line replaced (a list under it too), else one added as its first line.
        child = at + 1
        while child < len(block) and (not block[child].strip() or re.match(r"^ {3,}", block[child])):
            child += 1
        ind = next((re.match(r"^( +)", l).group(1) for l in block[at + 1:child] if l.strip()), "    ")
        own = next((i for i in range(at + 1, child) if re.match(rf"^{ind}apps:", block[i])), None)
        new = f"{ind}apps: {flow(apps)}{nl}"
        if own is None:
            block.insert(at + 1, new)
        else:
            stop = own + 1
            while stop < child and re.match(rf"^{ind}\s*- ", block[stop]):
                stop += 1
            block[own:stop] = [new]
    out = "".join(lines[:start + 1] + block + lines[last:])
    got = (yaml.safe_load(out) or {}).get("glass") or {}
    if any((got.get(k) or {}).get("apps") != v for k, v in want.items()):
        raise ValueError("the cache could not be written in place; write it by hand")
    return out


# ---------- the Heim ----------

@dataclass
class Heim:
    root: Path
    plan: Path
    docs: Path
    agents: Path
    own: str

    def rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()


def load(where: str | None) -> Heim:
    try:
        fl = heim_floor.load(heim=Path(where or "."))
    except heim_floor.FloorError as e:
        sys.exit(f"heimapp: no Heim: {e}")
    agents = fl.agents or fl.root / ".heimai" / "agents"
    return Heim(fl.root, fl.plan, fl.heimdocs, agents, str(fl.config.get("own_source") or "local").strip("/"))


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8", env=env, check=check)


# ---------- fetching, with the person's own access ----------

class NoAccess(Exception):
    pass


def fetch(src: Source, ref: str | None, into: Path) -> Path:
    """The app's folder and the source's runtime beside it, at `ref`, read with the person's own git access into `into`;
    the checkout's root. Only an address the person can read is fetched (NoAccess otherwise)."""
    runtime = f"{src.dir.rsplit('/', 1)[0]}/_runtime"
    clone = ["clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout", *(["--branch", ref] if ref else []), src.url, str(into)]
    r = subprocess.run(["git", *clone], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode != 0 and ref and re.fullmatch(r"[0-9a-f]{7,40}", ref):
        # A commit, not a branch or a tag: the whole default branch's history is not needed, only that commit.
        shutil.rmtree(into, ignore_errors=True)
        into.mkdir(parents=True)
        git(into, "init", "--quiet")
        git(into, "remote", "add", "origin", src.url)
        r = git(into, "fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", ref, check=False)
        if r.returncode == 0:
            git(into, "update-ref", "HEAD", "FETCH_HEAD")
    if r.returncode != 0:
        raise NoAccess((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "git could not read it")
    git(into, "sparse-checkout", "set", "--no-cone", f"/{src.dir}/", f"/{runtime}/")
    git(into, "checkout", "--quiet", "HEAD" if not ref or re.fullmatch(r"[0-9a-f]{7,40}", ref) else ref)
    if not (into / src.dir / "app.md").is_file():
        raise NoAccess(f"{src.dir}/app.md is not at {ref or 'the default branch'}")
    return into


def tags_of(src: Source) -> list[tuple[str, str]]:
    """[(version, tag)] of the app's release tags at its address (`<app>-v<version>`), newest first; none when unread."""
    r = subprocess.run(["git", "ls-remote", "--tags", src.url, f"refs/tags/{src.app}-v*"], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode != 0:
        return []
    tags = {line.split("refs/tags/", 1)[1].removesuffix("^{}") for line in r.stdout.splitlines() if "refs/tags/" in line}
    found = [(t[len(src.app) + 2:], t) for t in tags if re.fullmatch(rf"{re.escape(src.app)}-v[\d.]+", t)]
    out: list[tuple[str, str]] = []
    for v, t in found:
        at = next((i for i, (w, _) in enumerate(out) if newer(v, w)), len(out))
        out.insert(at, (v, t))
    return out


def runtime_needed(app_dir: Path, runtime: Path) -> list[str]:
    """The runtime files the app names, and those they name in turn."""
    want: list[str] = []
    todo = [f for f in app_dir.rglob("*") if f.is_file() and f.suffix in (".js", ".mjs", ".html", ".css")]
    for f in todo:
        for name in RUNTIME_REF.findall(f.read_text(encoding="utf-8", errors="replace")):
            if name not in want:
                want.append(name)
    for name in want:
        f = runtime / name
        if f.is_file():
            for more in RUNTIME_OWN.findall(f.read_text(encoding="utf-8", errors="replace")):
                if more not in want and (runtime / more).is_file():
                    want.append(more)
    return want


# ---------- what a copy writes ----------

def digest(b: bytes) -> str:
    """heim-sync's file digest (sync.py `digest`): line endings ignored."""
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()[:16]


def record_in_source(dest: Path, app: str, written: list[Path]) -> bool:
    """A copy into a folder heim-sync keeps (`<agents>/heim/`) is recorded in its `.source`, as the sync records what it
    copies, so the next sync sees the app as its own and never as a file added by hand; False when heim-sync keeps none."""
    f = dest / ".source"
    if not f.is_file():
        return False
    text = f.read_text(encoding="utf-8")
    head = "".join(l for l in text.splitlines(keepends=True) if l.startswith("#"))
    data = yaml.safe_load(text) or {}
    if data.get("generated_by") != "heim-sync":
        return False
    objects = data.setdefault("objects", {}) or {}
    data["objects"] = objects
    if app not in (objects.get("apps") or []):
        objects["apps"] = sorted([*(objects.get("apps") or []), app])
    files = data.setdefault("files", {}) or {}
    for p in written:
        files[p.relative_to(dest).as_posix()] = digest(p.read_bytes())
    data["files"] = dict(sorted(files.items()))
    f.write_text(head + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=200), encoding="utf-8", newline="\n")
    return True


@dataclass
class Copy:
    app: str
    src: Source
    ref: str | None
    folders: list[Folder]
    had: Path | None = None
    had_version: str | None = None


def plan_copies(heim: Heim, folders: list[Folder], update: bool) -> tuple[list[Copy], list[str]]:
    """(the apps to copy, notes): every app a folder names that the Heim has no copy of, fetched from the folder's address;
    with `update`, an app the Heim has whose address offers a newer release too."""
    copies = copies_of(heim.agents, heim.own)
    todo: dict[str, Copy] = {}
    notes = []
    for f in folders:
        src = source_of(f.source)
        have = copies.get(f.app)
        if have is not None:
            if src and update:
                tags = tags_of(src)
                if tags and newer(tags[0][0], version_of(have / "app.md")):
                    c = todo.setdefault(f.app, Copy(f.app, src, tags[0][1], [], have, version_of(have / "app.md")))
                    c.folders.append(f)
            continue
        if src is None:
            notes.append(f"{f.key}: {f.app} is fetched from {f.source or 'no address'}, which is no git repo; ask {f.contact or 'its maker'} for a copy")
            continue
        c = todo.setdefault(f.app, Copy(f.app, src, src.ref, []))
        c.folders.append(f)
    return list(todo.values()), notes


def do_copy(heim: Heim, c: Copy, scratch: Path) -> tuple[list[Path], list[str]]:
    """Fetches the app and writes it into the Heim's source; (the files written, notes)."""
    got = fetch(c.src, c.ref, scratch)
    app_from = got / c.src.dir
    runtime_from = app_from.parent / "_runtime"
    dest_src = heim.agents / c.src.name
    dest = dest_src / "apps" / c.app
    if c.had is not None and c.had != dest:
        dest = c.had
        dest_src = dest.parents[1]
    if dest.exists():
        shutil.rmtree(dest)
    written, notes = [], []
    for f in sorted(p for p in app_from.rglob("*") if p.is_file()):
        to = dest / f.relative_to(app_from)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, to)
        written.append(to)
    runtime_to = dest.parent / "_runtime"
    for name in runtime_needed(app_from, runtime_from):
        f, to = runtime_from / name, runtime_to / name
        if not f.is_file():
            notes.append(f"_runtime/{name}: the app names it, but its source has none")
        elif not to.is_file():
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, to)
            written.append(to)
        elif digest(to.read_bytes()) != digest(f.read_bytes()):
            notes.append(f"_runtime/{name}: the Heim's differs from the app's source; kept (heim-sync brings the runtime)")
    if record_in_source(dest_src, c.app, written):
        written.append(dest_src / ".source")
    return written, notes


def set_ref(folder: Folder, src: Source, ref: str) -> None:
    """The folder's `source:` pointed at the version taken, every other line as it was."""
    text = folder.file.read_text(encoding="utf-8")
    folder.file.write_text(re.sub(r"^(source:[ \t]*).*$", lambda m: m.group(1) + src.at(ref), text, count=1, flags=re.M),
                           encoding="utf-8", newline="")


# ---------- the commands ----------

def cache(heim: Heim, write: bool) -> int:
    text = heim.plan.read_text(encoding="utf-8")
    glass = (yaml.safe_load(text) or {}).get("glass")
    if not isinstance(glass, dict):
        sys.exit("heimapp: this Heim has no `glass:` (not on the new glass yet)")
    want = cache_wanted(glass, folders_of(heim.docs))
    print(f"heimapp cache: {heim.root.name}")
    for k, v in want.items():
        print(f"  {'set' if write else 'would set'} glass: {k}: apps: {flow(v)}")
    if not want:
        print("  the cache agrees with every heimapp.yaml")
    elif write:
        heim.plan.write_text(with_cache(text, want), encoding="utf-8", newline="")
    else:
        print("  (a plan: nothing written; run with --yes)")
    return 0


def status(heim: Heim) -> int:
    folders = folders_of(heim.docs)
    copies = copies_of(heim.agents, heim.own)
    glass = (yaml.safe_load(heim.plan.read_text(encoding="utf-8")) or {}).get("glass") or {}
    stale = cache_wanted(glass, folders)
    print(f"heimapp status: {heim.root.name}")
    if not folders:
        print("  no folder carries a heimapp.yaml")
    for f in folders:
        have = copies.get(f.app)
        print(f"  {f.key}: {f.app}")
        print(f"    source: {f.source or 'none'}")
        if have is None:
            print("    copy: none; the glass fetches it from the source, `copy --yes` copies it into the Heim")
        else:
            print(f"    copy: {heim.rel(have)} {version_of(have / 'app.md') or '(no version)'}")
        if f.key in stale:
            print(f"    cache: says {glass.get(f.key, {}).get('apps') or 'nothing'}; `cache --yes` writes {flow(stale[f.key])}")
        src = source_of(f.source)
        if have is not None and src:
            tags = tags_of(src)
            if tags and newer(tags[0][0], version_of(have / "app.md")):
                print(f"    offered: {f.app} {tags[0][0]} ({tags[0][1]}), newer than the copy; `copy --update --yes` takes it")
    return 0


def copy(heim: Heim, update: bool, write: bool, commit: bool = True) -> int:
    folders = folders_of(heim.docs)
    todo, notes = plan_copies(heim, folders, update)
    print(f"heimapp copy: {heim.root.name}")
    for c in todo:
        to = c.had or heim.agents / c.src.name / "apps" / c.app
        was = f" (replacing {c.had_version})" if c.had else ""
        print(f"  {'copy' if write else 'would copy'} {c.app} from {c.src.at(c.ref) if c.ref else c.src.at('(default branch)')} into {heim.rel(to)}{was}, for {', '.join(f.key for f in c.folders)}")
    for n in notes:
        print(f"  note: {n}")
    if not todo:
        print("  nothing to copy: the Heim has every app its folders name" + ("" if update else " (`status` shows what is newer)"))
        return 0
    if not write:
        print("  (a plan: nothing written; run with --yes)")
        return 0
    written: list[Path] = []
    names = []
    for c in todo:
        with tempfile.TemporaryDirectory(prefix="heimapp-") as tmp:
            try:
                files, more = do_copy(heim, c, Path(tmp) / "src")
            except NoAccess as e:
                print(f"  {c.app}: not copied, no access to {c.src.at(c.ref or '')}: {e}; ask {c.folders[0].contact or c.src.owner}")
                continue
        written += files
        names.append(f"{c.app} {version_of(next(p for p in files if p.name == 'app.md')) or ''}".strip())
        for n in more:
            print(f"  note: {n}")
        if c.had is not None:
            for f in c.folders:
                set_ref(f, c.src, c.ref)
                written.append(f.file)
        print(f"  copied {c.app}: {sum(1 for f in files if f.name != '.source')} files")
    if not names:
        return 1
    text = heim.plan.read_text(encoding="utf-8")
    glass = (yaml.safe_load(text) or {}).get("glass")
    if isinstance(glass, dict):
        want = cache_wanted(glass, folders)
        if want:
            heim.plan.write_text(with_cache(text, want), encoding="utf-8", newline="")
            written.append(heim.plan)
            for k, v in want.items():
                print(f"  cache: {k}: apps: {flow(v)}")
    if commit:
        paths = sorted({heim.rel(p) for p in written})
        # A copied app's files are removed from the index first, so a file the new version dropped goes in the same commit.
        for c in todo:
            to = c.had or heim.agents / c.src.name / "apps" / c.app
            git(heim.root, "add", "--all", "--", heim.rel(to))
        git(heim.root, "add", "--", *paths)
        msg = (f"heimapp: {', '.join(names)} copied into the Heim from {todo[0].src.owner}/{todo[0].src.repo}, "
               f"with heimai.yaml's apps: cache (open-glass story 8.2 AC9)")
        git(heim.root, "commit", "--quiet", "-m", msg, "--", *paths, *[heim.rel(c.had or heim.agents / c.src.name / "apps" / c.app) for c in todo])
        print(f"  committed: {git(heim.root, 'log', '-1', '--format=%h %s').stdout.strip()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="heimapp", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["status", "copy", "cache"])
    ap.add_argument("--heim", help="the Heim (default: the nearest above the current folder)")
    ap.add_argument("--update", action="store_true", help="copy: take the newer version offered of an app the Heim has")
    ap.add_argument("--no-commit", action="store_true", help="copy: write the files, leave the commit to the person")
    ap.add_argument("--yes", action="store_true", help="write; without it a plan only")
    a = ap.parse_args(argv)
    heim = load(a.heim)
    if a.what == "status":
        return status(heim)
    if a.what == "cache":
        return cache(heim, a.yes)
    return copy(heim, a.update, a.yes, not a.no_commit)


if __name__ == "__main__":
    sys.exit(main())
