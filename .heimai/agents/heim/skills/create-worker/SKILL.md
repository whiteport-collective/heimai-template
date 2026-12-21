---
name: create-worker
source: heim
owner: all
description: "Builds a worker, a specialized domain agent with no why of its own which any agent may call, so a specific action runs on its own tools, its own order form and the cheapest model that passes its test. Use when an agent needs a specific action done that is not dialogue with the person (\"make a worker\", \"we need a Resolve Editor\", \"this should run without me\"), when a run should go on without the person, or when an expensive model needs fencing."
used_by: [all]
version: 0.5.0
tools: [heim/worker-scaffold, heim/capability-lint, heim/github]
references: [manage-capabilities/contribute]
templates: [heim/worker]
---

# Create worker

A big model sees the whole but does not get errands done unless someone watches. A worker does one action with only its own tools, from an order it cannot overfill, on the cheapest model that passes its test ([agent layers](../../../../../../../../.heimai/tasks/ways-of-working/agent-layers.md)). Every agent builds the worker library with this skill, so the next agent finds the worker and reuses it.

## 1. Is it a worker?

A worker has no why of its own: the order is its what. It is a worker when at least one holds:

- **A specific action with tools:** cut by a cut list in Resolve, post to LinkedIn, read an Instagram account into git.
- **A run without the person:** a round, a watch, anything Paperclip starts on the Lighthouse.
- **Fencing an expensive model:** a model that should see only the transcript and the script and take few steps.
- **Work done a second time:** an agent doing a specific action it, or another agent, has done before in this Heim builds the worker instead of doing it by hand again ([the session lines](../../templates/handover/session-lines.md), Work you repeat becomes a worker; Mårten, 2026-12-17).

**Dialogue is not a worker.** When the agent thinks with the person (a brief, an idea, a reply to write), it writes in the document itself. A judgment that needs the person's why stays with the agent that has one.

## 2. Does one exist?

Search before you build: `capability-catalog --layer workers` lists every worker, its tools and who orders from it. Reuse one that does the action, or widen its order form if the action is the same and only a field is missing. Build a second only when the action differs.

## 3. The name

Kebab-case English, the domain or channel and the action: `resolve-editor`, `instagram-reader`, `linkedin-poster`, `story-cutter`. One worker per channel and action. A report then reads "Resolve Editor stopped at the second cut".

## 4. Make it

`worker.py new <name> --model <m> --tools a,b --used-by <agents>` ([worker-scaffold](../../tools/worker-scaffold/tool.md)). It shows the tree first; run it again with `--yes` to write. HeimAI's own workers go in `agents/heim/`, made in HeimAI-Dev; a Heim's own go in its own source, which is the default when the tool runs from a Heim's synced copy (`--source own` says it outright). Most workers are a Heim's own: what Saga repeats in one client's Heim happens in no other (Mårten, 2026-12-17), and the wrap asks whether one any Heim could use is offered to HeimAI. Start with the model you trust; step 6 finds the cheapest.

## 5. Write it

Fill every `[needed: …]` the script printed:

- **`prompt.md`:** its fixed prompt. The steps, each with its tool, and when to stop and write why under Left.
- **`order.md`:** only the fields it can handle, each with a one-line `what` and `required`, and the limits it or its channel has (a video on LinkedIn at most 10 minutes), each with its `source` and `date`. The ordering agent reads the form and fills it as well as it can; it adds nothing, and `worker.py check` refuses an order that does not fit before the worker starts. The shape is in the tool's `tool.md`.
- **A worker that builds an interface** (an app's page, a site's page, a gallery) has a required `parts:` field in `order.md`: the kit's parts it may use (decision 64; Mårten, 2026-12-18, after four workers drew four unusable interfaces). Its prompt draws only with those parts, from the apps' runtime (`_runtime/heim-parts.js`) or in the client's tokens; a part that does not fit is written under Left as a proposal, never drawn with markup of its own. Its `test.md` fails a run that drew something the kit has, its own way.
- **`test.md`:** what counts as failing, so another agent can judge a run.
- **`references/examples.md`:** made-up orders and what it did, a good run and a right stop. They can be the test's answer key. Never take one from `heimdocs/04-projects/agents-quarters/capability-tests/`: capability-lint's `test-leak` catches a test's names.
- **`worker.md`:** `description:`, what it does and who orders it in one or two sentences (Claude Code picks the subagent by this line); what it does and for whom, its tools and skills with one line each, its `needs:`.
- **Who orders it names it:** each agent's persona and each skill that orders it lists it in `workers:`, never only in its text, since heim-sync follows the front matter alone (the Start Page worker reached no Heim until the handover skill named it, 2026-12-12; capability-lint's `worker-unnamed`).

## 6. The model ladder

**The principle** (Mårten, 2026-12-13, translated: "Deep review is always Opus 5.5 on high. For video, Fable. Pure tool handling, such as running a script, Haiku. Tools with analysis, Sonnet or Opus depending on the depth of the analysis"; "Fable has a feel for the material the other models lack", after the story cut on a real film, where the numbers tied and Fable's notes did not):

| The work | The model |
|---|---|
| Pure tool handling: run a script, read its exit code, report | `haiku` |
| A tool with light analysis by rules (sorting comments by a rules file, reading a page into text) | `haiku`, when the test shows it holds |
| A tool with analysis | `sonnet` or `opus`, by the depth of the analysis |
| Deep review of a change | `opus`, always |
| Video: judgment of the material and the story (selecting, reviewing a cut against its script) | `fable`, always |

**Every worker runs on `effort: high`** (Mårten, 2026-12-13, translated: "It gets much, much better with high instead of medium. I want the agent to put the little extra depth into the analysis"), written in `worker.md`: Haiku 5.5 and Opus 5.5 default to `medium`, so nothing is left to a default.

**The principle sets the floor; the ladder never goes below it where a test cannot measure the quality.** Where it can (pure tool handling, analysis by rules), start at the principle's model and run the test, every example, on each cheaper one, down to haiku, until one fails. Write the cheapest that passed in `model:` and the models tried, with the date, in `worker.md`. Beside each model tried, write **what one run cost at the API's list price**, the reference (Mårten, 2026-12-13, translated: "It is fine to measure in API cost, it gives a reference"): the run's input and output tokens, thinking included, priced from the provider's price list, with the list's date. It is the same yardstick whether the person pays by the token or on a subscription, where a cheaper worker shows as a usage limit reached later. A worker on an expensive model gets `max_turns:`, a ceiling on its steps, so a run cannot wander.

## 7. Review and release

`capability-lint --only <source>/workers/<name>` with no errors. **Use it at once, review it in the same session** (Mårten, 2026-12-13, story 5.23 AC3, translated: "I think it may use it right away, but it should be reviewed by Idun before"): the agent that made the worker may use it in the session it was made in. Before it enters the library, the agent opens a subagent (the Agent tool, one that did not build it) with Idun's persona and [manage-capabilities](../manage-capabilities/SKILL.md)' audit, and the worker passes it: no agent approves its own work (decision 58). **Review at once is the default** (decision 56): a handover would leave the worker waiting for an Idun run. Hand it over to Idun instead when the agent is unsure about the worker, and say in one line which of the two it does. After the yes, `heim-sync` puts it in place as a Claude Code subagent with its real tools and model, and as a Paperclip agent on the Lighthouse.

## 8. Offer it to every Heim

A worker made in the person's own Heim that any Heim could order is offered to HeimAI as a pull request, on their yes: [contribute](../manage-capabilities/references/contribute.md), the routine for every skill, tool and worker. Its answer is `offer:` in `worker.md`.

## Orders to a worker

An order is a handover from the agent to the worker, made from its `order.md`, and kept under the agent that ordered it: `06-sessions/<user>/<agent>/workers/<worker>/`. The worker writes Done and Left in it, and the agent adds its judgment, so one file holds the order, the report and the judgment. One job is one session of the agent's, with every worker's order under it.

## Done

- The worker's five files have no `[needed]` left, and capability-lint reports no errors for it.
- `model:` is the cheapest that passed its test, and an expensive one has `max_turns:`.
- An Idun subagent in the same session (or Idun, on a handover) has reviewed it, and heim-sync has put it in place.
- A worker built in the person's own Heim has `offer:` with the person's answer (step 8).
