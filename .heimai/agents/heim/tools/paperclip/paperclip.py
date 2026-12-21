"""Idun's desk for the Paperclip loop: a thread's point becomes an issue, the desk shows what waits, and a done
issue closes its point. Talks to Paperclip's HTTP API on the Lighthouse (no MCP). See tool.md.

    python paperclip.py issue --thread <thread.md> --point "<words in the point>" [--to Mimir] [--now <repo>:<handover>] [--no-push] [--company HeimAI-Dev]
    python paperclip.py desk [--company HeimAI-Dev]
    python paperclip.py ping --handover <a handover to Idun> [--title "<title>"] [--now]   feedback wakes Idun (decision 47)
    python paperclip.py reply --handover <repo>:<a now-request> --text "<the answer>" [--checkout <repo>]… [--telegram]
    python paperclip.py now-develop [--checkout <main checkout>] [--dry-run]   Develop Now, once (decision 57)
    python paperclip.py run <owner/repo#n> --agent <name> [--dry-run]   a GitHub issue run by an agent (decision 66)
    python paperclip.py done <identifier> --thread <thread.md> --point "<words in the point>" [--note "<what>"]
    python paperclip.py notify [--company HeimAI-Dev] [--dry-run]
    python paperclip.py mirror [--checkout <main checkout>] [--dry-run]
    python paperclip.py doorbell [--checkout <main checkout>] [--watch <another repo>]… [--since YYYY-MM-DD] [--dry-run]
    python paperclip.py login   sign the Claude CLI in for the agents (the browser part is the person's)
    python paperclip.py health [--dry-run]   clear and wake an agent in error once its cause is gone; tell the person what stays down
    python paperclip.py round [--checkout <main checkout>] [--watch …] [--no-notify]   the scheduled round: health, mirror, doorbell, notify
"""
import argparse
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

# A Windows console speaks cp1252; the desk prints å, ä, ö and box lines.
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

# The scheduled round runs under pythonw.exe, which has no console, so every git or Python process started here
# opened a console window of its own: a flash of windows on the screen every five minutes (Mårten, 2026-12-07).
# Started with CREATE_NO_WINDOW they get one hidden console, which their own children (handover.py's git) share;
# a Python child runs as python.exe, a console program, so it takes that hidden console too. Every call here
# captures its output, so nothing is lost when run from a terminal.
PYTHON = sys.executable
if os.name == "nt":
    _console = Path(sys.executable).with_name("python.exe")
    if Path(sys.executable).name.lower() == "pythonw.exe" and _console.exists():
        PYTHON = str(_console)

    class _NoWindow(subprocess.Popen):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
            super().__init__(*args, **kwargs)

    subprocess.Popen = _NoWindow

API = os.environ.get("PAPERCLIP_API", "http://127.0.0.1:3100/api").rstrip("/")


def me(key, path=None):
    """A `key: value` line from ~/.heimai/me.md, the per-computer file every agent reads at start.
    A leading `~` is expanded, so a path such as `heim_dev: ~/heim/...` is never joined onto the working folder."""
    p = Path(path) if path else Path.home() / ".heimai" / "me.md"
    if p.exists():
        m = re.search(rf"^{re.escape(key)}:\s*(.+?)\s*$", p.read_text(encoding="utf-8-sig"), re.M)
        if m:
            return os.path.expanduser(m.group(1).strip().strip('"'))
    return None


def web():
    """Where the person opens Paperclip from anywhere (`paperclip_web:` in ~/.heimai/me.md, or PAPERCLIP_WEB)."""
    w = os.environ.get("PAPERCLIP_WEB") or me("paperclip_web")
    if not w:
        sys.exit("No Paperclip address for the links: add `paperclip_web: <url>` to ~/.heimai/me.md on this computer.")
    return w.rstrip("/")


# The Heim's main checkout on this computer (`heim_dev:` in ~/.heimai/me.md); "." (here) when the file has none.
HOME = me("heim_dev") or "."
NOTIFY = Path(__file__).resolve().parent.parent / "lighthouse" / "notify.py"


def tell(sender, event, text, next_=None, needs=None, link=None, dry=False):
    """A short line on the development channel (Mårten, 2026-12-18: "short lines when something is planned, delivered or
    failed", each saying whether it goes on by itself or what he must do). True when it was sent."""
    args = [PYTHON, str(NOTIFY), "--from", sender, "--event", event, "--text", text]
    args += (["--next", next_] if next_ else []) + (["--needs", needs] if needs else []) + (["--link", link] if link else [])
    if dry:
        print(f"would tell: [{event}] {text}" + (f" / next: {next_}" if next_ else "") + (f" / you: {needs}" if needs else ""))
        return False
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=180)
    if r.returncode != 0:
        print(f"The line was not sent: {(r.stderr or r.stdout).strip()[:300]}", file=sys.stderr)
    return r.returncode == 0
def state_dir(system=None, env=None, home=None):
    """The one state folder per system: Windows %LOCALAPPDATA%\\heim, macOS ~/Library/Application Support/heim,
    Linux $XDG_STATE_HOME/heim or ~/.local/state/heim. (The old fallback, ~/heim, is the dev root on a Mac.)"""
    system = system or sys.platform
    env = os.environ if env is None else env
    home = Path(home) if home else Path.home()
    if system.startswith("win"):
        return Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local") / "heim"
    if system == "darwin":
        return home / "Library" / "Application Support" / "heim"
    return Path(env.get("XDG_STATE_HOME") or home / ".local" / "state") / "heim"


def state_file(name, folder=None, old_folder=None):
    """The path of a state file in the state folder; a file at the old place (~/heim) is moved there once."""
    new = (folder or state_dir()) / name
    old = (old_folder or Path.home() / "heim") / name
    if not new.exists() and old.is_file() and old != new:
        try:
            new.parent.mkdir(parents=True, exist_ok=True)
            old.replace(new)
        except OSError:
            pass
    return new


NOTIFIED = state_file("paperclip-notified.json")


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        sys.exit(f"Paperclip answered {e.code} on {method} {path}: {e.read().decode(errors='ignore')[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"Paperclip does not answer at {API} ({e.reason}). Is it running on this computer?")


def items(d):
    return d if isinstance(d, list) else (d or {}).get("items", [])


def company(name):
    for c in items(call("GET", "/companies")):
        if c["name"].lower() == name.lower():
            return c
    sys.exit(f"No company named {name!r} in Paperclip.")


def agents(cid):
    return {a["id"]: a for a in items(call("GET", f"/companies/{cid}/agents"))}


def find_point(text, words):
    """The Points table's row whose first cell holds the words: (line index, cells)."""
    lines = text.split("\n")
    inside = False
    hits = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            inside = line.strip() == "## Points"
            continue
        if inside and line.startswith("|") and not line.startswith("|---"):
            # A cell may hold an escaped pipe (`\|`); split only on the bare ones, and keep the escapes when written back.
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
            if cells and cells[0] != "Point" and words.lower() in cells[0].lower():
                hits.append((i, cells))
    if not hits:
        sys.exit(f"No point in the thread holds {words!r}.")
    if len(hits) > 1:
        sys.exit(f"{len(hits)} points hold {words!r}; give more of the words.")
    return hits[0]


def set_status(path, words, status, history):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    i, cells = find_point(text, words)
    lines = text.split("\n")
    cells[-1] = status
    lines[i] = "| " + " | ".join(cells) + " |"
    h = next(k for k, l in enumerate(lines) if l.strip() == "## History")
    lines.insert(h + 3, f"| {datetime.date.today().isoformat()} | {history} | Idun |")
    p.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return cells


DONE_MEANS = ("the point is built and nothing more; it is documented in the same commit (the PRD or the tool's file, and a "
              "history row in the thread); the tests pass. The loop and its rules: `.heimai/paperclip/README.md`.")


# The worker that builds a now-request (decision 57), and its fixed prompt from the repo's root.
NOW_AGENT = "Develop Now"
NOW_PROMPT = "heimdocs/04-projects/agents-quarters/delivery/agents/heim/workers/develop-now/prompt.md"


def agent_slug(name):
    """The folder an agent's handovers go in: Develop Now's own name, else the first word (Mimir, Idun)."""
    return "develop-now" if name.lower() == NOW_AGENT.lower() else name.split()[0].lower()


def agent_file(name):
    """The instructions an agent works by in Paperclip: Develop Now's prompt.md, else `.heimai/paperclip/<agent>.md`."""
    return NOW_PROMPT if name.lower() == NOW_AGENT.lower() else f".heimai/paperclip/{agent_slug(name)}.md"


def stages(reviewer_id, board_user):
    """Paperclip's own stages on an issue: the reviewer agent first, then the board's approval, which is the person's yes."""
    return {
        "mode": "normal",
        "commentRequired": True,
        "stages": [
            {"type": "review", "participants": [{"type": "agent", "agentId": reviewer_id}], "approvalsNeeded": 1},
            {"type": "approval", "participants": [{"type": "user", "userId": board_user}], "approvalsNeeded": 1},
        ],
    }


# A GitHub issue's run (decision 66): its Paperclip issue's title begins `#<n>`, and the person hears of it by that number.
GH_REF = re.compile(r"^([\w.-]+/[\w.-]+)#(\d+)$")
GH_TITLE = re.compile(r"^#\d+\b")
GH_LINK = re.compile(r"\*\*GitHub issue:\*\*\s*\[[^\]]*\]\((https://github\.com/[^)\s]+)\)")
BOARD = "Heim development"


def shown(i):
    """How an issue is named to the person: a GitHub issue's run by its `#<n>` and title, never its HEI number."""
    return i["title"] if GH_TITLE.match(i.get("title") or "") else f"{i['identifier']} {i['title']}"


def shown_id(i):
    """The short name: `#<n>` for a GitHub issue's run, else the HEI number."""
    m = GH_TITLE.match(i.get("title") or "")
    return m.group(0) if m else i["identifier"]


def gh_link(i):
    """The GitHub issue a run was made from, or None."""
    m = GH_LINK.search(i.get("description") or "")
    return m.group(1) if m else None


def gh(*args):
    """The GitHub CLI, signed in as the person; its output, or an exit with what it said."""
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"gh {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def slug(text, words=5):
    """A branch's words: lower-case ASCII, the first few words joined by hyphens."""
    t = unicodedata.normalize("NFKD", re.sub(r"['’]", "", text)).encode("ascii", "ignore").decode().lower()
    return "-".join(re.findall(r"[a-z0-9]+", t)[:words])[:40].strip("-")


def board_status(repo, url, status, board=BOARD, dry=False):
    """Set a GitHub issue's Status on the owner's board, each found by name; the issue is added to the board when
    missing. Returns what it did, in a line."""
    owner = repo.split("/")[0]
    projects = json.loads(gh("project", "list", "--owner", owner, "--format", "json", "--limit", "100")).get("projects", [])
    proj = next((p for p in projects if p.get("title") == board), None)
    if not proj:
        return f"no board named {board!r} for {owner}"
    n = str(proj["number"])
    fields = json.loads(gh("project", "field-list", n, "--owner", owner, "--format", "json")).get("fields", [])
    field = next((f for f in fields if f.get("name") == "Status"), None)
    option = next((o for o in (field or {}).get("options", []) if o["name"].lower() == status.lower()), None)
    if not option:
        return f"the board {board!r} has no Status {status!r}"
    listed = json.loads(gh("project", "item-list", n, "--owner", owner, "--format", "json", "--limit", "1000")).get("items", [])
    item = next((x for x in listed if (x.get("content") or {}).get("url") == url), None)
    was = (item or {}).get("status") or "not on the board"
    if dry:
        return f"would set its Status on {board} from {was} to {option['name']}"
    if not item:
        item = json.loads(gh("project", "item-add", n, "--owner", owner, "--url", url, "--format", "json"))
    gh("project", "item-edit", "--id", item["id"], "--project-id", proj["id"], "--field-id", field["id"],
       "--single-select-option-id", option["id"])
    return f"its Status on {board} is {option['name']} (was {was})"


def git(args, cwd):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()


def write_handover(root, frm, to, ident, point, rel, title_line, link):
    """The handover the agent starts from, written by the handover tool so it is the session file every agent keeps."""
    words = " ".join(re.sub(r"[^\w\s-]", " ", point).split()[:4])
    tool = Path(__file__).resolve().parent.parent / "handover" / "handover.py"
    r = subprocess.run([PYTHON, str(tool), "new", "--from", frm, "--to", to, "--handoff", "--type", "development",
                        "--summary", f"{ident} {words}", "--tool", "paperclip"],
                       cwd=root, capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"work part\s+(\S.*?\.md)", r.stdout, re.M)
    if r.returncode != 0 or not m:
        return None, (r.stderr or r.stdout).strip()[:300]
    path = Path(m.group(1).strip())
    head, _ = path.read_text(encoding="utf-8").split("\n---\n", 1)
    body = (f"## Task\nHanded over from Idun's desk through Paperclip as [{ident}]({link}).\n\n"
            f"- **Thread:** `{rel}` ({title_line})\n- **The point:** {point}\n- **Done means:** {DONE_MEANS}\n\n"
            "## In progress\n\n## Done\n-\n\n## Left\n-\n\n## Next\n"
            f"1. Work on `pc/{ident.lower()}`, keep `## In progress` while you work, and at the hand-over to review write "
            "Done and Left. Leave the front matter alone: the desk sets its status from Paperclip (`.heimai/paperclip/mimir.md`).\n")
    path.write_text(head + "\n---\n\n" + body, encoding="utf-8", newline="\n")
    return path, ""


def cmd_issue(a):
    text = Path(a.thread).read_text(encoding="utf-8")
    title_line = text.split("\n", 1)[0].lstrip("# ").strip()
    _, cells = find_point(text, a.point)
    if cells[-1].strip().lower().startswith("done"):
        sys.exit(f"The point is already {cells[-1].strip()!r}; no issue is made for a done point (HEI-129 and HEI-131 were duplicates of it).")
    c = company(a.company)
    # A now-request goes to the worker Develop Now, so the chain's Mimir is never disturbed (decision 57).
    want = a.to or (NOW_AGENT if a.now else "Mimir")
    to = next((x for x in agents(c["id"]).values() if x["name"].lower() == want.lower()), None)
    if not to:
        sys.exit(f"No agent named {want!r} in {c['name']}." + (" Make it once with `paperclip.py now-develop`." if a.now else ""))
    rel = Path(a.thread).as_posix()
    rel = rel[rel.index(".heimai/"):] if ".heimai/" in rel else rel
    point = cells[0]
    reviewer = next((x for x in agents(c["id"]).values() if x["name"].lower() == a.reviewer.lower()), None)
    if not reviewer:
        sys.exit(f"No agent named {a.reviewer!r} in {c['name']} to review.")
    code, root = git(["rev-parse", "--show-toplevel"], Path(a.thread).resolve().parent)
    if code != 0:
        sys.exit(f"The thread is not in a git checkout: {root}")
    if git(["status", "--porcelain", "--", Path(a.thread).resolve().as_posix()], root)[1]:
        sys.exit("The thread has uncommitted changes; commit them first, since the handover and the thread go out in a commit of their own.")
    # Made without an assignee first, so the agent is woken only once its handover is in git.
    title = ("Now: " if a.now else "") + point
    description = f"**Thread:** `{rel}` ({title_line})\n\n**The point:** {point}\n\n**Done means:** {DONE_MEANS}"
    if a.now:
        description += (f"\n\n**Now, for:** `{a.now}`. A small change built at once: one review round, then Idun merges, "
                        "pushes and answers the session that asked (`.heimai/paperclip/idun-now.md`).")
    body = {
        "title": (title[:110] + "…") if len(title) > 111 else title,
        "description": description,
        "status": "todo",
        "executionPolicy": stages(reviewer["id"], a.board_user),
    }
    issue = call("POST", f"/companies/{c['id']}/issues", body)
    ident = issue.get("identifier", issue.get("id"))
    link = f"{web()}/{c.get('issuePrefix') or ''}/issues/{ident}"
    handover, err = write_handover(root, a.desk_agent.lower(), agent_slug(to["name"]), ident, point, rel,
                                   title_line, link)
    if not handover:
        sys.exit(f"{ident} is made but not assigned: the handover could not be written ({err}).")
    hrel = handover.resolve().relative_to(Path(root).resolve()).as_posix()
    set_status(a.thread, a.point, f"in Paperclip, {ident}",
               f"Issue {ident} made in Paperclip from the point \"{point[:60]}\", for {to['name']}, from the handover `{hrel}`")
    git(["add", hrel, Path(a.thread).resolve().relative_to(Path(root).resolve()).as_posix()], root)
    code, out = git(["commit", "-m", f"{ident} handed to {to['name']}: the handover and the thread\n\n{a.trailer}".rstrip()], root)
    if code != 0:
        sys.exit(f"{ident} is made but not assigned: the commit failed ({out[:300]}).")
    if a.no_push:
        print(f"{ident}: made, its handover committed ({hrel}) but not pushed, and not assigned. Push to main, then "
              f"assign it to {to['name']} in Paperclip.")
        return
    code, out = git(["push", "origin", "HEAD:main"], root)
    if code != 0:
        sys.exit(f"{ident} is made and its handover committed, but the push failed, so it is not assigned: {out[:300]}")
    call("PATCH", f"/issues/{issue['id']}", {
        "assigneeAgentId": to["id"],
        "description": body["description"] + f"\n\n**Start from the handover:** `{hrel}` (on main). Take it, keep it, and wrap it as `{agent_file(to['name'])}` says.",
    })
    print(f"{ident}: the handover {hrel} is on main, and the issue is assigned to {to['name']}.")


def cmd_desk(a):
    """Where things stand, in the three parts Idun shows the person (decision 47): built and waiting for their yes, the
    questions waiting for them, and what is running."""
    c = company(a.company)
    names = {k: v["name"] for k, v in agents(c["id"]).items()}
    open_ = [i for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200")) if i["status"] not in ("done", "cancelled")]
    talks = waiting_for_talk(a, c)
    if not open_:
        print(f"{c['name']}: no open issues.")
    yes = [i for i in open_ if waits_for_board(i)]
    questions = [i for i in open_ if i not in yes and (i["status"] == "blocked" or not i.get("assigneeAgentId"))]
    running = [i for i in open_ if i not in yes and i not in questions]
    print(f"{c['name']}: {len(yes)} built and waiting for the person's yes, {len(questions)} with questions for them, "
          f"{len(running)} running.")
    for heading, group in (("Built, waiting for the person's yes", yes), ("Questions for the person", questions),
                           ("Running", running)):
        if not group:
            continue
        print(f"\n{heading}")
        for i in sorted(group, key=lambda x: x["identifier"]):
            who = names.get(i.get("assigneeAgentId"), "the board")
            last = items(call("GET", f"/issues/{i['id']}/comments"))
            line = ""
            if last:
                newest = max(last, key=lambda x: x["createdAt"])
                line = re.sub(r"\s+", " ", newest.get("body") or "")[:140]
            title = GH_TITLE.sub("", i["title"], 1).strip()
            print(f"{shown_id(i):<8} {i['status']:<12} {who:<10} {title[:70]}")
            if line:
                print(f"{'':<8} └ {line}")
    if talks:
        print("\nHandovers to Idun waiting for a talk with the person (in every Heim on this computer)")
        for root, rel, frm in talks:
            print(f"{root.name:<22} {frm:<8} {rel}")


def waiting_for_talk(a, c):
    """The open handovers to Idun in every Heim on this computer that are not marked to be built and that no issue
    names: they wait for a session with the person, so the desk shows them at once (Mårten, 2026-12-07)."""
    home = Path(a.checkout).resolve()
    if not a.watch_all:
        a.watch_all = [str(home.parent.parent)]  # the dev root, two folders above the Heim's checkout: every Heim the person has cloned
    known = "\n".join((i.get("description") or "") for i in items(call("GET", f"/companies/{c['id']}/issues?limit=1000")))
    out = []
    for root in watched(a, home):
        for rel, frm, now, develop in to_idun(root, a.since):
            if not now and not develop and f"`{rel}`" not in known and f"`{root.name}:{rel}`" not in known:
                out.append((root, rel, frm))
    return out


SESSION_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-[a-z0-9]+-[a-z0-9]+-(.+)\.md$")


def cmd_ping(a):
    """Feedback rings Idun's doorbell (decision 47): the handover to her goes to main, then an issue assigned to her
    wakes her in Paperclip, with the handover's path in it, so the mirror shows it taken while she sorts it."""
    path = Path(a.handover).resolve()
    if not path.is_file():
        sys.exit(f"No handover at {a.handover}.")
    head = path.read_text(encoding="utf-8").split("\n---\n", 1)[0]
    to = re.search(r"^to:\s*(\S+)", head, re.M)
    if not to or to.group(1).lower() != "idun":
        sys.exit("The handover is not to Idun (its front matter needs `to: idun`); write it with the handover tool, "
                 "`new --from <you> --to idun --handoff --type development`.")
    frm = re.search(r"^from:\s*(\S+)", head, re.M)
    frm = frm.group(1) if frm else "an agent"
    now = bool(re.search(r"^now:[ \t]*yes\s*$", head, re.M))
    if a.now and not now:
        sys.exit("--now: the handover is not marked now; write it with the handover tool, "
                 "`new --handoff --from <you> --to idun --now`, so it carries the answer's address.")
    code, root = git(["rev-parse", "--show-toplevel"], path.parent)
    if code != 0:
        sys.exit(f"The handover is not in a git checkout: {root}")
    rel = path.relative_to(Path(root).resolve()).as_posix()
    m = SESSION_NAME.match(path.name)
    summary = (m.group(1) if m else path.stem).replace("-", " ")
    # Only this handover may go to main, whatever the checkout is on: an agent's branch never rides along.
    code, out = git(["fetch", "-q", "origin", "main"], root)
    if code != 0:
        sys.exit(f"Cannot fetch origin main ({out[:200]}); nothing pinged.")
    if git(["merge-base", "--is-ancestor", "origin/main", "HEAD"], root)[0] != 0:
        sys.exit("This checkout is behind origin/main. Run `git checkout --detach origin/main` (the new handover "
                 "stays, since it is not committed yet), then ping again.")
    extra = [f for f in git(["diff", "--name-only", "origin/main", "HEAD"], root)[1].splitlines() if f and f != rel]
    if extra:
        sys.exit(f"HEAD carries more than the handover ({', '.join(extra[:5])}); ping from a checkout at origin/main "
                 "(`git checkout --detach origin/main`), so nothing else goes to main.")
    if git(["status", "--porcelain", "--", rel], root)[1]:
        git(["add", "--", rel], root)
        kind = "now" if now else "feedback"
        code, out = git(["commit", "-m", f"{kind}: {summary}, handed to Idun\n\n{a.trailer}".rstrip(), "--", rel], root)
        if code != 0:
            sys.exit(f"The handover could not be committed: {out[:300]}")
    if git(["rev-parse", "HEAD"], root)[1] != git(["rev-parse", "origin/main"], root)[1]:
        code, out = git(["push", "origin", "HEAD:main"], root)
        if code != 0:
            sys.exit(f"The handover is committed but the push failed, so Idun is not pinged: {out[:300]}")
    try:
        c = company(a.company)
    except SystemExit as e:
        print(f"The handover {rel} is on main, but Paperclip does not answer here ({e.code}). "
              "The doorbell on the Lighthouse rings for it within five minutes (`paperclip.py round`).")
        sys.exit(3)
    issue = ring(c, Path(root), rel, frm, summary, a.title, home=Path(a.home).resolve() if a.home else None, now=now)
    print(f"{issue.get('identifier', issue.get('id'))}: the handover {rel} is on main, and Idun is woken to "
          + ("build it now." if now else "sort it."), flush=True)
    if not a.no_wait:
        wait_for_idun(c, issue, a.wait)


def idun_of(c):
    return next((x for x in agents(c["id"]).values() if x["name"].lower() == "idun"), None)


def wait_for_idun(c, issue, minutes):
    """The answer in the session that rang (Mårten, 2026-12-07: the agent starts it actively and gets Idun's response):
    say when her run has started, then print her first comment, her analysis and plan or her questions."""
    import time
    idun = idun_of(c)
    seen = {x["id"] for x in items(call("GET", f"/issues/{issue['id']}/comments"))}
    started = False
    end = time.time() + minutes * 60
    while time.time() < end:
        if not started:
            runs = call("GET", f"/companies/{c['id']}/heartbeat-runs?agentId={idun['id']}&limit=5") or []
            run = next((r for r in runs if r.get("issueId") == issue["id"] and r.get("status") in ("running", "succeeded")), None)
            if run:
                started = True
                print(f"{issue['identifier']}: Idun is at work (her run started {run['startedAt'][11:16]} UTC).", flush=True)
        new = [x for x in items(call("GET", f"/issues/{issue['id']}/comments"))
               if x["id"] not in seen and x.get("authorAgentId") == idun["id"]]
        if new:
            status = call("GET", f"/issues/{issue['id']}")["status"]
            print(f"\n{issue['identifier']}, Idun answers ({status}):\n\n{new[0]['body']}\n")
            if status == "blocked":
                print(f"She waits for an answer: `paperclip.py answer {issue['identifier']} --from <you> --text \"…\"`.")
            return
        time.sleep(10)
    print(f"{issue['identifier']}: no answer from Idun within {minutes} minutes"
          + ("" if started else ", and her run has not started (another run may be ahead of it)")
          + f". See it later with `paperclip.py desk`, or wait again with `paperclip.py answer {issue['identifier']} --wait-only`.")


def cmd_answer(a):
    """Answer Idun's questions on an issue: a comment from the agent that rang, the issue back to her, which wakes her;
    then wait for what she says next, as ping does."""
    c = company(a.company)
    issue = call("GET", f"/issues/{a.identifier}")
    if issue.get("companyId") != c["id"]:
        sys.exit(f"{a.identifier} is not in {c['name']}.")
    if not a.wait_only:
        if not a.text:
            sys.exit("--text: the answer to Idun's questions.")
        call("POST", f"/issues/{issue['id']}/comments", {"body": f"Answer from {a.sender}: {a.text}"})
        call("PATCH", f"/issues/{issue['id']}", {"status": "todo", "assigneeAgentId": idun_of(c)["id"]})
        print(f"{a.identifier}: the answer is on the issue, and Idun is woken again.", flush=True)
    if not a.no_wait:
        wait_for_idun(c, issue, a.wait)


def handover_ref(root, rel, home):
    """How an issue names a handover: the path alone in the Heim's own checkout, which the mirror reads; else the repo too."""
    if home and Path(root).resolve() == Path(home).resolve():
        return f"**Start from the handover:** `{rel}` (on main)."
    return (f"**The handover:** `{Path(root).name}:{rel}`, in `{Path(root).resolve().as_posix()}` on `origin/main`; read it with "
            f"`git -C {Path(root).resolve().as_posix()} fetch origin` and `git -C {Path(root).resolve().as_posix()} show origin/main:{rel}`.")


def ring(c, root, rel, frm, summary, title=None, home=None, now=False):
    """Wake Idun in Paperclip with an issue that names the handover (decision 47): the one bell for ping and the doorbell.
    A handover marked `now: yes` rings as `Now:`, which Idun takes past the build order (decision 57)."""
    idun = next((x for x in agents(c["id"]).values() if x["name"].lower() == "idun"), None)
    if not idun:
        sys.exit(f"The handover {rel} is on main, but {c['name']} has no agent named Idun to wake.")
    how = ("A now-request to Idun from {frm}: a small change, built at once and answered in the asking session. "
           "Take it as `.heimai/paperclip/idun-now.md` says." if now else
           "A handover to Idun from {frm}. Sort it as `.heimai/paperclip/idun-triage.md` says.").format(frm=frm)
    return call("POST", f"/companies/{c['id']}/issues", {
        "title": title or f"{'Now' if now else 'Feedback'}: {summary}"[:111],
        "description": how + "\n\n" + handover_ref(root, rel, home),
        "status": "todo",
        "assigneeAgentId": idun["id"],
    })


HANDED = re.compile(r"(^|/)(sessions|06-sessions)/[^/]+/idun/(\d{4}-\d{2}-\d{2})_[^/]+\.md$")


def heims_in(folder):
    """Every Heim on this computer under `folder` (Mårten, 2026-12-07: "Är det inte bättre att du letar i alla heim efter
    ändringar och överlämningar?"): a main checkout (`.git` a folder, so a worktree is not counted twice) with a floor
    plan, `.heimai/heimai.yaml` or `heim.yaml`, at most three folders down."""
    found, base = [], Path(folder).resolve()
    def walk(d, depth):
        try:
            if (d / ".git").is_dir() and ((d / ".heimai" / "heimai.yaml").is_file() or (d / "heim.yaml").is_file()):
                found.append(d)
                return
            if depth < 3:
                for e in sorted(d.iterdir()):
                    if e.is_dir() and not e.name.startswith(".") and e.name != "node_modules":
                        walk(e, depth + 1)
        except OSError:
            pass
    walk(base, 0)
    return found


def watched(a, home):
    """The Heim's own checkout, then each `--watch` repo and each Heim `--watch-all` finds, once each."""
    roots = [home, *[Path(w).resolve() for w in (a.watch or [])]]
    for folder in (getattr(a, "watch_all", None) or []):
        roots += heims_in(folder)
    seen, out = set(), []
    for r in roots:
        if str(r).lower() not in seen:
            seen.add(str(r).lower())
            out.append(r)
    return out


def to_idun(root, since):
    """The open handovers to Idun from another agent on `root`'s origin/main, from `since` on: (path, from, now, develop)."""
    if git(["fetch", "-q", "origin", "main"], root)[0] != 0:
        print(f"{root.name}: cannot fetch origin main; skipped.")
        return
    for rel in git(["ls-tree", "-r", "--name-only", "origin/main"], root)[1].splitlines():
        m = HANDED.search(rel)
        if not m or m.group(3) < since:
            continue
        head = git(["show", f"origin/main:{rel}"], root)[1].split("\n---\n", 1)[0]
        # A handover written with the Swedish keys keeps them (the handover tool): till, från, status öppen.
        def field(*keys):
            for k in keys:
                f = re.search(rf"^{k}:[ \t]*(\S*)", head, re.M)
                if f:
                    return f.group(1).lower()
            return ""
        frm = field("from", "från")
        if field("to", "till") != "idun" or frm in ("idun", "") or field("status") not in ("open", "öppen"):
            continue
        # `type: development` (the handover tool), or the older `develop: yes`; anything else is a dialogue (Mårten, 2026-12-07).
        develop = field("type", "typ") in ("development", "utveckling") or field("develop", "utveckla") in ("yes", "ja", "true")
        yield rel, frm, field("now") == "yes", develop


def cmd_doorbell(a):
    """The doorbell over git (Mårten, 2026-12-07: a ping from any computer): an agent anywhere pushes its handover to
    Idun; this round, on the Lighthouse, finds each new one on origin/main of the watched repos and wakes Idun for it.
    It reads origin/main only, so a checkout someone works in is never touched."""
    c = company(a.company)
    home = Path(a.checkout).resolve()
    known = "\n".join((i.get("description") or "") for i in items(call("GET", f"/companies/{c['id']}/issues?limit=1000")))
    rung = 0
    for root in watched(a, home):
        for rel, frm, now, develop in to_idun(root, a.since):
            # Only a handover marked to be developed rings; one that calls for a conversation with the person waits for
            # a session with them (Mårten, 2026-12-07), and the desk lists it; a now-request is always to be built.
            if not now and not develop:
                continue
            if (f"`{rel}`" if root == home else f"`{root.name}:{rel}`") in known:
                continue
            n = SESSION_NAME.match(Path(rel).name)
            summary = (n.group(1) if n else Path(rel).stem).replace("-", " ")
            if a.dry_run:
                print(f"{root.name}: would wake Idun for {rel} (from {frm})")
                continue
            issue = ring(c, root, rel, frm, summary, home=home, now=now)
            rung += 1
            print(f"{issue.get('identifier')}: Idun woken for {root.name}:{rel} (from {frm}).")
    if not rung and not a.dry_run:
        print(f"{c['name']}: no new handover to Idun.")


def cmd_done(a):
    c = company(a.company)
    issue = call("GET", f"/issues/{a.identifier}")
    if issue.get("companyId") != c["id"]:
        sys.exit(f"{a.identifier} is not in {c['name']}.")
    note = a.note or f"Done through Paperclip, {a.identifier}"
    # A GitHub issue's run has no thread: its pull request's `Closes #<n>` closes the GitHub issue (decision 66).
    if a.thread and a.point:
        set_status(a.thread, a.point, f"done {datetime.date.today().isoformat()}, {a.identifier}", note)
    elif not gh_link(issue):
        sys.exit(f"{a.identifier} came from a thread's point: give --thread and --point.")
    # Paperclip approves a review or approval stage only with the decision comment in the same PATCH, and one
    # PATCH closes one stage: an issue with a review and the board's approval needs two (HEI-48, 52, 53 were left
    # at the board's stage by a single PATCH, 2026-12-06).
    for _ in range(3):
        if issue["status"] == "done":
            break
        call("PATCH", f"/issues/{issue['id']}", {"status": "done", "comment": note})
        issue = call("GET", f"/issues/{a.identifier}")
    if issue["status"] != "done":
        sys.exit(f"{a.identifier} is still {issue['status']} in Paperclip; the thread's point is marked done.")
    print(f"{a.identifier}: done in Paperclip" + (" and in the thread. Commit the thread." if a.thread else "."))


def waits_for_board(i):
    """In review at the board's approval stage, or handed to a person: what waits for the person's yes."""
    if i["status"] != "in_review":
        return False
    state = i.get("executionState") or {}
    return state.get("currentStageType") == "approval" or bool(i.get("assigneeUserId"))


def cmd_notify(a):
    c = company(a.company)
    waiting = [i for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200")) if waits_for_board(i)]
    try:
        sent = set(json.loads(NOTIFIED.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        sent = set()
    # One notice per arrival. The file keeps only what waits now, so an issue that leaves and comes back is told again.
    new = [i for i in waiting if i["id"] not in sent]
    prefix = c.get("issuePrefix") or ""
    for i in new:
        # Paperclip has no approve button for the board's stage: the status itself is the decision.
        text = (f"{shown(i)[:130]} waits for your yes\n"
                "Approve: change the status from In review to Done and write a line. "
                "For changes: change it to In progress and write what.")
        link = glass_link(getattr(a, "checkout", None), i["identifier"]) or f"{web()}/{prefix}/issues/{i['identifier']}"
        args = [PYTHON, str(NOTIFY), "--from", "Paperclip", "--text", text, "--link", link]
        if a.dry_run:
            args.append("--dry-run")
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=180)
        if r.returncode != 0:
            sys.exit(f"The notice for {i['identifier']} failed: {(r.stderr or r.stdout).strip()[:300]}")
        print(f"{shown_id(i)}: {'would notify' if a.dry_run else 'notified'}")
    if not a.dry_run:
        NOTIFIED.parent.mkdir(parents=True, exist_ok=True)
        NOTIFIED.write_text(json.dumps(sorted(i["id"] for i in waiting)), encoding="utf-8")
    if not new:
        print(f"{c['name']}: {len(waiting)} waiting for the board, nothing new to tell.")


HANDOVER_LINE = re.compile(r"\*\*Start from the handover:\*\*\s*`([^`]+)`")
# What Paperclip's status means for the handover the agent works in: on the board while taken, in the history when done.
STATUS_OF = {"in_progress": "taken", "in_review": "taken", "blocked": "taken", "done": "done", "cancelled": "done"}


def front_status(text):
    m = re.search(r"^status:\s*(\S+)", text.split("\n---\n", 1)[0], re.M)
    return m.group(1).lower() if m else ""


def cmd_mirror(a):
    """Paperclip's status onto the handover on main, so the board in the glass shows the agent at work. The desk owns the
    handover's status on main; the agent writes only its body on the branch, so the two merge without a conflict."""
    root = Path(a.checkout).resolve()
    code, branch = git(["rev-parse", "--abbrev-ref", "HEAD"], root)
    if code != 0 or branch != "main":
        sys.exit(f"{root} is not on main ({branch}); the mirror writes only to main.")
    code, out = git(["pull", "-q", "--ff-only", "origin", "main"], root)
    if code != 0:
        sys.exit(f"main in {root} cannot fast-forward ({out[:200]}); nothing mirrored.")
    c = company(a.company)
    tool = Path(__file__).resolve().parent.parent / "handover" / "handover.py"
    changed = []
    for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200")):
        m = HANDOVER_LINE.search(i.get("description") or "")
        want = STATUS_OF.get(i["status"])
        if not m or not want:
            continue
        path = root / m.group(1)
        if not path.is_file() or front_status(path.read_text(encoding="utf-8")) in (want, {"taken": "tagen", "done": "klar"}[want]):
            continue
        args = [PYTHON, str(tool), "take", str(path), "--no-commit"]
        args += ["--done"] if want == "done" else ["--session", datetime.datetime.now().strftime("%Y-%m-%d_%H-%M"), "--force"]
        if a.dry_run:
            print(f"{i['identifier']}: would set {m.group(1)} {want}")
            continue
        r = subprocess.run(args, cwd=root, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            print(f"{i['identifier']}: the handover could not be set {want}: {(r.stderr or r.stdout).strip()[:200]}")
            continue
        git(["add", m.group(1)], root)
        changed.append(f"{i['identifier']} {want}")
    if not changed:
        print(f"{c['name']}: every handover already matches Paperclip.")
        return
    git(["commit", "-q", "-m", "heim: " + ", ".join(changed) + " (Paperclip, the board)"], root)
    for _ in range(2):
        code, out = git(["push", "-q", "origin", "main"], root)
        if code == 0:
            print(f"{c['name']}: {', '.join(changed)}; pushed.")
            return
        git(["pull", "-q", "--rebase", "origin", "main"], root)
    sys.exit(f"The mirror committed {', '.join(changed)} but the push failed: {out[:200]}")


# What the chain talks about, in the Heim itself (Mårten, 2026-12-18, translated: "an app in the HeimAI-Dev Heim that
# shows what Paperclip is talking about, I don't want to log into Paperclip separately"; "when I get them in Telegram I
# want a direct link to the glass that I can open on every device"). One document per issue under the documents' root,
# so the glass draws it on any device without a login to Paperclip, and every line on Telegram links to it.
TALK_DIR = ".heimai/paperclip/issues"
TALK_DAYS = 30
TALK_WORDS = {"board": "Waits for your yes", "blocked": "Waits for an answer", "in_progress": "Running", "in_review": "In review",
              "todo": "Planned", "backlog": "Planned", "done": "Done", "cancelled": "Cancelled"}


# The document format; a new one rewrites every issue's document once.
TALK_FORMAT = 2
STORY_REF = re.compile(r"\b[Ss]tor(?:y|ies)\s+(\d+\.\d+[a-z]?)")
THREAD_REF = re.compile(r"\.heimai/tasks/[^/`\s]+/([a-z0-9-]+)\.md")


def heading_anchor(text):
    """A heading's anchor as GitHub writes it: lower case, punctuation gone, spaces to dashes."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def story_index(root):
    """Every `### Story N.M …` heading in the Heim's PRDs: {number: [(project, prd path from the root, anchor)]}."""
    index = {}
    for prd in sorted(root.glob("heimdocs/04-projects/*/prd/prd.md")):
        project = prd.parent.parent.name
        for line in prd.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^###\s+Story\s+(\d+\.\d+[a-z]?)\b(.*)$", line)
            if m:
                index.setdefault(m.group(1), []).append((project, prd.relative_to(root).as_posix(), heading_anchor(line[3:])))
    return index


def story_links(i, index):
    """The stories an issue names, as links from its document: in the project its thread names when that PRD has the
    story, else the one PRD that has it; a number in several PRDs and no thread to choose by is linked in each."""
    text = f"{i.get('title') or ''}\n{i.get('description') or ''}"
    thread = THREAD_REF.search(text)
    links = []
    for n in dict.fromkeys(STORY_REF.findall(text)):
        found = index.get(n, [])
        mine = [f for f in found if thread and f[0] == thread.group(1)]
        for project, prd, anchor in mine or found:
            name = project.replace("-", " ").title()
            links.append(f"[{name} {n}](../../../{prd}#{anchor})")
    return links


def glass_link(checkout, ident):
    """The issue's document in the glass, `<glass>/#/<Heim>/d/paperclip/issues/<ident>.md`, when the talk has written it;
    None when it has not (the caller links to Paperclip then)."""
    root = Path(checkout or HOME).resolve()
    if not (root / TALK_DIR / f"{ident}.md").is_file():
        return None
    base = (me("glass_url") or "https://heim.heimai.org").rstrip("/")
    return f"{base}/#/{root.name}/d/{TALK_DIR.removeprefix('.heimai/')}/{ident}.md"


def local_time(stamp):
    try:
        return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")
    except (AttributeError, ValueError):
        return stamp or ""


def talk_text(i, status, who, notes, names, link, stories=()):
    """One issue as a document: its state in the front matter (the folder app shows `status:` as a badge), the task, then
    the conversation in the order it was said."""
    title = re.sub(r"\*\*|__", "", (i.get("title") or "").splitlines()[0] if i.get("title") else "").strip()
    head = ["---", "lang: en", f"talk: {TALK_FORMAT}", f"issue: {i['identifier']}", f"status: {status}", f"agent: {who}",
            f"updated: {i.get('updatedAt') or ''}", f"paperclip: {link}", "---", "",
            f"# {i['identifier']} {title}", "",
            f"{TALK_WORDS.get(status, status)} · {who} · {local_time(i.get('updatedAt'))}", ""]
    if stories:
        head += ["Stories: " + ", ".join(stories), ""]
    body = (i.get("description") or "").strip()
    if body:
        head += ["## Task", "", body, ""]
    head += ["## Conversation", ""]
    if not notes:
        head += ["Nothing said yet.", ""]
    person = me("name") or "The board"
    for n in sorted(notes, key=lambda x: x.get("createdAt") or ""):
        by = names.get(n.get("authorAgentId"), {}).get("name") if n.get("authorAgentId") else person
        # A heading inside a comment is pushed under the comment's own, so the conversation keeps its shape.
        text = re.sub(r"^(#{1,3}) ", lambda m: "#" * (len(m.group(1)) + 3) + " ", (n.get("body") or "").strip(), flags=re.M)
        head += [f"### {by or 'An agent'} · {local_time(n.get('createdAt'))}", "", text, ""]
    return "\n".join(head).rstrip() + "\n"


def cmd_talk(a):
    """Every issue of the last TALK_DAYS days, and every open one, as a document in the Heim's checkout on main, rewritten
    only when the issue has moved since; one commit, pushed. Comments are fetched only for an issue that moved."""
    root = Path(getattr(a, "checkout", None) or HOME).resolve()
    code, branch = git(["rev-parse", "--abbrev-ref", "HEAD"], root)
    if code != 0 or branch != "main":
        sys.exit(f"{root} is not on main ({branch}); the talk writes only to main.")
    code, out = git(["pull", "-q", "--ff-only", "origin", "main"], root)
    if code != 0:
        sys.exit(f"main in {root} cannot fast-forward ({out[:200]}); no talk written.")
    c = company(a.company)
    names = agents(c["id"])
    prefix = c.get("issuePrefix") or ""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=TALK_DAYS)).isoformat()
    folder = root / TALK_DIR
    index = story_index(root)
    changed = []
    # One line per issue for the Paperclip app's list (open-glass story 8.4), so it reads one file, not every document.
    listed = []
    for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200")):
        status = "board" if waits_for_board(i) else i["status"]
        if status in ("done", "cancelled") and (i.get("updatedAt") or "") < since:
            continue
        path = folder / f"{i['identifier']}.md"
        who_now = names.get(i.get("assigneeAgentId"), {}).get("name") or ("you" if i.get("assigneeUserId") else "nobody yet")
        listed.append({"issue": i["identifier"], "title": re.sub(r"\*\*|__", "", (i.get("title") or "").splitlines()[0] if i.get("title") else "").strip(),
                       "status": status, "agent": who_now, "updated": i.get("updatedAt") or ""})
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        if f"\nupdated: {i.get('updatedAt') or ''}\n" in old and f"\nstatus: {status}\n" in old and f"\ntalk: {TALK_FORMAT}\n" in old:
            continue
        who = names.get(i.get("assigneeAgentId"), {}).get("name") or ("you" if i.get("assigneeUserId") else "nobody yet")
        notes = items(call("GET", f"/issues/{i['id']}/comments"))
        text = talk_text(i, status, who, notes, names, f"{web()}/{prefix}/issues/{i['identifier']}", story_links(i, index))
        if text == old:
            continue
        if a.dry_run:
            print(f"{i['identifier']}: would write {TALK_DIR}/{path.name} ({len(notes)} comments)")
            continue
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        git(["add", f"{TALK_DIR}/{path.name}"], root)
        changed.append(i["identifier"])
    listing = json.dumps(sorted(listed, key=lambda x: x["updated"], reverse=True), ensure_ascii=False, indent=0) + "\n"
    list_path = folder / "index.json"
    if not a.dry_run and (not list_path.is_file() or list_path.read_text(encoding="utf-8") != listing):
        folder.mkdir(parents=True, exist_ok=True)
        list_path.write_text(listing, encoding="utf-8", newline="\n")
        git(["add", f"{TALK_DIR}/index.json"], root)
        changed = changed or ["index"]
    if not changed:
        print(f"{c['name']}: the talk in {TALK_DIR} is up to date.")
        return
    shown = ", ".join(changed[:12]) + (f" and {len(changed) - 12} more" if len(changed) > 12 else "")
    git(["commit", "-q", "-m", f"paperclip: what {shown} said, for the glass"], root)
    for _ in range(2):
        code, out = git(["push", "-q", "origin", "main"], root)
        if code == 0:
            print(f"{c['name']}: the talk of {shown} written; pushed.")
            return
        git(["pull", "-q", "--rebase", "origin", "main"], root)
    sys.exit(f"The talk committed {shown} but the push failed: {out[:200]}")


PAUSE = re.compile(r"^\*\*Paused until:\*\*\s*(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}).*\n?", re.M)


# A run that died leaves its issue looking busy (Mårten, 2026-12-08: the queue stood still two days; HEI-88 stayed
# in_progress after "ACP agent reported a terminal request failure", and the Lighthouse had run out of memory). An
# issue counts as stalled when its agent has no run queued or running and the issue has not moved for this long.
STALLED_MINUTES = 20
# Below this much free memory a new run may die as the last one did: Idun is still woken to free what is left over,
# and when her run dies too the round sends one message naming the largest holders (story 5.23 AC1).
LOW_MEMORY_MB = 1500
LIVE_RUN = ("queued", "running")


def minutes_since(stamp):
    if not stamp:
        return 1e9
    then = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return (datetime.datetime.now(datetime.timezone.utc) - then).total_seconds() / 60


def live_agents(c, agent_ids):
    """The agents among these with a run queued or running in Paperclip."""
    live = set()
    for aid in set(agent_ids):
        runs = items(call("GET", f"/companies/{c['id']}/heartbeat-runs?agentId={aid}&limit=5"))
        if any(r.get("status") in LIVE_RUN for r in runs):
            live.add(aid)
    return live


def busy_and_stalled(c, open_):
    """The open issues an agent holds, split into those really running and those whose run has died."""
    held = [i for i in open_ if i.get("assigneeAgentId") and i["status"] in ("todo", "in_progress", "in_review")
            and not waits_for_board(i)]
    live = live_agents(c, [i["assigneeAgentId"] for i in held])
    stalled = [i for i in held if i["assigneeAgentId"] not in live and minutes_since(i.get("updatedAt")) >= STALLED_MINUTES]
    return [i for i in held if i not in stalled], stalled


def environment():
    """The computer's state when the chain stops (Mårten, 2026-12-08: "kanske hade du kunnat kolla miljön när det
    stannar"): free and total memory in MB, the agent processes still alive, free disk. Reads only."""
    env = {"free_mb": None, "total_mb": None, "processes": None, "disk_free_gb": None}
    try:
        import shutil
        env["disk_free_gb"] = round(shutil.disk_usage(Path.cwd().anchor or "/").free / 2**30, 1)
    except OSError:
        pass
    try:
        import psutil  # type: ignore
        vm = psutil.virtual_memory()
        env["free_mb"], env["total_mb"] = vm.available // 2**20, vm.total // 2**20
        env["processes"] = sum(1 for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower().startswith(("claude", "node")))
        return env
    except ImportError:
        pass
    if os.name == "nt":
        ps = ("$o = Get-CimInstance Win32_OperatingSystem; "
              "$n = @(Get-Process -Name claude,node -ErrorAction SilentlyContinue).Count; "
              "\"$($o.FreePhysicalMemory) $($o.TotalVisibleMemorySize) $n\"")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
        parts = r.stdout.split()
        if r.returncode == 0 and len(parts) == 3:
            env["free_mb"], env["total_mb"], env["processes"] = int(parts[0]) // 1024, int(parts[1]) // 1024, int(parts[2])
    elif Path("/proc/meminfo").is_file():
        info = dict(l.split(":", 1) for l in Path("/proc/meminfo").read_text().splitlines() if ":" in l)
        env["free_mb"] = int(info["MemAvailable"].split()[0]) // 1024
        env["total_mb"] = int(info["MemTotal"].split()[0]) // 1024
    return env


def describe(env):
    mem = f"{env['free_mb']} MB free of {env['total_mb']} MB" if env["free_mb"] is not None else "memory unknown"
    procs = f"{env['processes']} claude/node processes" if env["processes"] is not None else "processes unknown"
    disk = f"{env['disk_free_gb']} GB disk free" if env["disk_free_gb"] is not None else "disk unknown"
    return f"{mem}, {procs}, {disk}"


STUCK = state_file("paperclip-stuck.json")


def biggest_holders(n=5):
    """The processes holding the most memory, as `name (MB)` (story 5.23 AC1). Reads only."""
    try:
        import psutil  # type: ignore
        procs = sorted(((p.info["name"], p.info["memory_info"].rss // 2**20) for p in psutil.process_iter(["name", "memory_info"])
                        if p.info["memory_info"]), key=lambda x: -x[1])[:n]
        return ", ".join(f"{name} ({mb} MB)" for name, mb in procs)
    except ImportError:
        pass
    if os.name == "nt":
        ps = "Get-Process | Sort-Object WS -Descending | Select-Object -First %d | ForEach-Object { \"$($_.Name) ($([int]($_.WS/1MB)) MB)\" }" % n
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
        return ", ".join(l.strip() for l in r.stdout.splitlines()[:n]) if r.returncode == 0 else "unknown"
    return "unknown"


def say_stuck(env):
    """Idun's Resume died with memory still short, so she cannot free it: one Telegram message per stop naming what
    holds it, never silence (Mårten, 2026-12-13, story 5.23 AC1)."""
    if STUCK.exists():
        print("Short of memory and the Resume died; the person was already told.")
        return
    text = (f"The queue stopped: the Lighthouse is short of memory ({describe(env)}) and Idun could not free it. "
            f"Largest holders: {biggest_holders()}.")
    sent = tell("Idun", "stopped", text, needs="close what holds the memory, or restart the Lighthouse; the queue then starts again by itself")
    print(text)
    if sent:
        STUCK.parent.mkdir(parents=True, exist_ok=True)
        STUCK.write_text(json.dumps({"told": datetime.datetime.now().isoformat()}), encoding="utf-8")


def idle(a, plan_text):
    """The chain never waits for someone to notice (decision 56: it does not stop). When nothing is stopped, paused or
    done and no agent's issue is really running (a run that died counts as stopped), the round looks at the computer
    and starts a new Idun session with a Resume issue that names what stalled and what the computer looked like. No
    message to the person: the new session is the answer (Mårten, 2026-12-08: "Nu får jag pingar i Telegram när det
    stannar, det kan vi sluta med, kanske kan du starta en ny Idun session när kön stannar automatiskt?")."""
    if re.search(r"^\*\*(Stopped|Done):\*\*", plan_text, re.M):
        return
    c = company(a.company)
    open_ = [i for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200")) if i["status"] not in ("done", "cancelled")]
    running, stalled = busy_and_stalled(c, open_)
    resumes = [i for i in stalled if i["title"].startswith("Resume:")]
    if running:
        return
    env = environment()
    short = env["free_mb"] is not None and env["free_mb"] < LOW_MEMORY_MB
    if not short:
        STUCK.unlink(missing_ok=True)
    elif resumes:
        say_stuck(env)
        return
    work = [i for i in stalled if i not in resumes]
    if a.dry_run:
        print(f"Would start a new Idun session: nothing runs ({len(work)} stalled; {describe(env)}).")
        return
    for old in resumes:  # a Resume whose own run died: it goes, and a new session takes over
        call("PATCH", f"/issues/{old['id']}", {"status": "cancelled", "comment": "Its run died; a new Resume takes over."})
    lines = "\n".join(f"- {i['identifier']} ({i['status']}, unmoved {int(minutes_since(i.get('updatedAt')))} min): {i['title'][:90]}"
                      for i in work) or "- none: a step ended without sending the next"
    issue = call("POST", f"/companies/{c['id']}/issues", {
        "title": "Resume: the chain stood still",
        "description": ("No agent has a run going, and the build order in `plan.md` on main is neither stopped, paused nor "
                        f"done.\n\n**The computer at the stop:** {describe(env)}.\n\n**Stalled, the agent's run gone:**\n{lines}\n\n"
                        "Go on as `.heimai/paperclip/idun-chain.md` says under **Resume**: the computer first, then each stalled "
                        "issue started again, then **Next**: the next open step of the build order, one step at a time per "
                        "queue. Close this issue when the steps run."),
        "status": "todo",
        "assigneeAgentId": idun_of(c)["id"],
    })
    print(f"{issue.get('identifier')}: nothing ran ({len(work)} stalled; {describe(env)}); a new Idun session goes on.")
    # Told with its cause, so the person knows why it stood still (Mårten, 2026-12-18: "if the queue stops I need to know,
    # based on memory issues or something like that"); it goes on by itself, so nothing is asked of him.
    cause = ("memory is short, " if short else "") + (f"{len(work)} issue(s) whose run died" if work else "a step ended without sending the next")
    tell("Idun", "stopped", f"The queue stood still: {cause}. The computer: {describe(env)}.",
         next_=f"a new Idun session ({issue.get('identifier')}) takes it up")


def cmd_watch(a):
    """Whether the chain runs, for an agent's round (Mårten, 2026-12-08: Ivonne watches the queue on her rounds and warns
    him when it has stopped). Prints one line; exit 3 when no agent's issue has moved for `--minutes` while the build
    order is neither stopped, paused nor done, so the agent warns the person. Reads only."""
    root = Path(a.checkout).resolve()
    plan = root / "heimdocs" / "05-progress" / "plan.md"
    git(["fetch", "-q", "origin", "main"], root)
    text = git(["show", "origin/main:heimdocs/05-progress/plan.md"], root)[1] or (plan.read_text(encoding="utf-8") if plan.is_file() else "")
    held = re.search(r"^\*\*(Stopped|Done|Paused until):\*\*[^\n]*", text, re.M)
    c = company(a.company)
    names = {k: v["name"] for k, v in agents(c["id"]).items()}
    issues = items(call("GET", f"/companies/{c['id']}/issues?limit=200"))
    running, stalled = busy_and_stalled(c, [i for i in issues if i["status"] not in ("done", "cancelled")])
    if stalled:
        print("Stalled, the run gone: " + ", ".join(f"{i['identifier']} {names.get(i['assigneeAgentId'], '?')}" for i in stalled))
    if running:
        print("The chain runs: " + ", ".join(f"{i['identifier']} {names.get(i['assigneeAgentId'], '?')}" for i in running))
        return 0
    if held:
        print(f"The chain is held: {held.group(0)[:120]}")
        return 0
    last = max((i["updatedAt"] for i in issues), default="")
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(last.replace("Z", "+00:00"))).total_seconds() / 60 if last else 1e9
    if since < a.minutes:
        print(f"Between steps: nothing runs, the last change {int(since)} minutes ago.")
        return 0
    print(f"The chain has stood still for {int(since)} minutes: nothing runs, and the build order is neither stopped nor done.")
    return 3


def cmd_resume(a):
    """The chain's pause ends by itself (Mårten, 2026-12-07, near the credit limit: "Pausa till kl 13"): when the time in
    `**Paused until:**` at the top of the build order has passed, the line goes from main and Idun is woken to go on.
    The round runs it; no AI is used until she wakes."""
    root = Path(a.checkout).resolve()
    plan = root / "heimdocs" / "05-progress" / "plan.md"
    code, branch = git(["rev-parse", "--abbrev-ref", "HEAD"], root)
    if code != 0 or branch != "main":
        sys.exit(f"{root} is not on main ({branch}); the pause is read and lifted only on main.")
    if git(["pull", "-q", "--ff-only", "origin", "main"], root)[0] != 0 or not plan.is_file():
        sys.exit("main cannot fast-forward, or there is no plan.md; the pause is left as it is.")
    text = plan.read_text(encoding="utf-8")
    m = PAUSE.search(text)
    if not m:
        idle(a, text)
        return
    until = datetime.datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M")
    if datetime.datetime.now() < until:
        print(f"The chain is paused until {m.group(1)} {m.group(2)}.")
        return
    if a.dry_run:
        print(f"Would lift the pause ({m.group(1)} {m.group(2)}) and wake Idun.")
        return
    plan.write_text(text[:m.start()] + text[m.end():], encoding="utf-8", newline="\n")
    rel = plan.relative_to(root).as_posix()
    git(["add", "--", rel], root)
    git(["commit", "-q", "-m", f"plan: the pause until {m.group(1)} {m.group(2)} is over; the chain goes on", "--", rel], root)
    for _ in range(2):
        if git(["push", "-q", "origin", "main"], root)[0] == 0:
            break
        git(["pull", "-q", "--rebase", "origin", "main"], root)
    c = company(a.company)
    issue = call("POST", f"/companies/{c['id']}/issues", {
        "title": "Resume: the chain after its pause",
        "description": (f"The pause in the build order (until {m.group(1)} {m.group(2)}) is over and its line is gone from main. "
                        "Go on as `.heimai/paperclip/idun-chain.md` says from **Next**: the next open step of the build order, "
                        "unless a step is still running. Close this issue when the next step is sent."),
        "status": "todo",
        "assigneeAgentId": idun_of(c)["id"],
    })
    print(f"{issue.get('identifier')}: the pause is over; Idun is woken to go on.")


def cmd_leftovers(a):
    """The eval: a branch or task worktree merged into main for over a day fails the round (branch-sweep)."""
    spec = importlib.util.spec_from_file_location("branch_sweep", Path(__file__).resolve().parents[1] / "branch-sweep" / "sweep.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    root = Path(a.checkout).resolve()
    found = mod.find(root)
    found["servers"] = mod.leftover_servers(mod.running_servers(), [Path(t).as_posix().lower() for t in mod.live_worktrees(root, found)])
    n = sum(len(v) for v in found.values())
    if n:
        print(f"FAIL branch-sweep: {n} merged branches, worktrees or dev servers older than a day; run `python tools/branch-sweep/sweep.py clean`.", file=sys.stderr)
    return n


def cmd_offline(a):
    """The round frees an offline cloud folder no active session lists, except the Heim's keep list (HEI-52). Windows only
    (Explorer's menu); elsewhere it only prints. A step that cannot run is reported and does not fail the round."""
    spec = importlib.util.spec_from_file_location("offline", Path(__file__).resolve().parents[1] / "cloud-storage" / "offline.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    roots = [str(Path(a.checkout).resolve())]
    for w in (getattr(a, "watch_all", None) or []):
        roots += [str(r) for r in heims_in(w)]
    args = ["round", "--yes"] if sys.platform == "win32" else ["round"]
    for r in dict.fromkeys(roots):
        args += ["--sessions", r]
    try:
        mod.main(args)
    except SystemExit as e:
        print(f"offline: {e}", file=sys.stderr)
    except Exception as e:
        print(f"offline: the round could not run: {e}", file=sys.stderr)


def cmd_structure(a):
    """The eval: every template folder in every Heim on this computer is checked for its template's shape (story 5.18).
    Printed in the round, never sent to Telegram, and it does not fail the round: moving old folders is Saga's."""
    spec = importlib.util.spec_from_file_location("shape", Path(__file__).resolve().parents[1] / "brief" / "shape.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    roots = [Path(a.checkout).resolve()]
    for w in (getattr(a, "watch_all", None) or []):
        roots += heims_in(w)
    n = 0
    for root in dict.fromkeys(roots):
        for d in mod.find(root):
            off = mod.shape(d)
            if off:
                n += 1
                print(f"structure: {d} ({mod.kind_of(d)}): {off[0]}" + (f" (+{len(off) - 1} more)" if len(off) > 1 else ""))
    print(f"structure: {n} template folder(s) off their template's shape")
    return n


# The agents' health (2026-12-15, the person's ask that Paperclip never stand still in error for days unchecked):
# Idun stood in `error` from 2026-12-11, and on 2026-12-15 every Claude Code agent was down because the CLI's login
# had expired, while nothing told anyone. The round now looks every five minutes.
HEALTH = state_file("paperclip-health.json")
AUTH_ERROR = re.compile(r"oauth|authenticat|not logged in|log ?in|401|credential", re.I)
CLEAR_AFTER_MINUTES = 10   # an agent in error longer than this is cleared and woken once
RETRY_HOURS = 1            # an agent that falls back into error within this after a clear is told about, not cleared again
REMIND_HOURS = 6           # an alarm still true is told again after this


HELD = re.compile(r"^\*\*(Stopped|Done):\*\*[^\n]*", re.M)
HELD_HOURS = 24            # a build order held this long is told to the person, once a day while it lasts


def chain_held(checkout):
    """(the line that holds the chain, hours since it came onto main) or None. On 2026-12-15 a `**Done:**` line of
    2026-12-09 had held the chain for four days after the person resumed it, with nobody told."""
    root = Path(checkout).resolve()
    rel = "heimdocs/05-progress/plan.md"
    code, text = git(["show", f"origin/main:{rel}"], root)
    m = HELD.search(text or "") if code == 0 else None
    if not m:
        return None
    code, when = git(["log", "-1", "--format=%cI", "-S", m.group(0)[:80], "origin/main", "--", rel], root)
    return m.group(0)[:160], hours_since(when.strip()) if code == 0 and when.strip() else 1e9


def claude_logged_in():
    """Whether the Claude CLI the agents run is signed in on this computer: True, False, or None when it cannot be asked.
    The desktop app's CLAUDE*/ANTHROPIC* variables are left out, since with them the CLI reports the app's login."""
    import shutil
    exe = shutil.which("claude")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, encoding="utf-8", timeout=120, env=claude_env())
        return bool(json.loads(r.stdout).get("loggedIn"))
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def claude_env():
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}


def cmd_login(a):
    """Signs the Claude CLI in for the agents: `claude auth login` without the desktop app's variables, so the CLI's own
    login is made and checked, not the app's. The browser part is the person's."""
    import shutil
    exe = shutil.which("claude")
    if not exe:
        sys.exit("No `claude` on this computer's PATH.")
    subprocess.run([exe, "auth", "login"], env=claude_env())
    print("Signed in." if claude_logged_in() else "Still not signed in: run it again.")


def hours_since(stamp):
    return minutes_since(stamp) / 60 if stamp else 1e9


def cmd_health(a):
    """Every agent in every Heim instance: one in `error` is cleared and woken once when the cause is gone; one whose
    cause stays (an expired login, an error that comes back) is told to the person on Telegram at once and every six
    hours until it is fixed, and once more when it runs again. An alarm, not a decision, so it is sent also where
    --no-notify keeps the decisions at the computer. Exit 2 while something is down."""
    try:
        state = json.loads(HEALTH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    cleared, told = state.get("cleared", {}), state.get("told")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    down, fixed = [], []
    every = [(c, ag) for c in items(call("GET", "/companies")) for ag in agents(c["id"]).values()]
    login = claude_logged_in() if any(ag.get("adapterType") == "claude_local" for _, ag in every) else None
    if login is False:
        down.append("Claude's login on the Lighthouse has expired, so no Claude Code agent can run. "
                    "Sign in at the Lighthouse: `python paperclip.py login` (the paperclip tool's folder).")
    for c, ag in every:
        if ag.get("status") != "error":
            continue
        name = f"{c.get('issuePrefix') or c['name']}/{ag['name']}"
        reason = (ag.get("errorReason") or "no reason given").strip().splitlines()[-1][:200]
        auth = bool(AUTH_ERROR.search(ag.get("errorReason") or ""))
        if auth and ag.get("adapterType") == "claude_local" and login is not True:
            continue                       # told above, cleared once the login is back
        if minutes_since(ag.get("updatedAt")) < CLEAR_AFTER_MINUTES:
            continue
        if hours_since(cleared.get(ag["id"])) < RETRY_HOURS:
            down.append(f"{name} is in error again after being cleared: {reason}")
            continue
        if a.dry_run:
            print(f"health: would clear {name} ({reason}) and wake it")
            continue
        call("POST", f"/agents/{ag['id']}/clear-error", {})
        # A wake with no issue does nothing: the agent does not know what it was woken for (found 2026-12-15).
        # So it is woken once per open issue it holds, oldest first, each run scoped to its issue.
        held = sorted((i for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200"))
                       if i.get("assigneeAgentId") == ag["id"] and i["status"] in ("todo", "in_progress")),
                      key=lambda i: i.get("createdAt") or "")
        for i in held:
            call("POST", f"/agents/{ag['id']}/wakeup", {"source": "on_demand", "reason": "resume after its error was cleared",
                                                        "payload": {"issueId": i["id"]}})
        cleared[ag["id"]] = now
        fixed.append(f"{name} cleared and woken on {len(held)} issue(s) ({reason})")
    for f in fixed:
        print(f"health: {f}")
    for d in down:
        print(f"health: DOWN {d}")
    held = chain_held(getattr(a, "checkout", None) or HOME)
    held_told = state.get("held_told")
    if held and held[1] >= HELD_HOURS:
        print(f"health: the chain has been held for {int(held[1])} hours by {held[0]}")
        if hours_since(held_told) >= 24 and not a.dry_run:
            text = f"The build order has held the queue for {int(held[1] // 24)} day(s), so nothing is built: {held[0]}"
            if tell("Paperclip", "stopped", text, needs="remove that line from heimdocs/05-progress/plan.md to let it run, or leave it if the stop is meant"):
                held_told = now
        elif a.dry_run:
            print("health: would tell the person the chain is held")
    elif not held:
        held_told = None
    key = "\n".join(sorted(down))
    send = None
    if down and (not told or told.get("key") != key or hours_since(told.get("at")) >= REMIND_HOURS):
        send = "Paperclip on the Lighthouse:\n- " + "\n- ".join(down)
    elif not down and told:
        send = "Paperclip on the Lighthouse"
    if send and not a.dry_run:
        ok = (tell("Paperclip", "needs", send, needs="what each line says; the queue waits until then") if down
              else tell("Paperclip", "running", send))
        if ok:
            told = {"key": key, "at": now} if down else None
    elif send:
        print(f"health: would tell the person: {send}")
    if not down:
        print("health: every agent can run" + (f"; {len(fixed)} cleared" if fixed else ""))
    if not a.dry_run:
        HEALTH.parent.mkdir(parents=True, exist_ok=True)
        HEALTH.write_text(json.dumps({"cleared": cleared, "told": told, "held_told": held_told}, indent=1), encoding="utf-8")
    return 2 if down else 0


EVENTS_SEEN = state_file("paperclip-events.json")


def cmd_events(a):
    """Short lines on the development channel as the chain's issues move (Mårten, 2026-12-18: "short lines when something
    is planned, delivered or failed"): a new issue is planned, one done is delivered, one blocked failed, one waiting for
    the board's yes needs him. The first round only remembers what it sees. A Resume is told by the round that made it."""
    c = company(a.company)
    issues = items(call("GET", f"/companies/{c['id']}/issues?limit=200"))
    try:
        seen = json.loads(EVENTS_SEEN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = None
    status = {i["id"]: ("board" if waits_for_board(i) else i["status"]) for i in issues}
    prefix = c.get("issuePrefix") or ""
    if seen is not None:
        for i in sorted(issues, key=lambda x: x.get("updatedAt") or ""):
            was, now_ = seen.get(i["id"]), status[i["id"]]
            if was == now_ or i["title"].startswith("Resume:"):
                continue
            what = shown(i)[:120]
            # A GitHub issue's run links to the GitHub issue; else the issue's document in the glass, which opens on any
            # device without Paperclip's login; Paperclip's own page only while the talk has not written it.
            link = gh_link(i) or glass_link(getattr(a, "checkout", None), i["identifier"]) or f"{web()}/{prefix}/issues/{i['identifier']}"
            if was is None and now_ not in ("done", "cancelled"):
                tell("Paperclip", "planned", what, link=link, dry=a.dry_run)
            elif now_ == "done":
                # Done only after Idun's review and merge (idun-chain.md, step 5), whose note ends with where to try it.
                notes = [x.get("body") or "" for x in items(call("GET", f"/issues/{i['id']}/comments"))]
                tries = [m.group(1).strip() for n in notes for m in [re.search(r"Try it:\s*(.+)", n)] if m]
                place = tries[-1] if tries else None
                url = re.search(r"https?://\S+", place or "")
                tell("Paperclip", "delivered", f"{what} (reviewed and merged by Idun)" + (f"; try it: {place}" if place and not url else ""),
                     link=url.group(0).rstrip(".,)") if url else link, dry=a.dry_run)
            elif now_ == "blocked":
                tell("Paperclip", "failed", what, needs="open the issue: it says what it waits for", link=link, dry=a.dry_run)
            elif now_ == "board":
                tell("Paperclip", "needs", what, needs="approve it in Paperclip (In review to Done), or set it to In progress with what to change",
                     link=link, dry=a.dry_run)
    if not a.dry_run:
        EVENTS_SEEN.parent.mkdir(parents=True, exist_ok=True)
        EVENTS_SEEN.write_text(json.dumps(status), encoding="utf-8")


def cmd_round(a):
    """The scheduled round: the agents' health, the board's statuses, the doorbell, the chain's pause, then the notices
    (unless --no-notify)."""
    try:
        cmd_health(a)
    except SystemExit as e:
        if e.code not in (0, None):
            print(e.code, file=sys.stderr)
    for step in (cmd_mirror, cmd_talk, cmd_doorbell, cmd_labels, cmd_resume, cmd_events):
        try:
            step(a)
        except SystemExit as e:
            if e.code not in (0, None):
                print(e.code, file=sys.stderr)
    if not a.no_notify:
        cmd_notify(a)
    # The round no longer keeps the development bot's listener alive (Mårten, 2026-12-19, translated: "my bots are all
    # to talk to OpenClaw; none is to catch things and leave them to the Paperclip queue; rather the other way round,
    # news from the queue going to the agent in OpenClaw, which sends it to me"). The bot is Idun's agent in OpenClaw.
    cmd_structure(a)
    cmd_offline(a)
    return 1 if cmd_leftovers(a) else 0


def cmd_now_develop(a):
    """Develop Now, the worker that builds a now-request (decision 57): a Paperclip agent of its own with a worktree of
    its own beside the chain's Mimir, made once from Mimir's settings, its instructions the worker's `prompt.md`.
    Running it again changes nothing that is already there."""
    c = company(a.company)
    team = agents(c["id"]).values()
    if any(x["name"].lower() == NOW_AGENT.lower() for x in team):
        print(f"{c['name']} has {NOW_AGENT} already.")
        return
    mimir = next((x for x in team if x["name"].lower() == "mimir"), None)
    if not mimir:
        sys.exit(f"{c['name']} has no agent named Mimir to copy.")
    home = Path(a.checkout).resolve()
    tree = home.parent / f"{home.name}-pc-develop-now"
    config = dict(mimir.get("adapterConfig") or {})
    config["cwd"] = tree.as_posix()
    # Its fixed prompt, read from its own worktree; the prompt points to mimir.md only for the shared steps.
    config["instructionsFilePath"] = (tree / NOW_PROMPT).as_posix()
    # Mimir's bundle points at mimir.md; Develop Now's is the worker's own folder, or Paperclip loads Mimir's entry file.
    if "instructionsRootPath" in config or "instructionsEntryFile" in config:
        config.update({"instructionsRootPath": (tree / NOW_PROMPT).parent.as_posix(),
                       "instructionsEntryFile": (tree / NOW_PROMPT).name, "instructionsBundleMode": "external"})
    if a.dry_run:
        print(f"would add the worktree {tree} at origin/main and the agent {NOW_AGENT} in {c['name']} "
              f"({mimir.get('adapterType')}, cwd {config['cwd']})")
        return
    if not tree.exists():
        git(["fetch", "-q", "origin"], home)
        code, out = git(["worktree", "add", "--detach", tree.as_posix(), "origin/main"], home)
        if code != 0:
            sys.exit(f"The worktree {tree} could not be made: {out[:300]}")
    made = call("POST", f"/companies/{c['id']}/agents", {
        "name": NOW_AGENT,
        "role": mimir.get("role") or "engineer",
        "title": "Builds a small change at once, beside the chain's Mimir",
        "adapterType": mimir.get("adapterType"),
        "adapterConfig": config,
        "runtimeConfig": mimir.get("runtimeConfig") or {"heartbeat": {"enabled": False, "wakeOnDemand": True}},
        # The Claude CLI as Mimir runs it: Paperclip 2026.12 otherwise picks its own Runner for claude_local, which
        # approves every tool (`approve-all`), drops the turn limit and refuses `permissionMode` with a 422.
        "runner": "legacy",
    })
    print(f"{NOW_AGENT}: made in {c['name']} ({(made or {}).get('id', '?')}), working in {tree}.")


def read_on_main(checkouts, ref):
    """A file named `<repo>:<path>` (or a path in the first checkout), read from its repo's origin/main."""
    repo, sep, rel = ref.partition(":")
    if not sep or re.match(r"^[A-Za-z]$", repo):
        repo, rel = "", ref
    for root in checkouts:
        name = Path(git(["rev-parse", "--path-format=absolute", "--git-common-dir"], root)[1]).parent.name
        url = git(["remote", "get-url", "origin"], root)[1]
        if repo and repo.lower() not in (name.lower(), re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1]).lower()):
            continue
        git(["fetch", "-q", "origin", "main"], root)
        code, text = git(["show", f"origin/main:{rel}"], root)
        if code == 0:
            return root, rel, text
    return None, rel, ""


def add_to_queue(root, rel, line, trailer):
    """One line under the session file's `## Queue` on origin/main, written in a worktree of its own, so the checkout
    someone works in is never touched. The asking agent reads its queue (decision 54, the queue-sweep skill)."""
    tmp = Path(os.environ.get("TEMP", "/tmp")) / f"heim-now-reply-{os.getpid()}"
    code, out = git(["worktree", "add", "--detach", tmp.as_posix(), "origin/main"], root)
    if code != 0:
        return False, out[:200]
    try:
        path = tmp / rel
        lines = path.read_text(encoding="utf-8").split("\n")
        at = next((k for k, l in enumerate(lines) if l.strip() == "## Queue"), None)
        if at is None:
            nxt = next((k for k, l in enumerate(lines) if l.startswith("## ")), len(lines))
            lines[nxt:nxt] = ["## Queue", ""]
            at = nxt
        end = next((k for k in range(at + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
        while end > at + 1 and not lines[end - 1].strip():
            end -= 1
        lines.insert(end, line)
        path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
        git(["add", rel], tmp)
        code, out = git(["commit", "-q", "-m", f"heim: a now-answer in the queue of {Path(rel).name}\n\n{trailer}".rstrip()], tmp)
        if code != 0:
            return False, out[:200]
        for _ in range(2):
            code, out = git(["push", "-q", "origin", "HEAD:main"], tmp)
            if code == 0:
                return True, ""
            git(["pull", "-q", "--rebase", "origin", "main"], tmp)
        return False, out[:200]
    finally:
        git(["worktree", "remove", "--force", tmp.as_posix()], root)


def cmd_reply(a):
    """Answer the session that asked for a now-change (decision 57): live where a run can reach it (OpenClaw through its
    gateway; Claude Code by Idun's own SendMessage, which a script cannot send), always a line in its session file's
    `## Queue`, and Telegram only when neither reached it."""
    checkouts = [Path(x).resolve() for x in [*(a.checkout or []), a.home]]
    root, rel, text = read_on_main(checkouts, a.handover)
    if not root:
        sys.exit(f"{a.handover} is not on origin/main of {', '.join(p.name for p in checkouts)}; give its repo's checkout "
                 "with --checkout.")
    head = text.split("\n---\n", 1)[0]
    field = lambda k: (re.search(rf"^{k}:[ \t]*(.*?)\s*$", head, re.M) or [None, ""])[1]
    if field("now").lower() != "yes":
        sys.exit(f"{rel} is not marked `now: yes`; only a now-request is answered this way.")
    host, peer, file = field("reply_host"), field("reply_peer"), field("reply_file")
    line = f"- [ ] ⚡ Now, from Idun ({datetime.date.today().isoformat()}): {a.text}"
    reached = []
    if host.startswith("openclaw:"):
        spec = importlib.util.spec_from_file_location("notify", NOTIFY)
        notify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notify)
        cmd = notify.openclaw_cmd()
        args = (cmd or []) + ["agent", "--session-id", host.split(":", 1)[1], "--message", a.text, "--json"]
        if not cmd:
            print("OpenClaw: not on this computer.")
        elif a.dry_run:
            print(f"OpenClaw: would run a turn in the session {host.split(':', 1)[1]}.")
        else:
            r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=700)
            print("OpenClaw: " + ("the session has the answer." if r.returncode == 0 else f"failed ({(r.stderr or r.stdout)[-200:]})"))
            if r.returncode == 0:
                reached.append("OpenClaw")
    queued = False
    if file:
        froot, frel, _ = read_on_main(checkouts, file)
        if not froot:
            print(f"Queue: {file} is not on origin/main here, so no line was written.")
        elif a.dry_run:
            print(f"Queue: would add to {file}: {line}")
            queued = True
        else:
            queued, err = add_to_queue(froot, frel, line, a.trailer)
            print(f"Queue: {'a line in ' + file + ' on main.' if queued else 'failed (' + err + ').'}")
    if peer:
        print(f"Claude Code: send the answer live yourself, SendMessage to \"{peer}\" (ListAgents shows whether it is up).")
    if a.telegram or (not reached and not queued and not peer):
        args = [PYTHON, str(NOTIFY), "--from", "Idun", "--text", a.text] + (["--dry-run"] if a.dry_run else [])
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=180)
        print("Telegram: " + ("sent." if r.returncode == 0 else f"failed ({(r.stderr or r.stdout).strip()[:200]})."))


def cmd_assign(a):
    """Wake the agent on an issue `issue --no-push` made and left unassigned, once its handover is on main: a
    prepared piece of work started on the person's go."""
    c = company(a.company)
    issue = call("GET", f"/issues/{a.identifier}")
    if issue.get("companyId") != c["id"]:
        sys.exit(f"{a.identifier} is not in {c['name']}.")
    if issue.get("assigneeAgentId"):
        sys.exit(f"{a.identifier} is already assigned.")
    to = next((x for x in agents(c["id"]).values() if x["name"].lower() == a.to.lower()), None)
    if not to:
        sys.exit(f"No agent named {a.to!r} in {c['name']}.")
    code, root = git(["rev-parse", "--show-toplevel"], Path(a.checkout).resolve())
    if code != 0:
        sys.exit(f"Not a git checkout: {a.checkout}")
    git(["fetch", "-q", "origin"], root)
    code, _ = git(["cat-file", "-e", f"origin/main:{a.handover}"], root)
    if code != 0:
        sys.exit(f"{a.handover} is not on main yet; push it first, so the agent starts from it.")
    call("PATCH", f"/issues/{issue['id']}", {
        "assigneeAgentId": to["id"],
        "description": (issue.get("description") or "") + f"\n\n**Start from the handover:** `{a.handover}` (on main). Take it, keep it, and wrap it as `{agent_file(to['name'])}` says.",
    })
    print(f"{a.identifier}: assigned to {to['name']}, who starts from {a.handover}.")


BUILD_REPOS = ["whiteport-collective/HeimAI-Dev"]
BUILD_AGENTS = {"build": "Develop Now", "build:mimir": "Mimir"}


def cmd_labels(a):
    """The label `build` starts a run (issue #121; Mårten, 2026-12-20, translated: "I will not start issues through
    Telegram that often"): each open issue labelled `build` (Develop Now) or `build:mimir` (Mimir) in the repos the
    round watches gets its run, and the label comes off, so a label is a button wherever the issue is seen."""
    repos = getattr(a, "build_repo", None) or BUILD_REPOS
    for repo in repos:
        try:
            found = json.loads(gh("issue", "list", "-R", repo, "--state", "open", "--limit", "100", "--json", "number,labels"))
        except Exception as e:  # noqa: BLE001 - one repo's trouble never stops the round
            print(f"build labels: {repo} not read: {e}", file=sys.stderr)
            continue
        for gi in found:
            names = [l["name"] for l in gi.get("labels") or []]
            label = next((x for x in names if x in BUILD_AGENTS), None)
            if not label:
                continue
            ref = f"{repo}#{gi['number']}"
            run = argparse.Namespace(**{**vars(a), "ref": ref, "agent": BUILD_AGENTS[label], "reviewer": "Idun",
                                        "board_user": os.environ.get("PAPERCLIP_BOARD_USER", "local-board"),
                                        "dry_run": getattr(a, "dry_run", False)})
            started = True
            try:
                started = cmd_run(run) in (0, None)
            except SystemExit as e:
                # Already running is as good as started; anything else keeps the label, so the next round tries again.
                started = "already running" in str(e.code)
                print(f"build labels: {ref}: {e.code}", file=sys.stderr)
            if started and not getattr(a, "dry_run", False):
                gh("issue", "edit", str(gi["number"]), "-R", repo, "--remove-label", label)
                print(f"build labels: {ref} started by its label {label}, which came off.")
    return 0


def cmd_run(a):
    """A GitHub issue run by an agent in Paperclip (decision 66): an issue titled `#<n> <title>` that links the GitHub
    issue as the task, assigned to the agent, which wakes it; then the issue's Status on the board is In Progress."""
    m = GH_REF.match(a.ref.strip())
    if not m:
        sys.exit("Give the GitHub issue as <owner/repo>#<n>, such as whiteport-collective/HeimAI-Dev#113.")
    repo, n = m.group(1), int(m.group(2))
    gi = json.loads(gh("issue", "view", str(n), "-R", repo, "--json", "number,title,url,state"))
    if gi["state"] != "OPEN":
        sys.exit(f"#{n} is {gi['state'].lower()} on GitHub; there is nothing to run.")
    branch = f"pc/{n}-{slug(gi['title'])}".rstrip("-")
    title = f"#{n} {gi['title']}"
    title = (title[:110] + "…") if len(title) > 111 else title
    description = (f"**GitHub issue:** [{repo}#{n}]({gi['url']})\n\n"
                   f"**The GitHub issue is the task**, and its *Done means* is what done means. Read it with "
                   f"`gh issue view {n} -R {repo} --comments`, work on the branch `{branch}`, open a pull request whose body "
                   f"says `Closes #{n}`, and write the closing note as a comment on the GitHub issue, as "
                   f"`.heimai/paperclip/mimir.md` says under **A run named by a GitHub issue**.")
    if a.dry_run:
        print(f"would make in Paperclip ({a.company}): {title}\n"
              f"  assigned to {a.agent}, which wakes it; reviewed by {a.reviewer}, then the board's yes\n"
              f"  branch {branch}\n\n{description}\n")
        print(f"the board: {board_status(repo, gi['url'], 'In Progress', dry=True)}")
        return 0
    c = company(a.company)
    found = agents(c["id"]).values()
    to = next((x for x in found if x["name"].lower() == a.agent.lower()), None)
    reviewer = next((x for x in found if x["name"].lower() == a.reviewer.lower()), None)
    if not to or not reviewer:
        sys.exit(f"No agent named {(a.agent if not to else a.reviewer)!r} in {c['name']}.")
    running = [i for i in items(call("GET", f"/companies/{c['id']}/issues?limit=200"))
               if i["status"] not in ("done", "cancelled") and gh_link(i) == gi["url"]]
    if running:
        sys.exit(f"#{n} is already running in Paperclip ({running[0]['identifier']}); nothing new is made.")
    issue = call("POST", f"/companies/{c['id']}/issues", {"title": title, "description": description, "status": "todo",
                                                          "executionPolicy": stages(reviewer["id"], a.board_user)})
    # Assigned once made, as `assign` does, which wakes the agent.
    call("PATCH", f"/issues/{issue['id']}", {"assigneeAgentId": to["id"]})
    print(f"#{n} {gi['title']}: running in Paperclip, assigned to {to['name']}, on the branch {branch}.")
    try:
        print(f"the board: {board_status(repo, gi['url'], 'In Progress')}")
    except SystemExit as e:
        print(f"the board: not set ({e.code})", file=sys.stderr)
        return 1
    return 0


def main():
    ap = argparse.ArgumentParser(description="Idun's desk for the Paperclip loop")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("issue", help="make an issue from a thread's point")
    i.add_argument("--thread", required=True)
    i.add_argument("--point", required=True)
    i.add_argument("--to", help="the agent who builds it (default: Mimir, or Develop Now with --now)")
    i.add_argument("--now", metavar="REPO:HANDOVER", help="a now-request: the handover that asked, built by Develop Now")
    i.add_argument("--reviewer", default="Idun")
    i.add_argument("--board-user", default=os.environ.get("PAPERCLIP_BOARD_USER", "local-board"))
    i.add_argument("--desk-agent", default="Idun", help="the agent the handover is from")
    i.add_argument("--no-push", action="store_true", help="commit the handover but neither push nor assign")
    i.add_argument("--trailer", default="", help="lines to end the commit message with (Co-Authored-By: …)")
    s_ = sub.add_parser("assign", help="wake the agent on an issue made with issue --no-push, once its handover is on main")
    s_.add_argument("identifier")
    s_.add_argument("--handover", required=True, help="the handover's path from the repo's root, as issue printed it")
    s_.add_argument("--to", default="Mimir")
    s_.add_argument("--checkout", default=".", help="the Heim's checkout (default: here)")
    rn = sub.add_parser("run", help="a GitHub issue run by an agent: a Paperclip issue named #<n>, the agent woken, the board In Progress")
    rn.add_argument("ref", metavar="OWNER/REPO#N", help="the GitHub issue, such as whiteport-collective/HeimAI-Dev#113")
    rn.add_argument("--agent", required=True, help="the Paperclip agent who builds it (Develop Now for a small piece, Mimir for a larger)")
    rn.add_argument("--reviewer", default="Idun")
    rn.add_argument("--board-user", default=os.environ.get("PAPERCLIP_BOARD_USER", "local-board"))
    rn.add_argument("--dry-run", action="store_true", help="read the issue and the board, make and change nothing")
    lb = sub.add_parser("labels", help="start a run for each open issue labelled build (Develop Now) or build:mimir, and take the label off")
    lb.add_argument("--build-repo", action="append", help="a repo to watch (default whiteport-collective/HeimAI-Dev)")
    lb.add_argument("--dry-run", action="store_true")
    d = sub.add_parser("desk", help="where things stand: waiting for the person's yes, questions for them, running")
    wt = sub.add_parser("watch", help="whether the chain runs; exit 3 when it has stood still (for an agent's round)")
    wt.add_argument("--checkout", default=HOME, help="the Heim's main checkout")
    wt.add_argument("--minutes", type=int, default=30, help="how long nothing may move before it counts as standing still")
    wt.add_argument("--company", default=os.environ.get("PAPERCLIP_COMPANY", "HeimAI-Dev"))
    g = sub.add_parser("ping", help="hand feedback to Idun: the handover to main, then an issue that wakes her")
    g.add_argument("--handover", required=True, help="a handover to Idun, written with the handover tool")
    g.add_argument("--title", help="the issue's title (default: Feedback: <the handover's summary>)")
    g.add_argument("--trailer", default="", help="lines to end the commit message with (Co-Authored-By: …)")
    g.add_argument("--home", default=HOME, help="the Heim's main checkout, whose handovers the mirror follows")
    aw = sub.add_parser("answer", help="answer Idun's questions on an issue, which wakes her, then wait for her reply")
    aw.add_argument("identifier")
    aw.add_argument("--text", help="the answer")
    aw.add_argument("--from", dest="sender", default="an agent", help="the agent answering")
    aw.add_argument("--wait-only", action="store_true", help="post nothing; only wait for Idun's next comment")
    for p in (g, aw):
        p.add_argument("--no-wait", action="store_true", help="do not wait for Idun's answer")
        p.add_argument("--wait", type=float, default=9, help="minutes to wait for Idun's answer (default 9)")
    g.add_argument("--now", action="store_true", help="a now-request (the handover has now: yes): Idun builds it at once")
    y = sub.add_parser("reply", help="answer the session that asked for a now-change: live, its queue, Telegram last")
    y.add_argument("--handover", required=True, help="the now-request, <repo>:<path> or a path in --home")
    y.add_argument("--text", required=True, help="the answer: what changed, the commit, how to try it on localhost")
    y.add_argument("--checkout", action="append", help="a checkout of the asking repo, when it is not --home (repeatable)")
    y.add_argument("--home", default=HOME, help="the Heim's main checkout")
    y.add_argument("--telegram", action="store_true", help="send on Telegram too (when the live answer did not reach it)")
    y.add_argument("--trailer", default="", help="lines to end the commit message with (Co-Authored-By: …)")
    y.add_argument("--dry-run", action="store_true")
    w = sub.add_parser("now-develop", help="make Develop Now once: a Paperclip agent and a worktree of its own for now-requests")
    w.add_argument("--checkout", default=HOME, help="the Heim's main checkout, beside which the worktree goes")
    w.add_argument("--dry-run", action="store_true")
    n = sub.add_parser("done", help="close an issue and its point")
    n.add_argument("identifier")
    n.add_argument("--thread", help="the thread (not for a GitHub issue's run)")
    n.add_argument("--point", help="words in the point (not for a GitHub issue's run)")
    n.add_argument("--note")
    o = sub.add_parser("notify", help="tell the person on Telegram about issues newly waiting for their yes")
    o.add_argument("--dry-run", action="store_true")
    ev = sub.add_parser("events", help="short lines on the development channel as issues are planned, delivered or fail")
    ev.add_argument("--dry-run", action="store_true")
    sub.add_parser("login", help="sign the Claude CLI in for the agents, outside the desktop app's own login")
    h = sub.add_parser("health", help="clear and wake an agent in error once its cause is gone; tell the person what stays down")
    h.add_argument("--dry-run", action="store_true")
    h.add_argument("--checkout", default=HOME, help="the Heim's main checkout, whose build order may hold the chain")
    m = sub.add_parser("mirror", help="set each handover's status on main from its issue in Paperclip, for the board")
    tk = sub.add_parser("talk", help="write each issue and its conversation into the Heim, for the glass and the Telegram links")
    r = sub.add_parser("round", help="the scheduled round: mirror, talk, doorbell, then notify")
    r.add_argument("--no-notify", action="store_true", help="skip the Telegram notices (off where another channel already tells the person)")
    b = sub.add_parser("doorbell", help="wake Idun for each new handover to her on origin/main of the watched repos")
    for p in (m, r, b, tk):
        p.add_argument("--checkout", default=".", help="the Heim's main checkout (default: here)")
        p.add_argument("--dry-run", action="store_true")
    d.add_argument("--checkout", default=HOME, help="the Heim's main checkout")
    for p in (r, b, d):
        p.add_argument("--watch", action="append", help="another repo's checkout to watch for handovers to Idun (repeatable)")
        p.add_argument("--watch-all", action="append", default=None,
                       help="a folder to search for every Heim on this computer, three folders down (repeatable; the desk: the dev root)")
        p.add_argument("--since", default="2026-12-06", help="only handovers from this date on (YYYY-MM-DD)")
    for p in (i, s_, rn, d, g, y, w, aw, n, o, ev, m, r, b, tk):
        p.add_argument("--company", default=os.environ.get("PAPERCLIP_COMPANY", "HeimAI-Dev"))
    a = ap.parse_args()
    sys.exit({"issue": cmd_issue, "assign": cmd_assign, "run": cmd_run, "labels": cmd_labels, "desk": cmd_desk, "ping": cmd_ping, "answer": cmd_answer, "done": cmd_done, "notify": cmd_notify, "events": cmd_events,
     "mirror": cmd_mirror, "talk": cmd_talk, "health": cmd_health, "login": cmd_login, "round": cmd_round, "doorbell": cmd_doorbell, "reply": cmd_reply, "now-develop": cmd_now_develop, "watch": cmd_watch}[a.cmd](a) or 0)


if __name__ == "__main__":
    main()
