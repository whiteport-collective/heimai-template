#!/usr/bin/env python3
"""Give a Heim its R2 storage: the bucket, its CORS rules, the R2 access keys, the storage Worker and `storage.previews:`.

Story 7.8 AC2 (decision 34). Idempotent: a second run changes nothing. `--dry` says what a run would make and makes nothing.
The Cloudflare token comes through Heim's keys tool (or any environment variable CLOUDFLARE_API_TOKEN); the agent never
sees it, and the new R2 keys go straight into Bitwarden and the keys tool, never the chat, a file or a command line.
See tool.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS / "heim-floor"))
import floor  # noqa: E402

API = "https://api.cloudflare.com/client/v4"
TOKEN_ENV = "CLOUDFLARE_API_TOKEN"
RELAUNCHED = "R2_SETUP_RELAUNCHED"
PERMISSION = "Workers R2 Storage Bucket Item Write"
SCOPES = "Account: Workers R2 Storage Edit, Workers Scripts Edit, Account API Tokens Edit"
CORS_METHODS = ["GET", "PUT", "HEAD"]
CORS_HEADERS = ["Content-Type"]
CORS_MAX_AGE = 3600


class Stop(Exception):
    """A step only the person can do (exit 2), or a failure (exit 3)."""

    def __init__(self, msg: str, code: int = 2):
        super().__init__(msg)
        self.code = code


# ── Cloudflare ──
class Cloudflare:
    def __init__(self, token: str):
        self.token = token

    def request(self, method: str, path: str, body=None, headers: dict | None = None) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(API + path, data=data, method=method)
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("Content-Type", "application/json")
        req.add_header("User-Agent", "heim-r2-setup/1.0")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {}


def codes(answer: dict) -> set[int]:
    return {e.get("code") for e in answer.get("errors") or [] if isinstance(e, dict)}


def check(status: int, answer: dict, what: str) -> dict:
    if 200 <= status < 300 and answer.get("success", True):
        return answer
    c = codes(answer)
    if 10042 in c:
        raise Stop("R2 is not enabled in this Cloudflare account. In the dashboard open R2 and press Enable "
                   "(Cloudflare may ask for a payment method; the free tier is 10 GB). Then run this again.")
    if status in (401, 403) or c & {9109, 10000, 10001}:
        raise Stop(f"The token may not do this ({what}). Make a token in the dashboard (My Profile, API Tokens) "
                   f"with: {SCOPES}. Put it in Bitwarden and run this again.")
    msg = "; ".join(str(e.get("message")) for e in answer.get("errors") or [] if isinstance(e, dict)) or f"HTTP {status}"
    raise Stop(f"Cloudflare refused {what}: {msg}", 3)


def missing(status: int, answer: dict) -> bool:
    return status == 404 or bool(codes(answer) & {10006, 10007})


# ── The vault: Bitwarden and the keys tool ──
class Vault:
    def has(self, key: str) -> bool:
        return subprocess.run([sys.executable, str(TOOLS / "keys" / "keys.py"), "has", key],
                              capture_output=True).returncode == 0

    def store(self, key: str, item: str, value: str, note: str) -> None:
        """The value goes through the clipboard into a new Bitwarden item (bw.ps1 clears it), then to the device."""
        ps = shutil_which("pwsh") or shutil_which("powershell")
        subprocess.run([ps, "-NoProfile", "-Command", "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
                       input=value.encode(), check=True)
        r = subprocess.run([ps, "-NoProfile", "-File", str(TOOLS / "bitwarden" / "bw.ps1"), "new", "-Name", item,
                            "-Notes", note, "-Window"])
        if r.returncode:
            raise Stop(f"Bitwarden did not save '{item}'.", 3)
        r = subprocess.run([sys.executable, str(TOOLS / "keys" / "keys.py"), "store", f"heim/{key}", "--from", item])
        if r.returncode:
            raise Stop(f"The keys tool did not keep heim/{key}.", 3)


def shutil_which(name: str):
    import shutil
    return shutil.which(name)


# ── The Worker ──
class Deployer:
    def __init__(self, app: Path | None):
        self.app = app

    def deploy(self, token: str, account: str, worker: str, variables: dict, keys: dict | None, key_names: tuple) -> None:
        if not self.app:
            raise Stop("The storage Worker's source (storage/worker.ts) was not found. Give its app folder with --app.", 3)
        env = {**os.environ, TOKEN_ENV: token, "CLOUDFLARE_ACCOUNT_ID": account}
        cmd = ["npx", "wrangler", "deploy", "-c", "storage/wrangler.jsonc", "--name", worker]
        for k, v in variables.items():
            cmd += ["--var", f"{k}:{v}"]
        shell = os.name == "nt"
        if subprocess.run(cmd, cwd=self.app, env=env, shell=shell).returncode:
            raise Stop("wrangler deploy failed.", 3)
        env.update(HEIM_WRANGLER_CONFIG="storage/wrangler.jsonc", HEIM_WRANGLER_NAME=worker)
        for name, env_name in (("R2_KEY_ID", "R2_KEY_ID"), ("R2_SECRET", "R2_SECRET")):
            put = ["node", "scripts/put-secret.mjs", name]
            if keys:  # just made: the value is in this process, handed over as an environment variable
                e = {**env, "HEIM_SECRET_VALUE": keys[name]}
                r = subprocess.run(put, cwd=self.app, env=e, shell=shell)
            else:     # made earlier: the keys tool hands it over for this one run
                key = key_names[0] if name == "R2_KEY_ID" else key_names[1]
                r = subprocess.run([sys.executable, str(TOOLS / "keys" / "keys.py"), "run", key, "--env",
                                    "HEIM_SECRET_VALUE", "--", *put], cwd=self.app, env=env, shell=False)
            if r.returncode:
                raise Stop(f"{name} was not set on the Worker.", 3)


def find_app(start: Path) -> Path | None:
    for base in [start, *start.parents]:
        for rel in ("storage/worker.ts", "app/storage/worker.ts", "heimdocs/04-projects/open-glass/app/storage/worker.ts"):
            if (base / rel).exists():
                return (base / rel).parent.parent
    return None


# ── The floor plan ──
def set_previews(text: str, url: str) -> tuple[str, bool]:
    """Put `storage.previews: <url>` into a floor plan's text, keeping everything else. Returns (text, changed)."""
    lines = text.splitlines(keepends=True)
    nl = "\r\n" if "\r\n" in text else "\n"
    start = next((i for i, l in enumerate(lines) if re.match(r"storage:\s*(#.*)?$", l)), None)
    if start is None:
        sep = "" if not text or text.endswith("\n") else nl
        return text + sep + f"{nl}storage:{nl}  previews: {url}{nl}", True
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end][:1] in " \t" or lines[end].startswith("#")):
        end += 1
    for i in range(start + 1, end):
        m = re.match(r"(\s+)previews:\s*(\S+)(.*)$", lines[i].rstrip("\r\n"))
        if m:
            if m.group(2).strip("\"'") == url:
                return text, False
            lines[i] = f"{m.group(1)}previews: {url}{m.group(3)}{nl}"
            return "".join(lines), True
    lines.insert(start + 1, f"  previews: {url}{nl}")
    return "".join(lines), True


def floor_plan_file(root: Path) -> Path:
    for p in (root / ".heimai" / "heimai.yaml", root / "heim.yaml"):
        if p.exists():
            return p
    raise Stop("No floor plan found.", 5)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "heim"


def repo_of(root: Path) -> str:
    try:
        url = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    except OSError:
        url = ""
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", url)
    if not m:
        raise Stop("The Heim's GitHub repo could not be read from its origin. Give it with --repo owner/name.", 5)
    return m.group(1)


# ── The run ──
class Run:
    def __init__(self, cf, vault, deployer, args, out=print):
        self.cf, self.vault, self.deployer, self.a, self.out = cf, vault, deployer, args, out
        self.made = 0
        self.same = 0

    def say(self, what: str, state: str, detail: str = ""):
        if state == "ok":
            self.same += 1
        else:
            self.made += 1
        self.out(f"{what}: {state}" + (f" ({detail})" if detail else ""))

    def go(self, f: floor.Floor, glasses: list[str], repo: str, token: str) -> int:
        a, cf, dry = self.a, self.cf, self.a.dry
        s = slug(a.name or f.name)
        bucket = a.bucket or f"{s}-previews"
        worker = a.worker or f"storage-{s}"
        key_id_name, secret_name = f"r2-{s}-key-id", f"r2-{s}-secret"
        jur = a.jurisdiction
        jh = {"cf-r2-jurisdiction": jur} if jur != "default" else {}

        account = a.account or os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        if not account:
            st, ans = cf.request("GET", "/accounts")
            accounts = check(st, ans, "reading the accounts").get("result") or []
            if len(accounts) != 1:
                raise Stop("The token reaches " + ("no account" if not accounts else f"{len(accounts)} accounts")
                           + ". Say which with --account <id> (the dashboard shows it).")
            account = accounts[0]["id"]
        self.out(f"{'DRY RUN, nothing is made. ' if dry else ''}Heim {f.name}: bucket {bucket} ({jur}), Worker {worker}, glass {', '.join(glasses)}")

        # 1 The bucket
        st, ans = cf.request("GET", f"/accounts/{account}/r2/buckets/{bucket}", headers=jh)
        if missing(st, ans):
            if not dry:
                st, ans = cf.request("POST", f"/accounts/{account}/r2/buckets", {"name": bucket}, jh)
                check(st, ans, "making the bucket")
            self.say("bucket", "would make" if dry else "made", bucket)
        else:
            check(st, ans, "reading the bucket")
            self.say("bucket", "ok")

        # 2 CORS: the glass may upload and read with the presigned links
        want = {"allowed": {"origins": sorted(glasses), "methods": CORS_METHODS, "headers": CORS_HEADERS},
                "maxAgeSeconds": CORS_MAX_AGE}
        st, ans = cf.request("GET", f"/accounts/{account}/r2/buckets/{bucket}/cors", headers=jh)
        have = [] if missing(st, ans) else (check(st, ans, "reading the CORS rules").get("result") or {}).get("rules") or []
        if len(have) == 1 and cors_same(have[0], want):
            self.say("cors", "ok")
        else:
            if not dry:
                st, ans = cf.request("PUT", f"/accounts/{account}/r2/buckets/{bucket}/cors", {"rules": [want]}, jh)
                check(st, ans, "setting the CORS rules")
            self.say("cors", "would set" if dry else "set", ", ".join(glasses))

        # 3 The R2 access keys: an account token for this bucket alone; its id is the key id, SHA-256 of its value the secret
        fresh = None
        on_device = self.vault.has(key_id_name) and self.vault.has(secret_name)
        token_name = f"heim-r2-{bucket}"
        st, ans = cf.request("GET", f"/accounts/{account}/tokens")
        existing = [t for t in (check(st, ans, "listing the account's tokens").get("result") or []) if t.get("name") == token_name]
        if on_device and existing and not a.rotate:
            self.say("keys", "ok", "in Bitwarden and on this device")
        else:
            if existing and not on_device and not a.rotate:
                raise Stop(f"A key '{token_name}' exists in Cloudflare but its secret is not on this device, and Cloudflare "
                           f"shows a secret once. Run again with --rotate to replace it (the old key stops working).")
            if dry:
                self.say("keys", "would make", f"{token_name}, kept in Bitwarden as {key_id_name} and {secret_name}")
            else:
                st, ans = cf.request("GET", f"/accounts/{account}/tokens/permission_groups")
                groups = [g for g in check(st, ans, "reading the permission groups").get("result") or [] if g.get("name") == PERMISSION]
                if not groups:
                    raise Stop(f"Cloudflare has no permission group '{PERMISSION}' for this account.", 3)
                resource = f"com.cloudflare.edge.r2.bucket.{account}_{jur}_{bucket}"
                st, ans = cf.request("POST", f"/accounts/{account}/tokens", {
                    "name": token_name,
                    "policies": [{"effect": "allow", "resources": {resource: "*"}, "permission_groups": [{"id": groups[0]["id"]}]}]})
                made = check(st, ans, "making the R2 key").get("result") or {}
                fresh = {"R2_KEY_ID": made["id"], "R2_SECRET": hashlib.sha256(made["value"].encode()).hexdigest()}
                try:
                    self.vault.store(key_id_name, f"{bucket} R2 key id", fresh["R2_KEY_ID"], f"R2 access key id for {bucket}, made by r2-setup")
                    self.vault.store(secret_name, f"{bucket} R2 secret", fresh["R2_SECRET"], f"R2 access key secret for {bucket}, made by r2-setup")
                except Exception:
                    cf.request("DELETE", f"/accounts/{account}/tokens/{made['id']}")  # no key that nobody holds
                    raise
                for old in existing:
                    cf.request("DELETE", f"/accounts/{account}/tokens/{old['id']}")
                self.say("keys", "made", f"{token_name}; secrets in Bitwarden as {key_id_name} and {secret_name}")

        # 4 The storage Worker, with the keys as secrets
        want_vars = {"R2_ACCOUNT": account, "R2_BUCKET": bucket, "R2_JURISDICTION": "" if jur == "default" else jur,
                     "REPOS": repo, "GLASS_ORIGINS": ",".join(sorted(glasses))}
        st, ans = cf.request("GET", f"/accounts/{account}/workers/scripts/{worker}/settings")
        if missing(st, ans):
            state = None
        else:
            binds = check(st, ans, "reading the Worker").get("result", {}).get("bindings") or []
            state = ({b["name"]: b.get("text", "") for b in binds if b.get("type") == "plain_text"},
                     {b["name"] for b in binds if b.get("type") == "secret_text"})
        good = state and all(state[0].get(k, "") == v for k, v in want_vars.items()) and {"R2_KEY_ID", "R2_SECRET"} <= state[1] and not fresh
        if good:
            self.say("worker", "ok", worker)
        else:
            if not dry:
                self.deployer.deploy(token, account, worker, want_vars, fresh, (key_id_name, secret_name))
            self.say("worker", ("would deploy" if dry else "deployed") if not state else ("would redeploy" if dry else "redeployed"), worker)

        # 5 The Worker's address, and the floor plan's line
        st, ans = cf.request("GET", f"/accounts/{account}/workers/subdomain")
        sub = (check(st, ans, "reading the workers.dev name").get("result") or {}).get("subdomain")
        if not sub:
            raise Stop("The account has no workers.dev name yet. In the dashboard open Workers & Pages and choose one "
                       "(once, for the whole account). Then run this again.")
        url = f"https://{worker}.{sub}.workers.dev"
        plan = floor_plan_file(f.root)
        text, changed = set_previews(plan.read_text(encoding="utf-8"), url)
        if changed and not dry:
            plan.write_text(text, encoding="utf-8")
        self.say("floor plan", ("would write" if dry else "wrote") if changed else "ok", f"storage.previews: {url}")
        self.out(f"Done: {self.made} {'to make' if dry else 'made'}, {self.same} already in place.")
        if self.made and not dry:
            self.out("The files lie in R2 at <owner>/<repo>/<repo path> in the bucket; the glass reads them through the Worker.")
        return 0


def cors_same(have: dict, want: dict) -> bool:
    al = have.get("allowed") or {}
    return (sorted(al.get("origins") or []) == want["allowed"]["origins"]
            and sorted(al.get("methods") or []) == sorted(want["allowed"]["methods"])
            and sorted(al.get("headers") or []) == sorted(want["allowed"]["headers"])
            and have.get("maxAgeSeconds") == want["maxAgeSeconds"])


def relaunch(args: argparse.Namespace, argv: list[str]) -> int:
    keys = TOOLS / "keys" / "keys.py"
    env = {**os.environ, RELAUNCHED: "1"}
    return subprocess.run([sys.executable, str(keys), "run", args.token_key, "--env", TOKEN_ENV, "--",
                           sys.executable, str(Path(__file__).resolve()), *argv], env=env).returncode


def main(argv: list[str] | None = None, cf=None, vault=None, deployer=None, out=print) -> int:
    floor.utf8_stdout()
    argv = sys.argv[1:] if argv is None else argv
    p = argparse.ArgumentParser(description="Give a Heim its R2 storage (story 7.8 AC2).")
    p.add_argument("--heim", help="the Heim's folder (default: the one around the current folder)")
    p.add_argument("--glass", action="append", help="the glass's address, repeatable (default https://heim.heimai.org)")
    p.add_argument("--repo", action="append", help="a GitHub repo the storage takes, owner/name or owner/* for every repo of an owner; repeatable (default: the Heim's, read from origin)")
    p.add_argument("--name", help="the storage's name, for the bucket, the Worker and the keys (default: the Heim's name); one name shared by several Heims gives them one storage")
    p.add_argument("--account", help="the Cloudflare account id (default: the token's only account)")
    p.add_argument("--bucket"), p.add_argument("--worker")
    p.add_argument("--jurisdiction", choices=["eu", "default"], default="eu")
    p.add_argument("--app", help="the glass's app folder holding storage/worker.ts")
    p.add_argument("--token-key", default="cloudflare", help="the keys tool's name for the Cloudflare token")
    p.add_argument("--rotate", action="store_true", help="replace the R2 key even if one exists")
    p.add_argument("--dry", action="store_true", help="say what would be made, make nothing")
    args = p.parse_args(argv)
    try:
        f = floor.load(heim=args.heim)
    except floor.FloorError as e:
        out(f"ERROR: {e}")
        return 2
    token = os.environ.get(TOKEN_ENV, "")
    if cf is None and not token:
        if os.environ.get(RELAUNCHED):
            out("ERROR: the keys tool gave no Cloudflare token.")
            return 2
        return relaunch(args, argv)
    try:
        glasses = [g.rstrip("/") for g in (args.glass or ["https://heim.heimai.org"])]
        for g in glasses:
            # https, or a glass on this computer for development (Mårten, 2026-12-17: "Ja, localhost", to see the
            # thumbnails in the local glass before a deploy).
            if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?|http://(localhost|127\.0\.0\.1):\d+", g):
                raise Stop(f"--glass must be an https origin like https://heim.heimai.org, or http://localhost:<port>, not {g}.", 5)
        run = Run(cf or Cloudflare(token), vault or Vault(), deployer or Deployer(Path(args.app) if args.app else find_app(HERE)), args, out)
        repos = args.repo or [repo_of(f.root)]
        for r in repos:
            if not re.fullmatch(r"[A-Za-z0-9-]+/([A-Za-z0-9_.-]+|\*)", r) or r.split("/")[1] in (".", ".."):
                raise Stop(f"--repo must be owner/name or owner/*, not {r}.", 5)
        return run.go(f, glasses, ",".join(repos), token)
    except Stop as e:
        out(("PERSON: " if e.code == 2 else "ERROR: ") + str(e))
        return e.code


if __name__ == "__main__":
    sys.exit(main())
