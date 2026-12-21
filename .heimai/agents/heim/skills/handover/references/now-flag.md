# The now flag: a small change built at once

Mårten, 2026-12-07, translated: "We often run into the problem that I want to change something while I am doing a piece of work. Do you think we can make a special flag where the Idun session starts a new Mimir that develops at once and sends the answer straight back? Then we win that I can test-run at once and avoid doing it in a new session." And: "I think the agent I work with should have all the knowledge to make that judgment." The rule is [decision 57](../../../../../../../../00-decisions.md); the route through Paperclip is `.heimai/paperclip/idun-now.md` in HeimAI-Dev.

## The judgment: is it small enough?

The agent the person works with decides, and tells them in one line what it sent ("Sent to Idun now: the Save button turns blue").

- **Now:** a change that can be described in a few sentences, with what done means plain from them: a label, a colour, a spacing, a missing translation, one behaviour on one page, a bug with a known cause, a line in a tool. It touches one feature and needs no decision the person has not already made.
- **Not now:** anything that needs a new story, a design or a choice between ways; anything across several features; a deploy, a payment, an account or a key. That is ordinary feedback: a handover to Idun without the flag, through the build order and the demo. The flag is never a way past documentation: Idun writes the point before it is built, now as always.
- **Do it yourself instead** when it is in your own work and your own repo and you can do it as fast: the flag is for what is Mimir's (the glass, the tools, the site) while you do something else.

- **One at a time, for the work at hand** (Mårten, 2026-12-07): the flag supports what the person is doing right now. While a now-change is running, a new request goes to Idun as ordinary feedback, unless it is the one thing that blocks the work in front of them; then say so in the handover.

## How to send it

1. **Your address, for the answer.** In Claude Code, run `ListAgents`: its first line says "This session is `<name> [ref]`", the name another session on the same computer, or over Remote Control, uses to message you. Your host's own session id (Claude Code's UUID, Codex's thread id, OpenClaw's session id) when you know it.
2. **The handover:** `python tools/handover/handover.py new --handoff --from <you> --to idun --now --summary "<the change in 3 to 6 words>" [--reply-host <tool>:<id>] [--reply-peer "<name> [ref]"]`. It writes `now: yes` and the address: `reply_session` and `reply_file` (`<repo>:<path>`) default to your running session file. Write the change in a few sentences under `## Task`, with what done means.
3. **Ring:** `python tools/paperclip/paperclip.py ping --handover <it> --now`. Where Paperclip does not answer (another computer), the push alone is enough: the round on the Lighthouse rings within five minutes.
4. **Go on with your work.** The answer comes to you: live where it can, else as a `⚡ Now` line under `## Queue` in your session file on main (pull to see it). When it comes, pull main, restart the glass on localhost (`npm run dev` in `heimdocs/04-projects/open-glass/app`, or the way the Heim runs it) and tell the person it is ready to try. A deploy is still the person's ok.

## How a Paperclip run reaches a running session (researched 2026-12-07, HEI-59)

Idun answers from a Paperclip run on the Lighthouse, itself a Claude Code session.

| The asking session | Live route | Found |
|---|---|---|
| **Claude Code** on the Lighthouse, or on another computer with Remote Control on | Idun's `SendMessage` to the session's name from `ListAgents` (`reply_peer`). The message waits for the session's next tool round; a session in another permission mode may hold it for the person's approval | From Mimir's run for HEI-59, `ListAgents` listed 14 interactive Claude Code sessions on the Lighthouse, each by name and ref. A script cannot send it: only the agent's own tool can, so `paperclip.py reply` names the peer and Idun sends |
| **Claude Code**, by its UUID only | None live: `claude --resume <uuid> -p` starts a new turn on the transcript that the open window does not show | The UUID is kept as `reply_host: claude:<uuid>`, for a later resume |
| **OpenClaw** | `openclaw agent --session-id <id> --message <text>` runs a turn in that session through the gateway on the Lighthouse; `paperclip.py reply` does it for `reply_host: openclaw:<id>` | `openclaw agent --help`, OpenClaw 2026.11.2 |
| **Codex** | None live: `codex exec resume <id> <prompt>` runs a new headless turn the open TUI does not see | `codex exec resume --help`. The queue is its route |
| **Any, and always** | The `## Queue` of its session file (decision 54), written on its repo's `origin/main` through a worktree of its own; the agent reads it at its next sweep | `paperclip.py reply` writes it every time, as the record |
| **None reached** | Telegram, through the Lighthouse (`notify.py --from Idun`) | `reply --telegram`, or by itself when there is neither a live route nor a session file on main |

A session file that is not on its repo's main (a branch, or not pushed) cannot get the queue line; the live route or Telegram carries the answer then.
