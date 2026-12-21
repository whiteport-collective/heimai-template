---
worker: develop-now
description: "Builds one small change a person wants now, in a worktree of its own beside the chain, and hands it to Idun for review; never pushes, merges or deploys. Idun orders it for a now-request."
model: opus
effort: high
tools: [read, edit, write, shell, git, proof-film]
test: "The repo's own tests green, and one review round by another agent, Idun, since no agent approves its own work (decision 58). What counts as failing: test.md"
used_by: [idun]
skills: [handover]
needs: Claude Code, git, a worktree of its own; Paperclip on the Lighthouse
version: 0.1.0
---

# develop-now

The first worker (Mårten, 2026-12-10, [agent layers](../../../../../../../../.heimai/tasks/ways-of-working/agent-layers.md)): a specialized domain agent with no why of its own, which any agent may call. Its what is the now-request it is sent: it builds one small change a person wants now, while they go on with their work ([decision 57](../../../../../../../00-decisions.md)). It replaced the Paperclip agent Mimir Now.

- **What it builds:** exactly the few sentences a now-request asks for, in one feature, with what done means plain. Who judges that a change is small, and how it is sent: the [now flag](../../skills/handover/references/now-flag.md).
- **Its order:** the fields it can handle are in [order.md](order.md): the request, what done means, the feature, the repo, the asking session, the thread and its point. Idun fills them and adds nothing, and `worker.py check develop-now <order>` refuses an order that does not fit before it starts ([worker-scaffold](../../tools/worker-scaffold/tool.md)).
- **Where it works:** in a worktree of its own beside the chain's Mimir, so the chain is never disturbed. One now-request at a time.
- **On the Lighthouse:** a Paperclip agent made from this file by `paperclip.py now-develop` ([paperclip](../../tools/paperclip/tool.md)): the worktree `<checkout>-pc-develop-now` at `origin/main`, Mimir's adapter and settings, and [prompt.md](prompt.md) in that worktree as its instructions file. Idun sends it work with `paperclip.py issue --now`.
- **On the person's own computer:** a subagent in a worktree of its own, started by the agent the person works with, with the same prompt, tools and test.
- **Its model:** the default strong model, as Mimir runs it (Opus on the Max subscription).
- **Its tools and skills:** read, edit, write, the shell and git to build and commit; [proof-film](../../tools/proof-film/tool.md) where a change needs a film; the [handover](../../skills/handover/SKILL.md) skill for the session file it works in. It never pushes, merges or deploys.
- **Its test:** the repo's own tests green, then Idun reviews it in one round; no agent approves its own work ([decision 58](../../../../../../../00-decisions.md)). What counts as failing: [test.md](test.md). Examples: [references/examples.md](references/examples.md).

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it is, its model, tools, skills, test and who sends it work |
| `prompt.md` | Its fixed prompt: what it does with a now-request; it points to `.heimai/paperclip/mimir.md` for the steps it shares with Mimir |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up now-requests and what it did |
