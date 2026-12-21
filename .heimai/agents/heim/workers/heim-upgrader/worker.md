---
worker: heim-upgrader
description: "Brings one repo still on the old method up to today's Heim on a branch of its own: syncs Heim in, removes the old method's folders and pointers, rewords what is in force, leaves the history, and opens a pull request; never merges. Idun orders it when a repo or Heim still runs on the old method (decision 61)."
model: sonnet
max_turns: 80
effort: high
skills: [handover]
tools: [read, edit, write, shell, git, heim-floor, heim-sync, heim-scaffold, rule-check, capability-lint, github]
test: "A pull request on its own branch where rule-check reports nothing of the old method in the repo's own material, nothing still in use was removed, the history is untouched and main is unchanged. What counts as failing: test.md"
used_by: [idun]
needs: "The repo checked out on the computer it runs on; git, gh signed in with push rights to the repo, Python 3.10+ with PyYAML; Heim's agents sources (HeimAI-Dev's delivery/agents or a released HeimAI) on the same computer"
version: 0.1.0
---

# heim-upgrader

Heim Upgrader is a worker: a specialized domain agent with no why of its own, which any agent may call. It takes one repo that still runs on the old method, the one Heim grew out of, and brings it up to today's Heim, for Idun, who gets back a pull request and a report of what it removed, what it reworded and what it left (Mårten, 2026-12-15, after Harbourline was upgraded by hand: "[Kan du skapa en worker på det? Så att du inte behöver göra det själv?]{lang=sv}"; [decision 61](../../../../../../../00-decisions.md)).

- **What it does:** on a branch of its own in a worktree of its own: syncs today's Heim in with heim-sync, removes the old method's folders and the pointers that only lead to them, rewords the lines of the repo's own material that still send an agent to the old method, and opens a pull request. It never merges, never pushes to main, never touches the person's home folder (`~/.claude/`), never edits the synced copy and never rewrites the history (handovers, sessions, decisions, design logs, threads).
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md). The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check heim-upgrader <order>`).
- **Where it runs:** as a subagent on the person's own computer, where the repo is checked out; on the Lighthouse when the repo is checked out there too.
- **Its model:** `sonnet`, set by the create-worker principle for a tool with analysis: telling what is in force from what is history, and whether a folder is still used, is judgment. Ladder: not yet run (2026-12-15). The examples need a scratch repo to be run as the test (the old folders, a folder still loaded, a mention of the product of the same name); until it is built, each real order's tokens at the API's list price go here, and Idun reviews every pull request. Runs: 2026-12-15, whiteport-team on `sonnet` (effort high): 89 213 tokens, 32 tool calls, 3.6 minutes; passed Idun's review (pull request 9). Price at the API's list price: [needed: the provider's price list and its date].
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - read, edit, write: the repo's own material, reworded where it sends an agent to the old method.
  - shell, git: the worktree and its branch, `git rm` for the old folders, commits and the push of the branch.
  - [heim-floor](../../tools/heim-floor/tool.md): whether the repo is a Heim, and where its folders lie.
  - [heim-sync](../../tools/heim-sync/tool.md): today's Heim into the repo, dry run first.
  - [heim-scaffold](../../tools/heim-scaffold/tool.md): `create`, only when the repo is not yet a Heim and the order gives its kind and name.
  - [rule-check](../../tools/rule-check/tool.md): the lines the branch adds, between the last commit and the push; the lines already there are found with `git grep`.
  - [capability-lint](../../tools/capability-lint/tool.md): the repo's own agents source, when it has one, still lints.
  - [github](../../tools/github/tool.md): the pull request, with `gh pr create`.
  - [handover](../../skills/handover/SKILL.md): Done and Left in the order's handover.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which can be the test's answer key, are in [references/examples.md](references/examples.md).

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
