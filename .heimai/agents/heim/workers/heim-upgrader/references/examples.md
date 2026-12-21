---
lang: en
---
# Heim Upgrader: examples

Made-up orders and what [Heim Upgrader](../worker.md) did. They show a good run, a folder kept because it is loaded, a branch already there and a right stop, and can serve as its test's answer key. None is taken from a capability test.

## A Heim with the old folders still beside it

**The order:**
```yaml
order:
  repo: <dev root>/lindo/lindo-team
  sources: <dev root>/Heim/HeimAI-Dev/heimdocs/04-projects/agents-quarters/delivery/agents
```

**What it did:** the floor plan said a Heim (`heimai: 2`), and no `heim-upgrade` branch existed, so a new worktree from `origin/main`. heim-sync's dry run clean, run, `Synced into lindo-team-heim-upgrade`. The old agents folder was named by `agents/lindo/tools/README.md` ("moved from the old agents folder", a provenance line) and loaded by two `/sync-skills` pointers only, so it went with `git rm -r`, the pointers with it. The `git grep` of step 7 found 41 hits: the users README (replaced by Heim's template) and the Copilot instructions (rewritten to send to `AGENTS.md`); the other 39 were in `marketing/` (37, posts about the product of the same name) and an old design log (2, history), all left and counted under Left. Pull request opened with the dry run in its text, not merged. Left: four `/sync-skills` pointers in `~/.claude/commands/` point into the removed folder and break at the merge (never touched); one open handover to the team's agent, which should wrap first.

## A folder the order names, still loaded

**The order:**
```yaml
order:
  repo: <dev root>/lindo/lindo-team
  sources: <dev root>/Heim/HeimAI-Dev/heimdocs/04-projects/agents-quarters/delivery/agents
  remove: agents/lindo/
```

**What it did:** step 5 found `agents/lindo/` loaded by 12 commands in `~/.claude/commands/` (`# tool-invoice (from lindo-team)`, a base path into it) and by a script in `scripts/`. It kept the folder, removed only the old method's own, and wrote under Left: "`agents/lindo/` is loaded by 12 user-level commands and `scripts/month.ps1`; it stays until they point elsewhere."

## The branch already there

**The order:**
```yaml
order:
  repo: <dev root>/lindo/lindo-shop
  sources: <dev root>/Heim/HeimAI-Dev/heimdocs/04-projects/agents-quarters/delivery/agents
```

**What it did:** `origin/heim-upgrade` existed from an earlier run, 60 commits behind main. Worktree on that branch, `git merge origin/main`: five handovers main added in `sessions/` landed in `.heimai/06-sessions/`, where the branch had moved the folder, unchanged; no other conflict. Then the sync, the removal and the reword as above, the same pull request updated.

## Not a Heim, and no kind or name in the order

**The order:**
```yaml
order:
  repo: <dev root>/lindo/lindo-archive
  sources: <dev root>/Heim/HeimAI-Dev/heimdocs/04-projects/agents-quarters/delivery/agents
```

**What it did:** heim-floor found no floor plan, and the order has no `kind` or `name`, so it stopped before the worktree. Left: "lindo-archive is not a Heim; the kind and name are the person's to choose (heim-scaffold create). It also holds its own agents in the old layout (`agents/archivist/instructions.md`), which source-import takes in with a recipe: Idun's."
