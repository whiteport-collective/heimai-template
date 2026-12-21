---
name: record-anything
source: heim
owner: all
description: Records anything done on a screen, in one of two settings. Steps (an installation, a setup, a review, a person trying a feature) keeps a step log on the recording's clock with private moments marked before they happen, so the recording can become a tutorial, a user test or feedback. Meeting records the screen and every voice in a meeting, separates the voices afterwards and writes a report with everything important. The base for Tutorial Anything, Usertest Anything and Feedback Anything. Use when someone says "record anything", "record this" ("spela in det här"), "record the meeting" ("spela in mötet"), or when one of those skills starts.
used_by: [saga, freya, mimir, idun]
version: 0.5.3
tools: [heim/meeting-live, heim/screen-steps, heim/airlock]
workers: [heim/meeting-reporter, heim/step-finder]
guardrails: [heim/recording]
templates: [heim/meeting-report]
replaces: [recording, live-meeting]
apps: [ffmpeg]
---

# Record Anything

A recording is only worth something afterwards if it can be read: what happened when, who said what, and which moments must never be shown. Record Anything records the screen and the sound on the person's own computer, with no bot in the call, and keeps a log on the same clock. [Tutorial Anything](../tutorial-anything/SKILL.md), [Usertest Anything](../usertest-anything/SKILL.md) and [Feedback Anything](../feedback-anything/SKILL.md) all start here.

## Two settings

| Setting | For | Afterwards |
|---|---|---|
| **Steps** (default) | Work on a screen: installing, setting up, reviewing, testing | The skill that started it builds a guide, a test report or feedback points |
| **Meeting** | A meeting where the person shares or watches a screen | The voices are separated and named, and a meeting report is written |

Infer the setting from what is asked: "record the meeting" ("spela in mötet"), a call that is starting, or several people talking means Meeting. Everything else is Steps.

A video or sound file that is already recorded goes the same way, from the file instead of the screen: see [From a file](#from-a-file).

## Start

**Start first, ask afterwards** (Mårten, 2026-11-11). The first thing the person sees is the click dialog, with no text before it. What the recording is about, and what it will become, is asked once it runs.

1. **Read the computer's settings** from the per-computer file, `~/.heimai/me.md`, before anything is shown: `screens:` (the names the person gave each screen, keyed by the name Windows uses) and `microphone:` (the rule for which microphone). Silently.
2. **When the request names the sources,** skip the click dialog and start at once with what was named (Mårten, 2026-11-27: "om jag anger källorna i min beställning då kan du starta direkt", if I name the sources in my request you can start at once). "Spela in datorskärmen och datorns mikrofon" (record the computer screen and the computer's microphone) names both; the screen is matched to the names in `screens:`. A source the request leaves out is asked alone, in the dialog below.
   **Otherwise the click dialog**, one message, two questions:
   - **Screen:** one option per named screen, by its name ("The big screen"), then "Part of a screen" if there is room. The dialog holds four options; "No screen" and anything else go in the free answer. No names saved yet (a new computer): list the screens by what Windows calls them, and ask the person to name them afterwards; save the names in `screens:`.
   - **Sound:** the default first, marked recommended: the headset or headphones when plugged in, else an external microphone, else the computer's own. Then "Another microphone" and "No sound".
3. **Start at once** with `meeting-live start --title <title> --screen "<the person's name for it>"` ([meeting-live, Start and stop](../../tools/meeting-live/tool.md#start-and-stop-one-command)), one call: it makes the folder as `airlock new <title>` does (`Heim Recordings` in the person's Videos folder by default, always on this computer, never synced, [guardrail](../../guardrails/recording.md)), picks the microphone by the rule from the device list and passes it explicitly, never Windows' default device, which on 2026-11-11 was the monitor's microphone and recorded silence. Its one line names the folder and the sources; say them to the person as they are.
4. **Say it runs as soon as sound is being written,** not when the speech model has loaded: the audio is recorded from the first second and the transcript catches up. If the model is slow to load, that is one line, once.
5. **Prove the sound** with `meeting-live check` ([meeting-live, Start and stop](../../tools/meeting-live/tool.md#start-and-stop-one-command)): one random two-digit number, in one short line, **to type in the chat and say aloud at the same time** ("Type 47 and say it at the same time."). The typed number proves the person did it, so a number that is typed but never heard is a sound problem, not a missed instruction; and the delay is told in the same line (Mårten, 2026-11-15). Two calls, so the number shows before anything waits: `check <dir>` gives the number, which the agent shows and ends its turn; when the typed number arrives, `check <dir> --wait`. Heard in the transcript: "Running: your sound ✓, the screen ✓, the text N s behind." With no live transcript (the speech model failed or still loads) the person's channel's sound level since the number is the proof, and the agent says it was the level, not the text. Not heard within 20 seconds: `check` itself switches to the next microphone by the rule in the running recording, keeping everything recorded, and gives a new number, which the agent shows as before; it never asks the person to diagnose. With no other microphone the rule allows, it says so in one line.
6. **Then ask what it is about,** in one line with a proposal ("Feedback on Viska Studio, which we fix ourselves?"), and open the log with `screen-steps mark <dir> start "<what>"` ([screen-steps](../../tools/screen-steps/tool.md): one line in `steps.jsonl` on the recording's clock). In a meeting: what it is about, which project, who takes part.

## During: Steps

| Mark | When |
|---|---|
| `do` | The agent takes or asks for an action. The text says what. |
| `check` | The result shows. The text says what you should see. |
| `problem`, `fix` | Something goes wrong, and what fixed it. |
| `step` | The person says "new step" ("nytt steg") or "this is important" ("det här är viktigt"), or a milestone is reached. |
| `struggle`, `hint` | In a user test: someone hesitates or backtracks, or the facilitator helps. |
| `feedback` | Only when the agent itself notices something the transcript will not show. Spoken points are collected from the transcript afterwards. |
| `note` | Anything else worth finding again. |

## Quiet while it runs

The chat is the person's screen while they work; it should stay still (Mårten, 2026-11-11: ten lines of "(Listening.)" and a tool call per point made the dialog unreadable).

- **Write nothing while listening.** No "(Listening.)", no "noted", no confirmations.
- **Watch only for what needs the agent now:** "stop" ("stopp"), "private" ("privat"), "pause" ("paus"), or a question to the agent. The watch filters the transcript for those words, so the agent is not woken by every line.
- **Check the screen at least every minute** when the screen is recorded (Mårten, 2026-12-14, translated: "Put in the skill that you should check by taking screenshots at least every minute", after the screen video stopped 22 minutes into a two-hour meeting and nobody saw it). The recorder saves a screenshot at least once a minute and its status row, every minute, says `screen video recording` or `stopped`; the watch lets those through. Every minute the agent checks both: the status says `recording` and a new screenshot has come in the last minute. If not, it says so in one line at once, even while quiet. The recorder restarts a stopped screen video by itself in `screen-<mm-ss>.mp4`; the line says whether it did.
- **Collect afterwards, not live.** Points, steps and struggles come from the full transcript, the frames and the clock when the recording has stopped. Live marks are for what the agent itself does (`do`, `check`), not for what the person says.

## During: Meeting

Quiet as above: a line in the chat only when someone asks the agent something or something needs saying now. Look at the latest frame when what is said depends on what is shown. Mark what the report will need, as it happens:

| Mark | When |
|---|---|
| `decision` | Something is decided. The text says what, in one sentence. |
| `action` | Someone takes on a task. Who, what, and by when if it was said. |
| `question` | A question is left open. |
| `shown` | Something on screen that a point depends on: a figure, a page, a document. |
| `topic` | The meeting moves to a new subject. |

## Private moments

In both settings, private moments are marked before they happen. When a key, password, token, recovery code or personal detail is about to appear, mark `private-start`, and `private-end` after. The person can say "private" ("privat") or "pause" ("paus") at any time, and the agent marks it. In a meeting, talk about matters other than the work is private too. Nothing from a private span is ever used.

## Pause

When the person asks to pause the recording without stopping it ("pausa inspelningen"), run `meeting-live pause`: nothing is heard or seen until `meeting-live resume`, and the recording goes on in the same folder on the same clock (Mårten, 2026-12-14). Say it in one line, "Paused: nothing is recorded until you say go on.", and resume when they say so. A private moment in an ongoing recording is still marked (Private moments); a pause is for when nothing at all should be kept, such as a break or another call.

## Stop

When the person says stop, run `meeting-live stop`, so sound and video close properly, and mark `done`. The recording also stops itself after some minutes without speech in any channel, or when the devices disappear, with a last line saying why: a forgotten recording would otherwise keep recording private talk. When a meeting audibly ends, the agent asks once whether to stop. The computer is kept awake while recording; the lid stays open.

**Ask before any analysis** (Mårten, 2026-12-07, translated: "Let us update the recording so that I get to choose whether you do a deep analysis of the material. If we got everything on the fly, maybe we can just save the recording and skip the deep analysis."). Once the recording has closed, and before the thorough transcript, voices, frames, report or steps run, ask one question with two buttons: **Keep the recording only** or **Deep analysis** (the thorough transcript, the voices, the frames, a report or steps). Propose one, with one reason: keep only when the live transcript already holds what was needed (the points are written, nothing is unclear); deep when something was missed, the sound was poor, or a report or a guide is to come out of it. Nothing runs until the person answers.

- **Keep only:** nothing more runs. Name the folder in the airlock (or `Heim Recordings`) in one line, and write a line in the session file: `Recording <id> kept without analysis: <folder>; the deep pass can be run from the file (From a file).` A later agent starts from that line.
- **Deep analysis:** continue as below.

The raw material stays in the airlock on this computer: video, audio, frames, the transcript and the log. It is analyzed there, and only what has been washed leaves, through `airlock release`. In the Steps setting, what happens next belongs to the skill that started the recording; the steps themselves are found by the [Step Finder](../../workers/step-finder/worker.md) worker, ordered with the recording's folder and transcript. In the Meeting setting, continue below.

## After a meeting

Only after a yes to the deep analysis at the stop. Tell the person roughly how long it takes and work in the background.

1. **The thorough transcript** with meeting-live's refine step.
2. **Separate the voices** with `screen-steps speakers <dir>`. The person's own microphone is already its own channel; the other channel is split into one voice per speaker.
3. **Name the voices.** Match them to the participants from what the person said at the start, from introductions and from names used in the meeting. Confirm in one message, one line per voice with a short quote: "Voice 2: 'I'll take the invoice by Friday'. Jonna?" Voices nobody can place stay "Participant 3".
4. **Write the report** from the [meeting report template](../../templates/meeting-report.md): the summary, the decisions, the actions with owner and date, the open questions, and the key points per topic, each with the picture of what was shown when it matters. Redact the pictures as in [Tutorial Anything](../tutorial-anything/SKILL.md#after). Leave out small talk and everything private. Order it from the [Meeting Reporter](../../workers/meeting-reporter/worker.md) worker, with the recording's folder, the transcript, the confirmed voices, what the meeting was about and the threads of the plan: it writes `report.md` in the airlock, `## The plan updated` included, and lists the pictures to wash and the plan changes for steps 5 and 5b. Read it before anything leaves.
5. **File it.** A meeting held in a project's name goes to that project's meeting folder in its Heim, through `airlock release`, with the recording's id. Each action becomes a point on the process it belongs to, as in [Feedback Anything](../feedback-anything/SKILL.md#where-the-points-go). A meeting that was not about work keeps its report in the airlock.
5b. **Update the plan from what was said** (Mårten, 2026-12-11, translated: "When a meeting ends, part of the report is to update the plan according to what was said in the meeting"). Every decision and action that changes the work changes the plan in the same go: a point added, changed, moved in the order, closed or dropped in its thread, and the start page swept (the Start Page worker). Each change gets a line under `## The plan updated` in the report, naming the thread and the point, and a yellow mark; one only the person can make (a priority between two things, a date) is a proposal there, not a change. `rule-check` reports a meeting report without the section (`meeting-unplanned`).
6. **Say in one line** where the report is, list the actions with owners so the person can send them on, and say how the plan changed.

## From a file

When the person gives a recording that already exists (a phone video, an exported Teams or Meet recording, a screen recording, a voice memo) and says what it is for ("processa den här filmen", "gör en mötesrapport av det här"), it is handled as if Record Anything had made it. Nothing is recorded, so there is no click dialog and no sound check.

1. **Into the airlock.** `airlock new <title>` and copy the file there. The original stays where it was; the copy is the raw material, on this computer only, never committed ([guardrail](../../guardrails/recording.md)).
2. **The transcript** with `refine.py --file <file> --timestamps` from meeting-live, written to `transcript.txt` in the airlock folder. It reads video and sound alike. A long file runs in the background; say roughly how long (about a quarter of its length on the Lighthouse computer) and do the next step meanwhile.
3. **The pictures,** when what is shown matters (a screen recording, a meeting where something was shared): frames from the video at each change of picture with ffmpeg, into the folder, on the transcript's clock.
4. **Ask once** what it is about and what it should become, with a proposal from the first minutes of the transcript ("The meeting with Nora about Example AB, a meeting report?"). Several voices means Meeting, otherwise Steps.
5. **Continue as after a recording.** Meeting: [After a meeting](#after-a-meeting) from step 2; the transcript is already the thorough one, and all voices are in one channel, so the person's own voice is found among the others. Steps: the skill that will use it, as for a recording.

## What counts as private

The rule for every skill that uses a recording. Redaction is fail-closed: what cannot be read with confidence is treated as private.

| Kind | Examples |
|---|---|
| Secrets | API keys, tokens, passwords, recovery codes, licence keys, QR codes for 2FA or pairing, connection strings, long random strings |
| Personal details | Names of people outside the work, e-mail addresses, phone numbers, personal identity numbers, addresses, faces and profile pictures |
| Money | Account numbers, bankgiro, IBAN, card numbers, amounts on invoices |
| Surroundings | Other windows, browser tabs and bookmarks, notifications, the taskbar and system tray, file paths with a user name |
| The transcript | The same patterns in what was said, and anything said about matters other than the work |

Redaction replaces the pixels; it is never a light blur or pixelation, which can be reversed. It can look like frosted glass, but nothing of the original survives under it. How it is done is in [screen-steps](../../tools/screen-steps/tool.md).

In a meeting report the participants' names stay, because the report is for the people who were there. Before anything from a meeting is released publicly, names are replaced as in every release.

## Guardrails

- **Must not:** commit video, audio, unredacted frames or the raw transcript; record people who have not been told.
- **Must:** tell everyone on screen or in the call that the session is recorded and transcribed by an AI; mark private spans before they happen; confirm the names of the voices before they go into a report.

## Dependencies

| What | Why |
|---|---|
| meeting-live | Screen, audio and frames with one clock; start, check, stop and the thorough transcript |
| screen-steps | The log, steps, redaction, export, clips and voices |
| ffmpeg | The screen video, frames and clips |
| Python with Pillow | The log, cropping, redaction and export |
| A local speech model | The transcript, on the computer |
| A local OCR | Finding text to redact without sending unredacted pictures anywhere |
| A local speaker model | Separating the voices in the other channel |

## Not yet

- From a file the frames are taken with ffmpeg directly, because `screen-steps` reads only what meeting-live recorded.
- `speakers` is specified, not built. Until it is, the report separates only the person's own voice from the others, and the agent names speakers where the transcript makes it clear.
- `meeting-live start` and `stop` are built (2026-12-13), on Windows only: `start` reads `screens:`, `microphone:` and `recordings:`, chooses the microphone by the rule, lists the other devices it saw, makes the airlock folder and starts the old local recorder (`local.py`) in the background; `stop` closes it and checks audio, video and transcript. On another system it says in one line that the system is not built yet. `meeting-live check` (step 5) and `screen-steps mark` are built too (2026-12-13, Windows): the number, the proof by transcript or by level, and the switch to the next microphone in the running recording. A microphone plugged in after `start` is not seen by the running recorder: stop and start again. Not built: stopping by itself after minutes without speech, and every `screen-steps` command but `mark`. `start` says `Recording into` only once sound is being written, and the sound is written before the speech model loads (step 4); when the model cannot load the recording goes on without a live transcript. The recorder's console output breaks å, ä and ö ("Hall�"); read `transcript.jsonl` as UTF-8 instead. `airlock` has `where` and `new`; `release` is not built.
