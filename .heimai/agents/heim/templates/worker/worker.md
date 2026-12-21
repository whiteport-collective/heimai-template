---
worker: {{name}}
description: "[needed: what it does and when an agent orders it, in one or two sentences; Claude Code picks the subagent by this line]"
model: {{model}}
{{max_turns}}effort: high
version: 0.1.0
skills: {{skills}}
tools: {{tools}}
test: "[needed: what passing means, in one line; what counts as failing is in test.md]"
used_by: {{used_by}}
needs: "[needed: what it runs on: the host, the programs, the sign-ins]"
---

# {{name}}

{{title}} is a worker: a specialized domain agent with no why of its own, which any agent may call. [needed: what it does, in one sentence, and for whom: the agents that send it orders and what they get back.]

- **What it does:** [needed: the one specific action it takes, and what it never does]
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md). The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check {{name}} <order>`).
- **Where it runs:** [needed: as a subagent on the person's own computer, as a Paperclip agent on the Lighthouse, or both]
- **Its model:** `{{model}}`, the cheapest model that passed its test on the model ladder (the create-worker skill). [needed: the models tried, which failed, what one run cost at the API's list price on each, and the date]
- **Its tools and skills:** only these, so it cannot do what it was not made for. [needed: one line per tool or skill: what it uses it for]
- **Its test:** what counts as failing is in [test.md](test.md); examples, which can be the test's answer key, are in [references/examples.md](references/examples.md).

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
