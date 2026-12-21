#!/usr/bin/env python3
"""Check a live URL the way a visitor and a search engine meet it. Read only. See tool.md.

Prints a table of PASS, WARN, FAIL and INFO rows: the address and its redirects, TLS, the security
headers, title and description, canonical, hreflang, robots.txt, the sitemap, a missing page that
answers 404, compression and, with --expect-text, the marker that shows the new version is live.
The limits are those of the guardrail page-checks (agents/heim/guardrails/page-checks.md).
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from html.parser import HTMLParser

UA = "heim-live-check/0.1"
HSTS_MIN = 15552000  # 180 days
TLS_WARN_DAYS = 14
TITLE_LEN = (10, 60)
DESC_LEN = (150, 160)  # page-checks: a description of 150 to 160 characters


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(url: str, timeout: int, follow: bool = True, method: str = "GET"):
    """(status, final url, headers, body text, redirect chain). Never raises for HTTP errors."""
    chain = []
    current = url
    for _ in range(10):
        req = urllib.request.Request(current, method=method, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
        try:
            r = urllib.request.build_opener(NoRedirect).open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            r = e
        status = r.status if hasattr(r, "status") else r.code
        headers = r.headers
        if follow and status in (301, 302, 303, 307, 308) and headers.get("Location"):
            nxt = urllib.parse.urljoin(current, headers["Location"])
            chain.append((status, current, nxt))
            current = nxt
            continue
        raw = r.read() if method == "GET" else b""
        if headers.get("Content-Encoding", "").lower() == "gzip":
            try:
                raw = gzip.decompress(raw)
            except OSError:
                pass
        charset = headers.get_content_charset() or "utf-8"
        return status, current, headers, raw.decode(charset, errors="replace"), chain
    raise RuntimeError(f"more than 10 redirects from {url}")


class Head(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.in_title = "", False
        self.description = None
        self.canonical = []
        self.hreflang = []
        self.lang = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self.in_title = True
        elif tag == "meta" and a.get("name", "").lower() == "description":
            self.description = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical.append(a.get("href", ""))
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a["hreflang"], a.get("href", "")))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def norm(u: str) -> str:
    p = urllib.parse.urlsplit(u)
    return urllib.parse.urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", p.query, ""))


def tls_days(host: str, port: int, timeout: int) -> tuple[bool, str, int | None]:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                cert = t.getpeercert()
                version = t.version()
    except ssl.SSLCertVerificationError as e:
        return False, f"certificate not valid: {e.verify_message}", None
    except (OSError, ssl.SSLError) as e:
        return False, f"TLS failed: {e}", None
    end = dt.datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=dt.timezone.utc)
    days = (end - dt.datetime.now(dt.timezone.utc)).days
    issuer = dict(x[0] for x in cert.get("issuer", ())).get("organizationName", "?")
    return True, f"{version}, valid to {end.date()} ({days} days), issued by {issuer}", days


def check(url: str, timeout: int, expect: list[str], multilingual: bool) -> tuple[list[tuple[str, str, str]], int]:
    rows: list[tuple[str, str, str]] = []
    add = lambda name, result, detail: rows.append((name, result, detail))
    if "://" not in url:
        url = "https://" + url
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""

    try:
        status, final, headers, body, chain = fetch(url, timeout)
    except (urllib.error.URLError, OSError, RuntimeError) as e:
        add("Reachable", "FAIL", f"{url}: {getattr(e, 'reason', e)}")
        return rows, 2

    hops = " -> ".join(f"{s} {b}" for s, a, b in chain)
    add("Status", "PASS" if status == 200 else "FAIL", f"{status} at {final}" + (f" (via {hops})" if chain else ""))
    add("HTTPS", "PASS" if final.startswith("https://") else "FAIL", final.split("://")[0])

    try:
        s2, _, h2, _, _ = fetch(f"http://{host}/", timeout, follow=False, method="HEAD")
        loc = h2.get("Location", "")
        ok = s2 in (301, 308) and loc.startswith("https://")
        add("HTTP to HTTPS", "PASS" if ok else ("WARN" if loc.startswith("https://") else "FAIL"),
            f"http:// answers {s2}" + (f" -> {loc}" if loc else ""))
    except (urllib.error.URLError, OSError) as e:
        add("HTTP to HTTPS", "INFO", f"http:// not reachable ({getattr(e, 'reason', e)})")

    if final.startswith("https://"):
        fp = urllib.parse.urlsplit(final)
        ok, detail, days = tls_days(fp.hostname or host, fp.port or 443, timeout)
        add("TLS", "FAIL" if not ok else ("WARN" if days is not None and days < TLS_WARN_DAYS else "PASS"), detail)

    h = {k.lower(): v for k, v in headers.items()}
    hsts = h.get("strict-transport-security", "")
    max_age = next((int(p.split("=")[1]) for p in hsts.replace(" ", "").split(";") if p.lower().startswith("max-age=") and p.split("=")[1].isdigit()), 0)
    add("Strict-Transport-Security", "PASS" if max_age >= HSTS_MIN else ("WARN" if hsts else "FAIL"), hsts or "missing")
    csp = h.get("content-security-policy", "")
    add("Content-Security-Policy", "PASS" if csp else ("WARN" if h.get("content-security-policy-report-only") else "FAIL"),
        (csp[:80] + ("..." if len(csp) > 80 else "")) if csp else ("report-only" if h.get("content-security-policy-report-only") else "missing"))
    add("X-Content-Type-Options", "PASS" if h.get("x-content-type-options", "").lower() == "nosniff" else "FAIL",
        h.get("x-content-type-options", "missing"))
    frame = h.get("x-frame-options") or ("frame-ancestors in CSP" if "frame-ancestors" in csp else "")
    add("Frame protection", "PASS" if frame else "FAIL", frame or "no X-Frame-Options and no frame-ancestors")
    add("Referrer-Policy", "PASS" if h.get("referrer-policy") else "FAIL", h.get("referrer-policy", "missing"))
    add("Permissions-Policy", "PASS" if h.get("permissions-policy") else "FAIL",
        (h.get("permissions-policy", "missing"))[:80])
    enc = h.get("content-encoding", "")
    add("Compression", "PASS" if enc else "WARN", enc or "none for gzip (brotli is not tested)")

    head = Head()
    if "html" in h.get("content-type", ""):
        head.feed(body)
    title = " ".join(head.title.split())
    if not title:
        add("Title", "FAIL", "missing")
    else:
        add("Title", "PASS" if TITLE_LEN[0] <= len(title) <= TITLE_LEN[1] else "WARN", f"{len(title)} chars: {title[:70]}")
    desc = " ".join((head.description or "").split())
    if not desc:
        add("Description", "FAIL", "missing")
    else:
        add("Description", "PASS" if DESC_LEN[0] <= len(desc) <= DESC_LEN[1] else "WARN", f"{len(desc)} chars: {desc[:70]}")
    add("Language", "PASS" if head.lang else "FAIL", f'lang="{head.lang}"' if head.lang else "no lang on <html>")

    if not head.canonical:
        add("Canonical", "FAIL", "missing")
    else:
        c = urllib.parse.urljoin(final, head.canonical[0])
        same = norm(c) == norm(final)
        absolute = head.canonical[0].startswith("http")
        add("Canonical", "PASS" if same and absolute and len(head.canonical) == 1 else "WARN",
            c + ("" if same else " (not this page)") + ("" if absolute else " (relative)")
            + ("" if len(head.canonical) == 1 else f" ({len(head.canonical)} canonicals)"))

    if head.hreflang:
        langs = [l for l, _ in head.hreflang]
        problems = []
        if not any(norm(urllib.parse.urljoin(final, u)) == norm(final) for _, u in head.hreflang):
            problems.append("no self-reference")
        if "x-default" not in [l.lower() for l in langs]:
            problems.append("no x-default")
        if any(not u.startswith("http") for _, u in head.hreflang):
            problems.append("relative URLs")
        add("hreflang", "WARN" if problems else "PASS", ", ".join(langs) + (f" ({'; '.join(problems)})" if problems else ""))
    else:
        add("hreflang", "FAIL" if multilingual else "INFO", "none" + (" on a multilingual site" if multilingual else " (one language)"))

    origin = f"{urllib.parse.urlsplit(final).scheme}://{urllib.parse.urlsplit(final).netloc}"
    sitemaps = []
    try:
        rs, _, rh, robots, _ = fetch(origin + "/robots.txt", timeout)
        if rs != 200:
            add("robots.txt", "FAIL", f"answers {rs}")
        elif "html" in rh.get("Content-Type", "") or "<html" in robots[:500].lower():
            add("robots.txt", "FAIL", "answers 200 with an HTML page, not a robots.txt")
        else:
            agent, blocked = None, False
            for line in robots.splitlines():
                k, _, v = line.partition(":")
                k, v = k.strip().lower(), v.strip()
                if k == "user-agent":
                    agent = v
                elif k == "disallow" and agent == "*" and v == "/":
                    blocked = True
                elif k == "sitemap":
                    sitemaps.append(v)
            add("robots.txt", "FAIL" if blocked else "PASS",
                ("Disallow: / for every crawler" if blocked else "allows crawling") + (f", names {len(sitemaps)} sitemap(s)" if sitemaps else ", names no sitemap"))
    except (urllib.error.URLError, OSError) as e:
        add("robots.txt", "FAIL", f"not reachable ({getattr(e, 'reason', e)})")

    sm_url = sitemaps[0] if sitemaps else origin + "/sitemap.xml"
    try:
        ss, _, sh, sm, _ = fetch(sm_url, timeout)
        is_xml = "<urlset" in sm or "<sitemapindex" in sm
        listed = norm(final) in {norm(x) for x in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm)}
        if ss == 200 and is_xml:
            add("Sitemap", "PASS" if listed or "<sitemapindex" in sm else "WARN",
                f"{sm_url}" + ("" if listed or "<sitemapindex" in sm else " (this page is not in it)"))
        else:
            add("Sitemap", "FAIL", f"{sm_url} answers {ss}" + ("" if is_xml else ", not a sitemap"))
    except (urllib.error.URLError, OSError) as e:
        add("Sitemap", "FAIL", f"{sm_url} not reachable ({getattr(e, 'reason', e)})")

    try:
        ns, _, _, _, _ = fetch(f"{origin}/heim-live-check-{uuid.uuid4().hex[:8]}", timeout)
        add("Missing page", "PASS" if ns == 404 else ("WARN" if ns in (410,) else "FAIL"),
            f"a page that does not exist answers {ns}" + (" (soft 404)" if ns == 200 else ""))
    except (urllib.error.URLError, OSError) as e:
        add("Missing page", "INFO", f"not checked ({getattr(e, 'reason', e)})")

    for text in expect:
        add("Expected text", "PASS" if text in body else "FAIL", f'"{text}"' + ("" if text in body else " not found in the page"))

    return rows, (1 if any(r[1] == "FAIL" for r in rows) else 0)


def main() -> int:
    ap = argparse.ArgumentParser(description="Check a live URL (read only; see tool.md).")
    ap.add_argument("url")
    ap.add_argument("--expect-text", action="append", default=[], help="text the new version shows (repeatable)")
    ap.add_argument("--multilingual", action="store_true", help="the site has several languages: hreflang is required")
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rows, code = check(a.url, a.timeout, a.expect_text, a.multilingual)
    fails = sum(r[1] == "FAIL" for r in rows)
    warns = sum(r[1] == "WARN" for r in rows)
    verdict = "PASS" if code == 0 else ("UNREACHABLE" if code == 2 else "FAIL")
    if a.json:
        print(json.dumps({"url": a.url, "result": verdict, "checks": [dict(zip(("check", "result", "detail"), r)) for r in rows]}, indent=1))
    else:
        print(f"live-check: {a.url}  ({dt.datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
        print("| Check | Result | Detail |\n|---|---|---|")
        for name, result, detail in rows:
            print(f"| {name} | {result} | {detail.replace('|', '/')} |")
        print(f"\nResult: {verdict} ({fails} fail, {warns} warn, {len(rows)} checks)")
    return code


if __name__ == "__main__":
    sys.exit(main())
