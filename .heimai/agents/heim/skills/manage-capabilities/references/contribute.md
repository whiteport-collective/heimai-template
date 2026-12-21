---
lang: en
---
# Offer a capability to every Heim

A skill, tool or worker made in a Heim's own source (`agents/local/` or the floor plan's `own_source:`) may serve every Heim. Then the agent that made it asks the person, once, whether to offer it to HeimAI, and on a yes sends it as a pull request to the public repo `whiteport-collective/HeimAI`, where every Heim gets its agents from (Mårten, 2026-12-15, translated: "It is easier that we make a general routine for this that the agent asks about. That the agents can contribute skills, tools and workers is great"). This is the routine; the wrap's step 8 in the [handover skill](../../handover/SKILL.md) is where it is asked.

## When to ask

When a session made a new skill, tool or worker in the Heim's own source, or a customization that changes how an agent works for any Heim rather than for this one, and its action is not tied to the person's accounts, clients or computer: any Heim with the same channel, program or need could use it. Ask in one line at the wrap, with the reason: "Den här kan alla Heim ha nytta av: [what it does]. Ska jag skicka den till HeimAI som en pull request?" One written around the person's own accounts is not asked about; it is theirs.

## The answer, in its front matter

Every new capability in the own source carries `offer:` in its front matter, so the answer is kept and never asked twice ([front-matter.md](front-matter.md); rule-check's `offer-unasked` reports a new one without it):

- `offer: own`: it stays in this Heim (written around the person's accounts, or the person said so). A comment after `#` says why.
- `offer: later`: the person wants it to run a while first; the next wrap that changes it asks again.
- `offer: <the pull request's address>`: offered.

## Ready to offer

- **It works here:** it has done real work in this Heim. A worker has passed create-worker's steps 6 and 7 (the ladder with the models tried and their list-price costs, the Idun review); a skill or tool has been used in at least one session and reviewed by an agent that did not make it (decision 58).
- **capability-lint** reports no errors and no warnings for it, so no `personal-detail`.
- **Washed for a public repo** ([HeimAI's CONTRIBUTING.md](https://github.com/whiteport-collective/HeimAI/blob/main/CONTRIBUTING.md)): examples, tests and templates made up, with no real people, clients, companies, paths or account names; no secrets, not even old ones; English, by HeimAI's style guide.
- **It names only what HeimAI has:** `used_by:` names HeimAI's agents or `all`; a tool, template or guardrail it uses either is in HeimAI already or goes in the same pull request.

## The pull request

**Where Heim is developed on this computer** (`heim_dev:` in `~/.heimai/me.md`), the capability goes there instead, by the same rule as a handover about Heim itself (the session lines, A handover lies where its work will be done): its folder into that repo's agents source, Idun reviews it there, and it reaches every Heim with the next heim-sync and the public repo with the next release (Mårten, 2026-12-15, translated: "We can use it ourselves internally too"). `offer:` then names that commit. Everyone else:

Only on the person's yes, since it publishes:

1. `gh repo fork whiteport-collective/HeimAI --clone`, then a branch named after the capability.
2. The capability's folder to its layer in `agents/heim/` (`skills/<name>/`, `tools/<name>/`, `workers/<name>/`), with `source: heim` where the layer has the key, and `offer:` taken out.
3. A line under Unreleased in `CHANGELOG.md`, and the guide in `docs/` when a person uses it directly.
4. capability-lint on the fork's `agents/`.
5. `gh pr create --repo whiteport-collective/HeimAI`, the body saying what it does, who uses it, the real work it did, and for a worker its ladder and costs.
6. `offer:` in the own copy set to the pull request's address; commit it.

## On HeimAI's side

Idun reviews it with [manage-capabilities](../SKILL.md)' audit, with the [deep-reviewer](../../../workers/deep-reviewer/worker.md) when it holds a key or an access. On the yes of HeimAI's owner it is merged and brought back into HeimAI-Dev, where Heim is developed, before the next release (CONTRIBUTING.md, How this repo works). The next heim-sync brings it to every Heim that wakes an agent or capability naming it; in the Heim that offered it, the own copy leaves its own source in the same commit as that sync, so there is one by that name.
