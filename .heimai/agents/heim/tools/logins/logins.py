#!/usr/bin/env python3
"""Show a person's logins: each service of theirs in a tab of its own, in the browser profile that holds it,
and say per service whether it is signed in, signed out, or dropped since the last check.

    logins.py list [--file <logins.yaml>]                         the people, their profiles and services
    logins.py show <person> [--file <logins.yaml>] [--profile <p>] [--no-open] [--wait <s>] [--json]

`show` starts each of the person's profiles visibly (OpenClaw's `browser start`), opens every service in a tab
labelled with its name (an open tab with that label is reused), waits, and judges each tab: the cookie that
proves a sign-in is there and the page did not land on a sign-in page. It never types, clicks or prints a
cookie's value. The last result per profile and service is kept on this computer
(`~/.heimai/state/logins.json`), so a service signed in before and signed out now is reported as dropped.
See tool.md.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("logins: PyYAML is needed (pip install pyyaml)")

STATE = Path.home() / ".heimai" / "state" / "logins.json"

# What Heim knows of a service: where to open it, which cookie proves a sign-in on which domain, and the words
# in a URL that mean the page sent us to sign in. The logins file may add services or override these.
SERVICES: dict[str, dict] = {
    "google": {"url": "https://myaccount.google.com/", "domain": "google.com", "cookie": "SAPISID",
               "login": ["accounts.google.com/v3/signin", "ServiceLogin", "accounts.google.com/signin", "/account/about"]},
    "youtube-studio": {"url": "https://studio.youtube.com/", "domain": "youtube.com", "cookie": "SAPISID",
                       "login": ["accounts.google.com", "ServiceLogin"]},
    "drive": {"url": "https://drive.google.com/", "domain": "google.com", "cookie": "SAPISID",
              "login": ["accounts.google.com", "ServiceLogin"]},
    "facebook": {"url": "https://www.facebook.com/", "domain": "facebook.com", "cookie": "c_user",
                 "login": ["/login", "checkpoint"]},
    "meta-business-suite": {"url": "https://business.facebook.com/latest/home", "domain": "facebook.com",
                            "cookie": "c_user", "login": ["/login", "checkpoint", "loginpage"]},
    "instagram": {"url": "https://www.instagram.com/", "domain": "instagram.com", "cookie": "sessionid",
                  "login": ["/accounts/login", "challenge"]},
    "linkedin": {"url": "https://www.linkedin.com/feed/", "domain": "linkedin.com", "cookie": "li_at",
                 "login": ["/login", "/uas/login", "/checkpoint", "authwall"]},
    "tiktok": {"url": "https://www.tiktok.com/tiktokstudio", "domain": "tiktok.com", "cookie": "sid_tt",
               "login": ["/login"]},
    "bitwarden": {"url": "https://vault.bitwarden.com/", "domain": "bitwarden.com", "cookie": None,
                  "login": ["#/login", "/login"]},
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def load_file(path: Path) -> dict:
    if not path.is_file():
        sys.exit(f"logins: no logins file at {path} (give --file, or see tool.md for where it lies)")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data.get("people"), dict):
        sys.exit(f"logins: {path} has no `people:`")
    return data


def services_of(data: dict) -> dict[str, dict]:
    known = {k: dict(v) for k, v in SERVICES.items()}
    for name, extra in (data.get("services") or {}).items():
        known[name] = {**known.get(name, {}), **(extra or {})}
    return known


def person_profiles(data: dict, person: str) -> dict[str, list[str]]:
    people = data["people"]
    key = person.lower()
    match = [k for k, v in people.items()
             if k.lower() == key or str((v or {}).get("name", "")).lower() == key]
    if not match:
        sys.exit(f"logins: no person {person!r} in the logins file; there are: {', '.join(people)}")
    profiles = (people[match[0]] or {}).get("profiles") or {}
    if not profiles:
        sys.exit(f"logins: {match[0]} has no profiles in the logins file")
    return {p: list(s or []) for p, s in profiles.items()}


def judge(service: dict, url: str | None, cookies: list[dict] | None) -> str:
    """signed-in, signed-out or unknown, from the tab's URL and the cookie names of its domain. Values never read."""
    if url is None:
        return "unknown"
    if any(w.lower() in url.lower() for w in service.get("login") or []):
        return "signed-out"
    name, domain = service.get("cookie"), service.get("domain")
    if not name:
        return "signed-in"
    if cookies is None:
        return "unknown"
    have = any(c.get("name") == name and str(c.get("domain", "")).lstrip(".").endswith(domain or "")
               for c in cookies)
    return "signed-in" if have else "signed-out"


def verdict(now: str, before: str | None) -> str:
    if now == "signed-out" and before == "signed-in":
        return "dropped"
    return now


def oc(profile: str, *args: str, timeout: int = 60) -> dict | None:
    """Run `openclaw browser --browser-profile <p> --json …`; None when it fails."""
    cmd = ["openclaw", "browser", "--browser-profile", profile, "--json", *args]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout,
                             shell=sys.platform == "win32")
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return None


def read_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def write_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def show(data: dict, person: str, only: str | None, do_open: bool, wait: float) -> list[dict]:
    known = services_of(data)
    rows: list[dict] = []
    state = read_state()
    for profile, names in person_profiles(data, person).items():
        if only and profile != only:
            continue
        status = oc(profile, "start", timeout=120)
        if status is None:
            rows.append({"profile": profile, "service": "*", "status": "profile-not-started", "url": None})
            continue
        if status.get("headless"):
            rows.append({"profile": profile, "service": "*", "status": "headless", "url": None})
        tabs = (oc(profile, "tabs") or {}).get("tabs") or []
        labelled = {t.get("label"): t for t in tabs if t.get("label")}
        for name in names:
            svc = known.get(name)
            if not svc or not svc.get("url"):
                rows.append({"profile": profile, "service": name, "status": "unknown-service", "url": None})
                continue
            if do_open:
                if name in labelled:
                    oc(profile, "focus", name)
                    oc(profile, "navigate", svc["url"], "--target-id", name)
                else:
                    oc(profile, "open", svc["url"], "--label", name)
        if do_open and names:
            time.sleep(wait)
        tabs = (oc(profile, "tabs") or {}).get("tabs") or []
        labelled = {t.get("label"): t for t in tabs if t.get("label")}
        for name in names:
            svc = known.get(name)
            if not svc or not svc.get("url"):
                continue
            tab = labelled.get(name)
            url = tab.get("url") if tab else None
            cookies = None
            if tab:
                got = oc(profile, "cookies", "--target-id", name)
                cookies = [{"name": c.get("name"), "domain": c.get("domain")} for c in (got or {}).get("cookies") or []]
            now = judge(svc, url, cookies)
            key = f"{profile}/{name}"
            before = (state.get(key) or {}).get("status")
            rows.append({"profile": profile, "service": name, "status": verdict(now, before),
                         "url": url, "before": before})
            if now in ("signed-in", "signed-out"):
                state[key] = {"status": now, "at": utc_now()}
    write_state(state)
    return rows


MARK = {"signed-in": "✓ signed in", "signed-out": "✗ signed out", "dropped": "⚠ dropped",
        "unknown": "? unknown", "unknown-service": "? no such service", "profile-not-started": "✗ profile did not start",
        "headless": "⚠ the profile runs headless"}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "show"):
        p = sub.add_parser(name)
        p.add_argument("--file", default="lighthouse/logins.yaml", help="the logins file in the owner's Heim")
        if name == "show":
            p.add_argument("person")
            p.add_argument("--profile", help="only this profile")
            p.add_argument("--no-open", action="store_true", help="judge the open tabs, open nothing")
            p.add_argument("--wait", type=float, default=6.0, help="seconds for the pages to settle")
            p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    data = load_file(Path(a.file))
    if a.cmd == "list":
        for person, v in data["people"].items():
            for profile, names in ((v or {}).get("profiles") or {}).items():
                print(f"{person}\t{profile}\t{', '.join(names or [])}")
        return 0
    rows = show(data, a.person, a.profile, not a.no_open, a.wait)
    if a.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        for r in rows:
            print(f"{r['profile']:<20} {r['service']:<22} {MARK.get(r['status'], r['status'])}")
    return 0 if all(r["status"] == "signed-in" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
