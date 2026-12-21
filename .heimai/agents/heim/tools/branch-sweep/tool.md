---
tool: branch-sweep
used_by: [idun, mimir, every agent that makes a worktree]
skills: [handover]
tools: []
needs: Python 3.10+, git
version: 0.1.3
---

# branch-sweep

Finds, and removes, the branches and task worktrees whose work is already on `origin/main` (Mårten, 2026-12-08, translated: "Why are they still there?"; the disk had filled with 29 worktrees and some 70 merged branches). **The rule, once:** a branch or worktree goes when its work is delivered. Idun deletes `pc/<issue>` locally and on GitHub in the same run that merges it ([idun-chain.md](../../../../../../../../.heimai/paperclip/idun-chain.md), step 4), and the agent that made a task worktree removes it in its wrap ([handover](../../skills/handover/SKILL.md), wrap step 9).

```bash
python agents/heim/tools/branch-sweep/sweep.py check [--repo <checkout>]   # exit 1 while a leftover exists
python agents/heim/tools/branch-sweep/sweep.py clean [--repo <checkout>]   # removes them
```

## What counts

A leftover is merged into `origin/main` (an ancestor) and its last commit is more than a day old: a local branch held by no worktree, a worktree of one task, or a remote `pc/*` branch. Never touched: the main checkout and the fixed worktrees (`-pc-mimir`, `-pc-idun`, `-pc-develop-now`, `-pc-freya`, `-pc-saga`, `-pc-viska`, `-desk`). Nothing unmerged is touched, so no unpushed work is lost; a worktree with uncommitted changes is kept and reported.

## Dev servers

`check` and `clean` also see the dev servers left running (Mårten, 2026-12-13, story 5.23 AC4, translated: "Yes, they should. Everything we can clean away we should clean away"; sixteen Vite servers from 2026-12-08 were still alive). A node process whose command line names `vite`, `webpack-dev-server`, `next dev` or `astro dev` and that has run **more than a day** is a leftover: `check` lists it and `paperclip.py round` counts it in `FAIL branch-sweep`, and `clean` stops it with its children. **Left alone:** a server younger than a day (a running issue or session owns it) and one running from a task worktree that is not delivered yet. A server from a fixed worktree (`-pc-mimir` and the others) is no owner once a day has passed.

## Where it runs

`paperclip.py round` runs `check` and ends non-zero with `FAIL branch-sweep` when it finds any; `capability-lint` reports each as the error `merged-leftover`. A worktree that git cannot remove (a process holds a file in it) is kept and reported: close that process, then run `clean` again.

**Links first.** Before git removes a worktree, `clean` takes away every junction and symlink in it, the link only (a task worktree's `node_modules` is often a junction to the main checkout's, [mimir.md](../../../../../../../../.heimai/paperclip/mimir.md) step 5). Removing one with the link still in it, by `git worktree remove --force`, emptied the main checkout's `node_modules` on 2026-12-13; so a task worktree is removed by `clean`, never by `--force`. The test: `python -m unittest test_sweep` in this folder, a real junction (Windows) or symlink to a `node_modules` kept whole.
