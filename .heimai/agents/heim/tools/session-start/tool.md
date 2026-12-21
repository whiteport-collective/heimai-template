---
tool: session-start
used_by: [every agent]
skills: [handover]
needs: Python 3.10+
version: 0.1.0
---

# session-start

Finds the handovers a session starts from, wherever the session runs: in a repo, in a worktree, or in a folder above them. Run it from the dev root (`dev_root:` in `~/.heimai/me.md`) and every checked-out repo is in reach, so a resume command works without knowing where the handover was written. This is story 1.1 in the [PRD](../../../../../prd/prd.md).

## Commands

```bash
python agents/heim/tools/session-start/find.py [folder] --stamp YYYY-MM-DD_HH-MM [--repo <name>] [--summary "<words>"]
python agents/heim/tools/session-start/find.py [folder] --open [--all] [--agent <agent>] [--user <user>] [--type development|dialogue] [--days N] [--every]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/session-start/find.py`. Add `--json` when an agent reads the result. `folder` is where the session runs; it defaults to the current folder.

- **Resume** (`--stamp`): every handover whose filename starts with the timestamp. The summary from the resume command ranks the matches. The repo does two things: it ranks them, as a hint rather than a path, so a handover written in a worktree (`HeimAI-Dev-quarters`) is found from a command that says `HeimAI-Dev`; and **the named repo is searched too**, under the dev root (`<dev_root>/<repo>`, `<dev_root>/*/<repo>`) with its worktrees, even when the session runs in another repo's folder. On 2026-11-29 Idun was started in the friends-of-the-coast window with `/idun HeimAI-Dev 2026-11-29_12-55 …`; the search reached only friends-of-the-coast, where Saga's session file of the same session had the same stamp, and Idun took that instead of her handoff in HeimAI-Dev.
- **Every repo** (`--all`): searches from the dev root (`dev_root:` in `~/.heimai/me.md`, else the folder two up from this repo) five folders down, the last 14 days unless `--days` says otherwise, so a dialogue handed over in any repo is found when the person starts a new session (Mårten, 2026-12-07). Only the newest per repo and agent is listed, with `+N older` for the rest (Mårten, 2026-12-08: a dialogue runs a day or two); `--every` lists them all. Each line ends with the handover's type, `(development)` or `(dialogue)`; `--type` keeps one kind, and a handover with no type counts as dialogue.
- **A normal start** (`--open`): the open handovers (`status: öppen` or `open`), to one agent if `--agent` is given, in the user's own folder and `all-users`.

## What it searches

- **The repo a resume command names** (`--repo`), under the dev root, with its worktrees, when it is not below the folder already.
- **Every sessions folder below the folder**: `sessions/` and the numbered `NN-sessions/` of a Heim (`heimdocs/06-sessions/`), up to seven levels down. It skips `.git`, `node_modules`, build output and links, and never descends into a sessions folder looking for another.
- **The other worktrees of the repo** the folder is in, so a session started inside one checkout still sees handovers on branches checked out beside it.
- **The private cabinet** (`private:` in `~/.heimai/me.md`), for the personal parts.

## What it returns

For each handover: the timestamp, the status, the checkout it is in (folder name and branch), user and agent folder, the summary from the filename and the path. Two things are folded in so the list shows each handover once:

- **The same file in several worktrees** of one repo is listed once, from the checkout on `main`, else the main checkout, else the first; the others are in `also_in`.
- **A file in the private cabinet with the same name** as a handover elsewhere is that handover's personal part, given in `personal`. Alone it is a handover of its own, since the private cabinet is also the private agent's working repo, unless its front matter says `part: personal`: the personal part of a handover in a repo not searched is never listed alone.

The checkout in the result is where the session works and where the handover is taken (`git -C <repo_path>`). If its branch is not the repo's default, say so when the handover is shown: the work is there and nowhere else until the branch is merged.

On a computer with a dev root of about 30 sessions folders, a search from it takes 2–5 seconds.
