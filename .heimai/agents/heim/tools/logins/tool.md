---
tool: logins
used_by: [idun, viska]
skills: [show-logins]
tools: []
needs: Python 3.10+, PyYAML, OpenClaw's CLI (`openclaw browser`) on the computer where the browser profiles are
version: 0.1.2
lang: en
---

# logins

Shows a person's logins: each service they use in a tab of its own, in the browser profile that holds it, and per service whether it is signed in, signed out, or dropped since the last check (issue [#126](https://github.com/whiteport-collective/HeimAI-Dev/issues/126); Mårten, 2026-12-20, translated: "I can easily see which are not signed in and which have dropped out").

```bash
python agents/heim/tools/logins/logins.py list [--file <logins.yaml>]
python agents/heim/tools/logins/logins.py show <person> [--file <logins.yaml>] [--profile <p>] [--no-open] [--wait <s>] [--json]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/logins/logins.py`. Run it on the computer where the profiles are, from the owner's Heim (the default `--file` is relative to it).

## The logins file

`lighthouse/logins.yaml` in the owner's Heim (the Heim of the person whose Lighthouse runs the profiles). It names people, their profiles and the services each holds, never a password, a cookie or a code:

```yaml
people:
  robin:
    name: Robin
    profiles:
      robin: [facebook, instagram, linkedin, meta-business-suite]
services:                      # optional: a service Heim does not know, or one it knows done otherwise
  accounted: {url: "https://app.accounted.se/", domain: accounted.se, cookie: null, login: ["/login"]}
```

The tool knows `google`, `youtube-studio`, `drive`, `facebook`, `meta-business-suite`, `instagram`, `linkedin`, `tiktok` and `bitwarden`. A service gives `url` (opened), `domain` and `cookie` (the cookie whose presence proves a sign-in; `null` when the URL alone tells) and `login` (words in a URL that mean the page sent us to sign in).

## What `show` does

1. Starts each of the person's profiles (`openclaw browser --browser-profile <p> start`). One that will not start is a row of its own, and one that runs headless is reported, since nobody can sign in there.
2. Opens every service in a tab labelled with its name; a tab that already has the label is reused, so a second check opens nothing new.
3. Waits (`--wait`, 6 s), then judges each tab: **signed in** when the page did not land on a sign-in page and the proving cookie is there; **signed out** otherwise; **dropped** when it was signed in at the last check. The tabs stay open for the person to see.
4. Prints one line per service, or `--json`. Exit 0 when everything is signed in, 1 otherwise.

The last result per profile and service is kept on this computer only, `~/.heimai/state/logins.json` (status and time, nothing else).

## What it refuses

- It never types, clicks, signs in or out, accepts anything, or closes a tab.
- It reads a cookie's name and domain only; a value is never printed, kept or compared.
- A person or a service the file does not name is an error, never a guess.

## Checked

`python -m unittest test_logins` (14): judged by cookie, a sign-in page winning over a cookie, a cookie on another domain not counting, a service judged by its URL alone, dropped only after signed in, a person by key or name, the file's services added to Heim's, the flow against a fake OpenClaw with no cookie value in the rows or the state, a labelled tab reused, `--no-open` opening nothing. On 2026-12-20 OpenClaw's `open --label`, `tabs` (the label and the URL after a redirect to LinkedIn's sign-in page) and `cookies` were tried on the Surface. The same day on lighthouse-mac: `show sam` and `show robin` opened every tab visibly in the right profile and judged all six signed out, as they were; Google signed out lands on `/account/about`, now one of its sign-in words (0.1.1).
