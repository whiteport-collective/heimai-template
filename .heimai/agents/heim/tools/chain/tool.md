---
tool: chain
used_by: [hugin, munin, viska, saga]
skills: [social-publish, queue-sweep]
tools: []
needs: Python 3.10+, git, the GitHub CLI (gh) signed in with access to the action's repo
version: 0.1.1
lang: en
---

# chain

Runs an action's chain as GitHub issues, one per step, taken in order (issue [#127](https://github.com/whiteport-collective/HeimAI-Dev/issues/127); Mårten, 2026-12-20, translated: "The studio is to set up everything before we start … then it is only a matter of carrying out one at a time"; "The issue is not to have content of its own but only point to its control file"). The plan is made in SoMe Studio. Starting it approves it, and the ravens then take one step at a time.

```bash
python agents/heim/tools/chain/chain.py show    <action.md>
python agents/heim/tools/chain/chain.py start   <action.md> --by <person> [--repo <owner/repo>] [--yes]
python agents/heim/tools/chain/chain.py next    <action.md> [--ravens] [--json]
python agents/heim/tools/chain/chain.py done    <action.md> <n> --note "<what it gave>" [--repo <owner/repo>] [--yes]
python agents/heim/tools/chain/chain.py blocked <action.md> <n> --why "<why>" [--repo <owner/repo>] [--yes]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/chain/chain.py`. Without `--yes`, `start`, `done` and `blocked` print their plan and write nothing. The tool writes the action's file; the agent commits and pushes it in the same piece.

## The chain

The action's `## Kedjan` or `## Chain`, its first table, read as the glass reads it (open-glass `shared/action.ts`): the columns `#`, `Konto`/`Account`, `Vad`/`What`, `Vem`/`Who`, `Efter`/`After`, `Tid`/`Time` and `Status`. A step is done when its Status starts with `klar`, `done`, `published`, `publicerad` or `finished`. It is ready when every step its After names is done. It is the ravens' when its Who names Hugin or Munin.

## What each command does

- **`show`:** every step, ✓ done, → ready, · waiting, with its issue.
- **`start`** is the approval of every open step as written now. It makes a parent issue for the action and one sub-issue per open step in the action's own repo (label `ravens`). The title is `<n>. <account>: <what>`, and the body is only the link to the chain and the step's number. It writes `#<issue>` into each step's Status (`öppen · #12`), and into the front matter `started:` (when, by whom), `started_steps:` (a fingerprint of each open step's account, what, who, after and time) and `chain_issue:`. A second start makes issues only for steps that have none.
- **`next`:** the ready steps, with `--ravens` only the ravens'. A step whose words changed since the start is marked changed and is not approved.
- **`done`:** writes `klar <date time>: <note>` in the step's Status and closes its issue with the note. It is refused for a step changed since the start.
- **`blocked`:** comments on the step's issue, labels it `blocked` and leaves it open. The Status is unchanged. The why is written in the action's own language, the one its steps are written in (Swedish in a Swedish Heim), since the glass shows it to the person beside the step (Mårten, 2026-12-20, translated: "fix the stop explanation in Swedish"); so is `done`'s note.

## What it refuses

- `next` and `done` on a chain that has not been started: nothing in it is approved.
- `done` on a step whose words changed after the start: it needs a new start.
- An action without a chain table.

## Checked

`python -m unittest test_chain` (11): the steps and their state read as the glass reads them, only the chain's table, a dry run making nothing, a start making the parent and one issue per open step with only a link in the body and the issue in Status, a second start making nothing new, `next` refused before a start, only the ravens' ready steps, a changed step flagged and its `done` refused, `done` writing the status, closing the issue and freeing the next step, and a dry-run `done` writing nothing. On 2026-12-20, `show` read Hillcrest's chain in Coastwind: 12 steps done, and 7, 11 and 14 ready.
