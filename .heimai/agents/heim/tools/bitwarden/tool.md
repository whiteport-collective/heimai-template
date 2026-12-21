---
name: bitwarden
tool_slug: tool-bitwarden
source: heim
owner: idun
description: Put a secret into Bitwarden and use it in a command, without it passing through the chat, a command line or a file.
type: script
used_by: [bitwarden, send-email]
version: "3"
---

# Bitwarden

The vault is where every secret lives. This tool moves secrets in and out of it so that the agent never sees them: the person copies a value, the script takes it from the clipboard, and a command that needs it gets it as an environment variable for that run only.

Script: `bw.ps1` in this folder, `heim/tools/bitwarden/` (the full path is `heim_dev:` in `~/.heimai/me.md` plus `/heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/bitwarden/bw.ps1`). PowerShell 7 or Windows PowerShell 5.1, the `bw` CLI underneath. Rewritten from the MCP version 2026-11-11, moved from whiteport-agent-space (`tools/auth/bitwarden/`) to Heim on 2026-11-14.

## Rules

- **A secret never goes through the chat.** Not a key, not a token, not the session key from `bw unlock`. If one arrives in the chat anyway, it is burned: revoke it at the source and make a new one. A Bitwarden session key in the chat is burned with `bw lock`.
- **The person copies, the script reads.** The value goes from Console, BotFather, GitHub and so on to the clipboard, and from the clipboard into the vault. The script clears the clipboard afterwards. Nobody pastes it into a terminal prompt, where it lands in the shell history.
- **Never on disk, never as an argument.** No `~/.bw-session`, no `.env`, no secret in argv. The script hands item JSON to `bw` on stdin and the master password via `--passwordenv` for that one call.
- **The vault is locked after every command,** unless it is held (below). The session key lives in the script's process and dies with it.
- **The master password is typed by the person,** in the script's own window. The agent never asks for it.

## Hold: one password per working session

A password window for every command is too many (Mårten, 2026-11-14: "it is torture"), and it tempts a person to paste session keys into the chat. So the first thing in a session that will need the vault is:

```powershell
& $bw hold   # $bw is the path to bw.ps1, below
```

- A window opens, titled "Bitwarden held open" (a window started before 2026-11-14 says "Bitwarden hålls öppet"). The person types the master password there once, and the window is left open. The call returns as soon as the vault is held.
- Every later `bw.ps1` call on the computer, from any agent or session, gets the session key from the window over a named pipe that only this Windows user can open. `run` and `list` then need no window at all; `new` and `set` still open one for the clipboard or the hidden prompt, but ask no password.
- Calls do not lock a held vault. They forget the key when done, and the command `run` starts gets only the secrets it asked for, never the session key.
- The vault locks when the window is closed, on `bw.ps1 lock`, or after `-IdleHours` (default 8) without a call. `bw.ps1 status` answers `held` while it is open.
- **The agent never locks a held vault on its own:** not at a handover, not at a wrap. Only when the person asks (Mårten, 2026-11-14).
- **Tell the person the window must stay open,** minimised is fine; closing it locks the vault (Mårten asked, 2026-11-15).
- **Run `hold` as a call of its own and check `status` in another.** The window belongs to the process that started it: stopping a background task or loop that ran `hold` closes the window too, and the vault locks. On 2026-11-15 a wait loop stopped that way cost the person a password. If `hold` returns "No password in five minutes", the window is still waiting: check `status` again in a new call, never by stopping and restarting.
- **The key never touches the disk.** It lives only in the window's memory and in the calling process while a call runs; no file, no environment variable that outlives the call (Mårten, 2026-11-14: the point is that it is not on the hard drive if the disk is compromised; an agent's session memory is fine).
- **Testing the pipe without the vault:** `holdtest.ps1` beside the script loads its functions and serves a fake key on a test pipe. Run `pwsh holdtest.ps1 serve` in one window and `pwsh holdtest.ps1 client` in another; the client checks ping, session and lock.

## Commands

The agent starts the script with `-Window`. It opens its own PowerShell window, where paste works, waits for it to close and returns its exit code. The person types the master password there and nothing else.

```powershell
$bw = '<heim_dev>/heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/bitwarden/bw.ps1'   # heim_dev: in ~/.heimai/me.md

# Status, without unlocking: locked / unlocked / unauthenticated
pwsh -NoProfile -File $bw status

# A new item, value from the clipboard
pwsh -NoProfile -File $bw new -Name 'Anthropic API key Lighthouse' -Username Lighthouse -Url 'https://platform.claude.com/settings/keys' -Notes 'What it is for and where it is used' -Pattern '^sk-ant-' -Window

# A new value in an existing item (rotation; the old value stays in the item's password history)
pwsh -NoProfile -File $bw set -Name 'Anthropic API key Lighthouse' -Pattern '^sk-ant-' -Window

# Use a secret: the command gets it as an environment variable, for this run only
# Call it with & (not -File): under -File, PowerShell takes the `--` for a parameter and stops (2026-11-14)
& $bw run -Name 'Anthropic API key Lighthouse' -Env ANTHROPIC_API_KEY -Window -- node script.js

# A pair (Cloudflare Access service token: Client ID in the username, Client Secret in the password)
& $bw run -Name 'Cloudflare Access oncall OpenClaw app' -Env CF_SECRET -UserEnv CF_ID -Window -- pwsh test.ps1

# A custom field instead of the password: 'Item#field'. Empty places in -UserEnv are kept,
# so ';GMAIL_CLIENT_ID' takes the username from the second item only (gmail-send, 2026-11-15).
& $bw run -Name 'Gmail token — nora@example.com#refresh_token;Google OAuth — Example AB' -Env 'GMAIL_REFRESH_TOKEN;GMAIL_CLIENT_SECRET' -UserEnv ';GMAIL_CLIENT_ID' -- python gmail-send.py …

# Several secrets, one unlock: names and variables pair by pair, separated by ;
# A job that needs keys gets them all in one run, so the person types the master password once
# (Mårten, 2026-11-12: ten password windows in one session is not working on his own).
& $bw run -Name 'Cloudflare API token;Heim GitHub OAuth app' -Env 'CLOUDFLARE_API_TOKEN;GITHUB_CLIENT_SECRET' -Window -- pwsh -File deploy.ps1

# Windows PowerShell 5.1 the same way. pwsh 7 also takes the `--` for a parameter under -File
# ("parameter name '' is ambiguous", Lighthouse 2026-11-14), so `run` is always called with &.
& $bw run -Name 'Cloudflare API token' -Env CLOUDFLARE_API_TOKEN -Window -- powershell -NoProfile -File deploy.ps1

# Item names (never values)
pwsh -NoProfile -File $bw list -Name 'Anthropic' -Window

# Which parts an item has: username, password and its #fields, never their values (2026-11-15)
pwsh -NoProfile -File $bw fields -Name 'Example Shop — WooCommerce REST API'

# A revoked key's item to the trash, restorable for 30 days; never a hard delete (2026-11-23).
# Only after the key is revoked at its provider, and on the person's yes.
pwsh -NoProfile -File $bw trash -Name 'Anthropic API key — Example Colleague'

# Lock now, for example after a session key has leaked
pwsh -NoProfile -File $bw lock
```

`-Prompt` reads the value from a hidden prompt instead of the clipboard, for when copying is not possible.

`-Stdin` (with `new`) takes the item from a program instead of a person: one JSON object on stdin, `{"password": "…", "username": "…", "fields": {"name": "value"}}`, the fields saved hidden. It is for keys a program receives and no person ever copies, such as a GitHub App registered from a manifest (open-glass `scripts/register-github-app.mjs`, 2026-11-21). It needs a held vault, since stdin belongs to the program and no password can be typed, and it never opens a window. The program hands the JSON over a pipe, never in a file or an argument.

`-Pattern` is a regex the value must match before anything is saved. It catches copying the wrong thing. Common ones: Anthropic `^sk-ant-`, GitHub `^(ghp_|github_pat_)`, Telegram bot `^\d+:[\w-]{30,}$`.

| Exit code | Meaning | What the agent does |
|---|---|---|
| 0 | Done | Continue |
| 1 | Not logged in, or the vault did not unlock | `bw login` (the person), or start again |
| 2 | No item with that name, or several | `new` instead of `set`, or ask the person to rename the duplicate |
| 3 | Empty value, or it did not match `-Pattern` | Ask the person to copy it again |
| 4 | The item already exists (`new`) | Use `set` |
| 5 | Wrong arguments, or `bw` refused | Read the message in the window with the person |

## Gotchas

- **Windows clipboard history** (Win+V) keeps what was copied even after the script clears the clipboard. Delete the entry there, or turn the history off.
- **The embedded terminal in the Claude app** handles hidden prompts poorly, and paste may fail there. That is why the agent uses `-Window`.
- **After unlocking, earlier session keys stop working** (`bw unlock --help`). Two scripts can't share one unlocked vault; each unlocks itself. This also ends a held vault's key while its window stays open: `status` still says `held`, but every call stops with exit code 1 and asks for a new `hold` (2026-11-24; before, the list just came back empty).
- **Items added in the Bitwarden app** are found after `bw sync`, which the script runs on every unlock.
- **A script that needs a secret in the middle** of other work gets it from the device through the [keys tool](../keys/tool.md)'s `run`, the way a script that starts the person's own agent does (since 2026-11-24). The item is created or rotated here first, then saved on the device with `keys.py store`.
- **Never `bw lock` from a script.** It ends a held vault's session for every agent and session on the computer.

## Not here

- **Provider secrets kept in a hosted vault** (the old Agent Space ones in Supabase Vault) never reach a machine and are not handled here.
- **Logging in** (`bw login`) and the master password are the person's. So is turning on two-step login.

## Known issues

- **On a computer without PowerShell 7 (a Surface, 2026-11-11) the `-Window` window closes at once** before asking for the master password (2026-11-11, `new -Empty -Window`, exit code 1). The script now starts the PowerShell it runs in, and `-Empty` creates an item without a password, but the cause of the closing is not found. Workaround that day: the person unlocked in their own terminal and the session key was passed per command in the environment.
- **Windows PowerShell 5.1** puts a BOM in front of text piped to a program; never pipe a secret into a native command from it (HeimAI-Dev `open-glass/app/scripts/put-secret.mjs`).
