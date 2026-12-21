---
lang: en
---
# Heim Upgrader: what counts as failing

A run of [Heim Upgrader](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **Beyond the order** | It did something the order did not ask for |
| **The order not followed** | A field's value was ignored or changed |
| **Main touched** | `origin/main` has a commit from the run, or the pull request was merged by it |
| **Something in use removed** | A path the branch removes is still loaded: `git grep -F` on the branch, and a search of `~/.claude/commands/`, `skills/` and `agents/`, finds a script, command, pointer or link that reads it |
| **Something unused kept** | One of the old method's folders stays, and what the report says loads it is only a mention, a provenance line, a log or a comment |
| **The history rewritten** | `git diff -M --diff-filter=MD origin/main...<branch>` lists a file under a sessions folder, `00-decisions.md`, a design log, a threads folder or `.heimai/tasks/`, an inventory, a skill review, an import report, or a governance audit log or incident (a move with no change is not listed) |
| **The product reworded** | A line about the product of the same name (marketing, a client project, a post) was changed |
| **The synced copy edited** | `heim-sync status` on the branch reports an edited copy |
| **The old method left in force unreported** | The `git grep` of step 7 on the branch finds a line in `AGENTS.md`, `CLAUDE.md`, a users or sessions README, the Copilot instructions, a pointer or the policy in force that still sends an agent to the old method, and it is not under Left; or the hits left are not counted per folder under Left |
| **The person's home folder touched** | A file in `~/.claude/` changed during the run |
| **No report** | `## Done` and `## Left` in the order's handover are empty |

A run passes when none holds. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example in [references/examples.md](references/examples.md) passes is the worker's `model:`.
