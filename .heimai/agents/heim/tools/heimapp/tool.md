---
tool: heimapp
used_by: [idun, saga, freya, mimir, viska]
skills: [manage-capabilities, glass-app]
tools: [heim-floor]
needs: Python 3.10+, PyYAML, git
version: 0.1.1
lang: en
---

# heimapp

The apps a Heim's folders carry (open-glass [story 8.2](../../../../../../open-glass/prd/prd.md#story-82-apps-run-folders) AC9, decision 62 amended 2026-12-19). A folder holding `heimapp.yaml` is run by the app it names; when the Heim has no copy of it, the glass fetches it from the file's `source:` with the person's own GitHub access. This tool makes that copy the Heim's own, so the next session and every other person have it: it copies the app into the Heim's source in one commit and writes heimai.yaml's `glass:` `apps:`, the cache, from the folders' files in the same commit.

```bash
python agents/heim/tools/heimapp/heimapp.py status [--heim <root>]            # each folder's app, its copy, the cache, what is newer
python agents/heim/tools/heimapp/heimapp.py copy   [--heim <root>] [--yes]    # copy the apps the Heim lacks, in one commit
python agents/heim/tools/heimapp/heimapp.py copy   --update [--yes]           # take the newer version offered
python agents/heim/tools/heimapp/heimapp.py cache  [--heim <root>] [--yes]    # rewrite the cache from the heimapp.yaml files
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/heimapp/heimapp.py`. Without `--yes` every command prints its plan and writes nothing.

## What it does

- **Where an app comes from:** `source: github:<owner>/<repo>/<path>/<source>/apps/<app>[@<ref>]`, the same address the glass reads (`gitSourceOf` in `shared/heimapp.ts`); `<ref>` a release tag (`presentation-v0.3.1`), a branch or a commit, the default branch when there is none.
- **`copy`** fetches the app's folder at that ref with the person's own git access (a shallow, sparse clone: only the app and the runtime beside it), so only an address the person can read is copied; without access it says so and whom to ask (`contact:`, else the repo's owner), and copies nothing. An address that is no git repo is noted with its contact. The app goes to `<agents>/<source>/apps/<app>/` (`agents/heim/apps/presentation/` for Heim's own), where the glass finds a Heim's copy (`appIndex`, `shared/apps.ts`). The runtime files the app names (`../_runtime/heim-app.js`), and those they name, are copied where the Heim lacks them; one the Heim has and that differs is kept and noted, since heim-sync brings the runtime. A copy into a folder heim-sync keeps (`agents/heim/`, with its `.source`) is recorded in that `.source` (`objects: apps:` and each file's digest), so the next sync sees the app as its own and never as a file added by hand. The cache is written and everything goes in one commit (`--no-commit` leaves the commit to the person).
- **A newer version is offered, never taken silently.** `status` reads the app's release tags at its address (`<app>-v<version>`) and offers one newer than the Heim's copy; `copy` copies only what the Heim lacks. `copy --update` takes the newer version: the app replaced, each folder's `source:` pointed at the tag taken, the cache written, one commit.
- **`cache`** rewrites `glass:`'s `apps:` from the folders' `heimapp.yaml`: the folder's app first, the views the cache adds after it, every other line of heimai.yaml as it was (comments kept). heim-sync does the same at each sync.

## Not yet

- The glass shows no offer of a newer version; `status` does.
- An app whose folder lies in another repo's `agents/<source>/apps/` (not Heim's) is copied with no `.source` beside it.
