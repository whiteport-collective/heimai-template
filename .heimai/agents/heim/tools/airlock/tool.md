---
name: airlock
source: heim
type: script
status: where and new built (2026-12-13); list, release, clean and forget specified, not built
description: Keeps every recording on the person's own computer and is the only way out of it. Raw recordings live in a local folder that is never synced or in a repo; nothing leaves until it has been washed (redacted, private spans removed, the transcript cleaned) and a receipt says what was removed. Runs on the person's computer.
used_by: [record-anything, tutorial-anything, usertest-anything, feedback-anything, bugreport-anything]
apps: [ffmpeg]
version: 0.1.0
---

# Tool: airlock

A recording can hold anything that was on the screen or said in the room: keys, passwords, faces, other people's messages, talk that was never meant for anyone else. So recordings stay on the computer they were made on, always (Mårten, 2026-11-11). They are analyzed there, and only what has been washed goes anywhere else: a repo, the Open Glass, cloud storage. This is the exception to decision 28: large files go to cloud storage, recordings never do.

The airlock has one door in (a recording starts in it) and one door out (`release`). Everything between, the analysis by [screen-steps](../screen-steps/tool.md), happens inside.

The script: `airlock/airlock.py`, Python 3, with no packages. **Built: `where` and `new`** (2026-12-13), with the check below; `list`, `release`, `clean` and `forget` are not built yet. `meeting-live start` calls `new` itself (it imports `airlock.py`), so the recording lands in a checked folder without a second command. Tests: `python -m unittest discover -s agents/heim/tools/airlock`.

## Where the recordings live

**Default: `Heim Recordings` in the person's Videos folder.**

| System | Default |
|---|---|
| Windows | `<Videos>\Heim Recordings`, from the known folder (`[Environment]::GetFolderPath('MyVideos')`), usually `C:\Users\<user>\Videos\Heim Recordings` |
| macOS | `~/Movies/Heim Recordings` |
| Linux | `$XDG_VIDEOS_DIR/Heim Recordings`, else `~/Videos/Heim Recordings` |

The folder is saved as `recordings:` in the per-computer file. The person can choose another local folder.

**Checked at every start, not only the first time.** The folder is refused when it, or any folder above it, is:

- synced by a cloud client: OneDrive (including Windows moving Videos into OneDrive with "back up folders"), Google Drive, Dropbox, iCloud Drive, Box, or a network drive
- inside a git repo
- on removable media (except `recordings_archive:`, see the [guardrail](../../guardrails/recording.md))

Refused means: no recording starts. The tool says why in one line and proposes `<home>/Heim Recordings` instead.

## Commands

| Command | Does |
|---|---|
| `where` | Prints the recordings folder after checking it, and whether it came from `recordings:` or the default, or why it is refused (built) |
| `new <title>` | Creates `<date>_<time>-<title>/` in the folder (`2026-12-13_21-05-demo-4`; the title in lower-case ASCII, å to a; `-2` when it exists) and prints its path, for meeting-live to record into (built) |
| `list` | Every recording: date, title, length, size, and what has been released from it |
| `release <dir> <files…> --to <destination>` | The only way out. See below |
| `clean [--older-than <days>]` | Lists recordings for deletion with what was released from each; deletes only on the person's yes, never by itself |
| `forget <dir>` | Deletes one recording entirely, for example when a test participant asks. Asks first |

## Bringing recordings home

Recordings that landed in a synced folder before the airlock existed are brought home with `bring-home.py` beside this file (built and run 2026-11-21, when a Google Drive folder of recordings went to a local archive disk):

```
python bring-home.py --src "<the synced folder>" --dest "<the folder in recordings_archive: in ~/.heimai/me.md>" --delete
```

Folder by folder, it reads each file once, hashes it while writing, reads the copy back and compares. Only a folder where every file matches is removed at the source (on Google Drive it goes to the trash for 30 days), and a `.bring-home.json` with every file's size and SHA-256 is left in the copy. It waits while the cloud client's cache disk (`--cache-drive`, C: on Windows) has less than `--min-free-gb` free, and can be run again: folders already home are skipped. `--only <folder>…` tries it on a few first.

## Release

`release` lets a file out only when all of these hold:

1. **It was made by screen-steps** (`redacted/`, `export`, a clip, a report), never a raw file: no `screen.mp4`, `*.wav`, `frames/`, `transcript.jsonl` or `final.jsonl` from the recording itself.
2. **It has a redaction record** in `redactions.json`, and nothing in it comes from a private span in the log.
3. **A second check passes:** OCR runs again on every picture and the secret patterns run again on every text. A hit stops the release and names the file and the place.
4. **Text is clean:** transcripts and quotes are run through the same patterns; names are replaced as the skill says (User n in a user test).

Then it copies the files to the destination and writes a receipt.

## The receipt

`releases.jsonl` in the recording's folder, one line per release, and the same summary for the commit message:

```json
{"at": "2026-11-11T14:02", "to": "heimdocs/04-projects/open-glass/guides/images/example-bot/", "files": 9, "redacted": {"token": 2, "email": 1, "taskbar": 9}, "skipped_private": 1, "check": "passed"}
```

## Guardrail

`guardrails/recording.md`: unwashed material never leaves the computer.
