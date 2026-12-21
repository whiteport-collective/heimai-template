---
name: tutorial-anything
source: heim
owner: saga
description: Turns anything done on a screen (installing an app, setting up a system, onboarding a person) into a step-by-step guide with screenshots that people and agents can both follow. Records with Record Anything while the work happens, finds the steps afterwards, removes everything private, and writes the guide as markdown that the Open Glass, the repo and heimai.org show. Use when someone says "tutorial anything", "make a tutorial", "document this", "make a guide" ("gör en guide"), or when an installation or setup is about to start (decision 17).
used_by: [saga, freya, mimir, idun]
version: 0.1.1
tools: [heim/meeting-live, heim/screen-steps]
workers: [heim/step-finder]
templates: [heim/guide]
apps: [ffmpeg]
---

# Tutorial Anything

Everything we build has to be documented before it counts as done (decision 17), and every guide is markdown that the website shows (decision 22). Writing guides by hand afterwards is slow and gets skipped. Tutorial Anything makes the guide a by-product of the work: the agent follows along while the person installs or sets something up, and afterwards the recording becomes a clean, pedagogical guide with screenshots.

One guide serves both readers. A person reads the text and looks at the pictures. An agent reads the same steps, runs the commands and uses each step's check to know it worked. Nobody writes the guide twice.

## Start

Start when the person asks, or offer it in one line when an installation or setup is about to begin: "Shall I record it, so it becomes a guide?" A yes starts at once.

1. **Record** with [Record Anything](../record-anything/SKILL.md). Its step log is the skeleton of the guide, so every `do` and `check` counts.
2. **Name the guide** in the same line that says the recording is running: a working title as a task ("Give an agent its own Telegram bot") and who it is for. Infer both from the work; ask only if they are unclear.

Something going wrong during the recording is part of the guide: mark the `problem` and the `fix`. Good guides say what to do when a step fails.

## After

When the person says stop, build the guide. Tell the person roughly how long it takes and work in the background.

1. **Find the steps** with `screen-steps segment <dir>`. It combines the step log, the spoken markers, the screen changes and the transcript into draft steps, each with a time span, its candidate frames and the words said. Read the draft and fix it: merge steps that are one action, split steps that are two, drop detours that are not part of the path. The [Step Finder](../../workers/step-finder/worker.md) worker does this step and the next one from the recording's folder, with the private moments taken out, and writes `steps.md` in the airlock with the frames to redact; read it, then go on from step 3.
2. **Choose one picture per step:** the frame that shows the result of the action, or the place to click if it is hard to find. Skip pictures that add nothing; a command in a code block needs no screenshot of a terminal.
3. **Remove everything private** with `screen-steps redact <dir>`, by the rules in [Record Anything](../record-anything/SKILL.md#what-counts-as-private). Then look at every redacted picture yourself. Anything that still shows something private is redacted again; when in doubt, redact.
4. **Make the pictures readable** with `screen-steps export`: crop to the window that matters, mark the click target, at most 1600 px wide, WebP under 500 KB. They leave the computer only through `airlock release`, into the guide's images folder.
5. **Write the guide** from the [guide template](../../templates/guide.md), in the reader's words, not the session's.
6. **Show it to the person** in the Open Glass or as a file, with a short list: which steps were merged or dropped, what was redacted, and anything the agent was unsure of. On their yes, commit.

## The guide

What good looks like is in the [guide template](../../templates/guide.md). In short:

- **The yardstick is HeimAI's:** a high school student can follow it without help (HeimAI's `docs/_style-guide.md`).
- **The title is a task.** The opening says what the reader gets, what they need first, and roughly how long it takes.
- **One action per step.** Each step says what to do and why in a sentence or two, shows a picture or a command, and ends with **Check:** (what you should see) and, where the recording showed a failure, **If not:** (what to do).
- **Placeholders, never values.** Anything the reader supplies is written `<your bot token>`. Real keys, names and addresses never appear in the text.
- **Five to fifteen steps.** Longer work becomes several guides, each with its own outcome.

## Where it goes

| Situation | Guide | Pictures |
|---|---|---|
| Work on a Heim feature | `heimdocs/04-projects/<feature>/guides/<slug>.md` | `guides/images/<slug>/` |
| A client or other repo | Where its `AGENTS.md` says; else `docs/guides/<slug>.md` | `docs/guides/images/<slug>/` |
| A person's own setup (their computer, their accounts) | Their private Heim | Next to the guide |

The Open Glass shows guides from wherever the Heim's floor plan points. A guide reaches HeimAI's public `docs/` only through a release (HeimAI-Dev's AGENTS.md), with real names replaced by fictional examples.

## Guardrails

Record Anything's guardrails apply. In addition:

- **Must not:** put a real secret in any text; publish a guide outside the repo without the person's yes.
- **Must:** look at every redacted picture before it is committed; put the redaction list in the commit message so the person can check it.

## Not yet

- `screen-steps` is specified, not built. Until it is, steps 1 to 4 of After are done by hand from `frames/` and the transcript, with the same rules.
- Short video clips in guides: later, once clips can be redacted as safely as stills.
