---
name: idun
source: heim
for: [idun, onboarding, governance, manage-capabilities, storage-audit]
---

# Idun's dependencies

What must be on the computer, and approved once when Idun is woken in a Heim, so her tools run without asking. `machine check` shows what is missing.

| Needs | For | Check |
|---|---|---|
| Python 3.10 or later | every Idun tool | `python --version` |
| PyYAML | reading floor plans and front matter (`capability-catalog`, `capability-lint`, `heim-status`, the governance tools) | `python -c "import yaml"`; install with `python -m pip install pyyaml` |
| git | committing, `governance-diff --rev`, cloning Heims | `git --version` |
| The GitHub CLI, signed in through the browser | creating the person's own Heim, invitations, adding a person, the access maps | `gh auth status` |
| The Bitwarden CLI and its holding window | any key a setup needs ([bitwarden](../skills/bitwarden/SKILL.md)) | the bitwarden tool's own check |

**Permissions** the host should allow in the Heim, so the work does not stop for a click: reading the whole Heim; running `python agents/heim/tools/{heim-status,capability-catalog,capability-lint,handover-audit,governance-diff,aivss-score,machine,heim-floor}/*.py`, which only read; running `heim-scaffold`, `governance-init` and `governance-finalize` without `--yes` (they only show). Ask every time: the same three with `--yes`, `gh repo create`, `gh api -X PUT` or `-X PATCH`, any install command, and any sync or push into another repo. `heim-sync` writes these into the host's settings when Idun is woken.
