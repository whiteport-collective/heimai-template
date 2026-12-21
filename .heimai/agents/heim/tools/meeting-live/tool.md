---
name: meeting-live
source: heim
type: script
description: Records and transcribes what is heard (and shown) on the computer locally with Whisper, live and thoroughly afterwards, and archives the meeting. `meeting_live.py start` and `stop` start a recording in one command, the screen and microphone chosen from ~/.heimai/me.md and the rule (Windows; other systems not built yet); `check` proves the person's sound with a number they type and say, and switches microphone by the rule when none comes. Fireflies only when the person explicitly asks for it. Everything runs on the computer, with no server and no MCP. The scripts are in meeting-live/.
used_by: [live-meeting, recording]
tools: [airlock, screen-steps]
version: 0.1.0
---

# Tool: meeting-live

**Ported** from the earlier meeting-live tool on 2026-11-11, unchanged except `refine.py --file`. Record Anything uses it as `heim/meeting-live`.

**One file, text out (2026-11-11):** `python refine.py --file <audio or video> [--lang sv] [--timestamps]` transcribes a single file with the same model and device choice as the thorough transcript (KB-Whisper medium, Intel graphics through OpenVINO, else the CPU) and prints only the text on stdout, one utterance per line; progress goes to stderr. OpenClaw uses it for voice notes (`tools.media.models`, a CLI entry with `{{AttachmentPath}}`); OpenClaw's audio path does not take video files, so an agent transcribes a video by running the command itself. Measured on martens-lighthouse: an 8-second Swedish clip in about 7 s, audio and mp4 alike.

**Local recording is the default (Mårten, 2026-10-21).** Fireflies handles the languages poorly, and the local transcript answers much faster. Start and stop a recording with `meeting_live.py` ([Start and stop](#start-and-stop-one-command)); it runs `local.py` (the section [Local transcript](#local-transcript-without-a-bot-default)), then `refine.py` and `live.py archive`. The Fireflies parts (`join`, `watch` against Fireflies, the fetch in `archive`) are used only when the person explicitly says Fireflies. A meeting bot of our own for Google Meet is to be built for the cases where a visible participant is needed.

## Start and stop (one command)

Built 2026-12-13 (Mårten, translated: "Please optimize the recording, because it is quite a pain that the start takes so long!"): from the person's words to a running recording in one tool call, the agent choosing no device.

```bash
python agents/heim/tools/meeting-live/meeting_live.py start --title "<title>" [--screen "<the person's name for it>" | <n> | all | none] [--region l,t,w,h]
python agents/heim/tools/meeting-live/meeting_live.py check "<the folder start printed>"          # a number to type and say
python agents/heim/tools/meeting-live/meeting_live.py check "<the folder start printed>" --wait   # when the typed number has arrived
python agents/heim/tools/meeting-live/meeting_live.py stop "<the folder start printed>"
```

**start** reads `~/.heimai/me.md`, makes the airlock folder and starts `local.py` into it in the background, detached, so it outlives the agent's call. It prints one line: the folder, the screen and the microphone, and why each was chosen, for example `Recording into <recordings>\2026-12-13_21-05-demo-4 · screen 1 "Datorskärmen" (Surface Panel 2736x1824) · microphone Microphone (Jabra Evolve2 65) (the headset, by the rule; also seen: Microphone Array (…) (builtin)) · the sound is being written; the live transcript follows once the speech model has loaded · stop: …`. **It reports only what is true** (Idun's test, 2026-12-13: the recorder died seconds after `start` had said it ran): it waits until the recorder has written sound, a wav file growing past its header (with `--no-mic`, until it listens, since Windows gives the computer's sound only while something plays), for at most 20 seconds (`SOUND_WAIT`), and only then says `Recording into`. When the recorder has exited it says `Not recording: the recorder stopped (<code>) in <folder>: <the last line of recorder.log>`, and after 20 seconds without sound `Not confirmed: …`, both with exit 1. Usually a second or two. `--dry-run` chooses everything and prints it without starting anything.

Values are read through one reader (`airlock.py`, `front_matter`), which drops a trailing ` #` comment (not one inside quotes) before use, so `recordings: C:/Rec   # always local` is the folder `C:/Rec`; `airlock.py where` and `start` share it. A `--screen` name with letters outside ASCII is matched however the shell hands it over (composed or not, or UTF-8 bytes read under a legacy code page, as Git Bash can); `--screen 1` always works.

| From me.md | Used for | When the key is missing |
|---|---|---|
| `recordings:` | The folder the recording's folder is made in, checked by the [airlock](../airlock/tool.md) (`new`): synced, git or removable is refused and nothing starts | `Heim Recordings` in the Videos folder; the line says so |
| `screens:` | `--screen <name>`: the person's name for a screen, matched to what Windows calls it (`Datorskärmen: Surface Panel 2736x1824`, either way round, a mapping, `- name: screen` items or `a: b; c: d`; the Windows side may be the name, the size or `DISPLAY2`) | The name is matched to Windows' names, or the only screen is used; the line says so. No `--screen`: the main screen |
| `microphone:` | Words added to the rule below: a name in double quotes is used first when plugged in (`the "Shure MV7", else the headset`), and what follows "never" ("aldrig") is never used, kinds (screen, camera, phone) or parts of a name (`never a screen's, the iPad's or a Qreator`) | The rule alone; the line says so |

**The microphone rule** (`mic_rule.py`, Record Anything's Start): the headset when one is plugged in, else an external microphone, else the computer's own. Never Windows' default as such (on 2026-11-11 it was the screen's microphone and recorded silence), and never a screen's, a camera's, a phone's or a virtual one. A headset is known by Windows' form factor (headset, headphones, handset), a Bluetooth bus or its name; the computer's own by the built-in audio bus (Intel, HD Audio, ACPI) or a name like "Microphone Array"; a screen's by Windows' form factor for a display, a screen word in its name, or the name of a screen in its EDID (every screen the computer has had). A screen's microphone whose name says nothing of a screen the computer has not seen looks external: name it after "never" in `microphone:`. `--mic <part of a name>` when the person names one, `--no-mic` for only the computer's sound.

**check** proves the person's sound (Mårten, 2026-12-13, translated: "Build check and screen-steps mark too"), as [Record Anything, Start](../../skills/record-anything/SKILL.md#start) step 5 asks. Two calls, so the agent shows the number before anything waits:

1. `check <folder>` draws a random two-digit number (21 to 99, no round tens, never the one before), writes it to `check.json` with the time on the recording's clock, and prints `Number 47: show the person one line, "Type 47 in the chat and say it aloud at the same time." When the typed 47 arrives: … check "<folder>" --wait · microphone …`. The agent shows that one line and ends its turn.
2. `check <folder> --wait`, when the person's typed number has arrived, looks for the number in the person's channel from when it was given, for up to 20 s (`CHECK_WAIT`, `--limit`):
   - **In the live transcript**, in digits or words, Swedish or English ("47.", "fyrtiosju", "forty-seven"), spoken by the person's channel (never the computer's sound): `Heard: 47 in your channel at 0:41 ("Fyrtiosju.") · the text 6 s behind the speech · microphone …`, exit 0. The delay is how far the text is behind the speech; `at most` when the line was already there as the wait began. The live transcript keeps a two-digit number said alone, though it drops other lines without letters ("000").
   - **By the sound level when there is no live transcript** (the speech model failed, and the transcript's `no live transcript` row says so, or it is still loading), or when the number has not come in the transcript in 20 s but sound has: the loudest 100 ms in `me.wav` since the number was given, at or above -44 dB (`SPEECH_DB`, `local.py`'s speech threshold), is the proof, and the line says so: `Heard by the sound level, not the transcript (<why>): your channel rose to -24 dB at 0:41, quiet -61 dB · the sound is written 0.2 s behind · microphone …`, exit 0. Sound that came is never a microphone problem, so it never switches then.
   - **Neither**: the next microphone by the rule, never one already tried (`tried` in `recorder.json`), is opened by the running recorder: `check` writes its name to a file named `MIC` in the folder, `local.py` opens it, and only then closes the old one, so the folder, the clock, `them.wav`, the screen and the sound recorded so far stay, and `me.wav` goes on from the new microphone (a `microphone` row in the transcript marks when). Then a new number: `Not heard in 20 s on <the old one> (your channel peaked at -90 dB): switched to <the new one> (<why>, by the rule) at 0:52, in the same folder; what was recorded stays and the recording goes on. Number 63: …`, exit 3 (`SWITCHED`); the agent shows the new number and waits again. With no other microphone the rule allows, it says so and switches nothing, exit 1. A microphone plugged in after `start` is not seen by the running recorder: the line says to stop and start again.
   - A recorder that has stopped: `Not recording: …`, exit 1. A recording with `--no-mic` has no sound of the person's to check, exit 1.

**The recording's clock.** `local.py` writes `t0`, the clock's start to the millisecond, in the transcript's joined row; `check`'s times, `start` in the transcript, the time in `me.wav` and `them.wav` and [screen-steps](../screen-steps/tool.md) `mark` are all seconds on it. A recording from before 2026-12-13 has only `at`, to the second.

**The screen every minute** (Mårten, 2026-12-14, after the screen video stopped 22 minutes into a two-hour meeting). `local.py` saves a screenshot in `frames/` at least once a minute even when the screen has not changed, and the status row says `screen video recording` or `stopped`. If ffmpeg ends on its own, `local.py` writes an `error` row and goes on in `screen-<mm-ss>.mp4` at once (at most once in 30 s). The watch's filter must let the status row through, so the agent can check it every minute (Record Anything, Quiet while it runs).

**pause** and **resume** (Mårten, 2026-12-14, translated: "Can you pause the recording without having to stop it entirely?"). `pause <folder>` puts a file named `PAUSE` in the folder; `local.py` hands over what was said up to then, closes the screen video, writes a `paused` row and keeps nothing it hears or sees until the file is gone. `resume <folder>` removes it; `local.py` writes a `resumed` row with the pause's length and goes on, on the same clock. Both wait until the row has come and answer in one line: `Paused at 0:13: nothing is heard or seen until resume.` and `Resumed at 0:24 after 0:11.` The audio files get silence for the pause, so `them.wav`, `me.wav`, the transcript and `refine.py` keep one timeline. The screen video goes on in `screen-<mm-ss>.mp4`, named by the time it resumed (ffmpeg needs a few seconds to start, so its first seconds are missing), and no pictures are taken during the pause. `stop` while paused is fine; its line lists the video parts and `paused <m:ss>`, the sum the end row keeps. A recorder started before 2026-12-14 does not know `PAUSE`: `pause` says so after 10 s, and the way out is `stop`.

**stop** puts `STOP` in the folder, waits until the recorder has closed (up to `--timeout`, 150 s), and checks the files in one line: the length, `them.wav` and `me.wav`, `screen.mp4` by ffprobe, and the utterances in the transcript (or `no live transcript: <why>` when the model never loaded: the sound is whole, and `refine.py` writes the text), with `NOT WHOLE: …` and exit 1 when one is missing or unreadable. It never kills the recorder: that would break audio and video. `recorder.json` in the folder keeps the process id and the choices, `recorder.log` the recorder's output.

**A backend per operating system** (Mårten, 2026-12-13, translated: "the recording should have different tools depending on the operating system, or?"). The skill and the agent see only `start`, `check`, `pause`, `resume` and `stop`; `meeting_live.py` picks the backend by the platform. Windows: `backend_windows.py` (WASAPI loopback and ffmpeg's gdigrab through `local.py`; the devices from PortAudio and the registry, no COM). Any other system prints one line, `recording on macOS is not built yet`, and exits 2; macOS is its own point in the agents-quarters thread.

Tests: `python -m unittest discover -s agents/heim/tools/meeting-live` (the rule, reading me.md, the screen by name, a start and stop with a stand-in recorder, one that dies at once and one that writes no sound, `local.py` with a stand-in sound card and model that loads slowly or fails, the line on another system; `check` on a folder: the number in digits and words, heard in the transcript, by the level without one, sound without the number, no other microphone, a stopped recorder; `pause` and `resume` with a stand-in recorder that knows `PAUSE`, and on a folder with none running; and `start`, `check` and `stop` with `local.py` on a stand-in sound card whose headset is dead: the switch to the computer's array in the same folder with the sound before it kept, the level proof, a `screen-steps mark` on `me.wav`'s clock, and the number heard in a stand-in live transcript) and the same for `airlock` and `screen-steps`.

## Fireflies (only on explicit request)

Fireflies realtime goes straight to a jsonl file on the computer. The agent watches the file and gets new utterances about every 30 seconds.

```
Fireflies (socket.io) → live.py join (in the background) → ~/.heimai/live/<time>-<title>.jsonl → live.py watch → the agent
```

The stream and the watch are two processes. The watch can be restarted at any time without losing the meeting, and it continues where it stopped (`<file>.seen`).

## Configuration

**New computer:** run `powershell -ExecutionPolicy Bypass -File agents/heim/tools/meeting-live/setup.ps1` (with `-Preload` to also download and convert the models for the thorough transcript). It installs Python if it is missing, the packages, ffmpeg and, with Intel graphics, OpenVINO, and checks that the screens are found. Can be run again.

| What | Where |
|---|---|
| Fireflies language | **Multi-Language on every meeting** (Mårten, 2026-10-17), in the Fireflies settings: several languages in the same meeting, beta. The language cannot be set in the calendar invitation. |
| The Fireflies key | The Bitwarden item `Fireflies API Key`, the password field. Fetched at run time, never written to file. |
| Python packages | `python -m pip install "python-socketio[client]"` (once per computer). The local recording: `pyaudiowpatch faster-whisper numpy pillow`, and `ffmpeg` in PATH for the screen video (`winget install Gyan.FFmpeg`). The graphics card: see below. |
| The meeting file | `~/.heimai/live/` in the home folder, working material during the meeting, outside every repo so it is never committed. |
| The meeting archive | `communication/meetings/` at the level it concerns (the repo root for a client), with the index `communication/meetings.md`. The repo's `AGENTS.md` can name another place. |

The script: `agents/heim/tools/meeting-live/live.py`; in HeimAI-Dev, until the release, under `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/meeting-live/`.

## Actions

### Meetings in progress

```bash
FIREFLIES_API_KEY="$(bw get password 'Fireflies API Key')" python agents/heim/tools/meeting-live/live.py list
```

### Join (in the background)

The latest meeting in progress, or a specific one with `--id <id>`. Run with Bash `run_in_background`, since the process lives as long as the meeting:

```bash
FIREFLIES_API_KEY="$(bw get password 'Fireflies API Key')" python agents/heim/tools/meeting-live/live.py join --number 1
```

The output starts with `Connected to "<title>"` and `File: <path>`. The meeting's earlier utterances are written in first, so that the agent catches up.

**The join keeps itself alive.** If the connection to Fireflies drops and does not come back within 20 seconds, the join builds a new one in the same file and fills the gap from Fireflies' saved transcript. The watch shows `== The connection dropped, reconnecting ==` and `== Gap filled with N utterances from Fireflies ==`. No utterance is written twice.

**If the process has died,** continue in the same file instead of starting a new one:

```bash
FIREFLIES_API_KEY="$(bw get password 'Fireflies API Key')" python agents/heim/tools/meeting-live/live.py join --continue ~/.heimai/live/<file>.jsonl
```

### Watch

**Claude Code:** Monitor with the command below and `timeout_ms: 1800000`. Each output is a batch of new utterances. When the watch runs out after 30 minutes, it is started again with the same command.

```bash
python agents/heim/tools/meeting-live/live.py watch ~/.heimai/live/<file>.jsonl --every 10
```

The watch prints `== THE MEETING IS OVER: <reason> ==` and exits when Fireflies stops recording, and `== ERROR: … ==` if something goes wrong.

**Copilot and Codex** have no watch that wakes them. Read new rows with `transcript` when the person asks, or between every answer.

### The whole meeting as text

```bash
python agents/heim/tools/meeting-live/live.py transcript ~/.heimai/live/<file>.jsonl
```

### Local transcript, without a bot (default)

Listens to the computer's audio out, that is what the person hears, and the microphone, and transcribes locally with Whisper when the speaker pauses, in the same format. The audio never leaves the computer. No bot joins the meeting, so it works whoever sent the invitation and on whatever platform. With `--no-mic` only the computer's audio: videos, webinars, podcasts.

**The others should know about it.** A bot is visible in the meeting; the local transcript is not. Use it only when everyone in the conversation knows it is being transcribed, and never in private conversations that do not concern the work. If a conversation turns to something else, stop the transcript.

Whisper sometimes makes up text in noise and short sounds (".", "000", `<|nospeech|>`, made-up words). That is sorted out with the model's own measures of whether it was speech and how sure the words are; in the trial all 32 real utterances were kept. Windows. Swedish uses KB-Whisper, which is downloaded the first time (a few minutes). Run in the background and watch the file with `watch` as usual:

```bash
python agents/heim/tools/meeting-live/local.py ~/.heimai/live/<time>-local.jsonl --them "<the others>" --me "<the person>" --lang sv
```

`--lang auto` detects the language for each piece, for meetings that switch language.

Measured 2026-10-17 on a test computer (8 cores, no graphics card acceleration) with a Swedish voice message of 131 seconds:

| Model | Time against realtime | Swedish |
|---|---|---|
| `KBLab/kb-whisper-small` (`--lang sv`, default) | 0.17 | Best: names and words right |
| `small` (`--lang auto`) | 0.18 | Detects Swedish, but more errors |
| `medium` (`--lang auto`) | 0.49 | No better than KB-Whisper; with two audio sources close to realtime |

The figures apply to long pieces. **Every piece costs at least about 2 seconds**, since Whisper always computes on 30 seconds of audio: 2 s of audio takes 2.4 s, 8 s takes 2.7 s and 28 s takes 4.1 s (measured 2026-10-21). Many short pieces, like "ja" and "mm" (yes, mm) in the microphone, therefore eat the most time.

**Delay:** the audio is cut at pauses (0.5 s) and after 8 seconds at the latest (`--pause`, `--max`). Measured 2026-10-21 with four minutes of a real meeting through the speakers, with `--screen`: the first utterance 13 seconds after the start (the model was then loaded before), then text **8 seconds after the utterance began** (median), 12 for 90 % and at most 15. Counted from when the speaker stopped, it is 3–4 seconds. The speakers are told apart only as "the others" and "me".

```bash
python agents/heim/tools/meeting-live/local.py ~/.heimai/live/<time>-<title>.jsonl --no-mic --them "<the video>"
```

**The recording and the transcription run separately.** The audio is always written to file and never lost, however far behind the transcription is. The transcription runs in its own thread:

- What is waiting to be transcribed **is merged per speaker**, up to 25 seconds per piece, so that the transcription catches up by itself.
- **Echo is sorted out live.** When the speakers are heard in the microphone, the microphone's audio level follows the computer's audio up and down; such pieces are not transcribed as "me". In the trial with the computer's speakers, 28 of 67 echo pieces were sorted out, and in the Northwind meeting (headphones) only 1 of 59 real ones. With headphones there is no echo. `refine.py` removes the echo from its transcript afterwards.
- If the transcription is still more than `--max-lag` seconds (30) behind the speech, **it skips** the piece. The audio is still there, and the thorough transcript takes it.

**The status row.** After 10 seconds and then every minute, a row is written in the transcript, which the watch shows:

```
== Status 05:15: Others -20 dB, Nora -46 dB · text 3 s after the speech · 8 s echo from the speakers in the microphone ==
```

The audio level per channel shows that sound is coming in (0 dB is full, below -60 more or less silent, -90 or `no audio` when nothing is playing). Speech from the meeting lies around -20 dB in the computer's audio; the microphone around -45 when the person is silent. With the status row after 10 seconds, the agent can say "your audio ✓, the computer's audio ✓" without waiting for an utterance: the computer's audio shows only when something is playing, so ask the person to say something or play something short if that channel is silent. "text N s after the speech" is how far behind the transcription is. If it says seconds were skipped, the computer cannot keep up. `audio blocks dropped` means the sound card had to wait for the program and dropped a piece (about 0.1 s per block); a few per minute is harmless. Read the status row instead of the file sizes: Drive for desktop does not show new sizes until the file is closed.

**Windows must not throttle the process.** A process an agent started in the background, while a video meeting has the foreground, can be throttled by Windows (EcoQoS). `local.py` turns that off for itself, and the screen video runs at a lower priority than the transcription.

**The computer must cope with the meeting too.** Whisper gets three of four cores (`--threads 3`): as fast as four, and one core is left for the audio, the video and the meeting app. With all four, the playback in the speakers stuttered during a trial. Measured 2026-10-21 with 90 seconds of meeting audio in the speakers (processor on average):

| What runs | Processor | Dropped |
|---|---|---|
| Only the playback | 17 % | – |
| Recording and live transcript | 43 % | no audio blocks |
| Plus screen video (`--screen`) | 49 % | 1 microphone block |

So the screen video costs little: 5 frames per second takes a third of a core, and most of it is the screen capture itself (2736×1824), not the encoding. Hardware encoding (`h264_qsv`) saved only a fifth and is not used; 2 frames per second halves the cost if that should be needed.

### Recording: audio, screen and a thorough transcript afterwards

Everything in one folder: the live transcript, the audio per channel and, with `--screen`, the screen as video and a picture when the screen changes. The skill [recording](../skills/recording/SKILL.md) describes the flow.

```bash
python agents/heim/tools/meeting-live/local.py --list-screens
python agents/heim/tools/meeting-live/local.py --dir "<the recording's folder>" [--monitor <n>] --them "<the others>" --me "<the person>"
```

**Choosing a screen.** `--list-screens` lists the connected screens in real pixels, for example `1. Surface Panel (\\.\DISPLAY1): 2736x1824 (main screen), position 0,0`. Use it when the skill asks which screen to record. `--monitor <n>` records only that screen, both video and pictures (and turns on `--screen`). `--screen` without `--monitor` takes all screens as one picture. No screen: neither `--screen` nor `--monitor`.

**Only part of the screen** (Mårten, 2026-10-31: a smaller film): `--region left,top,width,height` as fractions of the screen, for example `--monitor 2 --region 0,0,0.5,0.5` for the top left quarter. Applies to both video and pictures.

**Choosing a microphone:** `meeting_live.py start` chooses it by the rule and passes it as `--mic`. Run by hand, `local.py` takes `--mic <part of the name>`, for example `--mic Surface`, otherwise Windows' default microphone. If the status row shows -90 dB for the microphone, it is silent or muted: switch (2026-10-31: the camera microphone in the screen gave no sound). `meeting_live.py check` switches by itself when the person's number is not heard, in the running recording (a file named `MIC` holding part of the new one's name, which `local.py` reads like `STOP`).

| File | Content |
|---|---|
| `transcript.jsonl` | The live transcript, with a row `{"event": "frame", "file": …}` for each new picture and a status row every minute |
| `them.wav`, `me.wav` | The audio per channel, 16 kHz. As long as the recording: silence is filled in by the clock, also when nobody says anything. The time in the file is the same as `start` in the transcript and the time in the pictures' names |
| `screen.mp4` | The screen, 5 frames per second, 1080 p (`--screen` or `--monitor`) |
| `frames/<mm-ss>.jpg` | A picture when the screen has changed, checked every five seconds (`--screen`) |
| `recorder.json`, `recorder.log` | `start`'s choices and the recorder's process id (with the microphone now in use and `tried`, after `check` switched), and the recorder's output |
| `check.json` | The number `check` gave last and when, on the recording's clock |
| `steps.jsonl` | The step log, by [screen-steps](../screen-steps/tool.md) `mark` |

- **Stop** with `meeting_live.py stop <folder>`, which puts a file named `STOP` in the folder and waits. Then audio and video are finished properly; a process that is killed hard leaves them broken.
- **The sound before the model** (2026-12-13; Record Anything, Start step 4): `local.py` opens the audio and the screen and writes them from the first second, and loads the speech model in the transcription's thread; what is said meanwhile is transcribed when the model is in (or, more than `--max-lag` behind, by `refine.py`). When the model cannot load (on 2026-12-13 the model cache was a junction to a disconnected disk), the recording goes on: one line in the output and an `error` row in the transcript, `no live transcript: <why>; the thorough transcript afterwards with refine.py`.
- **The computer is kept awake** during the recording, so it continues when nobody touches the computer. If the lid is closed, Windows follows the setting for the lid.
- **Ask before the thorough work** (Mårten, 2026-12-07; record-anything 0.5.0): when the recording has stopped, nothing runs by itself. The agent asks once, keep the recording only or a deep analysis, with a proposal and one reason ([Record Anything, Stop](../../skills/record-anything/SKILL.md#stop)). `refine.py` and the steps after it run only on a deep analysis; keep-only leaves the folder and the live transcript as they are, and `refine.py` can be run on the folder later.
- **The thorough transcript** afterwards (on a deep analysis): a larger model, the whole audio in one pass, a more thorough search, and the echo from the speakers removed by comparing the channels. It writes `final.jsonl`, which `archive` takes:

```bash
python agents/heim/tools/meeting-live/refine.py "<the recording's folder>" [--model KBLab/kb-whisper-medium]
```

KB-Whisper medium is downloaded the first time (about 1.5 GB). Without graphics card acceleration it takes about half the conversation's length per channel.

#### The graphics card (Intel graphics via OpenVINO)

**NVIDIA cards (2026-10-23, not tried yet):** `local.py` and `refine.py --device auto` use faster-whisper on CUDA (float16) when an NVIDIA card is present, before the Intel graphics. `setup.ps1` installs cuBLAS and cuDNN 9 as pip packages. Check on the first computer with an NVIDIA card that `ctranslate2.get_cuda_device_count()` is greater than zero; if the DLL files are not found, add `site-packages/nvidia/*/bin` to PATH.

`refine.py --device auto` (default) uses the Intel graphics when present, otherwise the processor. `--device gpu` or `--device cpu` forces one of them; `--first <seconds>` and `--out <file>` are for measuring without overwriting `final.jsonl`.

| What | Where |
|---|---|
| Packages | `openvino-genai`, and once for the conversion `optimum-intel[openvino]` |
| Models | `~/.venvs/models/<model>-ov` (fp16, for example `kb-whisper-small-ov` from 2026-10-14) is used first, otherwise `<model>-int8-ov`, which `refine.py` converts by itself the first time |
| Compiled kernels | `cache/` in the model folder (`CACHE_DIR`), so that the next start takes a few seconds |
| Media files with times per word | [meeting-live/ov_transcribe.py](meeting-live/ov_transcribe.py): videos and audio files, the whole file in one call, with `<id>.words.json` |

The speech detection (VAD) is still done by faster-whisper, and only the speech is sent to the graphics card, in pieces of at most 28 seconds. A meeting recording has long silent stretches filled with zeros, and in them Whisper otherwise makes up text. `ov_transcribe.py` sends the whole file, which works for videos without such silence.

Measured on a test computer (Intel Iris Xe):

| Model and device | Audio | Time against realtime |
|---|---|---|
| KB-Whisper small, fp16, the graphics card (2026-10-14) | Three YouTube videos, 18–33 min | 8.0–8.9x |
| KB-Whisper medium, int8, the graphics card (2026-10-23) | Five minutes of a meeting, the others' channel | 3.7x, while the processor was running another transcription at the same time |
| KB-Whisper medium, int8, the graphics card (2026-10-23) | The same five minutes, the microphone (mostly silence) | 11.1x |
| KB-Whisper medium, int8, the processor | Meetings | about 2x |

**Lesson (2026-10-23):** the OpenVINO path was built 2026-10-14 but lay only in a temporary work folder and in `~/.venvs`, and was therefore rebuilt nine days later. Code that works goes into this repo the same day. It first prints how much of each audio file has sound (`them.wav: 19:13 long, sound in 4:39 of it`); if that is much less than the recording's length, audio has been lost. `final.jsonl` gets the recording's end time and length, so that `archive` writes the right time in the header and the length in the index.

#### Lessons from the Northwind meeting 2026-10-21

The first real meeting with `--screen` (19 minutes, Teams) gave only the first 4.5 minutes. The causes, which are now fixed:

1. **The transcription and the recording ran in the same loop.** During the meeting the transcription took about three times longer than the audio (Teams, the screen video and many short pieces from the microphone). While the loop was transcribing, the audio stayed in memory, and at the stop it was thrown away: 15 minutes of audio were never written to file. The live transcript therefore came about once a minute and fell further and further behind. It could not be noticed during the meeting.
2. **The model was loaded after the audio had started recording,** so the first 25 seconds of audio landed before the clock's start: negative times at the beginning. After that the time was computed from the clock minus the audio that was waiting, and went wrong when audio was missing.
3. **`final.jsonl` had no end time,** so `archive` wrote "11:08–11:08" and left the length empty.

The rest of that meeting cannot be recovered: the audio after about 4:40 was never written to disk, and the screen video has no sound.

### Archive

After the meeting: the whole meeting to the repo's meeting archive, joined from all the files that belong to the meeting (several connections, a new recording in the right language, the local backup). The finished transcript is fetched from Fireflies when there is one, since it is cleaner than the live transcript; otherwise the live transcript is used.

```bash
FIREFLIES_API_KEY="$(bw get password 'Fireflies API Key')" python agents/heim/tools/meeting-live/live.py archive ~/.heimai/live/<file>.jsonl [<file>.jsonl …] --out communication/meetings --lang sv --title "<the meeting's name>"
```

`--media <the media folder>` writes where audio and video are in the transcript's header and in the index. It writes `communication/meetings/<date>-<title>.md` and adds a row to `communication/meetings.md` (date, meeting, length, Fireflies id, transcript, summary). The summary column is filled in once the summary is written. `--out` is the folder, and the index lies next to it with the folder's name. If `--out` ends in `.md`, it is the transcript's file name, and the index belongs to the file's folder. `--lang sv` writes the archive's labels in Swedish (the language of the meeting); the default is English. Fireflies' finished transcript can take a few minutes after the meeting; `--no-fetch` archives the live transcript at once.

### End

Stop the background process. The join writes an end row by itself when the meeting is no longer running in Fireflies (checked every minute).

## File format

One row per event, in order:

```json
{"event": "joined", "title": "…", "meeting_id": "…", "participants": ["…"], "at": "…"}
{"n": 1, "start": 3.2, "speaker": "Anna", "text": "…", "seed": true}
{"n": 2, "start": 61.0, "speaker": "Nora", "text": "…", "id": "<chunk_id>"}
{"event": "reconnecting", "at": "…"}
{"event": "filled", "count": 4, "at": "…"}
{"event": "ended", "reason": "…", "at": "…"}
```

`seed: true` is utterances from before the connection, `fill: true` utterances that filled a gap. `start` is seconds from the start of the meeting.

The local transcript also has its channels and the clock's start in the joined row (`t0`, since 2026-12-13), status rows, a row when `check` switched the microphone, and the length in the end row:

```json
{"event": "joined", "title": "Local transcript (KBLab/kb-whisper-small)", "participants": ["Others", "Nora"], "channels": {"them": "Others", "me": "Nora"}, "at": "2026-12-13T21:05:00", "t0": 1797019500.123}
{"event": "status", "start": 75.1, "levels": {"Others": -20, "Nora": -45}, "lag": 3, "skipped": 0, "echo": 8}
{"event": "microphone", "start": 52.3, "device": "Microphone Array (Realtek High Definition Audio(SST))"}
{"event": "ended", "reason": "stopped", "at": "…", "duration": 253.4}
```

Recordings made before 2026-11-14 have the Swedish values: the speaker "De andra" (the others) and "Jag" (me) by default, and the reasons "stoppad" (stopped) and "grundlig utskrift" (thorough transcript). Nothing reads these values, so old and new files work alike.

## Errors

| What happens | Say and do |
|---|---|
| Bitwarden is locked | "Unlock Bitwarden: `bw unlock`, and paste BW_SESSION." Pass it in the environment per command, never save it. |
| `No meetings in progress` | "Fireflies is not recording right now. Start the recording, and I will join in 30 seconds." |
| `auth failed` | The key is wrong or has expired. Check the Bitwarden item. |
| `Package missing` | Install `python-socketio[client]` and join again. |
| The background process ends unexpectedly | Read its output and continue in the same file with `join --continue <file>`. |
| The status row shows `no audio` or below -60 dB for a channel | Wrong device or a muted microphone. Stop and start again with the right device. |
| The status row shows that seconds were skipped | The computer cannot transcribe live in time. The audio is recorded anyway; the thorough transcript takes it. Headphones instead of speakers reduce the work. |
| The text is incomprehensible or in the wrong language | Fireflies has the wrong language setting. Say so at once, start the local backup, and ask the person to change the language in Fireflies (that gives a new meeting id; join that too). `archive` includes all the parts. |

The delay from speech to file is a few seconds (Fireflies' speech recognition), plus the watch's interval.

## Not available

**The agent cannot speak in the meeting.** There are two ways if it is needed, so that it does not have to be investigated again:

| Way | How | Suits |
|---|---|---|
| Virtual audio cable | Text to speech into a virtual microphone: VB-Cable and VoiceMeeter (Windows), BlackHole and Loopback (Mac). The person chooses the cable as microphone, and the agent speaks in the person's place. Cheap but fragile. | Own use |
| Our own meeting bot for Google Meet | To be built (decision 2026-10-21): joins as a visible participant with its own microphone. Replaces the idea of a bought meeting bot (Recall.ai, Meetstream.ai). | When a visible participant is needed |

The audio cable is enough for own use until the Meet bot exists.
