#!/usr/bin/env python3
"""Publish a project's built site to where it lives. A dry run unless --yes. See tool.md.

The project says where and how in its publishing plan, `08-development/publishing.yaml`.
Targets built: cloudflare-pages, cloudflare-workers (both through wrangler) and hostup (SFTP with
the person's SSH key). WordPress and Joomla are next and are refused with that reason.
Keys are never read from a file: the plan names the Bitwarden items, and the command is run
through `agents/heim/tools/bitwarden/bw.ps1 run`, which hands them over as environment variables.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "heim-floor"))
try:
    import floor  # type: ignore
except ImportError:
    floor = None

PLAN = Path("08-development") / "publishing.yaml"
BUILT = ("cloudflare-pages", "cloudflare-workers", "hostup")
NEXT = ("wordpress", "joomla")
ENV_FOR = {"cloudflare-pages": ["CLOUDFLARE_API_TOKEN"], "cloudflare-workers": ["CLOUDFLARE_API_TOKEN"], "hostup": []}


def fail(msg: str, code: int = 2) -> None:
    sys.stdout.flush()
    print(f"deploy: {msg}", file=sys.stderr)
    sys.exit(code)


def load_yaml(path: Path) -> dict:
    if floor is not None:
        try:
            return floor.read_yaml(path)
        except floor.FloorError as e:
            fail(str(e))
    try:
        import yaml  # type: ignore
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except ImportError:
        fail("neither heim-floor nor PyYAML is available to read the plan")
    return {}


def heim_root_and_project(project: str | None, heim: str | None) -> tuple[Path, Path | None]:
    if floor is not None:
        try:
            f = floor.load(start=project if project and Path(project).is_dir() else None, heim=heim)
        except floor.FloorError as e:
            fail(str(e))
        if not project:
            return f.root, None
        if Path(project).is_dir():
            return f.root, Path(project).resolve()
        for base in f.projects:
            if (base / project).is_dir():
                return f.root, base / project
        fail(f"no project '{project}' in {', '.join(f.rel(p) for p in f.projects)}")
    start = Path(heim or ".").resolve()
    for d in [start, *start.parents]:
        if (d / ".heimai" / "heimai.yaml").is_file() or (d / "heim.yaml").is_file():
            if project and Path(project).is_dir():
                return d, Path(project).resolve()
            for card in d.glob(f"**/{project}/feature.yaml"):
                return d, card.parent
            return d, None
    fail("no .heimai/heimai.yaml or heim.yaml at or above here")
    return Path("."), None


def as_list(v) -> list[str]:
    if v is None:
        return []
    return [str(x) for x in v] if isinstance(v, list) else [s.strip() for s in str(v).split(";") if s.strip()]


def wrangler(code: Path) -> str:
    local = code / "node_modules" / ".bin" / ("wrangler.cmd" if os.name == "nt" else "wrangler")
    return "npx wrangler" if local.exists() else "npx --yes wrangler@4"


def sftp_batch(dist: Path, remote: str) -> list[str]:
    """mkdir and put lines for every folder and file under dist; nothing on the server is deleted."""
    lines = [f'-mkdir "{remote}"']
    for p in sorted(dist.rglob("*")):
        rel = p.relative_to(dist).as_posix()
        if p.is_dir():
            lines.append(f'-mkdir "{remote}/{rel}"')
        else:
            lines.append(f'put "{p.as_posix()}" "{remote}/{rel}"')
    return lines


def plan_for(cfg: dict, root: Path, project: Path | None) -> dict:
    target = str(cfg.get("target") or "").strip().lower()
    if target in NEXT:
        fail(f"target '{target}' is not built yet: Cloudflare and HostUp came first (skill review, question 11); "
             f"{' and '.join(NEXT)} are next. Publish by hand and record it in the process.", 3)
    if target not in BUILT:
        fail(f"unknown target '{target}' in the plan; one of {', '.join(BUILT)} (next: {', '.join(NEXT)})")
    code = (root / str(cfg.get("code"))).resolve() if cfg.get("code") else (project or root)
    dist = (code / str(cfg.get("dir"))).resolve() if cfg.get("dir") else None
    env = as_list(cfg.get("env")) or ENV_FOR[target]
    keys = as_list(cfg.get("keys"))
    steps, problems = [], []

    if not code.is_dir():
        problems.append(f"the code folder {code} does not exist")
    if cfg.get("build"):
        steps.append(("build", str(cfg["build"]), code))

    if target == "cloudflare-pages":
        if not cfg.get("project"):
            problems.append("`project:` (the Pages project name) is missing")
        if not dist:
            problems.append("`dir:` (what is published) is missing")
        steps.append(("deploy", f'{wrangler(code)} pages deploy "{dist}" --project-name {cfg.get("project")} '
                                f'--branch {cfg.get("branch") or "main"}', code))
        if not shutil.which("npx"):
            problems.append("npx is not on PATH (install Node.js)")
    elif target == "cloudflare-workers":
        config = cfg.get("config") or next((n for n in ("wrangler.jsonc", "wrangler.json", "wrangler.toml") if (code / n).exists()), None)
        if not config or not (code / str(config)).exists():
            problems.append(f"no wrangler config ({config or 'wrangler.jsonc/json/toml'}) in {code}")
        steps.append(("deploy", f'{wrangler(code)} deploy --config "{config}"', code))
        if not shutil.which("npx"):
            problems.append("npx is not on PATH (install Node.js)")
    else:  # hostup
        for k in ("host", "user"):
            if not cfg.get(k):
                problems.append(f"`{k}:` is missing")
        if not dist:
            problems.append("`dir:` (what is published) is missing")
        if not shutil.which("sftp"):
            problems.append("sftp is not on PATH (OpenSSH)")
        remote = str(cfg.get("remote") or "public_html").rstrip("/")
        port = str(cfg.get("port") or 22)
        ident = f' -i "{Path(str(cfg["identity"])).expanduser()}"' if cfg.get("identity") else ""
        steps.append(("deploy", f'sftp -b <batch> -P {port}{ident} -o BatchMode=yes {cfg.get("user")}@{cfg.get("host")}', code))
        if dist and dist.is_dir():
            cfg["_batch"] = sftp_batch(dist, remote)

    if cfg.get("command") and target != "hostup":  # the project's own publish script wins over the default
        steps = [s for s in steps if s[0] != "deploy"] + [("deploy", str(cfg["command"]), code)]
        problems = [p for p in problems if "wrangler config" not in p and "Pages project" not in p and "`dir:`" not in p]
    if dist is not None and cfg.get("build") is None and not dist.is_dir():
        problems.append(f"the folder to publish, {dist}, does not exist and the plan has no `build:`")
    files = [p for p in dist.rglob("*") if p.is_file()] if dist and dist.is_dir() else []
    return {"target": target, "code": code, "dist": dist, "files": len(files),
            "bytes": sum(p.stat().st_size for p in files), "env": env, "keys": keys,
            "missing_env": [e for e in env if not os.environ.get(e)], "steps": steps,
            "problems": problems, "url": cfg.get("url"), "batch": cfg.get("_batch", [])}


def bw_line(plan: dict, argv: list[str]) -> str:
    if not plan["keys"]:
        return ""
    return (f"& agents/heim/tools/bitwarden/bw.ps1 run -Name '{';'.join(plan['keys'])}' -Env '{';'.join(plan['env'])}' -Window "
            f"-- python agents/heim/tools/deploy/deploy.py {' '.join(argv)} --yes")


def run(cmd: str, cwd: Path, batch: list[str] | None = None) -> int:
    if batch is not None:
        with tempfile.NamedTemporaryFile("w", suffix=".sftp", delete=False, encoding="utf-8") as f:
            f.write("\n".join(batch) + "\n")
        cmd = cmd.replace("<batch>", f'"{f.name}"')
    print(f"\n$ {cmd}", flush=True)
    try:
        return subprocess.run(cmd, shell=True, cwd=cwd).returncode
    finally:
        if batch is not None:
            os.unlink(f.name)


def main() -> int:
    ap = argparse.ArgumentParser(description="Publish a project's built site (dry run unless --yes; see tool.md).")
    ap.add_argument("--project", help="the project's slug or folder; its plan is 08-development/publishing.yaml")
    ap.add_argument("--plan", help="a publishing plan elsewhere")
    ap.add_argument("--heim", help="the Heim's folder (default: the nearest at or above here)")
    ap.add_argument("--yes", action="store_true", help="really publish (the default only shows what would happen)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    root, project = heim_root_and_project(a.project, a.heim)
    plan_path = Path(a.plan).resolve() if a.plan else (project / PLAN if project else None)
    if not plan_path or not plan_path.is_file():
        fail(f"no publishing plan at {plan_path or '<project>/' + PLAN.as_posix()}; write it first (tool.md, The plan)")
    plan = plan_for(load_yaml(plan_path), root, project)
    argv = [x for x in sys.argv[1:] if x not in ("--yes", "--json")]

    if a.json and not a.yes:
        out = {k: (str(v) if isinstance(v, Path) else v) for k, v in plan.items() if k != "steps"}
        out["steps"] = [{"step": s, "command": c, "in": str(w)} for s, c, w in plan["steps"]]
        out["batch"] = len(plan["batch"])
        out["ready"] = not plan["problems"] and not plan["missing_env"]
        print(json.dumps(out, indent=1))
        return 0 if out["ready"] else 1

    print(f"deploy: {plan['target']}, plan {plan_path}")
    print(f"Code: {plan['code']}")
    if plan["dist"]:
        print(f"Publishes: {plan['dist']} ({plan['files']} files, {plan['bytes'] // 1024} KB now)")
    for step, cmd, where in plan["steps"]:
        print(f"{step.capitalize()}: {cmd}")
    if plan["batch"]:
        print(f"SFTP batch: {len(plan['batch'])} lines, for example:\n    " + "\n    ".join(plan["batch"][:4]))
    if plan["env"]:
        print("Keys: " + ", ".join(f"{e} ({'present' if e not in plan['missing_env'] else 'missing'})" for e in plan["env"])
              + (f", from Bitwarden: {'; '.join(plan['keys'])}" if plan["keys"] else ""))
    if plan["url"]:
        print(f"Live URL: {plan['url']} (verify with live-check after the deploy)")
    for p in plan["problems"]:
        print(f"Problem: {p}")

    if not a.yes:
        ready = not plan["problems"] and not plan["missing_env"]
        print("\nDry run: nothing was built or published.")
        if plan["missing_env"] and plan["keys"]:
            print("Publish with the keys from Bitwarden in one unlock:\n    " + bw_line(plan, argv))
        elif ready:
            print("Publish with: python agents/heim/tools/deploy/deploy.py " + " ".join(argv + ["--yes"]))
        return 0 if ready else 1

    if plan["problems"]:
        fail("not published: " + "; ".join(plan["problems"]), 1)
    if plan["missing_env"]:
        fail(f"not published: {', '.join(plan['missing_env'])} missing. Run through Bitwarden:\n    {bw_line(plan, argv)}", 1)
    for step, cmd, where in plan["steps"]:
        if step == "deploy" and plan["target"] == "hostup":
            plan["batch"] = sftp_batch(plan["dist"], str(load_yaml(plan_path).get("remote") or "public_html").rstrip("/"))
        code = run(cmd, where, plan["batch"] if step == "deploy" and plan["target"] == "hostup" else None)
        if code != 0:
            print(f"\ndeploy: the {step} failed (exit {code}). The page is built, not live: say so and ask for the unblock "
                  "(guardrail done-means-live).", file=sys.stderr)
            return 1
    print(f"\nPublished. Next: python agents/heim/tools/live-check/live_check.py {plan['url'] or '<the live URL>'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
