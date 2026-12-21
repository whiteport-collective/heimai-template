---
tool: heim-install
used_by: [idun]
skills: [onboarding]
tools: [machine, heim-sync]
guardrails: [scripted-install]
needs: Node 18+ (the only thing before it; npx heimai installs the rest); Python 3.10+ for install.py, which the Node part installs on a clean computer, standard library only. What it installs, it installs itself: Homebrew on a Mac, Python, git, the GitHub CLI, PyYAML, the Bitwarden CLI when the person takes Bitwarden, and what the person wants Heim for
version: 0.3.4
status: published on npm as heimai 0.3.2 (2026-12-20, on Mårten's word, under his npm account); firstrun.heimai.org still shows the older way until its new page is deployed
---

# heim-install

Installs Heim on a computer as one script the agent follows (decision 46): from the person's own sentence, "Run npx heimai", to their Heim in the glass, with what they want Heim for installed. Each step knows whether it is done, does the agent's part, and says which screen to show and which one thing the person does. The design and why: HeimAI-Dev's `04-projects/warm-welcome/install.md` and its PRD, `warm-welcome/prd/prd.md`, Epic 1. The agent's loop: the [onboarding skill](../../skills/onboarding/SKILL.md#install-from-one-command). The rule that the agent adds nothing of its own: [scripted-install](../../guardrails/scripted-install.md).

In HeimAI-Dev, until the release, the folder is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/heim-install/`.

## The way in

```
npx heimai
```

The person installs Node and says "Run npx heimai" to Claude; Claude runs the command, which is the person's own and not a fetched page's (Claude runs no script a page asks for, found on a clean Mac, 2026-12-15). The npm package `heimai` lives in [npm/](npm/): `bin/heimai.mjs` (Node 18+, no dependencies) and, copied in by `build.mjs` at `npm pack`, `install.py`, [screens.json](screens.json), the [machine](../machine/tool.md) tool's `machine.py` and firstrun's locales. Nothing is fetched and run from a web page.

- **The Node part** does what must happen before Python exists, with the same screen lines: the welcome, Homebrew on a Mac (its installer in a Terminal window of its own, where the person types the computer's password; then its `shellenv` line in `~/.zprofile` and `~/.zshenv`, since Claude Code's shell reads no login file) and Python (Homebrew's, or winget's for the user only; never Apple's `/usr/bin/python3`, which on a clean Mac offers the developer tools, nor the Store's alias). It keeps the welcome's yes in the same `state.json` as install.py. Once Python, and Homebrew on a Mac, are there, every call goes to `install.py`, with Homebrew's folders on its PATH and the person's language in `HEIM_LANG`.
- **No permission rule is written** (story 1.2). Git, the GitHub CLI and the package managers run inside the installer's own process, and the pages the person acts on (`open`) are opened by the installer in their own browser. The person allows `npx heimai` once, in Claude Code's own prompt, with *Yes, and don't ask again*, which writes `Bash(npx heimai *)`: the form Claude Code's [permissions page](https://code.claude.com/docs/en/permissions) gives (read 2026-12-15: a trailing ` *` after a space also matches the bare command, the dialog writes the space-separated form, and `PowerShell(npx heimai *)` has the same shape). `install.ALLOW_RULE` holds it; the tests check that every `run` in every preset is `npx heimai …`.
- `HEIM_RUN` replaces `npx heimai` in what the screen lines print (a trial from a checkout: `node <folder>/npm/bin/heimai.mjs`), `HEIM_FIRSTRUN` the pages' address, `HEIM_DEV_ROOT` the dev root, `HEIM_SOURCES` heim-sync's and the machine tool's sources, `HEIM_LANG` the language.

## Commands

```bash
npx heimai [--json]                              # the start: the loop rules, then the first screen (FR1)
npx heimai next [--json]                         # the first step not done: its screen and what to run
npx heimai do <step> [options] [--json]          # the agent's part of a step; a screen line per change
npx heimai status [--json]                       # every step and whether it is done
npx heimai --sim <state.json> person <step>      # simulation: the person's part
npx heimai --sim <state.json> walk [--md <file>] # simulation: the whole flow at once
```

`python install.py …` takes the same commands, for the tests and a checkout.

| Option | |
|---|---|
| `--sim <file>` | A made-up computer read from a JSON state file instead of the real one; actions change the file. The presets are in [states/](states/) |
| `--auto-person` | Simulation: the person's part happens at once. Without it, a step that waits for the person waits until `person` is run (`--wait` seconds, 300 by default) |
| `--dry` | Reads the real computer and changes nothing; `do` lists what it would run |
| `--dev-root <folder>` | Where the repos live: `C:/heim` on Windows, `~/heim` elsewhere (decision 48), or the `dev_root` an existing `~/.heimai/me.md` names, which is kept |
| `--pages <url>` | The base of the information screens, `https://firstrun.heimai.org/` by default |
| `do welcome --yes` / `--no` | Start, or not: a no installs nothing |
| `do purpose --for <a,b>` | What Heim is for: `personal`, `media`, `projects`, `lighthouse`, comma-separated, or `none`; earlier answers (`film-photo`, `development` and 0.2.0's benefits) still count as their choice |
| `do bitwarden --account has\|new` / `--server com\|eu` / `--skip` | Whether there is an account (not asked when the app is on the computer); the server, bitwarden.com or bitwarden.eu (not asked when the CLI already has one); skip for now |
| `do github --user <name>` / `--new` / `--has-account` | Their username, checked on GitHub / they have none yet (the sign-up opens) / they have one but not its name at hand |
| `do heim --existing <owner/repo>` / `--new` | A Heim found on GitHub is theirs, and is cloned / a new one beside those found |
| `do heim --name "<Name>" --language <code>` | The name for a new Heim's floor plan, by default the one on GitHub; the language for the per-computer file `~/.heimai/me.md`, the one the agent speaks with the person. Every `heim` screen's run carries `--language <language>` for the agent to fill (the sandbox run, 2026-12-13: a Swedish person on an English computer got `language: en`, HEI-330); left out or not a two-letter code, it is the computer's (`HEIM_LANG`, then `LANG`) |
| `do glass --seen` / `--missing` | The person sees their Heim in the glass / they do not: an error for the agent, whose fix asks `gh api /user/installations` first (HEI-125) |
| `do move-in --yes` / `--no` | Move the person's information in now, handed to Idun, or later |

## The screen line

Every command prints JSON lines with `--json`; the last line is where the flow stands.

```json
{"schema": "heim-install/1", "step": "github-auth", "state": "github-auth-you",
 "page": "https://firstrun.heimai.org/#github-auth-you?code=WDJB-MJHT",
 "say": "GitHub's page opens in your browser and asks for a code: the code Claude shows you, WDJB-MJHT.",
 "you": "Enter the code Claude shows you, WDJB-MJHT, on GitHub's page in your browser, then click Authorize.",
 "open": "https://github.com/login/device", "code": "WDJB-MJHT"}
```

| Key | |
|---|---|
| `step`, `state` | The step, and the screen: one of `SCREENS`, `done` when the glass takes over, or `error` |
| `page` | The screen to show in the built-in browser, the state in the hash (with `?code=` at `github-auth-you`, so the page shows the code large); the glass at `done` |
| `say` | What the agent says, one line: the first screen in the person's language (firstrun's locales), the rest in English, which the agent says in theirs |
| `you` | The one thing the person does now (FR5) |
| `open` | Where they do it (GitHub's sign-up and device page, Bitwarden's sign-up, the glass), opened by the installer in the person's own browser when `do` prints it (FR8); the agent never opens it |
| `code` | GitHub's one-time code, on the page large and on the `you` line |
| `ask` | The one question to ask the person; its answer fills `<username>` in `run`, picks one of `choices`, or gives the `value`s of `options` for `<purposes>` |
| `run` | The one command to run next, exactly as printed: always `npx heimai …`, with `<language>` filled with the code of the language the agent speaks with the person (`sv`, `en`) |
| `choices` | Instead of `run` where the answer decides: `[{"answer": "yes", "run": "…"}, …]` |
| `options` | With `run`, where several answers may be chosen (what Heim is for): `[{"answer": "film, video and social media", "value": "media"}, …]` |
| `error`, `fix` | What went wrong and how to fix it; exit code 1 |

The loop rules the first call prints, and the Node part's own screens, are in [screens.json](screens.json), read by both parts.

## The steps

| Step | Done when | `do` |
|---|---|---|
| `welcome` | The person said yes | What Heim does for the person and whether to start, from firstrun's locales (`welcome.why`, `agent.about`, `agent.plan`, `agent.ask`) |
| `homebrew`, `python` | Homebrew (a Mac) and Python 3.10+ are found | The Node part's ([npm/bin/heimai.mjs](npm/bin/heimai.mjs)); install.py only simulates them, and stops with an error when asked to do them for real |
| `purpose` | The answer is remembered | Remembers what Heim is for; each choice maps to its agents (`PURPOSES`: personal productivity to ivonne, film, video and social media to viska, projects with others to saga, freya, mimir and idun, a Lighthouse to none, set up from its own guide), and the installation wakes them in the Heim. An agent no source gives everyone yet (`NOT_YET`: Ivonne, until the alexexample channel) is kept in the answer, not woken, and the last screen says so (Mårten, 2026-12-20) |
| `permissions` | The dev root exists | Makes the dev root. Nothing else: no rule in Claude Code's settings, no launcher |
| `programs` | git, the GitHub CLI and PyYAML are found (also in winget's and Homebrew's folders, since the agent's PATH was read before the install) | One program at a time, each checked after; on Windows a `programs-you` screen per program for the admin prompt. PyYAML with `pip install --user`, `--break-system-packages` where PEP 668 refuses, then the user site added to the running script |
| `bitwarden` | `bw status` is locked or unlocked, or the person skipped it | Finds the Bitwarden app (`/Applications/Bitwarden.app`, `~/Applications`; `%LOCALAPPDATA%\Programs\Bitwarden`, `%PROGRAMFILES%\Bitwarden`) and the CLI; asks whether there is an account unless the app is there, and the server once unless the CLI has one; installs the CLI, sets the server with `bw config server` before `bw login`, opens `bw login` in a window of its own and waits up to 30 minutes. The `you` line says "log in" to a person with an account, and opens the chosen server's sign-up only for a new one (FR6). Every program the script starts gets `BITWARDENCLI_APPDATA_DIR` (HEI-18) |
| `github` | Claude already has access, or the username is known and exists on GitHub | Asks for the username, or that there is none yet; `--new` opens the sign-up (`github-you`) |
| `github-auth` | `gh` is signed in, git signs in through gh, and git has a name and an email | `gh auth login --web --scopes workflow` (the Watchdog is a workflow) without a terminal (gh prints the code and the device address and waits; both of gh's code lines are read, the one from 2.107 on too); the code where the person looks (FR8); then `gh auth setup-git` and the identity from `gh api user` with GitHub's noreply address |
| `heim` | An existing Heim is cloned; or `<login>/<name>` exists, is cloned and its first-run list holds the installation | First looks for a Heim the person has (FR7): one GraphQL query per 100 repos over their own and their organisations' (`gh api graphql --paginate`), those with `.heimai/heimai.yaml` or `heim.yaml`, archived and template repos left out; offered are the ones whose floor plan says `kind: private`, else those on their own account. One or more found: `ask`, and `--existing` clones it to `<dev root>/<owner>/<repo>` (decision 48) and writes the per-computer file when the computer has none, never a second Heim. None, or `--new`: `<first name>-heim` (HEI-140) from the template, the purpose's agents added to `agents_woken:` in its floor plan, the first-run list and the per-computer file written, committed and pushed |
| `sync` | Remembered as done | heim-sync (`run --yes`) into the Heim from HeimAI's agents: `HEIM_SOURCES`, a HeimAI already at `<dev root>/Heim/HeimAI` or `<dev root>/whiteport-collective/HeimAI`, else cloned to the latter. Its user-level pointers make `/idun` work from any folder (FR9); what it changed in the Heim is committed and pushed A Heim that already has its agents is synced from its own copy, never rolled back to the release; a Heim with no Watchdog gets the template's `.github/workflows/watchdog.yml` in the same commit, left out (and said) when the sign-in may not push workflows (Mårten, 2026-12-20) |
| `session` (a `do` only) | `state.json` says `moved` | After `sync`, `next` prints `heim-you` with `do session`: Claude Code starts in a window of its own in the Heim's folder with "Go on with the Heim installation: run `npx heimai start`", and this session is told to stop; without the `claude` command it names the folder and the line instead (HEI-110). It writes `heim` (`heim.cmd`) in `.heim-install/`, which starts Claude Code in the Heim |
| `glass` | The person said they see their Heim in the glass | Opens the glass; with `--seen` ticks *Sign in to the glass* in a new Heim's first-run list, commits and pushes |
| `tools` | Installed, or nothing chosen needs a program | The chosen agents' tools' `packages:` through the [machine](../machine/tool.md) tool, one at a time, each checked after (FR10); a `tools` screen per package, `tools-you` where an installer asks the person (a Homebrew cask, run in a Terminal window of its own for the password; winget's admin prompt) |
| `move-in` | Answered | The last question (FR11): on a yes, `move-in-you` tells the agent to read the Heim's `.claude/commands/idun.md` and go on as Idun with the onboarding's moving in; on "later", `done` |

What must be remembered before the Heim exists (the welcome's yes, the purpose, a skip, the username, the Heims found) is kept in `<dev root>/.heim-install/state.json`.

**The installation in Git.** The `heim` step writes the steps already done as the first sub-steps of the first step of a new Heim's first-run list (the task file with `kind: first-run`, HeimAI-Dev's `floor-plan/heimai-yaml.md`), so the glass shows the real installation from there:

```markdown
- [ ] Heim setup `/idun`
  - [x] Installed: git, the GitHub CLI and Python (heim-install, 2026-12-02)
  - [x] Bitwarden for the keys
  - [x] The GitHub account `alex-berg`
  - [x] Claude's access to GitHub
  - [x] This Heim created, `alex-berg/alex-heim`
  - [ ] Sign in to the glass at heim.heimai.org
```

A Heim whose template has no first-run list yet gets a minimal one holding only these lines under *Heim setup*. An existing Heim's list is left as it is.

## The simulation and its tests

[states/](states/) holds a computer per situation; each has `about:` saying which. Among them: `clean-mac-no-homebrew` (no Homebrew, no Python, film and photo chosen, with `agent_packages:` standing in for the tools' `packages:`), `existing-heim` (`github_heims:` the Heims GitHub would answer), `bitwarden-app-eu` and `clean-windows-sv` (a person who speaks Swedish with the agent on an English computer). A preset's `language:` is the person's: the walk fills `<language>` with it, and where a screen's run has no `<language>` the computer's `en` stands. `walk` takes one through the whole flow with the person's part at once and prints the screens in order; `--md` writes a transcript with what the agent says, what the person does, what the script ran and what the first-run list holds afterwards.

```bash
cp states/clean-mac-no-homebrew.json /tmp/m.json
npx heimai --sim /tmp/m.json walk --md /tmp/m.md
python -m unittest test_install.py
cd npm && npm test && npm pack && npx --package ./heimai-<version>.tgz heimai --json
```

[test_install.py](test_install.py) checks every preset's sequence of screens, that the presets together show every screen, that every `run` in every preset is `npx heimai …`, one question and one thing for the person per screen, no rule written into Claude's settings, the rule's form, Homebrew's window and shellenv on a clean Mac, Bitwarden's app meaning "log in" on its server, an existing Heim cloned and none made, the person's language in the per-computer file from the `heim` screen's `<language>` (HEI-330), GitHub's code on the `you` and `say` lines, the installer opening the device page itself, heim-sync between the clone and the session's move, the purpose waking its agents and installing their packages one at a time, the last screen handing to Idun, the windows on Windows (`bw login`'s and `do session`'s are opened with `cmd /c start "Heim" …`, the title in quotes: unquoted, cmd's `start` runs a program named Heim and no window opens, HEI-327, and a real `start` runs its command in the folder it names), and the machine tool reading the packages from the tools' front matter, film and photo on a Mac giving what the Mac got by hand on 2026-12-15. [npm/test/](npm/test/) checks the Node part before Python: the rules and the welcome from `npx heimai` alone, in the person's language, the yes remembered where install.py reads it, Python (or Homebrew) next, and a simulation walked through install.py. In a simulation no program is run, nothing is fetched and no page is opened (the tests make sure). An agent's dry run against the presets, graded against the guardrail: [evals/dry-run.md](evals/dry-run.md).

## Never

- Types, reads or stores a password, a one-time code or a token: gh keeps its token in the system's key store, the person types the Bitwarden master password in Bitwarden's own window and the computer's password in the installer's Terminal window.
- Writes a rule into Claude Code's settings, or asks the agent to run anything but `npx heimai …`.
- Overwrites the per-computer file or a repo: it is written only when there is none, an existing Heim is cloned as it is, and its first-run list and floor plan are left alone.
- Installs anything the steps and the chosen agents' tools do not name.

## Open

- Not tried on a clean computer end to end with `npx heimai`, nor whether Claude runs it from the person's own sentence in a fresh desktop session (story 1.1 AC3): tried in simulation, from the packed package with `npx --package`, and the Node part's welcome before Python on this computer.
- The npm account that owns `heimai`, and publishing it, wait for a yes.
- Linux: the Node part stops with how to install Python; the programs step has no package manager for it yet.
