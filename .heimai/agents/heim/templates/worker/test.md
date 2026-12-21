---
lang: en
---
# {{title}}: what counts as failing

A run of [{{title}}](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **Beyond the order** | It did something the order did not ask for |
| **The order not followed** | A field's value was ignored or changed |
| **[needed: a failure that belongs to this action]** | [needed: how a checker sees it] |
| **No report** | `## Done` and `## Left` in the order's handover are empty |

A run passes when none holds. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example in [references/examples.md](references/examples.md) passes is the worker's `model:`.
