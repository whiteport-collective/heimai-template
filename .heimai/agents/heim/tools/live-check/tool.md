---
tool: live-check
used_by: [mimir]
skills: [build]
needs: Python 3.10+ (standard library only)
version: 0.1.0
---

# live-check

Checks the live address the way a visitor and a search engine meet it, so "verified live" is a tool result and not a claim ([done-means-live](../../guardrails/done-means-live.md)). It only reads: one request per check, nothing is sent or changed.

## Commands

```bash
python agents/heim/tools/live-check/live_check.py <url> [--expect-text "<text>"] [--multilingual] [--json]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/live-check/live_check.py`. `--expect-text` is something only the new version shows (a heading, a price, a date), so the check proves that the deploy reached the address and not only that the old page still answers. Add `--multilingual` on a site with several languages, so missing hreflang fails.

## What it checks

| Check | Passes when |
|---|---|
| Status, HTTPS | the address answers 200 over HTTPS, after its redirects (listed) |
| HTTP to HTTPS | `http://` answers 301 or 308 to `https://` |
| TLS | the certificate is valid; a warning under 14 days left |
| Security headers | Strict-Transport-Security (at least 180 days), Content-Security-Policy, `X-Content-Type-Options: nosniff`, X-Frame-Options or `frame-ancestors`, Referrer-Policy, Permissions-Policy |
| Compression | the page comes gzip-compressed (brotli is not tested) |
| Title, description, language | present, `lang` on `<html>`; a title over 60 characters or a description outside 150–160 is a warning (page-checks) |
| Canonical | one, absolute, pointing at the page itself |
| hreflang | when present: a self-reference, `x-default` and absolute URLs |
| robots.txt | a real robots.txt that does not block every crawler |
| Sitemap | the one robots.txt names, else `/sitemap.xml`, is a sitemap, and lists the page |
| Missing page | an address that does not exist answers 404, not a page (a soft 404) |
| Expected text | each `--expect-text` is in the page |

Which of these a page must pass is the guardrail [page-checks](../../guardrails/page-checks.md)'s to say: a page behind a sign-in, such as the glass, has no use for a sitemap or a canonical, and its failures there are read with that in mind. The rendered page, console errors and the spec's states are [browser-check](../browser-check/tool.md)'s; run it against the live address too.

## What it returns

A table of PASS, WARN, FAIL and INFO rows and a result line. Exit codes: 0 nothing failed, 1 a check failed, 2 the address could not be reached.
