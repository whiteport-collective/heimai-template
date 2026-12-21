#!/usr/bin/env python3
"""Check a page against its spec's states. See tool.md.

Two parts:
- Checks that need no browser, on the page's HTML: one h1 and no skipped heading level, alt on
  every image (and width and height), links that answer, and the page weight. The limits are
  those of the guardrail page-checks (agents/heim/guardrails/page-checks.md).
- With Playwright (optional), the page is opened in Chromium at desktop and phone width for the
  default state and every --state: screenshots, console errors, failed requests, --expect-text
  and --expect-selector. The HTML checks then run on the rendered page.

The spec's states are listed from its `## States` section, so the agent judges each one with the
screenshots; the tool does not decide whether a state looks right.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

UA = "heim-browser-check/0.1"
PAGE_MAX = 3 * 1024 * 1024        # page weight: images, CSS and JS together
IMAGE_WARN = 200 * 1024           # one image
IMAGE_MAX = 400 * 1024            # a hero image at most
VIEWPORTS = {"desktop": (1280, 800), "phone": (390, 844)}
STATES_HEADING = re.compile(r"^(#{2,4})\s+(states|tillst[åa]nd)\b", re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[int, str]] = []
        self.images: list[dict] = []
        self.links: list[str] = []
        self.assets: list[tuple[str, str]] = []  # (kind, url)
        self._h, self._text = None, ""

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): v for k, v in attrs}
        if re.fullmatch(r"h[1-6]", tag):
            self._h, self._text = int(tag[1]), ""
        elif tag == "img":
            self.images.append(a)
            if a.get("src"):
                self.assets.append(("image", a["src"]))
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "script" and a.get("src"):
            self.assets.append(("script", a["src"]))
        elif tag == "link" and "stylesheet" in (a.get("rel") or "").lower() and a.get("href"):
            self.assets.append(("css", a["href"]))

    def handle_endtag(self, tag):
        if self._h and tag == f"h{self._h}":
            self.headings.append((self._h, " ".join(self._text.split())[:60]))
            self._h = None

    def handle_data(self, data):
        if self._h:
            self._text += data


# ---------- reading the page and its links ----------

def is_url(s: str) -> bool:
    return s.startswith(("http://", "https://"))


def read(target: str, timeout: int) -> str:
    if is_url(target):
        req = urllib.request.Request(target, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")
    return Path(target).read_text(encoding="utf-8", errors="replace")


def resolve(base: str, ref: str) -> str:
    if is_url(base):
        return urllib.parse.urljoin(base, ref)
    path = ref.split("#")[0].split("?")[0]
    return str((Path(base).parent / urllib.parse.unquote(path)).resolve())


def size_and_status(target: str, timeout: int) -> tuple[int | None, int | None]:
    """(bytes, HTTP status) of a URL or a file; None where it cannot be known."""
    if not is_url(target):
        p = Path(target)
        if p.is_dir():
            p = p / "index.html"
        return (p.stat().st_size, 200) if p.is_file() else (None, 404)
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(target, method=method, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                n = r.headers.get("Content-Length")
                if n is None and method == "GET":
                    n = len(r.read())
                if n is not None or method == "GET":
                    return int(n), r.status
        except urllib.error.HTTPError as e:
            if method == "GET" or e.code not in (405, 403, 501):
                return None, e.code
        except (urllib.error.URLError, OSError):
            return None, None
    return None, None


# ---------- the checks that need no browser ----------

def html_checks(target: str, html: str, timeout: int, max_links: int, external: bool) -> list[tuple[str, str, str]]:
    rows = []
    add = lambda n, r, d: rows.append((n, r, d))
    p = Page()
    p.feed(html)

    h1 = [t for lvl, t in p.headings if lvl == 1]
    add("One h1", "PASS" if len(h1) == 1 else "FAIL", f"{len(h1)} h1" + (f": {h1[0]}" if len(h1) == 1 else (f": {'; '.join(h1)}" if h1 else "")))
    skips, prev = [], 0
    for lvl, text in p.headings:
        if prev and lvl > prev + 1:
            skips.append(f"h{prev} -> h{lvl} ({text})")
        prev = lvl
    add("Heading order", "PASS" if not skips else "FAIL", "no skipped level" if not skips else "; ".join(skips[:5]))

    no_alt = [i.get("src", "?") for i in p.images if "alt" not in i]
    empty = sum(1 for i in p.images if i.get("alt") == "")
    no_size = [i.get("src", "?") for i in p.images if not (i.get("width") and i.get("height"))]
    add("Image alt", "PASS" if not no_alt else "FAIL",
        f"{len(p.images)} images" + (f", {empty} marked decorative (alt=\"\")" if empty else "")
        + (f"; no alt: {', '.join(no_alt[:5])}" if no_alt else ""))
    if p.images:
        add("Image width and height", "PASS" if not no_size else "WARN",
            "all set" if not no_size else f"missing on {', '.join(no_size[:5])}")

    seen, broken, checked = set(), [], 0
    base_host = urllib.parse.urlsplit(target).netloc if is_url(target) else None
    for href in p.links:
        if href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        full = resolve(target, href)
        if full in seen:
            continue
        seen.add(full)
        if is_url(full) and urllib.parse.urlsplit(full).netloc != base_host and not external:
            continue
        if checked >= max_links:
            break
        checked += 1
        _, status = size_and_status(full, timeout)
        if status is None or status >= 400:
            broken.append(f"{href} ({status or 'no answer'})")
    add("Links", "PASS" if not broken else "FAIL",
        f"{checked} checked" + ("" if external else ", external skipped") + (f"; broken: {', '.join(broken[:8])}" if broken else ""))

    total, big, unknown = len(html.encode("utf-8")), [], 0
    for kind, ref in p.assets:
        n, _ = size_and_status(resolve(target, ref), timeout)
        if n is None:
            unknown += 1
            continue
        total += n
        if kind == "image" and n > IMAGE_WARN:
            big.append((ref, n))
    over = [f"{r} ({n // 1024} KB)" for r, n in big if n > IMAGE_MAX]
    heavy = [f"{r} ({n // 1024} KB)" for r, n in big if n <= IMAGE_MAX]
    add("Page weight", "PASS" if total <= PAGE_MAX else "FAIL",
        f"{total / 1024:.0f} KB (limit {PAGE_MAX // 1024 // 1024} MB)" + (f", {unknown} files of unknown size" if unknown else ""))
    if big:
        add("Image size", "FAIL" if over else "WARN",
            "; ".join((["over 400 KB: " + ", ".join(over)] if over else []) + (["over 200 KB: " + ", ".join(heavy)] if heavy else [])))
    return rows


# ---------- the spec's states ----------

def spec_states(spec: Path) -> list[tuple[str, str]]:
    """(state, what the spec says) from the spec's States section: sub-headings, list items or table rows."""
    lines = spec.read_text(encoding="utf-8", errors="replace").splitlines()
    out, inside, level = [], False, 0
    for line in lines:
        m = STATES_HEADING.match(line)
        if m:
            inside, level = True, len(m.group(1))
            continue
        if not inside:
            continue
        h = re.match(r"^(#{1,6})\s+(.*)", line)
        if h and len(h.group(1)) <= level:
            break
        if h:
            out.append((h.group(2).strip(), ""))
        elif re.match(r"^\s*[-*]\s+", line):
            item = re.sub(r"^\s*[-*]\s+", "", line)
            name, _, desc = re.sub(r"\*\*", "", item).partition(":")
            out.append((name.strip(), desc.strip()))
        elif line.startswith("|") and not re.match(r"^\|[\s:|-]+\|?$", line):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells and cells[0].lower() not in ("state", "tillstånd"):
                out.append((re.sub(r"\*\*", "", cells[0]), " / ".join(cells[1:])))
        elif out and line.strip() and not out[-1][1]:
            out[-1] = (out[-1][0], line.strip())
    return out


# ---------- the browser ----------

def browse(targets: list[tuple[str, str]], shots: Path, expect_text: list[str], expect_sel: list[str], timeout: int):
    """Open each (state, url) at every viewport. Returns (rows, rendered html of the default, note)."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        return [], None, ("Playwright is not installed: python -m pip install playwright && python -m playwright "
                          "install chromium. Screenshots, console errors, the states and --expect-* were not checked.")
    rows, rendered = [], None
    add = lambda n, r, d: rows.append((n, r, d))
    shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as e:  # browsers not installed
            return [], None, f"Chromium did not start ({str(e).splitlines()[0]}): python -m playwright install chromium"
        for state, url in targets:
            for vp, (w, hgt) in VIEWPORTS.items():
                page = browser.new_page(viewport={"width": w, "height": hgt})
                errors, failed = [], []
                page.on("console", lambda m, e=errors: e.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda ex, e=errors: e.append(str(ex)))
                page.on("response", lambda r, f=failed: f.append(f"{r.status} {r.url}") if r.status >= 400 else None)
                goto = url if is_url(url) else Path(url).resolve().as_uri()
                try:
                    page.goto(goto, wait_until="networkidle", timeout=timeout * 1000)
                except Exception as e:
                    add(f"Open [{state}, {vp}]", "FAIL", str(e).splitlines()[0])
                    page.close()
                    continue
                name = re.sub(r"[^a-z0-9]+", "-", f"{state}-{vp}".lower()).strip("-")
                path = shots / f"{name}.png"
                page.screenshot(path=str(path), full_page=True)
                add(f"Screenshot [{state}, {vp}]", "INFO", str(path))
                add(f"Console [{state}, {vp}]", "PASS" if not errors else "FAIL",
                    "no errors" if not errors else "; ".join(x[:120] for x in errors[:3]))
                if failed:
                    add(f"Requests [{state}, {vp}]", "FAIL", "; ".join(failed[:3]))
                if state == "default" and vp == "desktop":
                    rendered = page.content()
                    for t in expect_text:
                        n = page.get_by_text(t).count()
                        add("Expected text", "PASS" if n else "FAIL", f'"{t}"' + ("" if n else " not on the page"))
                    for s in expect_sel:
                        n = page.locator(s).count()
                        add("Expected element", "PASS" if n else "FAIL", f"{s}: {n} found")
                page.close()
        browser.close()
    return rows, rendered, "Chromium through Playwright"


def main() -> int:
    ap = argparse.ArgumentParser(description="Check a page against its spec's states (see tool.md).")
    ap.add_argument("target", help="the page: a URL (local dev server or live) or an HTML file")
    ap.add_argument("--spec", help="the page's approved spec; its States section is listed")
    ap.add_argument("--state", action="append", default=[], metavar="NAME=URL", help="a state reached at its own URL (repeatable)")
    ap.add_argument("--expect-text", action="append", default=[])
    ap.add_argument("--expect-selector", action="append", default=[])
    ap.add_argument("--screenshots", help="folder for screenshots (default: a new folder in the temp folder)")
    ap.add_argument("--no-browser", action="store_true", help="only the checks that need no browser")
    ap.add_argument("--external", action="store_true", help="also check links to other sites")
    ap.add_argument("--max-links", type=int, default=60)
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    target = a.target if is_url(a.target) else str(Path(a.target).resolve())
    rows, note = [], "no browser (--no-browser)"
    rendered = None
    if not a.no_browser:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        shots = Path(a.screenshots) if a.screenshots else Path(tempfile.gettempdir()) / "browser-check" / stamp
        states = [("default", target)] + [tuple(s.split("=", 1)) for s in a.state if "=" in s]
        brows, rendered, note = browse(states, shots, a.expect_text, a.expect_selector, a.timeout)
        rows += brows
    try:
        html = rendered if rendered is not None else read(target, a.timeout)
    except (urllib.error.URLError, OSError) as e:
        print(f"browser-check: cannot read {target}: {getattr(e, 'reason', e)}", file=sys.stderr)
        return 2
    rows = html_checks(target, html, a.timeout, a.max_links, a.external) + rows
    if rendered is None and (a.expect_text or a.expect_selector):
        for t in a.expect_text:
            rows.append(("Expected text", "PASS" if t in html else "FAIL", f'"{t}" (in the HTML, not rendered)'))

    states = spec_states(Path(a.spec)) if a.spec else []
    given = {s.split("=", 1)[0].lower() for s in a.state if "=" in s} | ({"default"} if rendered is not None else set())
    for name, desc in states:
        rows.append((f"State: {name}", "JUDGE", (desc[:90] or "see the spec")
                     + ("; screenshots above" if name.lower() in given else "; no --state URL, judge from the default or set it up by hand")))
    if a.spec and not states:
        rows.append(("Spec states", "WARN", f"no States section found in {a.spec}"))

    fails = sum(r[1] == "FAIL" for r in rows)
    if a.json:
        print(json.dumps({"target": target, "browser": note, "result": "FAIL" if fails else "PASS",
                          "checks": [dict(zip(("check", "result", "detail"), r)) for r in rows]}, indent=1))
    else:
        print(f"browser-check: {target}\nBrowser: {note}\n")
        print("| Check | Result | Detail |\n|---|---|---|")
        for n, r, d in rows:
            print(f"| {n} | {r} | {d.replace('|', '/')} |")
        judge = sum(r[1] == "JUDGE" for r in rows)
        print(f"\nResult: {'FAIL' if fails else 'PASS'} ({fails} fail" + (f", {judge} states to judge from the screenshots" if judge else "") + ")")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
