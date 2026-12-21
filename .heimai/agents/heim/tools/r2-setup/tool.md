---
tool: r2-setup
source: heim
owner: idun
used_by: [idun]
skills: [onboarding]
needs: Python 3.10+; the keys tool and the Bitwarden tool; Node.js with npx (wrangler) for the Worker
version: 0.2.0
---

# r2-setup

Gives a Heim its R2 storage when the person has a Cloudflare account (story 7.8 AC2, decision 34; Mårten, 2026-12-09, translated: "We must also have a routine to add R2 to every new glass if the user has it"). One run makes, in the person's own account:

1. **the bucket** `<heim>-previews` (EU jurisdiction by default, `--jurisdiction default` for none);
2. **its CORS rules** for the glass's address (`--glass`, default `https://heim.heimai.org`; repeat it for a glass of their own);
3. **the R2 access keys**: an account token `heim-r2-<bucket>` that reaches that bucket alone (Workers R2 Storage Bucket Item Write); its id is the key id and the SHA-256 of its value the secret. They go straight into Bitwarden (`<bucket> R2 key id`, `<bucket> R2 secret`) and the keys tool (`heim/r2-<heim>-key-id`, `heim/r2-<heim>-secret`), never the chat, a file or a command line. A key that cannot be stored is deleted again, so no key exists that nobody holds;
4. **the storage Worker** `storage-<heim>` (story 7.8's `storage/worker.ts`, deployed by wrangler) with the repo, the bucket and the glass as variables and the two keys as secrets;
5. **`storage.previews:`** in the floor plan, the Worker's address, written without touching the rest of the file.

A second run changes nothing: every step first reads what is there (the bucket, the CORS rules, the token by name and the keys on the device, the Worker's variables and secrets, the floor plan's line) and makes only what differs. `--dry` reads the same and says what it would make, and makes nothing.

## Running it

```
python r2_setup.py [--heim <folder>] [--glass <https origin, or http://localhost:<port> for a glass on this computer>]… [--repo owner/name|owner/*]… [--name <storage>] [--account <id>] [--dry] [--rotate]
```

In HeimAI-Dev the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/r2-setup/r2_setup.py`. The Cloudflare token is the keys tool's `heim/cloudflare` (`--token-key` for another name); the tool starts itself again through `keys.py run`, so the agent never sees the value. The repo is read from `origin`, the account is the token's only account, the Worker's source is found as `storage/worker.ts` in the glass's app folder above the tool (`--app` for another). **One storage for several repos** (Mårten, 2026-12-15, translated: "all Whiteport repos are to have access"): `--repo` is repeatable, and `owner/*` takes every repo of that owner, now and later (the storage Worker matches it; GitHub still decides per person). `--name` names the bucket, the Worker and the keys (`<name>-previews`, `storage-<name>`, `r2-<name>-*`) instead of the Heim; each Heim that shares the storage runs the tool with the same `--name` and `--repo` list, which only writes its own floor plan's line. `--rotate` replaces the R2 key: Cloudflare shows a key's secret once, so a key that exists in Cloudflare but not on this device is never guessed at.

## What only the person can do

The tool stops with one line starting `PERSON:` (exit 2); the person does it, says so, and the run is started again.

- **Enable R2** in the dashboard (R2, Enable); Cloudflare may ask for a payment method. The free tier is 10 GB-month.
- **A token** with Account: Workers R2 Storage Edit, Workers Scripts Edit and Account API Tokens Edit, kept in Bitwarden and stored as `heim/cloudflare`.
- **A workers.dev name** for the account, once (Workers & Pages), if the account has none.
- **Bitwarden's window:** each new item opens bw.ps1's own window for the master password when the vault is not held.

## When it is called

The [onboarding skill](../../skills/onboarding/SKILL.md) (step 8b) and Idun's setup of a new Heim ask **once, as one line of the setup**, whether the person has a Cloudflare account. On a yes it runs `--dry`, shows the result, and on the person's yes runs it for real; on a no, or without Cloudflare, nothing about R2 is asked, and R2 is offered as story 7.8 AC2 says. After the run it says where the files lie: in the bucket under `<owner>/<repo>/<the repo path>`, read by the glass through the Worker, with the originals staying in the person's cloud drive. It also runs on a Heim that exists.

**Creating keys and deploying the Worker in a real account wait for the person's yes at the time.**

| Exit code | Meaning |
|---|---|
| 0 | Done, or nothing to change |
| 2 | A step only the person can do (the `PERSON:` line), or no Heim |
| 3 | Cloudflare, Bitwarden, the keys tool or wrangler failed |
| 5 | Wrong arguments |

## Tests

`python -m unittest test_r2_setup.py` in this folder: a stand-in for Cloudflare answering in the shapes its API documentation shows (`fixtures.json`; written from the documentation, not recorded from a live account), and the floor-plan edit. They cover one run making everything, a second run making nothing, `--dry`, R2 not enabled, a token without the scopes, no workers.dev name, a key in Cloudflare but not on the device, `--rotate`, a vault that fails, changed CORS rules, and that no secret reaches the output. The first run in a real account is the check against the real API, and waits for Mårten's yes.
