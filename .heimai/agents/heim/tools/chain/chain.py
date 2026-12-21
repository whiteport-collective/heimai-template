#!/usr/bin/env python3
"""An action's chain run as GitHub issues, one per step, taken in order (issue #127).

    chain.py show    <action.md>
    chain.py start   <action.md> --by <person> [--repo <owner/repo>] [--yes]
    chain.py next    <action.md> [--ravens] [--json]
    chain.py done    <action.md> <n> --note "<what it gave>" [--repo <owner/repo>] [--yes]
    chain.py blocked <action.md> <n> --why "<why>" [--repo <owner/repo>] [--yes]

The chain is the action's `## Kedjan` / `## Chain` table, read as the glass reads it (open-glass shared/action.ts):
the same column names, a step done when its Status starts with klar/done/published/publicerad/finished, the order
from After. `start` is the approval of every open step as written then. Without `--yes` every command that writes
prints its plan and writes nothing. The tool edits the action's file; the agent commits and pushes it. See tool.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

COLUMNS = {"#": "n", "nr": "n", "konto": "account", "account": "account", "kanal": "account", "channel": "account",
           "vad": "what", "what": "what", "steg": "what", "step": "what", "vem": "who", "who": "who",
           "efter": "after", "after": "after", "status": "status", "tid": "time", "time": "time",
           "inom": "time", "within": "time"}
CHAIN = re.compile(r"^#{2,3}\s+(kedjan|chain)\s*$", re.I)
HEADING = re.compile(r"^#{1,3}\s")
ROW = re.compile(r"^\s*\|.*\|\s*$")
RULE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
DONE = re.compile(r"^(klar|done|published|publicerad|finished)\b", re.I)
ISSUE = re.compile(r"#(\d+)\b")
RAVENS = re.compile(r"\b(hugin|munin)\b", re.I)


def cells(row: str) -> list[str]:
    inner = row.strip()
    inner = inner[1:] if inner.startswith("|") else inner
    inner = inner[:-1] if inner.endswith("|") else inner
    return [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", inner)]


def split_front(text: str) -> tuple[str, str]:
    """The front matter block (with its fences and newline) and the body."""
    m = re.match(r"^---\r?\n.*?\r?\n---\r?\n", text, re.S)
    return (m.group(0), text[m.end():]) if m else ("", text)


def front_value(front: str, key: str) -> str | None:
    m = re.search(rf"^{re.escape(key)}:\s*(.*)$", front, re.M)
    return m.group(1).strip().strip('"') if m else None


def set_front(front: str, key: str, value: str) -> str:
    line = f"{key}: {value}"
    if re.search(rf"^{re.escape(key)}:.*$", front, re.M):
        return re.sub(rf"^{re.escape(key)}:.*$", lambda _: line, front, count=1, flags=re.M)
    nl = "\r\n" if "\r\n" in front else "\n"
    head, _, _ = front.rstrip("\r\n").rpartition("---")
    return f"{head}{line}{nl}---{nl}"


class Chain:
    def __init__(self, path: Path):
        self.path = path
        self.text = path.read_text(encoding="utf-8")
        self.front, self.body = split_front(self.text)
        self.lines = self.body.split("\n")
        self.header_at = -1
        self.cols: list[str | None] = []
        self.rows: list[int] = []  # line index of each step row
        self._read()

    def _read(self) -> None:
        start = next((i for i, l in enumerate(self.lines) if CHAIN.match(l.strip())), None)
        if start is None:
            return
        end = next((i for i in range(start + 1, len(self.lines)) if HEADING.match(self.lines[i])), len(self.lines))
        for i in range(start + 1, end - 1):
            if not ROW.match(self.lines[i]) or not RULE.match(self.lines[i + 1]):
                continue
            cols = [COLUMNS.get(h.lower().rstrip(".:")) for h in cells(self.lines[i])]
            if not any(c and c != "n" for c in cols):
                continue
            self.header_at, self.cols = i, cols
            r = i + 2
            while r < end and ROW.match(self.lines[r]):
                self.rows.append(r)
                r += 1
            return

    def open_word(self) -> str:
        """`öppen` in a Swedish chain (`## Kedjan`), `open` in an English one."""
        return "öppen" if any(re.match(r"^#{2,3}\s+kedjan\s*$", l.strip(), re.I) for l in self.lines) else "open"

    def steps(self) -> list[dict]:
        out = []
        for k, r in enumerate(self.rows):
            step = {"n": "", "account": "", "what": "", "who": "", "after": "", "status": "", "time": ""}
            for j, c in enumerate(cells(self.lines[r])):
                key = self.cols[j] if j < len(self.cols) else None
                if key and not step[key]:
                    step[key] = c
            step["n"] = step["n"] or str(k + 1)
            out.append(step)
        return out

    def set_status(self, n: str, status: str) -> None:
        if "status" not in self.cols:
            sys.exit(f"chain: the chain in {self.path.name} has no Status column")
        at = self.cols.index("status")
        for k, r in enumerate(self.rows):
            cs = cells(self.lines[r])
            num = cs[self.cols.index("n")] if "n" in self.cols else str(k + 1)
            if num != n:
                continue
            while len(cs) <= at:
                cs.append("")
            cs[at] = status.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()
            self.lines[r] = "| " + " | ".join(cs) + " |" + ("\r" if self.lines[r].endswith("\r") else "")
            return
        sys.exit(f"chain: no step {n} in {self.path.name}")

    def write(self) -> None:
        self.path.write_text(self.front + "\n".join(self.lines), encoding="utf-8")


def is_done(step: dict) -> bool:
    return bool(DONE.match(step["status"].strip()))


def after_of(step: dict, numbers: set[str]) -> list[str]:
    return [n for n in re.findall(r"\d+", step["after"]) if n != step["n"] and n in numbers]


def fingerprint(step: dict) -> str:
    words = "|".join(step[k].strip() for k in ("account", "what", "who", "after", "time"))
    return hashlib.sha256(words.encode("utf-8")).hexdigest()[:8]


def issue_of(step: dict) -> int | None:
    m = ISSUE.search(step["status"])
    return int(m.group(1)) if m else None


def state_of(steps: list[dict]) -> list[dict]:
    numbers = {s["n"] for s in steps}
    done = {s["n"]: is_done(s) for s in steps}
    out = []
    for s in steps:
        ready = all(done.get(n) for n in after_of(s, numbers))
        out.append({**s, "state": "done" if done[s["n"]] else ("ready" if ready else "waiting"),
                    "ravens": bool(RAVENS.search(s["who"])), "issue": issue_of(s)})
    return out


def started_steps(front: str) -> dict[str, str]:
    raw = front_value(front, "started_steps")
    if not raw:
        return {}
    try:
        return {str(k): str(v) for k, v in json.loads(raw).items()}
    except (json.JSONDecodeError, AttributeError):
        return {}


def gh(*args: str) -> str:
    out = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        sys.exit(f"chain: gh {' '.join(args[:3])} failed: {out.stderr.strip()[:300]}")
    return out.stdout.strip()


def repo_of(path: Path, given: str | None) -> str:
    if given:
        return given
    url = subprocess.run(["git", "-C", str(path.parent), "remote", "get-url", "origin"],
                         capture_output=True, text=True).stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+/[^/.]+)", url)
    if not m:
        sys.exit("chain: give --repo <owner/repo>; the action's repo has no GitHub origin")
    return m.group(1)


def file_url(path: Path, repo: str) -> str:
    top = subprocess.run(["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True).stdout.strip()
    rel = path.resolve().relative_to(Path(top).resolve()).as_posix() if top else path.name
    anchor = "kedjan" if re.search(r"^#{2,3}\s+kedjan", path.read_text(encoding="utf-8"), re.M | re.I) else "chain"
    return f"https://github.com/{repo}/blob/main/{rel}#{anchor}"


def title_of(text: str, path: Path) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else path.stem


def short(text: str, n: int = 90) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def ensure_label(repo: str, label: str, color: str) -> None:
    subprocess.run(["gh", "label", "create", label, "--repo", repo, "--color", color, "--force"],
                   capture_output=True, text=True)


def new_issue(repo: str, title: str, body: str, label: str) -> int:
    url = gh("issue", "create", "--repo", repo, "--title", title, "--body", body, "--label", label)
    return int(url.rstrip("/").rsplit("/", 1)[-1])


def add_sub_issue(repo: str, parent: int, child: int) -> None:
    node = gh("api", f"repos/{repo}/issues/{child}", "--jq", ".id")
    subprocess.run(["gh", "api", "-X", "POST", f"repos/{repo}/issues/{parent}/sub_issues", "-F", f"sub_issue_id={node}"],
                   capture_output=True, text=True)


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def cmd_show(c: Chain, a) -> int:
    started = front_value(c.front, "started")
    print(f"{title_of(c.text, c.path)} · {'started ' + started if started else 'not started'}")
    for s in state_of(c.steps()):
        mark = {"done": "✓", "ready": "→", "waiting": "·"}[s["state"]]
        iss = f" #{s['issue']}" if s["issue"] else ""
        print(f"{mark} {s['n']:>3} {short(s['account'], 34):<34} {short(s['what'], 50):<50} {s['who']}{iss}")
    return 0


def cmd_start(c: Chain, a) -> int:
    steps = [s for s in state_of(c.steps()) if s["state"] != "done"]
    if not steps:
        print("chain: every step is done; nothing to start")
        return 0
    repo = repo_of(c.path, a.repo)
    title = title_of(c.text, c.path)
    print(f"Start {title} in {repo}, approved by {a.by}: a parent issue and {len(steps)} step issues")
    for s in steps:
        print(f"  {s['n']}. {short(s['account'] + ': ' + s['what'])}  ({s['who']}{', after ' + s['after'] if s['after'] else ''})")
    if not a.yes:
        print("dry run: nothing made (add --yes)")
        return 0
    link = file_url(c.path, repo)
    ensure_label(repo, "ravens", "5319e7")
    had = front_value(c.front, "chain_issue")
    parent = int(had.rsplit("#", 1)[1]) if had and had.startswith(repo + "#") else \
        new_issue(repo, short(title), f"The chain of [{title}]({link}), started by {a.by} {now()}.", "ravens")
    for s in steps:
        if s["issue"]:
            continue
        n = new_issue(repo, short(f"{s['n']}. {s['account']}: {s['what']}"), f"Step {s['n']} of [{title}]({link}).", "ravens")
        add_sub_issue(repo, parent, n)
        c.set_status(s["n"], f"{s['status'] or c.open_word()} · #{n}")
    prints = {s["n"]: fingerprint(s) for s in state_of(c.steps()) if s["state"] != "done"}
    c.front = set_front(c.front, "started", f'"{now()}, {a.by}"')
    c.front = set_front(c.front, "started_steps", json.dumps(prints, ensure_ascii=False))
    c.front = set_front(c.front, "chain_issue", f"{repo}#{parent}")
    c.write()
    print(f"Made #{parent} and its steps; the action's file is written: commit and push it")
    return 0


def changed_since_start(c: Chain, s: dict) -> bool:
    prints = started_steps(c.front)
    return s["n"] not in prints or prints[s["n"]] != fingerprint(s)


def cmd_next(c: Chain, a) -> int:
    if not front_value(c.front, "started"):
        sys.exit("chain: not started; nothing is approved (chain.py start)")
    ready = [s for s in state_of(c.steps()) if s["state"] == "ready" and (s["ravens"] or not a.ravens)]
    rows = []
    for s in ready:
        rows.append({**s, "changed": changed_since_start(c, s)})
    if a.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        for s in rows:
            flag = "  CHANGED since the start: not approved" if s["changed"] else ""
            print(f"{s['n']}. {s['account']}: {s['what']} ({s['who']}) #{s['issue'] or '-'}{flag}")
        if not rows:
            print("nothing ready")
    return 0


def step(c: Chain, n: str) -> dict:
    for s in state_of(c.steps()):
        if s["n"] == n:
            return s
    sys.exit(f"chain: no step {n}")


def cmd_done(c: Chain, a) -> int:
    s = step(c, a.n)
    if not front_value(c.front, "started"):
        sys.exit("chain: not started; nothing is approved")
    if changed_since_start(c, s):
        sys.exit(f"chain: step {a.n} changed since the start; it needs a new start before it is done by an agent")
    status = f"klar {now()}: {a.note}".strip()
    print(f"Step {a.n}: {status}" + (f"; close #{s['issue']}" if s["issue"] else ""))
    if not a.yes:
        print("dry run: nothing written (add --yes)")
        return 0
    c.set_status(a.n, status)
    c.write()
    if s["issue"]:
        repo = repo_of(c.path, a.repo)
        gh("issue", "close", str(s["issue"]), "--repo", repo, "--comment", f"Done {now()}: {a.note}")
    return 0


def cmd_blocked(c: Chain, a) -> int:
    s = step(c, a.n)
    if not s["issue"]:
        sys.exit(f"chain: step {a.n} has no issue")
    repo = repo_of(c.path, a.repo)
    print(f"Step {a.n} blocked: {a.why} (#{s['issue']} stays open, labelled blocked)")
    if not a.yes:
        print("dry run: nothing written (add --yes)")
        return 0
    ensure_label(repo, "blocked", "b60205")
    gh("issue", "comment", str(s["issue"]), "--repo", repo, "--body", f"Blocked {now()}: {a.why}")
    gh("issue", "edit", str(s["issue"]), "--repo", repo, "--add-label", "blocked")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("show", "start", "next", "done", "blocked"):
        p = sub.add_parser(name)
        p.add_argument("action")
        if name in ("done", "blocked"):
            p.add_argument("n")
        if name in ("start", "done", "blocked"):
            p.add_argument("--repo")
            p.add_argument("--yes", action="store_true")
        if name == "start":
            p.add_argument("--by", required=True, help="who approves the chain by starting it")
        if name == "next":
            p.add_argument("--ravens", action="store_true", help="only the steps Hugin or Munin take")
            p.add_argument("--json", action="store_true")
        if name == "done":
            p.add_argument("--note", required=True)
        if name == "blocked":
            p.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    path = Path(a.action)
    if not path.is_file():
        sys.exit(f"chain: no file {path}")
    c = Chain(path)
    if not c.rows:
        sys.exit(f"chain: {path.name} has no chain table (## Kedjan or ## Chain)")
    return {"show": cmd_show, "start": cmd_start, "next": cmd_next, "done": cmd_done, "blocked": cmd_blocked}[a.cmd](c, a)


if __name__ == "__main__":
    sys.exit(main())
