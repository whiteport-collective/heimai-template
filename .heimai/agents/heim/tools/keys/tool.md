---
tool: keys
source: heim
owner: idun
used_by: [idun, saga, freya, mimir, the person's own agent]
skills: [bitwarden]
needs: Python 3.8+ (standard library only); Windows Credential Manager, or on a Mac the login Keychain and /usr/bin/security; the Bitwarden tool for store (on a Mac the Bitwarden CLI, bw)
version: 0.3.0
---

# keys

`keys.py` next to this file keeps the keys agents use every day in the device's own store, Windows Credential Manager, so they work without a vault open and with nobody at the computer. The original of every key stays in Bitwarden. Why, and when to ask the person, is in the [bitwarden skill](../../skills/bitwarden/SKILL.md) (Keys on the device). Agents Quarters story 5.12.

The full path is `heim_dev:` in `~/.heimai/me.md` plus `/heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/keys/keys.py`.

## Commands

```
python keys.py list                                   names and where each came from, never values
python keys.py has <key>                              exit 0 if the key is here, 2 if not
python keys.py run <key>[;<key>…] --env <VAR>[;<VAR>…] -- <command> [args]
python keys.py store <key> --from "<Bitwarden item>[#field]"
python keys.py forget <key>
python keys.py resolve                                an OpenClaw exec secrets provider: JSON in on stdin, values out on stdout
```

- **A key is named `heim/<name>`.** `gmail` and `heim/gmail` are the same key. The gmail tool's `heim/gmail` follows the convention.
- **`run`** gives the command each key as an environment variable for that run only. A missing key stops it with exit code 2 and the question to ask.
- **`store`** runs the Bitwarden tool's `run`, which hands the value to `keys.py put` as an environment variable. `put` writes it, reads it back and compares SHA-256. The value never reaches argv, the chat or a file. The vault opens its password window only when it is not held. The source item's name is kept with the key, so `list` shows where it came from.
- **`forget`** removes the key from this device only. The original stays in Bitwarden.
- **`resolve`** is for OpenClaw, not for people or agents. It speaks OpenClaw's exec provider protocol 1: the request `{"protocolVersion":1,"provider":…,"ids":["heim/<name>",…]}` on stdin, the values on stdout into OpenClaw's own pipe. An id that is not a `heim/` key on this device answers `NOT_FOUND`.

## Programs that start with their keys

| Program | How | Keys |
|---|---|---|
| The person's own agent runtime (OpenClaw, for example) | An exec provider that calls `keys.py resolve` with `jsonOnly`, so the runtime asks the device for the key when it starts; how it is set up is in the Heim's customization of this tool | one `heim/<name>` entry per key |
| A program that needs one key | It runs itself again through `keys.py run` when its key is not in the environment | `heim/<name>` |
| Paperclip | `C:\paperclip\bin\start-paperclip.cmd` starts the server through `keys.py run`. A missing key stops it before it starts, which matters: without `PAPERCLIP_SECRETS_MASTER_KEY` Paperclip writes a new master key and its stored secrets are lost | `heim/paperclip-master-key`, `heim/paperclip-agent-jwt-secret`, `heim/paperclip-tool-action-signing-secret` |

Set up on the Lighthouse 2026-11-24. To wire a new program: put the key in Bitwarden, `store` it here, then give it through `run` (environment) or, for OpenClaw, a `keyRef` through `openclaw secrets apply --allow-exec` with the gateway stopped (`openclaw gateway stop --force`; the state database is busy while it runs).

| Exit code | Meaning |
|---|---|
| 0 | Done |
| 2 | The key is not on this device: ask the person (the skill) |
| 3 | Credential Manager or Bitwarden refused, or the read-back did not match |
| 5 | Wrong arguments, or not on Windows |

## The store

- Generic credentials, `CRED_PERSIST_LOCAL_MACHINE`: encrypted with the Windows login (DPAPI), this computer only, never roaming.
- Anything that runs as the Windows user can read them, an agent included. "The agent never sees the value" is a rule this tool keeps, not a lock.
- To see what is there by hand: Control Panel › Credential Manager › Windows Credentials, the entries starting with `heim/`.

**On a Mac** (built 2026-12-15, for the Lighthouse moving to a MacBook): the login Keychain, through Apple's own `/usr/bin/security`. A key is a generic password with service `heim/<name>`, its account the Bitwarden item it came from. The value is stored as the hex of its UTF-8, so it reads back unambiguously, and it reaches `security` only on stdin (`security -i`), never in argv where other processes could see it. Every item is made with `-T /usr/bin/security`, so `security` reads it without a prompt, and a Python that moves with a Homebrew upgrade is never asked about. The Keychain is open while the person's account is signed in, which on a Lighthouse means automatic login. `store` takes the Bitwarden CLI straight (`bw unlock --raw` asks for the master password in the Terminal when the vault is locked; the session and the value stay in the process), so PowerShell is not needed. To see the keys by hand: Keychain Access, the login keychain, items named `heim/`. Tried on a real Mac 2026-12-15 (lighthouse-mac, macOS 27): `python3 keys.py selftest` passed (store, list, remove), and Paperclip's three keys were stored from Bitwarden with one unlock and are read by its LaunchAgent at every start.

`python keys.py selftest` saves a made-up key with å, ä and ö, reads it back, finds it in the list and removes it: `store ok · list ok · remove ok` (exit 0).

## Not yet

- **Windows Hello** before a key is given out, on a computer whose `~/.heimai/me.md` says `keys_hello: true`. The Lighthouse says `false`.
- **Linux (libsecret).** There, use the Bitwarden tool's `run`.
