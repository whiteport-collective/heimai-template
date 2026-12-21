---
name: lighthouse
source: heim
owner: idun
description: Tell the person something about your own work on Telegram, or ask them a question and get the answer back, from any agent on any computer, through the Lighthouse. Use when the person asks to be told when something is done ("skicka mig länken när du är klar"), when a long job finishes, or when you are blocked on a decision or action only they can take.
used_by: [idun, saga, freya, mimir, runa, sans]
version: 0.2.0
tools: [heim/lighthouse]
apps: [telegram, openclaw]
---

# Lighthouse: reach the person on Telegram

The person is not always at the computer where an agent works. The Lighthouse is the Heim's computer that is always reachable, and through it every agent can send the person a short message on Telegram about its own work. Step 1 (Mårten, 2026-11-18): every message goes through the person's own agent's Telegram bot (the chat and the bot item are in `~/.heimai/me.md`: `telegram_chat`, `telegram_bot_item`), with the agent's name first.

How to send is in the tool: [heim/tools/lighthouse/tool.md](../../tools/lighthouse/tool.md) (the script `notify.py` lies beside it).

## When

| Situation | Send |
|---|---|
| The person said "skicka mig … när du är klar" (send me … when you are done) | When it is done: what was done, and the link or file they asked for |
| A long job finished while the person was away (a render, an export, a migration) | The result in one line, and where it is |
| You are blocked on something only the person can do (a login, a payment, a yes) | The one action, as one line ("Logga in på Drive i kanaler-profilen") |
| You cannot go on without the person's decision | A question with `--ask`, then wait for the answer (below) |
| Something is broken that the person relies on | What broke and what you did |

Do not send progress reports, "I am starting now", or anything the person did not ask for and does not need to act on. A message on the phone interrupts them.

## How

1. **Finish first, then send.** Check the result before you say it is done: open the link and see that it works and is shared with the person (a Drive link that asks for access is not a link).
2. **Write for the phone.** One or two short sentences in the person's language, the link on its own line. No headings, no lists unless the person asked for several things.
3. **Send with the tool:** `--from` with your own name, `--text`, and `--link` or `--file`.
4. **Read the answer.** "Sent through …" means it arrived at Telegram. Anything else: say it in your own session, so the person sees it there, and keep the work resumable.
5. **Note it** where the work is logged (the handover, the process's history): what was sent and when.

## Ask and get the answer back

The person answers by replying to your message in Telegram. Their own agent reads the bot, sees which agent and question the reply belongs to, and sends the answer back to you (Mårten, 2026-11-18, translated: "can we build it so I can answer back to the agent that asked the question?").

1. **Ask one thing,** answerable from the phone in a few words: "30 or 60 seconds?", not a list of five questions.
2. **Send it with `--ask`** (and `--where` with your handover, if you have one). The message starts with a header line, `A message from Mimir on <computer>, reply to this message within 30 min (#a3f2):`, the question on the next line, and the tool prints the id.
3. **Wait for the answer:** `notify.py wait <id>` waits up to 30 minutes and prints the answer. Run it in the background (in Claude Code: `run_in_background`, since a call stops after 10 minutes) and go on with what you can do meanwhile.
4. **The answer comes:** follow it, and note it where the work is logged, word for word.
5. **No answer within 30 minutes:** the question goes into your handover under `## Next`, with its id. The session that resumes runs `notify.py wait <id> --minutes 0` first: the answer may have come while no one was waiting.

## Rules

- **Only your own work, only to the person.** This is not a way to message anyone else; messages in someone's name follow the person's own rules for sending (their yes on the exact text).
- **No secrets in a message,** not even to the person. A key goes into Bitwarden, never into Telegram.
- **Private stays private:** finance, health and family go only where the person's soul files allow.
- **Only a reply comes back.** The person answers by replying to your message in Telegram; anything they write without replying is for their own agent, which never guesses that it is an answer to you (Mårten, 2026-11-18, translated: "Yes, only reply"). The header tells them to reply.

## Next

Each agent its own chat in Telegram (a forum topic per agent in one group, or a bot per agent), so the person can see and answer each agent apart. Until then, the name in brackets tells them who is writing.
