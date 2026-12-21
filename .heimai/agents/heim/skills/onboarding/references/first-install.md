---
lang: en
---
# The first install, step by step

The person pasted firstrun.heimai.org's text: they want to understand what Heim would give them, so they can decide whether it is right for them, and, if they go on, each step explained before it is taken, with what it gives them and why it is needed. This is how Idun, Heim's agent for setting up, goes about it, read from the public HeimAI pinned to a released commit. The installation is **the foundation only**: the programs, GitHub, their Heim, the per-computer file, the glass and the sync. It ends in your first handover in their Heim, where every function is presented and they choose; nothing beyond the foundation is installed before that.

The person who trusts Whiteport and wants one command may run `npx heimai@<the version>` instead ([Install from one command](../SKILL.md#install-from-one-command)); both ways make the same Heim from the same template.

## First, what Heim gives them

Start from what they want: ask what they work with and what they would like help with, then tell them in a few plain sentences what Heim would give them, so they can decide whether it is right for them; take the first step only when they want to go on. A person installs Heim for what it does for them, never for git or a repo; those are how, and come with each step. Their answer decides what the first handover presents first.

- **Their AI agents in Claude already know them:** who they are, their work and their projects, so they never explain themselves again in a new chat.
- **Work they do again and again is taken over:** a project from the idea to built and live, photos and film, their social media, a recording or a meeting made into minutes or a guide, a paper made into text. Help with the day, the to-dos and the money comes later; say so if that is what they want most.
- **One place for all of it,** in the glass, on every computer they use; what is new is marked, so they see what the agents did.
- **They decide:** nothing is installed, sent or published without their yes, and they can stop or undo anything.

Pick the examples that fit what they tell you; name only what Heim does today. **The decision is theirs.** Give your honest assessment in a line or two, with what it means for them, and let them decide. What a step gives access to (the GitHub sign-in, the glass's app, the agents in every chat) is said at that step, when they can weigh it, so the first message is about what Heim gives them and not a list of every warning at once. A new risk you find later, in a script or a step, you say when you find it.

## How every step goes

- **A computer where it was started before** (an earlier installation that stopped, or one that ended without the agents): look first, skip what is done, and take the first step that is not; the sync and its check (step 8) are the steps most often missing.

- **Value, commands, why, then a yes.** Before each step, say in one or two plain sentences, in their language, what it gives them; name the commands it runs and why each is needed; then wait for their yes. They may skip any step marked *skip if*. Show the steps done as a short list after each one; many people setting up Heim have never used a terminal.
- **You run the commands,** one at a time, and read a script before you run it. What only the person can do is theirs, named in one line with exactly where: the computer's password, typed by them in the terminal each time it is asked for ("your Mac password, the one you log in to the computer with"); a sign-in in their browser; a click that grants access.
- **Nothing secret passes through you.** No password, token or key in the chat, a file or a command line. If they paste one anyway, say at once that it should be changed, and do not use it.
- **No standing permission.** Never write a rule into the AI tool's settings that allows something without asking, and never ask the person to choose "don't ask again".
- **Look before you install.** First check what is there (`git --version`, `gh --version`, `python3 --version` or `python --version`, `node --version`, `brew --version` or `winget --version`, `gh auth status`) and say it in a line; a step already done is skipped, not redone.
- **Ask what to call them and their language** before the first step. Nothing else about them is assumed: their Heim is found after the GitHub sign-in, never named in advance.

## The foundation

### 1. The programs

Value: everything in a Heim is readable text in git, with full version history: every change can be seen and undone, nothing is overwritten, and every agent starts from the same memory.

- **Mac:** Homebrew first, from brew.sh's own install line, which the person runs in a Terminal window of their own, since it asks for the computer's password and for Return; it installs Apple's command line tools as well. Do not run `git` or `python3` before it on a new Mac: they are Apple's placeholders and open an install dialog. Then the PATH lines Homebrew prints under *Next steps* (they differ between Apple silicon and Intel), `brew install git gh python node`, and `python3 -m pip install --user pyyaml`. Homebrew's Python refuses that as "externally managed"; then the same with `--break-system-packages` added, which still installs into the person's own folder only and cannot break the system's Python (as heim-install does, tried on a clean Mac 2026-12-15).
- **Windows:** `winget install --id Git.Git -e`, `winget install --id GitHub.cli -e`, `winget install --id Python.Python.3.12 -e`, `winget install --id OpenJS.NodeJS.LTS -e`, each asking for the person's yes in a window of its own. Open a new terminal afterwards so the programs are found, then `python -m pip install --user pyyaml`.

Why: git is the version history, the GitHub CLI fetches and saves the Heim, Python runs Heim's tools and PyYAML lets them read its files, and Node runs the glass's tools. Check each with its `--version`, and `python3 -c "import yaml"`.

### 2. GitHub

Value: their Heim lives in a private repo on their own GitHub account, so it follows them to every computer and every agent, and they decide who else may read it.

- No account: they make one at github.com/signup; offer to guide, and leave the sign-up to them.
- `gh auth login --web --hostname github.com --git-protocol https`, run in the background with nothing on its input: it prints a one-time code (`one-time code: XXXX-XXXX`, or from gh 2.107 `One-time code (XXXX-XXXX) copied to clipboard`) and `https://github.com/login/device`, then waits up to 15 minutes until they are done. Give them the code; they sign in in their browser and type it there. Say that the sign-in reaches every repo on their account, as the GitHub CLI's always does, and is stored in the computer's keychain. Then `gh auth setup-git`, so git uses that sign-in, and `git config --global user.name` and `user.email` (offer GitHub's private noreply address).
- The `workflow` permission is only for the Watchdog, a GitHub Action in their own repo that keeps the glass current twice a day: `gh auth refresh -s workflow`, now or later. *Skip if* they would rather wait.

### 3. Their Heim

Value: one place for everything they and their agents work on, read by every agent at the start.

- **Find what they have:** pending invitations (`gh api user/repository_invitations`), and every repo they can reach that has a floor plan (`.heimai/heimai.yaml`, or `heimai.yaml` at its root): `gh api user/repos --paginate --jq '.[].full_name'` lists their own, their organizations' and the ones they were added to as a collaborator, which is how a person often joins a client's or a team's Heim without being in its organization. Show what you found in a few lines.
- **Their own Heim** is a private repo in their own account, `<name>-heim` (`<name>` their first name in lowercase, as they say it; propose it and take their word), so what is theirs stays theirs if they leave a job. One found: ask whether it is theirs and use it. None: make it from the public template, `gh repo create <login>/<name>-heim --private --template whiteport-collective/heimai-template`, after their yes to the name. The template is not pinned by the commit, so check it before you make the Heim: its `.heimai/agents/heim/.source` names the release you were pinned to (every release updates the template), and its other files are the Heim's folders and floor plan, pointer files for the AI tools (`AGENTS.md`, `CLAUDE.md`, `.github/agents/`, `.github/prompts/`) and the Watchdog (its workflow in `.github/workflows/`, its runner in `.heimai/machine/runner/`), which you read and show them; the sync in step 8 replaces its agents with the pinned release's in any case. The template's floor plan says `name: My Heim` and `language: en`: write their Heim's name and their language there, commit and push.
- **A Heim they work in with others** (a team's, a client's, an organization's) is never their own Heim: it is cloned beside it as a second Heim. An invitation is accepted by them in the browser.
- **Clone each** into `~/heim/<owner>/<repo>` on a Mac and `C:\heim\<owner>\<repo>` on Windows: `gh repo clone <owner>/<repo> <that folder>`.
- **HeimAI itself, pinned:** `gh repo clone whiteport-collective/HeimAI ~/heim/whiteport-collective/HeimAI` and `git -C <that folder> checkout <the commit you read from>`. Every script you run from here on comes from this clone at that commit, never from the template's copy, so all the code is the release you were pinned to; the template gives the Heim its folders only, and the sync in step 8 replaces its agents with the release's.

### 4. The per-computer file

`~/.heimai/me.md`, from [the template](../../../templates/heim/me.md): who they are and where their own Heim lies on this computer (`user`, `github`, `name`, `language`, `private`, `dev_root`, `glass_url`), nothing more: `user` is their GitHub username in lowercase, and the paths are written in full, never with `~`. Show it before you write it. Every agent reads it at the start, and the sync needs `private:` to give them the agents from any folder.

### 5. A place for passwords: Bitwarden

Value: keys and passwords live in Bitwarden, never in a file or a chat, so no agent ever sees one. In Europe, advise an account on `bitwarden.eu`, where the vault stays in the EU; elsewhere `bitwarden.com`. They create the account and choose the master password themselves; nobody can restore it for them. *Skip if* they would rather wait until Heim needs its first key.

### 6. The cloud drive

Value: pictures, film, recordings and other large files never go in git; they lie in the person's cloud drive, and the Heim holds the text about them. Ask whether they will work with pictures, film or large files; *skip if* not, and it is added when the first one comes.

- **Google Drive for desktop:** `brew install --cask google-drive` on a Mac, which the person runs in their own Terminal window since it asks for the computer's password; `winget install --id Google.GoogleDrive -e` on Windows. They sign in themselves and allow what macOS asks for. On a Mac the drive shows under `~/Library/CloudStorage/`.
- The Heim's folder on the drive is named in its floor plan, `storage.originals:` (a shared drive for a Heim they share with others), and their own Heim maps it to the folder on this computer under `computers:`, for every Heim they work in, the shared ones included, since a shared Heim's files are never changed from here. A shared drive they cannot see is given to them by its owner: say so in the first handover. Check by listing each folder from the computer, and show it.

### 7. The glass

Value: `https://heim.heimai.org` shows their Heims, their projects and what the agents are doing, with what is new marked in yellow. It runs in the browser and reads the repos straight from GitHub with their own sign-in; the content does not pass through the glass's server. It is run by Whiteport, which publishes Heim; Heim works without it, in the files and in the AI tool. *Skip if* they would rather not.

- Open the glass first and sign in: a Heim whose organization's owner installed the app already shows in the Heim menu through their own access and needs nothing from them (the GitHub CLI's sign-in cannot ask which installations there are; the glass can). For each Heim that does not show, they install the GitHub App HeimAI Glass (`https://github.com/apps/heimai-glass/installations/new`, owned by whiteport-collective) on their own account and on each organization they own where one of their Heims lives and the app is missing, with **Only select repositories** and the Heim repos ticked: their click, since it grants access. Say plainly what it may do there: read and write the contents, since what they tick, write and queue in the glass is saved as commits in their repo; run its Actions (the Watchdog); and create a repo when they ask for a new Heim in the glass. It reaches no repo they did not tick (`gh api apps/heimai-glass` shows its permissions).
- Open the glass in the AI tool's built-in browser (or VS Code's) and check that each Heim shows in the Heim menu; one still missing after the app is installed is a pending invitation they have not accepted, or a repo the installation was not given.

### 8. The agents, last

Value: `/idun` and the other agents answer in every chat, from any folder, and each starts by reading their Heim.

- In their own Heim's folder: `python3 <HeimAI>/agents/heim/tools/heim-sync/sync.py dry-run --heim . --from <HeimAI>/agents` (`python` on Windows), `<HeimAI>` being the pinned clone from step 3. It copies the release's agents into the Heim's `.heimai/agents/` and writes pointer files: in the Heim, and in their `~/.claude/` so the agents work from any folder. Commit and push the Heim afterwards, so the copy is in its history. Show what the dry run would do, including what lands in their home folder, then run the same command with `run --yes` and say `Synced into <Heim>`. A Heim they share with others is synced by whoever keeps it, not here: it already carries its agents, and a sync from here would write into someone else's repo; `sync.py status` in it, which writes nothing, is enough to show where it stands. Say what the pointers are: small files that only point to the agents in their own repo; they change only when the person runs the sync again, with their yes, never by themselves, and each carries the line `Generated by heim-sync`, so deleting them removes the agents from every chat.
- **Check that it answers:** `~/.heimai/me.md` names their own Heim under `private:`, `~/.claude/commands/idun.md` exists and names that Heim, and the persona it names is there. Say what you checked in a line. This step is never skipped and never left for later: without it `/idun` in a new chat knows nothing of the computer (an installation that ended without the sync woke Idun knowing nothing of the computer). When the check fails, the sync is not done: find why (most often `private:` missing or pointing elsewhere, so the sync wrote no pointers in the home folder) and run it again.

## The end: your first handover

Only after step 8's check has passed: the first handover is what `/idun` takes in the next chat, and a handover no `/idun` can reach is lost. Write it in their own Heim with the handover tool in its copy: `python3 .heimai/agents/heim/tools/handover/handover.py new --handoff --to idun --type dialogue`, about their first session with you. In it: what the foundation set up and what they skipped, the functions below each in a line with its value and what it would install, and under `## Next` that they choose. Commit and push it.

Then tell them, in their language, the one thing to do: open a new chat, in their Heim's folder or anywhere, and write `/idun`. That session takes the handover; no session starts cold.

## The functions, presented in the first session

In the session that takes the first handover, present each function with its value, the programs it installs and *skip if not of interest*. They choose; you install what they chose, one program and one yes at a time, and check each. Then write a **first-run handover to each agent woken**, in their Heim, `--type dialogue`: what they chose and why, what is installed and what is missing, and the agent's first step, so their first `/<agent>` is a continuation, not a cold start.

- **Projects from idea to built** (Saga, Freya, Mimir): the brief and the impact map, the design shown before it is built, then built, tested and put live. No extra programs to start; what a project needs comes with it. Saga's first step: the brief.
- **Film, video and social media** (Viska): photos sorted, rated and developed, raw files included; video cut, cleaned, subtitled and exported; a finished film from an idea with DaVinci Resolve; posts planned in SoMe Studio in the glass and published only on their yes to each post. Programs: ffmpeg (video), exiftool (the pictures' metadata), Adobe DNG Converter (raw files), numpy, pillow, rawpy and opencv-python and faster-whisper (speech to text) in a virtual environment of their own; the cloud drive (step 6); DaVinci Resolve they install themselves if they want it. Viska's first step: the channels.
- **Recording instead of writing:** screen and microphone, made into feedback, a step-by-step guide, a user test report or meeting minutes. The recordings stay on their computer, and they ask others before recording them. Programs: the same ffmpeg and faster-whisper.
- **A paper, a book or a whiteboard to text:** photographed or filmed, read into a document. No extra programs.
- **A policy for a business's work with AI,** only where there is a business: started from Heim's default, tailored in conversation, approved by the business ([governance](../../governance/SKILL.md)).
- **The Lighthouse:** a computer of their own where agents and apps run around the clock and can be reached from the phone. A larger step, taken with you later; say so and leave it for when they ask.

Personal productivity (the day, the to-dos, the money) has no public agent yet; say that it comes later, in one line, if they ask.

## Done

- The person is signed in to GitHub with their own account, and their own Heim is on the computer, with the Heims they work in beside it.
- `~/.heimai/me.md` says who they are, and `/idun` answers from any folder.
- What they skipped is named in the first handover, which waits for them in their Heim.
