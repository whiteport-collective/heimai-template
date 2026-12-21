#!/usr/bin/env python3
"""Create a new Heim's floor plan and folders from templates/heim/, or add a person to one.

Shows what it would write and writes nothing without --yes. Never overwrites: a file
that exists is kept and reported. See tool.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import unicodedata
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
try:
    import floor  # type: ignore
except ImportError:  # heim-floor not beside this tool: a minimal stand-in
    floor = None

TEMPLATES = (HERE / ".." / ".." / "templates" / "heim").resolve()
AGENTS_SOURCE = (HERE / ".." / "..").resolve()          # agents/heim/ (or the delivery folder in HeimAI-Dev)
CODE_MARKERS = ("package.json", "pyproject.toml", "Cargo.toml", "go.mod", "composer.json", "src")
GITIGNORE_NEEDS = (".heim-notify.txt", ".heimai/machine/notify.txt")  # the machine folder itself is in git (the Watchdog)


def utf8() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def fill(text: str, values: dict) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values.get(m.group(1), m.group(0))), text)


def template(rel: str) -> str:
    return (TEMPLATES / rel).read_text(encoding="utf-8")


def persona_line(agent: str) -> str:
    """The first sentence of an agent's persona description, for the agents table."""
    p = AGENTS_SOURCE / "agents" / agent / "persona.md"
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return "(not in this source)"
    m = re.search(r"^description:\s*(.+)$", text, re.MULTILINE)
    if not m:
        return ""
    first = re.split(r"(?<=\.)\s", m.group(1).strip(), maxsplit=1)[0]
    return first.rstrip(".")

def yq(value: str) -> str:
    """A YAML scalar: plain when that is safe, else double-quoted, so a colon, a # or a leading
    indicator in a name or description never makes the floor plan invalid (HEI-219 gap 4)."""
    v = str(value)
    unsafe = (v == "" or v != v.strip() or re.search(r": |:$| #|\t", v) or v[0] in "!&*?|>%@`\"'[]{}#,-:"
              or v.lower() in ("null", "~", "true", "false", "yes", "no", "on", "off") or re.fullmatch(r"[-+]?[0-9.]+", v))
    if not unsafe:
        return v
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def slug(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")   # Sommarkaféet: sommarkafeet
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


class Plan:
    def __init__(self, root: Path, shown_from: Path | None = None):
        self.root = root
        self.shown_from = shown_from or root
        self.items: list[tuple[Path, str | None, str]] = []   # (path, content or None for a note, note)

    def add(self, rel: str, content: str) -> None:
        self.items.append((self.root / rel, content, ""))

    def note(self, rel: str, text: str) -> None:
        self.items.append((self.root / rel, None, text))

    def show_and_write(self, write: bool) -> int:
        new = kept = 0
        for path, content, note in self.items:
            rel = path.relative_to(self.shown_from).as_posix()
            if content is None:
                print(f"  note   {rel}: {note}")
                continue
            if path.exists():
                kept += 1
                print(f"  kept   {rel}  (exists, not changed)")
                continue
            new += 1
            print(f"  {'wrote ' if write else 'new   '} {rel}")
            if write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8", newline="\n")
        if not write:
            print(f"\n{new} new, {kept} kept. Nothing written: run again with --yes to write.")
        else:
            print(f"\n{new} written, {kept} kept.")
        return 0


def existing_heim(folder: Path) -> Path | None:
    for p in (folder / ".heimai" / "heimai.yaml", folder / "heim.yaml", folder / "heimai.yaml"):
        if p.is_file():
            return p
    return None


def cmd_create(a) -> int:
    root = Path(a.into or ".").resolve()
    found = existing_heim(root)
    if found:
        print(f"Refused: {root} is already a Heim ({found.relative_to(root).as_posix()}). Nothing written.")
        print("Show it with heim-status; a Heim is never scaffolded twice.")
        return 3
    if a.kind == "private" and a.governance:
        print("Refused: a private Heim has no governance (decision 15). Nothing written.")
        return 2
    code = [m for m in CODE_MARKERS if (root / m).exists()]
    heimdocs = (a.heimdocs or ".heimai/").replace("\\", "/")
    if heimdocs.startswith("/") or ".." in heimdocs.split("/"):
        print(f"Refused: --heimdocs must be a folder inside the Heim, not {a.heimdocs}. Nothing written.")
        return 2
    hd = "" if heimdocs in (".", "./") else heimdocs.rstrip("/") + "/"
    agents = [x.strip() for x in (a.agents or "idun").split(",") if x.strip()]
    today = a.date or dt.date.today().isoformat()
    org_line = f"organization: {yq(a.organization)}\n" if a.organization else ""
    # The business's logo, already saved in the Heim's documents (business.md, The logo; HEI-144).
    logo_line = ""
    if a.logo:
        logo = re.sub(r"^\./", "", a.logo.strip())
        if not re.search(r"\.(svg|png|jpe?g|webp|gif)$", logo, re.I) or logo.startswith("/") or ".." in logo.split("/"):
            print(f"Refused: --logo must be an image file (svg, png, jpg, webp, gif) inside the Heim's documents, not {a.logo}. Nothing written.")
            return 2
        if not (root / (hd + logo)).is_file():
            print(f"Refused: the logo {hd + logo} is not there; save it first (onboarding's business.md, The logo). Nothing written.")
            return 2
        logo_line = f"logo: {yq(hd + logo)}  # beside the Heim's name in the glass's Heim menu\n"
    gov_line = ("# governance: governance-compliance/   # added by governance-init when the business wants a policy"
                if a.kind == "business" else "")
    if a.inherits:
        inherits = "inherits:\n" + "".join(
            f"  - from: {src}\n    take: [agents/heim]\n" for src in a.inherits)
    else:
        inherits = ("# inherits:                  # what is copied in, and from where; each copy gets a .source\n"
                    "#   - from: github:<owner>/HeimAI\n#     take: [agents/heim]\n")
    if a.kind == "private":
        policy = ("A private Heim has no governance: the person's soul files are the rules, and Heim's defaults "
                  "are offered as advice with the reason first.")
    else:
        policy = ("The policy is read in the order of `governance-compliance/policies.md` once it is set up; "
                  "until then Heim's defaults are offered as advice.")
    values = {
        "name": yq(a.name), "description": yq(a.description or f"{a.name}'s Heim"), "kind": a.kind, "hd": hd,
        "organization_line": org_line, "logo_line": logo_line, "language": a.lang, "heimdocs": yq(heimdocs),
        "governance_line": gov_line, "agents": ", ".join(agents), "inherits_block": inherits,
        "agents_table": "\n".join(f"| {x.capitalize()} | heim | {persona_line(x)} | `/{x}` |" for x in agents),
        "policy_line": policy, "person": a.person or "the owner", "date": today,
    }
    plan = Plan(root)
    plan.add(".heimai/heimai.yaml", fill(template("heimai.yaml"), values))
    plain = dict(values, name=a.name, description=a.description or f"{a.name}'s Heim")
    plan.add("AGENTS.md", fill(template("agents-md.md"), plain))
    plan.add("CLAUDE.md", template("claude-md.md"))
    gi = root / ".gitignore"
    if gi.exists():
        have = gi.read_text(encoding="utf-8", errors="replace")
        missing = [x for x in GITIGNORE_NEEDS if x not in have]
        if missing:
            plan.note(".gitignore", f"exists; add by hand: {', '.join(missing)}")
    else:
        plan.add(".gitignore", template("gitignore.txt"))
    ga = root / ".gitattributes"
    if ga.exists():
        if "eol=lf" not in ga.read_text(encoding="utf-8", errors="replace"):
            plan.note(".gitattributes", "exists; add by hand: * text=auto eol=lf")
    else:
        plan.add(".gitattributes", template("gitattributes.txt"))
    plan.add(f"{hd}00-decisions.md", fill(template("decisions.md"), plain))
    plan.add(f"{hd}06-sessions/README.md", template("sessions-readme.md"))
    plan.add(f"{hd}users/README.md", template("users/README.md"))
    for f in ("user.md", "soul.md", "objectives.md"):
        plan.add(f"{hd}users/_template/{f}", template(f"users/_template/{f}"))
    plan.add(f"{hd}tasks/inbox.md", template("inbox.md"))
    if a.user:
        pv = dict(values, person=a.person or a.user, github=a.github or a.user)
        for f in ("user.md", "soul.md", "objectives.md"):
            plan.add(f"{hd}users/{a.user}/{f}", fill(template(f"users/_template/{f}"), pv))
    print(f"Heim: {a.name}  ({a.kind})  at {root}")
    print(f"heimdocs: {heimdocs}" + (f"  (code found: {', '.join(code)}; the Heim lies in {heimdocs}, so the project's own files are left alone)" if code else ""))
    print(f"agents woken: {', '.join(agents)}\n")
    code = plan.show_and_write(a.yes)
    if a.yes and floor is not None and root.is_dir():
        floor.stamp(root, "heim-scaffold create", "heim")
    if a.yes and code == 0 and floor is not None:
        code = start_brief_and_map(root)
    return code


def start_brief_and_map(root: Path) -> int:
    """A Heim has its brief and its impact map from the first minute, empty (HEI-59, PRD 5.21 AC18): the
    Heim's, never a project's. brief.py new and impact-map/new.py write them, every place `[needed: ...]`, in
    `brief/` and `impact-map/` (no numbers in names, open-glass story 8.8 AC6); in a Heim with `glass:` their order
    there is the brief first, the impact map second."""
    rc = 0
    f = floor.load(heim=str(root))
    orders = {}
    for (key, tool, verb), order in zip((("brief", "brief/brief.py", ["new"]), ("impact_map", "impact-map/new.py", [])), (1, 2)):
        folder = root / str(f.config.get(key) or "").rstrip("/")
        orders[folder] = order
        r = subprocess.run([sys.executable, str(HERE.parent / tool), *verb, str(folder), "--heim", str(root)],
                           capture_output=True, text=True, encoding="utf-8")
        for line in r.stdout.splitlines():
            if line.lstrip().startswith(("wrote", "skipped")):
                print(line)
        if r.returncode != 0 and key == "brief":
            print(f"Warning: {tool} ended with {r.returncode}: {r.stderr.strip()[:200]}")
            rc = 1
    sys.path.insert(0, str(HERE.parent / "brief"))
    import shape  # type: ignore
    for line in shape.glass_orders({p: o for p, o in orders.items() if p.is_dir()}, str(root)):
        print("  " + line)
    return rc


def people_folder(f) -> Path:
    cfg = f.config
    if f.format == 2:
        return (f.root / str(cfg.get("users") or cfg.get("people") or ".heimai/users/")).resolve()
    return (f.heimdocs / str(cfg.get("people") or "users/")).resolve()


def cmd_add_person(a) -> int:
    if floor is None:
        print("Error: heim-floor is not beside this tool.", file=sys.stderr)
        return 2
    try:
        f = floor.load(heim=a.heim)
    except floor.FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    user = slug(a.user)
    if user != a.user:
        print(f"The id is written in lowercase with hyphens: {user}")
    folder = people_folder(f) / user
    if folder.exists():
        print(f"Refused: {f.rel(folder)} exists. Nothing written. It holds:")
        for p in sorted(folder.iterdir()):
            print(f"  {p.name}")
        return 3
    values = {"person": a.name or user, "github": a.github or user}
    plan = Plan(f.root)
    for name in ("user.md", "soul.md", "objectives.md"):
        plan.add(f"{f.rel(folder)}/{name}", fill(template(f"users/_template/{name}"), values))
    print(f"Heim: {f.name}  ({f.root})\nPerson: {user}\n")
    code = plan.show_and_write(a.yes)
    if a.yes and floor is not None and folder.is_dir():
        floor.stamp(folder, "heim-scaffold add-person", "person")
    return code


def set_line(text: str, key: str, value: str) -> str:
    """The floor plan with `key:` set to value, keeping the line's comment; added after `name:` when missing."""
    m = re.search(rf"^{key}:[ \t]*([^#\n]*?)([ \t]+#.*)?$", text, re.MULTILINE)
    line = f"{key}: {yq(value)}" + ((m.group(2) or "") if m else "")
    if m:
        return text[:m.start()] + line + text[m.end():]
    return re.sub(r"^(name:.*)$", lambda x: x.group(1) + "\n" + line, text, count=1, flags=re.MULTILINE)


def rewrite_agents_md(text: str, old_desc: str, name: str | None, desc: str | None) -> str:
    """AGENTS.md's title and description line, as `create` wrote them, now saying the new name and description."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if name and line.startswith("# ") and line.endswith(": instructions for all AI agents"):
            lines[i] = f"# {name}: instructions for all AI agents"
        elif desc and old_desc.strip() and line.strip() == old_desc.strip():
            lines[i] = desc
    return "\n".join(lines)


def rename_decision_1(text: str, old: str, new: str) -> str:
    """Decision 1's `**<old> is a Heim**` and the file's `# Decisions: <old>` title say the new name."""
    if not old or old == new:
        return text
    text = text.replace(f"**{old} is a Heim**", f"**{new} is a Heim**", 1)
    return re.sub(r"^(# Decisions: )" + re.escape(old) + r"\s*$", lambda m: m.group(1) + new, text, count=1, flags=re.MULTILINE)


def cmd_set_kind(a) -> int:
    if floor is None:
        print("Error: heim-floor is not beside this tool.", file=sys.stderr)
        return 2
    try:
        f = floor.load(heim=a.heim)
    except floor.FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    text = f.plan.read_text(encoding="utf-8")
    m = re.search(r"^kind:[ \t]*([^\s#]+)?(.*)$", text, re.MULTILINE)
    old = (m.group(1) if m else None) or "(none)"
    print(f"Heim: {f.name}  ({f.root})\nFloor plan: {f.rel(f.plan)}\nkind: {old} -> {a.kind}")
    old_name, old_desc = str(f.config.get("name") or ""), str(f.config.get("description") or "")
    desc = a.description
    if a.name and not desc and old_name and old_desc in (old_name, f"{old_name}'s Heim"):
        desc = a.name if old_desc == old_name else f"{a.name}'s Heim"   # a description that only said the old name follows it
    changes = {"name": a.name, "description": desc, "language": a.language, "organization": a.organization}
    for k, v in changes.items():
        if v:
            print(f"{k}: {f.config.get(k) or '(none)'} -> {v}")
    print()
    kind_same = old == a.kind
    if kind_same and not any(changes.values()):
        print("Nothing to change.")
        return 0
    if a.kind == "private" and f.config.get("governance"):
        print("Refused: a private Heim has no governance (decision 15); this one has a `governance:` key. Nothing written.")
        return 2
    if not kind_same:
        if m:
            rest = m.group(2)
            new = f"kind: {a.kind}" + (rest if rest.strip().startswith("#") else "")
            text = text[:m.start()] + new + text[m.end():]
        else:
            text = re.sub(r"^(name:.*)$", lambda x: x.group(1) + f"\nkind: {a.kind}", text, count=1, flags=re.MULTILINE)
    for k, v in changes.items():
        if v:
            text = set_line(text, k, v)
    agents_md = f.root / "AGENTS.md"
    new_agents = None
    if (a.name or desc) and agents_md.is_file():
        old_text = agents_md.read_text(encoding="utf-8")
        new_agents = rewrite_agents_md(old_text, old_desc, a.name, desc)
        if new_agents == old_text:
            new_agents = None
        else:
            print("AGENTS.md: its title and description line say the new name and description.")
    decisions = f.heimdocs / "00-decisions.md"
    new_decisions = None
    if a.name and decisions.is_file():
        old_dec = decisions.read_text(encoding="utf-8")
        new_decisions = rename_decision_1(old_dec, old_name, a.name)
        if new_decisions == old_dec:
            new_decisions = None
        else:
            print(f"{f.rel(decisions)}: decision 1 and the title say the new name.")
    if not a.yes:
        print("Nothing written: run again with --yes to write.")
        return 0
    f.plan.write_text(text, encoding="utf-8", newline="\n")
    if new_decisions is not None:
        decisions.write_text(new_decisions, encoding="utf-8", newline="\n")
        print(f"Written: {f.rel(decisions)}.")
    print(f"Written: {f.rel(f.plan)}.")
    if new_agents is not None:
        agents_md.write_text(new_agents, encoding="utf-8", newline="\n")
        print("Written: AGENTS.md.")
    if a.kind == "business" and not kind_same and not f.config.get("governance"):
        org_name = a.name or f.name
        org = slug(org_name)
        init = HERE.parent / "governance-init" / "init.py"
        print(f'Starting the business\'s policy from the Heim default: governance-init --org {org} --name "{org_name}"')
        r = subprocess.run([sys.executable, str(init), "--org", org, "--name", org_name, "--heim", str(f.root), "--yes"],
                           capture_output=True, text=True, encoding="utf-8")
        print(r.stdout.rstrip())
        if r.returncode != 0:
            print(r.stderr.rstrip())
            print(f"[needed: the business's policy did not start (governance-init exit {r.returncode}); run it by hand]")
    return 0


def add_to_sections(text: str, entry: str) -> tuple[str, bool] | None:
    """The parent's floor plan with `entry` added under `sections:` (or `brands:`, which the glass reads the same way), keeping
    every other line. (text, changed); None when the key is written inline and has to be edited by hand."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^(sections|brands):[ \t]*(.*)$", line)
        if not m:
            continue
        if floor and floor.strip_comment(m.group(2)).strip():
            return None
        last, indent = i, "  "
        for j in range(i + 1, len(lines)):
            im = re.match(r"^(\s+)-\s+(.*)$", lines[j])
            if im:
                last, indent = j, im.group(1)
                if floor and str(floor._scalar(floor.strip_comment(im.group(2)))).rstrip("/") == entry.rstrip("/"):
                    return text, False
            elif lines[j].strip() and not lines[j].lstrip().startswith("#"):
                break
        lines.insert(last + 1, f"{indent}- {entry}")
        return "\n".join(lines), True
    block = f"sections:                      # one heading per sub-Heim, in this order\n  - {entry}\n"
    return text.rstrip("\n") + "\n\n" + block, True


def cmd_sub_heim(a) -> int:
    if floor is None:
        print("Error: heim-floor is not beside this tool.", file=sys.stderr)
        return 2
    try:
        f = floor.load(heim=a.heim)
    except floor.FloorError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if f.format != 2:
        print(f"Refused: {f.name} has a `heim: 1` floor plan; a sub-Heim is named under `sections:` in `heimai: 2`. Nothing written.")
        return 2
    sl = a.slug or slug(a.name)
    rel = (a.into or sl).replace("\\", "/").strip("/")
    if not sl or rel.startswith("/") or ".." in rel.split("/"):
        print(f"Refused: the folder must be inside the Heim, not {a.into}. Nothing written.")
        return 2
    folder = (f.root / rel).resolve()
    found = existing_heim(folder)
    if found:
        print(f"Refused: {rel}/ already has a floor plan ({found.relative_to(folder).as_posix()}). Nothing written.")
        return 3
    depth = len(Path(rel).parts)
    lang = a.lang or str(f.config.get("language") or "en")
    values = {
        "name": yq(a.name), "short_name_line": f"short_name: {yq(a.short_name)}\n" if a.short_name else "",
        "description": yq(a.description or f"{a.name}, a part of {f.name}"), "language": lang,
        "parent": "/".join([".."] * depth), "own_block": template("sub-heimai-own.yaml") if a.own_users else "",
    }
    plan = Plan(folder, f.root)
    plan.add(".heimai/heimai.yaml", fill(template("sub-heimai.yaml"), values).rstrip("\n") + "\n")
    if a.own_users:
        plain = {"name": a.name, "description": a.description or f"{a.name}, a part of {f.name}", "kind": "project",
                 "agents": "", "agents_table": "", "policy_line": f"The parent Heim's rules apply ({f.name})."}
        plan.add("AGENTS.md", fill(template("agents-md.md"), plain))
        plan.add(".heimai/users/README.md", template("users/README.md"))
        for name in ("user.md", "soul.md", "objectives.md"):
            plan.add(f".heimai/users/_template/{name}", template(f"users/_template/{name}"))
        plan.add(".heimai/06-sessions/README.md", template("sessions-readme.md"))
        plan.add(".heimai/tasks/inbox.md", template("inbox.md"))
    parent_text = f.plan.read_text(encoding="utf-8")
    edited = add_to_sections(parent_text, rel + "/")
    if edited is None:
        print(f"Refused: {f.rel(f.plan)} writes `sections:` inline; make it a list, then run again. Nothing written.")
        return 2
    print(f"Parent: {f.name}  ({f.root})\nSub-Heim: {a.name}  at {rel}/  (parent: {values['parent']})"
          + ("  with its own users and sessions" if a.own_users else "  using the parent's users, sessions and inbox") + "\n")
    code = plan.show_and_write(a.yes)
    new_text, changed = edited
    print(f"  {'wrote ' if a.yes and changed else 'edit  ' if changed else 'kept  '} {f.rel(f.plan)}"
          + (f"  (`sections:` + {rel}/)" if changed else "  (already names it)"))
    if a.yes and changed:
        f.plan.write_text(new_text, encoding="utf-8", newline="\n")
    if not a.yes:
        return code
    floor.stamp(folder, "heim-scaffold sub-heim", "sub-heim")
    for key in ("brief", "impact_map"):
        held = f.root / str(f.config.get(key) or "")
        if f.config.get(key) and held.is_dir() and [p.name for p in held.iterdir()] == ["README.md"]                 and "For the agent: when" in held.joinpath("README.md").read_text(encoding="utf-8")[:200]:
            held.joinpath("README.md").unlink()
            held.rmdir()
            plan_text = floor.remove_structure_line(f.plan.read_text(encoding="utf-8"), key)
            f.plan.write_text(re.sub(rf"^{key}:[^\n]*\n", "", plan_text, count=1, flags=re.MULTILINE),
                              encoding="utf-8", newline="\n")
            print(f"  removed {f.rel(held)}/ and `{key}:`: only the template's placeholder, and the work lies in the sub-Heims")
    sys.path.insert(0, str(HERE.parent / "brief"))
    import shape  # type: ignore
    off = shape.shape(folder, "sub-heim")
    for o in off:
        print(f"structure: {rel}: {o}")
    print(f"structure: {rel}: " + ("off the shape" if off else "ok"))
    print(f"[needed: its brief, made with brief.py new in {rel}/ (the brief key is .heimai/brief/ in it)]")
    return 1 if off else 0


def main() -> int:
    utf8()
    ap = argparse.ArgumentParser(description="Create a Heim, or add a person to one (see tool.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create", help="a new Heim's heim.yaml and folders")
    c.add_argument("--name", required=True)
    c.add_argument("--kind", choices=["private", "business", "project"], required=True)
    c.add_argument("--into", help="the folder (default: here)")
    c.add_argument("--description")
    c.add_argument("--organization")
    c.add_argument("--logo", help="the business's logo, an image file already saved in the Heim's documents, e.g. 03-brand/logo.svg")
    c.add_argument("--heimdocs", help="where the Heim's documents lie, inside the Heim (default .heimai/; '.' puts them at the root)")
    c.add_argument("--agents", help="the agents to wake, comma-separated (default: idun)")
    c.add_argument("--inherits", action="append", help="a source to inherit from, e.g. github:<owner>/HeimAI")
    c.add_argument("--lang", default="en")
    c.add_argument("--person", help="who the Heim is set up with, for the first decision")
    c.add_argument("--user", help="also make this person's folder in users/")
    c.add_argument("--github")
    c.add_argument("--governance", action="store_true", help=argparse.SUPPRESS)
    c.add_argument("--date")
    c.add_argument("--yes", action="store_true", help="write (default: only show)")
    p = sub.add_parser("add-person", help="a person's folder from users/_template/")
    p.add_argument("user")
    p.add_argument("--name")
    p.add_argument("--github")
    p.add_argument("--heim")
    p.add_argument("--yes", action="store_true")
    k = sub.add_parser("set-kind", help="change an existing Heim's kind, e.g. private to business")
    k.add_argument("kind", choices=["private", "business", "project"])
    k.add_argument("--heim")
    k.add_argument("--name", help="the Heim's new name, in the floor plan and AGENTS.md's title")
    k.add_argument("--description", help="the Heim's new description, in the floor plan and AGENTS.md")
    k.add_argument("--language", help="the Heim's language, e.g. sv")
    k.add_argument("--organization", help="the organization the glass shows for the Heim, e.g. the client's name")
    k.add_argument("--yes", action="store_true")
    s = sub.add_parser("sub-heim", help="a brand or part with its own floor plan inside a Heim, named under the parent's sections:")
    s.add_argument("name", help="its display name, e.g. Sommarkaféet")
    s.add_argument("--slug", help="its folder name (default: the name in lowercase letters and hyphens)")
    s.add_argument("--short-name", help="the heading in the glass's menu, when the name is long")
    s.add_argument("--into", help="its folder from the parent's root (default: <slug>, beside the parent's .heimai/)")
    s.add_argument("--description")
    s.add_argument("--lang", help="default: the parent's language")
    s.add_argument("--own-users", action="store_true", help="give it its own AGENTS.md, users, sessions and inbox")
    s.add_argument("--heim", help="the parent Heim's folder (default: the Heim found from here)")
    s.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    return {"create": cmd_create, "add-person": cmd_add_person, "set-kind": cmd_set_kind, "sub-heim": cmd_sub_heim}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
