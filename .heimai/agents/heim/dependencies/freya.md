---
name: freya
source: heim
for: [freya, ux-design, ux-scenarios, folder-presentation, feedback-anything, usertest-anything]
---

# Freya's dependencies

What must be on the computer, and approved once when Freya is woken in a Heim, so her tools run without asking.

| Needs | For | Check |
|---|---|---|
| Python 3.10 or later | every Freya tool | `python --version` |
| PyYAML | `tools/scenario-index/index.py` (it reads the impact map) | `python -c "import yaml"`; install with `python -m pip install pyyaml` |
| A browser the agent can drive | showing the working draft and looking at a built page; the person and Freya see the same page | the Heim's browser tool |
| ffmpeg, and what `tools/meeting-live/` needs | recorded feedback rounds and user tests ([Record Anything](../skills/record-anything/SKILL.md)) | `ffmpeg -version`; the meeting-live tool file |

`token-extract` and `feedback-round` need only Python. `token-extract` reaches the network only when it is given a URL.

**Permissions** the host should allow in the Heim, so the work does not stop for a click: reading the brief, the impact map and the design system; reading and writing the projects' `07-design/` and `tasks/`; running `python agents/heim/tools/{scenario-index,sketch-preview,token-extract,feedback-round,project-log,heim-floor}/*.py`; serving a sketch preview locally (`python -m http.server` in its folder) to show it; `git add` and `git commit` in the Heim. `heim-sync` writes these into the host's settings when Freya is woken (story 5.6).
