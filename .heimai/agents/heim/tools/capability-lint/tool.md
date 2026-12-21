---
tool: capability-lint
used_by: [idun]
skills: [manage-capabilities, create-worker]
tools: [capability-catalog, worker-scaffold]
needs: Python 3.10+, PyYAML (recommended), capability-catalog beside it, worker-scaffold beside it for the order form
version: 0.5.1
---

# capability-lint

Checks every agent and capability in an agents folder against Heim's conventions, the mechanical half of an audit. It replaces an earlier audit checklist, which required an XML workflow in every skill and allowed 500 lines: nothing here asks for a step format, and size is guidance, not a gate. It uses `capability-catalog`'s scan, so it sees the same objects and links. Reads only; it fixes nothing. The judgment half is the [capability review](../../agents/idun/subagents/capability-review.md).

## Commands

```bash
python agents/heim/tools/capability-lint/lint.py                                  # the Heim's agents folder
python agents/heim/tools/capability-lint/lint.py agents/ --only heim/skills/governance
python agents/heim/tools/capability-lint/lint.py agents/ --errors
python agents/heim/tools/capability-lint/lint.py agents/ --json
```

In HeimAI-Dev, until the release: `python heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/capability-lint/lint.py heimdocs/04-projects/agents-quarters/delivery/agents`.

## Rules

| Rule | Level | Checks |
|---|---|---|
| `front-matter` | error | a persona, worker, skill, tool, app, dependency or guardrail has front matter |
| `required-keys` | error (warning for tools) | skill: `name`, `description`, `used_by` (or `owner`), `version`; persona: `name`, `description`, `skills`, `guardrails` (an empty list `[]` counts as present: an agent with no skills yet); guardrail: `name`, `applies_to`; dependency: `name`, `for`; app: `name`; tool: `tool`, `used_by`, `skills`; worker: `worker`, `model`, `tools`, `test`, `used_by` |
| `version-missing` | error in source `heim`, warning elsewhere | a persona, worker, skill, tool, app or guardrail has `version:` ([front-matter.md](../../skills/manage-capabilities/references/front-matter.md#versions), Versions) |
| `worker-files` | error | a worker has `prompt.md` (its fixed prompt), `order.md` (its order form) and `test.md` (what counts as failing) beside `worker.md`, and `order.md` parses in the shape [worker-scaffold](../worker-scaffold/tool.md) documents: a `fields:` map, each field with a one-line `what`, `required` true or false, only the known limits, and `source` and `date` for a field with a limit |
| `guardrail-evals` | error | every guardrail ends with an `## Evals` table with at least one case |
| `old-agents-path` | error | no file points into the old agents folder, the agents layout before the Heim |
| `secret` | error | nothing that looks like a GitHub token, an API key, a Slack token, an AWS key or a private key |
| `missing-reference` | error | from the catalog: a reference to an object that does not exist |
| `trigger-phrases` | warning | a skill's description says when to use it ("Use when …") or quotes the words people say |
| `size` | warning | a skill above about 150 lines, a persona above about 80, a reference above 250 |
| `name-matches-folder` | warning | `name:` (or `tool:`, `worker:`) is the folder's name |
| `bmad-markers` | warning | no BMad workflow tags or `{output_folder}` placeholders in prose (code spans and blocks are skipped) |
| `calm-rules` | warning | three or more shouted words (`MUST`, `NEVER`, `ALWAYS` …) in a file: write the rule and its reason instead |
| `dead-link` | warning | a relative link in a markdown file leads to a file that exists |
| `review-by-passed` | warning | a `review_by:` date in any front matter of the object has passed |
| `personal-detail` | warning | a general capability (source `heim`) names the person or a personal path: any value of 6+ characters from `~/.heimai/me.md` (name, handle, mail, chat id, folders), or a home or dev folder with a real name. A dated origin quote `(Name, 2026-12-08, …)` and a `decided:` or `source:` line are skipped. The rule for where it goes instead: the [soul review](../../skills/handover/references/soul-review.md#general-or-his-own-where-a-rule-about-one-person-goes) |
| `test-leak` | error | no name from a capability test (`names:` in the front matter of each test in `capability-tests/` near the agents folder) stands in any file of the agents folder, folded so Sommarkaféet and sommarkafeet match: an example that carries the test's names shows the test its answer |
| `merged-leftover` | error | a branch or task worktree merged into main for over a day (from [branch-sweep](../branch-sweep/tool.md)) |
| `asymmetric`, `front-matter-not-yaml`, `used-by-names-a-skill` | warning | from the catalog |

A link from the delivery folder in HeimAI-Dev into `heimdocs/` (a decision, the PRD) resolves there and is dead in a Heim; such links are reported so they can be checked before the release.

## Output

Per object, each finding with its level, rule, message and `path:line`, then `N objects checked: E errors, W warnings.` `--json` gives `{"schema": "heim-capability-lint/1", "folder", "errors", "warnings", "results": [{"object", "level", "rule", "message", "line", "path"}]}`.

Exit codes: 0 no errors, 1 errors found, 2 no folder or no Heim.
