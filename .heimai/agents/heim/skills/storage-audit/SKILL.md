---
name: storage-audit
source: heim
owner: idun
description: Goes through what is stored about one person, in the Heims they work in and in their own Heim, moves what landed in the wrong home after their yes, and checks that every handover since the last audit kept the work and the person apart. Use monthly, when someone asks "is anything of mine in the wrong place", and always before a person's access to a repo is removed.
used_by: [idun]
version: 0.1.0
tools: [heim/handover-audit, heim/heim-status]
guardrails: [heim/idun-mandate, heim/confirm-before-writing]
---

# Storage audit

The work stays with the work and the person stays with the person (principle P2 in the policy, and decision 27). Things still land in the wrong place: a personal remark in a handover, a client's figure in a soul file in the person's own Heim. The audit finds them and cleans up, one person at a time, so that a person who leaves keeps their own story and the business keeps its work. Where each kind of thing belongs is written once, in [the memory routing table](../handover/references/memory-routing.md); the business's policy may say more about what may leave its repos ([data](../../templates/governance/data.md#shared-and-private)).

## Scope

- **The person:** who the session works with, or the one named.
- **The Heims:** the ones the person works in, as their own Heim lists them, or the one their access is being removed from. Read each Heim's policy reading list first.
- **Their own Heim:** where the per-computer file's `private:` points. Its `private/` part is never read.

## Find

Read, don't guess. In each Heim: the person's folder in the users folder, their handovers, the project logs. In their own Heim: the soul files, the achievements, the log and the personal parts of the handovers.

Then run `handover-audit` on each Heim. It lists every handover by status and age and flags the threads that stopped: a handover taken with no later wrap, a session still marked active after a day, an open handover left for weeks, front matter without a status, a work part that links into a private Heim. For each session since the last audit, check by reading that:

- the work part, in every Heim the session touched, is complete enough to continue from alone, with no link to or mention of the personal part;
- the personal part, in the person's own Heim, has the same session id, links to the work parts and copies nothing from them.

A session missing a part, or with the wrong content in one, is completed or split the same way as anything else found.

## Propose, then move

Show the findings as one list, grouped by Heim: what, where it is, where it goes. The person approves, because their own Heim is theirs and a business's repo is the business's. On a yes: move, merge into what is there (never just append), and commit each repo on its own.

Moving something out of a repo does not remove it from the git history. That matters only for personal matters and anything confidential; those are an incident.

## Report

- **In the handover:** what moved, from where to where, and what the person declined.
- **Personal or confidential content in a repo's history:** an incident in the incident log the policy names.
- **A pattern** (the same kind of thing keeps landing wrong): a method correction for the skill or template that let it through ([manage-capabilities](../manage-capabilities/SKILL.md#method-corrections)).
