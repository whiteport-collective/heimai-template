---
tool: browser-check
used_by: [mimir]
skills: [build, bugreport-anything]
needs: Python 3.10+; Playwright for Python with Chromium (optional, for screenshots, console errors and states)
version: 0.1.0
---

# browser-check

Checks a page against its approved spec: what a visitor sees, not what the code says. It replaces the earlier browser-verifier subagent, which depended on whatever browser the host happened to offer. The browser is driven by a script, never through an MCP server.

## Commands

```bash
python agents/heim/tools/browser-check/browser_check.py <url-or-file> [--spec <spec.md>] [--state "<name>=<url>"] \
    [--expect-text "<text>"] [--expect-selector "<css>"] [--screenshots <folder>] [--no-browser] [--external] [--json]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/browser-check/browser_check.py`. The page is a local dev server, the live URL or a built HTML file.

## What it checks

**Without a browser,** on the page's HTML (the rendered page when Playwright ran, otherwise the fetched one):

| Check | Fails when |
|---|---|
| One h1 | there is none, or more than one |
| Heading order | a level is skipped going down (h2 to h4) |
| Image alt | an image has no `alt` (an empty `alt=""` is a decorative image and passes); a missing width or height is a warning |
| Links | a link on the same site answers 400 or more, or a linked file is missing; `--external` checks other sites too, `--max-links` caps the number (60) |
| Page weight | HTML, images, CSS and scripts together are over 3 MB; an image over 200 KB is a warning, over 400 KB a failure |

The limits are those of the guardrail [page-checks](../../guardrails/page-checks.md); when it changes them, the constants at the top of the script follow.

**With Playwright,** the page is opened in Chromium at desktop (1280 px) and phone (390 px) width, for the default state and every `--state`: a full-page screenshot of each, the console errors, the requests that failed, and `--expect-text` and `--expect-selector` on the default state.

**The spec's states** are read from its `## States` section (sub-headings, list items or table rows) and listed as JUDGE rows with what the spec says. A state reached at its own address is given with `--state`; a state that needs an action (an error, an empty cart) is set up by hand and checked with its own run. Whether a state looks as specified is Mimir's judgment from the screenshots, not the tool's.

When Playwright or its Chromium is missing, the HTML checks still run and the output says what is missing and how to install it ([dependencies](../../dependencies/mimir.md)).

## What it returns

A table of PASS, WARN, FAIL, INFO (the screenshot paths) and JUDGE rows. Screenshots go to `--screenshots`, or a new folder under the temp folder; they are evidence for the session, never committed.

Exit codes: 0 nothing failed, 1 a check failed, 2 the page could not be read.
