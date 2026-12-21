# Front matter, layer by layer

Every object says which agents use it and what it uses, so the catalog can draw an agent with its layers under it and the glass can show it. This is the one place the keys are written. Values are YAML: quote a value that holds `: ` (a colon and a space), or the glass cannot read it.

References between objects are written `heim/<name>` (another layer is told by the key) or `<source>/<name>` for another source; within the same source a bare name is enough in a persona's `skills:` and `guardrails:`.

## Persona: `agents/<name>/persona.md`

```yaml
name: saga
source: heim
description: <who, in one or two sentences>
version: 0.1.0
copied_from: <repo>, <path> (<date>), <how it was changed>    # only for something taken from elsewhere
skills: [brief, impact-map, project-setup]
workers: [develop-now]           # workers the agent calls directly; optional
guardrails: [one-question-at-a-time, confirm-before-writing]
apps: []
```

Subagents and references lie beside the persona, in `agents/<name>/`. A subagent has `name`, `source`, `used_by`, `skills`, `version`.

## Versions

Every persona, worker, skill, tool, app and guardrail carries `version:` (Mårten, 2026-12-15, translated: "Do we have versions on all agentic assets, so we can keep track of which are out of date?"). It starts at `0.1.0` and is bumped in the same change as the object: patch for a fix, minor for something new, major for a change that breaks a Heim already using it (as a feature's `feature.yaml`). A template or a dependency carries none: its file's hash in the Heim's `.source` tells a changed one.

- `capability-lint` reports an object without it (`version-missing`: an error in Heim's own source, a warning in a Heim's own).
- `rule-check` reports an object a change touched whose `version:` the change did not bump (`version-unbumped`).
- `heim-sync status` lists each object in a Heim's copy whose version differs from the source's (Behind the source).

## Worker: `workers/<name>/worker.md`

A worker is a specialized domain agent with no why of its own, which any agent may call: a persona or a skill names it in `workers:`.

```yaml
worker: develop-now             # the folder's name
model: opus                     # the cheapest model that passed its test (the model ladder)
max_turns: 40                   # a ceiling on its steps; a worker on an expensive model has one; optional otherwise
tools: [read, edit, write, shell, git, proof-film]   # Heim tools, and the host's own read, edit, write, shell, git
skills: [handover]              # the skills it uses; optional
test: <what passing means>      # the answer key is test.md
used_by: [idun]                 # agents
needs: <what it runs on>
version: 0.1.0                  # Versions, above
```

Beside `worker.md`: `prompt.md` (its fixed prompt), `order.md` (its order form: the fields it can handle, each with `what`, `required` and its limits with their source and date; the shape is in [worker-scaffold](../../../tools/worker-scaffold/tool.md)), `test.md` (what counts as failing) and `references/examples.md` (examples, never taken from a capability test). Made by `worker.py new` from `templates/worker/` (the [create-worker](../../create-worker/SKILL.md) skill). `capability-lint` checks the keys, the three files and that `order.md` parses.

## Skill: `skills/<name>/SKILL.md`

```yaml
name: brief                      # the folder's name
source: heim
owner: saga                      # the agent that keeps it; "all" when nobody owns it alone
description: <what it does>. Use when <the situations, and the words people say>.
used_by: [saga]                  # every agent that uses it
version: 0.1.0
copied_from: <repo>, <path> (<date>), <how it was changed>
tools: [heim/brief, heim/project-log]
workers: []                     # workers the skill calls; optional
templates: [heim/brief]
guardrails: [heim/one-question-at-a-time]
replaces: [product-brief]        # older names it answers to
```

`references/` beside `SKILL.md`, one level deep. A reference with dated facts has `checked:` and `review_by:` (YYYY-MM-DD) in its own front matter; `capability-lint` warns when `review_by:` has passed.

## Tool: `tools/<name>/tool.md`

```yaml
tool: brief
used_by: [saga]                  # agents
skills: [brief]                  # the skills that use it; each of them lists the tool in tools:
needs: Python 3.10+
version: 0.1.0
status: specified                # only while the tool is a specification, not yet built
```

The script lies beside `tool.md`. A tool finds a Heim's folders through `heim-floor`, never by a fixed path.

## A Heim's own capability: `offer:`

A skill, tool or worker in a Heim's own source (`agents/local/` or `own_source:`) carries the person's answer to whether it is offered to every Heim, so it is asked once ([contribute.md](contribute.md)):

```yaml
offer: own                       # own (stays here; a comment says why), later, or the pull request's address
```

rule-check reports a new one without it (`offer-unasked`). The key is taken out when the capability goes to HeimAI.

## Template: `templates/<name>` or `templates/<name>/`

No front matter of its own: a template is content that is copied, and its own front matter, if any, belongs to the copy. Who uses it is read from the skills that list it in `templates:`.

## App: `apps/<name>/app.md`

`name`, `source`, `used_by`, `version`, and how it is started (`start:`, `url:`). An app is something the person opens and works in; a program a tool calls is a dependency.

**Customizable** (story 5.11): an app a Heim may make its own lists its points, `customizable: [settings, theme, texts, plugins]` (any of the four), and, only when it reads a copy of its own files from the customization, `forkable: [static/]`. The app reads `agents/heim/customizations/apps/<name>/` at start and runs unchanged without it; heim-sync stops on a file there that is none of the declared points. The points' files are `settings.yaml`, `theme.css` with `assets/`, `texts/<lang>.json` and `plugins/<plugin>/`. The app's `app.md` has a section *Customizing it* with the keys, the slots and *Changes to the contract*: a key or slot is removed only with a line there. [viska-studio](../../../apps/viska-studio/app.md#customizing-it) is the example.

## Automation: `automations/<name>/`

`name`, `source`, `used_by`, `skills`, `tools`, and when it runs (`schedule:`). It never does what needs a person's yes.

## Dependencies: `dependencies/<agent-or-capability>.md`

```yaml
name: saga
source: heim
for: [saga, brief, impact-map]
```

The body is a table: what is needed, for what, and how to check it; then the permissions the host should allow.

## Guardrail: `guardrails/<name>.md`

```yaml
name: confirm-before-writing
source: heim
applies_to: <who and when>
used_by: [saga, freya, mimir, idun]
decided: <who, date, where>
```

The body states the rule and its reason, calmly, once, and ends with `## Evals`: a table with at least one case (a prompt or a fixture) and what is expected, concrete enough for a grader to check.
