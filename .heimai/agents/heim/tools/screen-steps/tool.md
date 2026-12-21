---
name: screen-steps
source: heim
type: script
status: mark built (2026-12-13); the other commands specified, not built
description: Turns a screen recording from the meeting-live tool into steps, redacted pictures and clips. Keeps a step log on the recording's clock, finds steps and struggles, removes everything private (fail-closed, local OCR), and exports pictures for guides. Runs on the person's computer; unredacted material never leaves it.
used_by: [record-anything, tutorial-anything, usertest-anything, feedback-anything]
apps: [ffmpeg]
version: 0.1.0
---

# Tool: screen-steps

Works on a recording folder from [meeting-live](../meeting-live/) (`start`, `check`, `stop`, refine): `transcript.jsonl`, `final.jsonl`, `them.wav`, `me.wav`, `screen.mp4`, `frames/<mm-ss>.jpg`. meeting-live records; screen-steps reads what was recorded. Everything it writes goes into the same folder, inside the [airlock](../airlock/tool.md) on the person's computer. screen-steps never writes outside it; what is to leave goes through `airlock release`.

The script: `screen-steps/steps.py`, Python 3 (Pillow and ffmpeg in PATH for the commands still to build). `mark` is built (2026-12-13, Mårten, translated: "Build check and screen-steps mark too"):

```bash
python agents/heim/tools/screen-steps/steps.py mark "<the recording's folder>" <kind> "<text>"
```

It appends one line to `steps.jsonl` with `t` read off meeting-live's clock (`t0` in the transcript's joined row, [meeting-live, The recording's clock](../meeting-live/tool.md#start-and-stop-one-command)), and prints `Marked do at 1:14: <folder>\steps.jsonl`. The text may be left out (`private-end`). A kind not in the list below, or a folder with no recording's clock, writes nothing and exits 1. A mark after the recording has ended (`done` after `stop`) is put at its end and the line says so. Tests: `python -m unittest discover -s agents/heim/tools/screen-steps`, and a mark on a running stand-in recording in meeting-live's tests.

## Commands

| Command | Does | Writes |
|---|---|---|
| `mark <dir> <kind> "<text>"` | Appends a line to the step log, timed from the recording's start | `steps.jsonl` |
| `segment <dir>` | Combines the step log, spoken markers, screen changes and transcript into draft steps | `steps.draft.json` |
| `redact <dir> [--frames <list>]` | Finds and removes private content in the chosen frames | `redacted/<frame>.png`, `redactions.json` |
| `export <dir> --steps <file>` | Crops to the relevant window, marks the click target, scales to 1600 px wide, WebP under 500 KB; `airlock release` then lets the files out | `export/<nn>-<slug>.webp` |
| `clip <dir> <start> <end> --name <f3-user2>` | Cuts a clip from the screen video and audio | `clips/<name>-<mm>m<ss>s.mp4` |
| `struggles <dir> [--expected <guide.md>]` | Finds candidate struggles in one session from marks and signals | `struggles.json` |
| `matrix <report.md> <dir> [<dir> …]` | Builds the observation matrix (finding × user) and the clip index for a report across several sessions | the report's appendix |
| `speakers <dir>` | Splits the other channel (`them.wav`) into one voice per speaker with time spans, and tags each line of `final.jsonl` with its voice. Local speaker model | `speakers.json`, `final.jsonl` updated |

**Kinds for `mark`:** `start`, `do`, `check`, `problem`, `fix`, `private-start`, `private-end`, `step`, `struggle`, `hint`, `feedback`, `decision`, `action`, `question`, `shown`, `topic`, `done`, `gave-up`, `note`.

## Formats

`steps.jsonl`, one line per mark, `t` in seconds on the same clock as `start` in `transcript.jsonl` and the frame names:

```json
{"t": 74.2, "kind": "do", "text": "Open BotFather in Telegram and send /newbot"}
{"t": 96.0, "kind": "private-start", "text": "bot token shown"}
{"t": 104.5, "kind": "private-end", "text": ""}
```

`redactions.json`, one entry per region, so the person can see what was removed and why:

```json
{"frame": "01-36.jpg", "box": [412, 230, 980, 262], "rule": "token", "confidence": 0.94}
```

## Redaction rules

- **Fail-closed.** A text region the OCR cannot read with confidence is redacted. A frame inside a private span is never exported. A frame where OCR fails entirely is not exported.
- **Pixels are replaced,** not blurred lightly: the region is filled, then styled as frosted glass. Pixelation and weak blur can be reversed.
- **Patterns:** key and token formats (long random strings, `sk-`, `ghp_`, JWTs, digits-colon-string bot tokens), e-mail addresses, phone numbers, Swedish personal identity numbers, IBAN, bankgiro and card numbers, URLs with query secrets, QR codes, password fields, faces and avatars.
- **Surroundings:** export crops to the active window by default, so taskbars, tabs, bookmarks and notifications fall outside.
- **OCR is local.** Candidates: Windows OCR (Swedish language pack) on Windows, Tesseract with `swe+eng` elsewhere. Chosen by measuring on the first recordings: å, ä and ö, small UI text and terminals.

## Not built yet

Every command but `mark`. Build against the first real recording (feature.yaml `next:`). Until then the skills do these steps by hand with the same rules.
