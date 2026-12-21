---
tool: handover
used_by: [every agent]
skills: [handover, demo-anything]
tools: [heim/heim-floor, heim/session-start, heim/project-log]
templates: [heim/handover]
needs: Python 3.10+, git
version: 0.5.3
---

# handover

The mechanics of a handover, so the filename, the keys, the logs and the resume command come out the same every time, whichever agent and model writes them. What goes in a handover is the [handover skill](../../skills/handover/SKILL.md)'s judgment; this tool only does the steps that never vary. This is story 1.2 in the [PRD](../../../../../prd/prd.md).

## Commands

```bash
python agents/heim/tools/handover/handover.py new --active --agent saga [--session YYYY-MM-DD_HH-MM] [--projects a,b] [--model <id>] [--tool claude]
python agents/heim/tools/handover/handover.py new --from saga [--to freya] --type development|dialogue [--for <user>|all-users] --summary "<3 to 6 words>" [--continues <file>] [--handoff]
python agents/heim/tools/handover/handover.py new --handoff --from saga --to idun --now --summary "<the change>" [--reply-host <tool>:<id>] [--reply-peer "<name> [ref]"] [--reply-session <id>] [--reply-file <repo>:<path>]
python agents/heim/tools/handover/handover.py take <handover> --session YYYY-MM-DD_HH-MM [--trailer "Co-Authored-By: …"]
python agents/heim/tools/handover/handover.py take <handover> --done
python agents/heim/tools/handover/handover.py log <work part> --text "<one to three points in one line>"
python agents/heim/tools/handover/handover.py receipt <work part>
python agents/heim/tools/handover/handover.py vibe --agent saga [--project <folder>] [--why wrap|handoff]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/handover/handover.py`. Every command takes `--user` (default `user:` in `~/.heimai/me.md`) and `--heim`.

- **`new --active`** writes the session file `<session-id>-<agent>-active.md` in `<sessions>/<user>/<agent>/`, with `status: active` and empty `## In progress`, `## Done`, `## Left` and `## Next`. The session id is `YYYY-MM-DD_HH-MM-<user>`, the session's start in local time; without `--session` it is now. **Two computers in one minute:** without `--session`, it fetches the branch's upstream first, and when that already holds the same file (the same agent started the same minute on another computer) it takes the next minute and says `taken`, so the two pushes never meet; `start:` keeps the real start (found 2026-12-15, when the Surface's and lighthouse-mac's Idun both started at 20:25).
- **`new --from`** writes the handover in two parts with the same filename, `<session-id>-<from>-<summary>.md`:
  - **The work part** in the recipient's folder, `<sessions>/<for>/<to>/`. When this agent's session file is there, it becomes the work part: the tool refuses while `## In progress` still holds anything (sorting it is the skill's step), then removes the heading, sets `status: open`, `end`, `from`, `to` and an empty `taken_by`, and moves the file with `git mv`. The session id is then the session file's. Without one, the work part is written from `templates/handover/work.md`.
  - **The personal part** in the private cabinet, `sessions/<repo>/<to>/` at the root of the repo or folder that holds it ([decision 27](../../../../../../../00-decisions.md)), from `templates/handover/personal.md`, linking the work part. A session that touched several repos has one personal part: a second `new` with the same session id adds its link and repo to the first one. `--no-personal` writes none; so does `--handoff`, which hands one task over while the session goes on, and leaves the session file alone.
  - It never overwrites a file. The summary is lowercased, å and ä become a and ö becomes o, and it notes when the summary is not 3 to 6 words or the checkout is not on the default branch.
- **The window follows across a wrap:** `new --active --continues <handover>` copies that handover's `glass:` into the new session file, so the person's glass window follows the next session without anything to do (Mårten, 2026-12-09, translated: "If I do a wrap, the new agent should link itself to the same glass by itself, I should not have to do anything"); it prints the window.
- **`--type development` or `--type dialogue`** is required for every handover (`new --from`), written as `type:` after `to:` (the Swedish `utveckling` and `dialog` are read too); `--now` means development. Development is built without the person and rung in Paperclip; dialogue waits for a session with them (Mårten, 2026-12-07; the session lines, During).
- **`new --handoff --to idun --now`** marks a small change to be built at once ([decision 57](../../../../../../../00-decisions.md), the [now flag](../../skills/handover/references/now-flag.md)): the handover gets `now: yes` and the asking session's address, `reply_session` and `reply_file` (`<repo>:<path>`), by default this agent's running session file (`status: active`) and its repo's name, and, when given, `reply_host` (`claude:<uuid>`, `codex:<id>`, `openclaw:<id>` or `copilot:<id>`, the host's own session id) and `reply_peer` (the session's name in Claude Code's `ListAgents`). It refuses `--now` without `--handoff --to idun`, and without a session file when `--reply-file` is not given.
- **`take`** sets `status: taken` and `taken_by: <session id>` in the handover and in its personal part, and commits each in its own checkout, the one file alone (`take: <stamp> handover, by <session id>`). It refuses a handover that is not open, or that another session has taken (another window may still run it); `--force` takes it over on the person's yes. `--done` sets `status: done` when the work it handed over is delivered (`close: <stamp> handover, done`). A handover written with the Swedish keys keeps them (`status: tagen`, `tagen_av:`).
- **`log`** adds the line, with a link to the handover, at the top of each project's design log through [project-log](../project-log/tool.md) (the projects in the handover's `projects:`, or `--project`), and the line `- <session id> <repos> (<from> → <to>): <text> · <personal part>` at the top of `log.md` in the private cabinet.
- **`vibe`** makes `vibe.md` in the Heim's progress folder (the floor plan's `progress:`, else `05-progress/` under heimdocs), or in `<project>/05-progress/` with `--project`, from [the template](../../templates/handover/vibe.md) when it is missing: `lang: en`, the title, the Updated line, and a line in `made.log`. When it exists, it sets the Updated line and leaves the rest for the agent to rewrite. The vibe is the agents' working document, in English like a thread's facts (test 1's third run, gap 13).
- **`receipt`** prints the session, both parts and, for each, what is not yet where others can see it: not committed, not pushed (or no upstream), and a branch not merged into the default branch, where the work is only on that branch (FR5). It flags a handover with no Done or Next, a `## In progress` left, or `status: active`. The last line is the resume command, with the folder name of the checkout the work part is in:

  ```
  /saga HeimAI-Dev 2026-11-20_00-25 viska whole and agents merged
  ```

## Where it writes

- **The sessions folder** is the floor plan's `sessions:` ([heim-floor](../heim-floor/tool.md)), else `sessions/` at the checkout root. A repo whose `sessions/README.md` says `sessions: private` needs `--sessions <folder>`, the place in the private cabinet the skill names.
- **The private cabinet** is `private:` in `~/.heimai/me.md`; the personal parts lie in `sessions/` at the root of the repo or folder holding it, found the same way as [session-start](../session-start/tool.md) finds them.
- The tool itself pushes nothing; the agent pushes each change as the [session lines](../../templates/handover/session-lines.md) say, and a repo's `AGENTS.md` may add its own limit.

## Exit codes

0 done, 1 refused (a missing or wrong argument, a file that exists, `## In progress` left, a handover not open or taken by another session), 2 on an error (a Heim or file that cannot be read).

## The session from start to wrap

Every session makes its session file at the start (the session lines, Start step 5), not when there is first something to keep (Mårten, 2026-11-27 and 2026-11-28), so the agents' board in the glass shows each running session under Agents (open-glass story 6.2):

- `new --active --agent <you> --tool <tool> [--continues <handover>]` writes `<session>-<agent>-active.md` with `status: active`, the tool the board groups by, `computer:` (this computer's name, so a glass window's menu tells two sessions of one agent apart, open-glass 4.10), and the handover the session took.
- `new --from <you> …` at the wrap turns that file into the handover, and sets the handover named in `continues:` done when it is still taken, its personal part too, so no taken handover is left on the board after its session ended. The change is left for the wrap's commit. A `--handoff` closes nothing, since the session goes on.
