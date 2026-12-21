---
tool: machine
used_by: [idun]
skills: [onboarding]
needs: Python 3.10+ (the check itself runs on any Python 3); Homebrew on a Mac and winget on Windows for `install`
version: 0.1.0
---

# machine

Checks which programs a Heim needs are on this computer, and says how to install the rest; and installs what the tools of a set of agents name in their `packages:`, which is how the installer sets up what the person wants Heim for ([heim-install](../heim-install/tool.md), the `tools` step; HeimAI-Dev's warm-welcome PRD, story 1.7).

## Commands

```bash
python agents/heim/tools/machine/machine.py check [--json]
python agents/heim/tools/machine/machine.py packages --agents viska[,mimir] [--from <agents folder>] [--system mac|windows] [--check] [--json]
python agents/heim/tools/machine/machine.py install --agents viska[,mimir] [--from <agents folder>] [--dry] [--json]
```

`check` checks git, the GitHub CLI, Python (3.10 or newer: every Heim tool needs it), PyYAML, and, as optional, Node.js 18 or newer and VS Code. For each one missing or too old it prints the install command for this system. Exit code 1 when a required program is missing, 0 otherwise. `--json` gives `{"schema": "heim-machine/1", "system", "programs": [{"program", "found", "ok", "required", "minimum", "install"}]}`.

`packages` lists what the agents' tools name for the system, in order and each once (`--check`: which are on this computer); `install` installs the missing ones one at a time, each checked after, and stops at the first that fails. `--from` is the agents folder (HeimAI's `agents/`, or HeimAI-Dev's `delivery/agents/`); without it, the one this tool lies in.

## Packages

A tool whose `needs:` names a program carries `packages:` beside it, one flow list per system; rule-check's `packages-missing` reports a tool naming ffmpeg, ffprobe, ExifTool, Adobe DNG Converter or faster-whisper without it.

```yaml
needs: Python 3.9+, ffmpeg, faster-whisper ...
packages:
  mac: [brew:ffmpeg-full!link, venv:whisper:faster-whisper, venv:whisper:av<17]
  windows: [winget:Gyan.FFmpeg, pip:faster-whisper, pip:av<17]
```

| Spec | Installs | Checked with |
|---|---|---|
| `brew:<formula>` | `brew install`; with `!link` after it, also `brew link --force --overwrite` (a keg-only formula such as `ffmpeg-full`, which has the `drawtext`, `subtitles` and `ass` filters Homebrew's `ffmpeg` lacks) | `brew list --versions` |
| `cask:<cask>` | `brew install --cask`, in a Terminal window of its own when the installer runs it, since a cask's package asks for the computer's password | `brew list --cask` |
| `winget:<id>` | `winget install --id <id> -e` | `winget list --id <id> -e` |
| `pip:<requirement>` | `pip install --user`, `--break-system-packages` where PEP 668 refuses (Homebrew's Python) | `pip show` |
| `venv:<env>:<requirement>` | Into `~/.venvs/<env>`, made on the first Python of 3.13, 3.12, 3.14, 3.11 found (installing `python@3.13` on a Mac when none is): faster-whisper's onnxruntime had no wheel for 3.15 (a Mac, 2026-12-15) | `pip show` in the venv |

What a set of agents brings is found by following the front matter as heim-sync does: an agent's `workers`, `skills`, `tools` and `apps`, a skill's `workers`, `tools` and `apps`, a worker's `skills` and `tools`, a tool's and an app's `tools`; `heim/` references are heim's, another source's are not followed. Film and photo (Viska) on a Mac gives what the Mac got by hand on 2026-12-15: `ffmpeg-full`, exiftool, Adobe DNG Converter, numpy, rawpy, Pillow and OpenCV, and faster-whisper with PyAV below 17 in `~/.venvs/whisper`.

## Installing

| Program | Windows (winget) | Mac (Homebrew) |
|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` |
| GitHub CLI | `winget install --id GitHub.cli -e` | `brew install gh` |
| Python | `winget install --id Python.Python.3.12 -e` | `brew install python` |
| PyYAML | `python -m pip install pyyaml` | `python3 -m pip install pyyaml` |
| Node.js | `winget install --id OpenJS.NodeJS.LTS -e` | `brew install node` |
| VS Code | `winget install --id Microsoft.VisualStudioCode -e` | `brew install --cask visual-studio-code` |

- After an install on Windows a new terminal may be needed before the program is found.
- **On a Mac,** `python3` is often Apple's own 3.9 even after `brew install python`. Homebrew's wins only when Homebrew comes first in the path: ask, check that the line is not already in `~/.zprofile`, then add `eval "$(/opt/homebrew/bin/brew shellenv)"` (`/usr/local/bin/brew` on an Intel Mac) and open a new terminal. `which python3` should then show Homebrew's.
- **A Mac without Homebrew:** ask before installing it, with the command from brew.sh.

## Git identity

```bash
git config --global user.name "<Name>"
git config --global user.email "<email>"
```

The dev root, where the repos live, is `C:/dev` on Windows and `~/dev` on a Mac or Linux unless the person has another; it is written in the per-computer file (`heim-setup write-computer-file`).
