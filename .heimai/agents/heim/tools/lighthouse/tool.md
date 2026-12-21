---
name: lighthouse
tool_slug: tool-lighthouse
source: heim
owner: idun
description: Send the person a Telegram message from any agent on any computer, through the Lighthouse and the person's own agent's bot, and get their answer to a question back.
type: script
used_by: [lighthouse]
version: "3.2.0"
---

# Lighthouse

The Lighthouse is the computer that is always reachable (OpenClaw, Paperclip, the person's own agent). This tool lets any agent tell the person something about its own work on Telegram: a finished video, a question it cannot go on without, a result.

Script: `notify.py` in this folder (`agents/heim/tools/lighthouse/notify.py` under the Heim's checkout, the folder in `heim_dev:` in `~/.heimai/me.md`). Python 3, no packages.

## Call

```powershell
$n = '<heim checkout>/agents/heim/tools/lighthouse/notify.py'

# On the Lighthouse (OpenClaw is installed): no key needed
python $n --from Mimir --text "The video is ready." --link "https://drive.google.com/…"

# On any other computer: the bot token through bw.ps1 run, for this run only
$bw = '<heim checkout>/agents/heim/tools/bitwarden/bw.ps1'
& $bw run -Name '<telegram_bot_item from ~/.heimai/me.md>' -Env TELEGRAM_BOT_TOKEN -- python $n --from Mimir --text "…"

# Test the other computers' way on the Lighthouse: $env:HEIM_NOTIFY_VIA = 'bot'
```

| Option | What |
|---|---|
| `--from` | The agent writing. The message starts with a header line, `A message from Mimir on <computer>:`, and the text comes on the next line. The computer is `computer:` in `~/.heimai/me.md`, else its host name |
| `--text` | The message, in the person's language |
| `--link` | A link on its own line (the video on Drive, a pull request, a page) |
| `--file` | A file attached as a document, uncompressed |
| `--silent` | Delivered without a sound |
| `--ask` | A question: the header becomes `A message from Mimir on <computer>, reply to this message within 30 min (#a3f2):`, and the question is saved in the Heim repo. Prints the id |
| `--within` | With `--ask`: the minutes named in the header (default 30, as `wait`) |
| `--where` | With `--ask`: where the work waits if no answer comes (the handover) |
| `--dry-run` | Shows what would be sent, sends nothing, saves no question |

## The way back

```powershell
python $n --from Mimir --text "30 or 60 seconds?" --ask --where "06-sessions/<user>/mimir/…md"
#   Sent through OpenClaw (Lighthouse). Question #a3f2: wait with `notify.py wait a3f2`.

python $n wait a3f2                      # waits up to 30 minutes; the answer on stdout, exit 0
python $n wait a3f2 --minutes 0          # look once (a resumed session)
#   no answer: exit 2, a line on stderr

# The person's own agent, when the person answers question #a3f2 in Telegram:
python $n answer a3f2 --text "60 seconds" --from <own agent>   # "--to Mimir" when there is no question file
python $n questions --minutes 30                                # the questions not yet answered, newest first
```

Questions and answers are files in the Heim repo: `.heim/lighthouse/questions/<id>.md` (who asked, when, from which computer, the question) and `.heim/lighthouse/answers/<id>.md` (the answer word for word, then the question). The tool reads and writes them through a bare clone of its own in `~/.heimai/lighthouse/<repo>.git`: each write is a commit built on the remote branch and pushed straight to it, retried if someone pushed in between. No working copy is touched, so it never disturbs the own agent's clone on the Lighthouse or the person's. `wait` fetches once a minute (`--interval`). Git needs push access to the Heim repo on the computer.

The person replies in Telegram with *reply*; OpenClaw gives the own agent the quoted message as a `[Replying to …]` block, so it sees the header with `(#a3f2)` and runs `answer`. That rule is in the own agent's SOUL in OpenClaw. Reading the bot's updates here instead would compete with OpenClaw's polling, which is why the answer goes through git.

## Setup per computer

`~/.heimai/me.md` holds who to send to, so no agent needs to know it:

```
telegram_chat: <the person's Telegram chat id>
telegram_bot_item: <the Bitwarden item with the bot token>   # only for computers other than the Lighthouse
lighthouse_repo: <git url of the Heim repo>                  # for --ask, wait, answer, questions
computer: <a name the person knows this computer by>         # in the header; else the host name
```

`TELEGRAM_CHAT` and `LIGHTHOUSE_REPO` in the environment override them.

## The social media speak through Viska

Mårten, 2026-12-20, translated: "Viska is to talk social media." A message from Hugin, Munin or Viska goes to Viska's agent in OpenClaw, who tells him in one or two short Swedish lines on her own bot (@your_viska_bot), never through the development bot or Ivonne's: `notify.py --from Hugin --event needs --text "…" --needs "…"`. Her direct messages share her main session, so the turn names it (`--session-key agent:viska:main`, or `social_bot_session:` in `~/.heimai/me.md`) and delivers to the chat by `--reply-channel telegram --reply-to`; `social_bot_agent:` and `social_bot_account:` override `viska`. A question with an id, or a file, goes the own agent's way, as does a message OpenClaw does not take. **Checked** 2026-12-20 on the Surface: a test from Hugin arrived from Viska.

## Development's own bot

Mårten, 2026-12-18, translated: "I think we should set up an Idun channel of her own, so that no development things come to my Ivonne." A computer whose `~/.heimai/me.md` has `dev_bot_key:` (`heim/idun-telegram`, kept on the device by the [keys tool](../keys/tool.md) from Bitwarden's `Idun Telegram bot`, @your_idun_bot) sends every message from Idun, Mimir, Develop Now, Deep Reviewer, Heim Upgrader, Paperclip or the chain through that bot by the Bot API, never through the own agent's bot or OpenClaw. The script runs itself again through `keys.py run` when the key is not in its environment, so a caller does nothing different. A question asked there carries `bot:` in its file, and `wait` reads the person's reply straight from the bot (a reply to the message with `(#id)`), saves it as the answer and prints it: no own agent reads that bot, and nothing else polls it. Without `dev_bot_key:` everything goes the way it did.

**Short lines** (Mårten, 2026-12-18, translated: "short lines when something is planned, delivered or failed; each message should be very clear on if progress continues or if I need to do anything"): `notify.py --from <agent> --event planned|delivered|failed|stopped|needs|running --text "<what>" [--next "<what comes by itself>"] [--needs "<what he must do>"]` sends `<sender> · <computer>`, then `<mark>: <what>`, then one line: `▶ … Goes on by itself` or `✋ You: …`. Paperclip's round sends them as its issues move (`paperclip.py events`): planned when an issue is made, delivered with its number only when Idun has reviewed and merged it, with the `Try it:` place from her closing note, failed when one is blocked, needs you when one waits for the board, and stopped with its cause (memory, a run that died) when the queue stands still.

**The listener**, `devbot.py` beside it, reads the development bot on the Lighthouse (the round keeps it alive with `devbot.py ensure`; `serve`, `once`, `summary`). Only the person's own chat is heard. **"progress"** (status, läge, ?) is answered with a status summary: the queue, the agents' health, the computer's memory and disk, what runs, what was delivered last, and what Idun works on in her dialogue sessions, ending with whether it goes on by itself. **A reply to a question** asked there is saved as its answer. **Anything else**, a photo, a video or words from the phone, is a message to Idun, read for what it means and never taken for a bug unasked: a handover to her in `heim_dev:`, pushed without touching a working copy, which she answers on the bot with the answer itself (a question answered, a thing to keep put where it belongs, only a bug or a wish planned; `.heimai/paperclip/idun-triage.md`, A message from the phone; Mårten, 2026-12-19); a file stays on the Lighthouse in the state folder's `idun-inbox/`, never in git, since a screen may show something private (a bot fetches at most 20 MB). A message is marked read only once it is handled.

## How it chooses

1. `openclaw` on the PATH: `openclaw message send --channel telegram`, on the bot's channel. OpenClaw holds the bot token in its own store.
   `HEIM_NOTIFY_VIA=bot` skips it, to test the other computers' way on the Lighthouse.
2. Otherwise Telegram's Bot API over HTTPS with the same bot, the token from `TELEGRAM_BOT_TOKEN`. Sending does not disturb OpenClaw, which reads the bot's updates; only sending happens here.

The token is never printed, not even in an error (the API's URL holds it).

## Next (not built)

Each agent its own chat: a Telegram group with one forum topic per agent, posted to with `--thread-id` (OpenClaw supports it), or a bot of its own per agent once the person has created them in BotFather.

## History

Built 2026-11-18 (Mårten, translated: "all agents should be able to communicate with the Lighthouse … In the first step everything may go through the bot"). First message sent from the Lighthouse through OpenClaw the same day, and a second through the Bot API with the token from Bitwarden.

Version 2, the same day, built on the branch `open-glass/quarters`: the way back (`--ask`, `wait`, `answer`, `questions`). the person asked, translated: "can we build it so I can answer back to the agent that asked the question?" Tested against a scratch repo, then live: Idun asked #5325 from the Lighthouse, the person replied in Telegram, the own agent routed the answer two minutes later and `wait` printed it. Brought onto main 2026-12-15 (HEI-24), with the paths of decision 61 (`~/.heimai/`) and the header and commit lines in English (they were Swedish on the branch).
