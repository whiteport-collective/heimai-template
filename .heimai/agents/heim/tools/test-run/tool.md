---
tool: test-run
used_by: [mimir]
skills: [build]
needs: Python 3.10+; the project's own test runner (Node.js, pytest and so on)
version: 0.1.1
---

# test-run

Runs a project's own tests and says, per suite, whether they passed. It replaces the earlier tester subagent, which described the same steps in prose: finding the command and reading the result are the same every time, so a script does them and Mimir keeps the judgment of what a failure means. A page reaches the point *tested* only on a PASS ([build](../../skills/build/SKILL.md)).

## Commands

```bash
python agents/heim/tools/test-run/test_run.py [--project <slug>] [--code <folder>] [--command "<cmd>"] [--json]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/test-run/test_run.py`. The project is found through [heim-floor](../heim-floor/tool.md); `--code` is where the code lies when it is not the project folder (`app/`, its own repo). `--timeout` is per suite (default 900 seconds).

## How it finds the tests

The first of these that gives a command decides:

1. `--command`, repeatable, one suite each.
2. **The platform requirements:** `test:` lines in the platform requirements in the project's `brief/solution.md` (`01-brief/10-solution.md` in a Heim not yet moved, `20-platform-requirements.md` before decision 52), else the Heim's (its floor plan's `brief:` folder). A name in brackets names the suite: `- test (unit): \`npm test\``. This is where a project says how it is tested when the files cannot tell.
3. **package.json:** `test` (not npm's placeholder) and every `test:*` script, one suite each; with no test script, a Playwright, Vitest or Jest config.
4. **Python:** `pyproject.toml` or a `tests/` folder: pytest when installed, else `unittest discover`.

On Windows the folder is given a capital drive letter, since Vitest loads two copies of itself from a path that starts with `c:` and every suite fails.

## What it returns

A table with each suite's command, where it was found, PASS or FAIL, the counts when the runner prints them (Vitest, Jest, pytest, Playwright, node:test, unittest) and the time; then, for each failing suite, the lines that say what failed (up to 20), or its last lines. It does not fix anything, and it does not say whether a failure was there before the change: run it on the previous commit when that matters.

Exit codes: 0 every suite passed, 1 a suite failed, 2 bad input (no such project or folder), 3 no tests found (SKIP, with the reason). A SKIP is not a pass: the build skill says what to do then.
