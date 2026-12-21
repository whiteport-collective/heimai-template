---
name: mimir
source: heim
for: [mimir, build, test-run, browser-check, live-check, deploy]
---

# Mimir's dependencies

What must be on the computer, and approved once when Mimir is woken in a Heim, so his tools run without asking.

| Needs | For | Check |
|---|---|---|
| Python 3.10 or later | every Mimir tool (standard library only) | `python --version` |
| Node.js 20 or later, with npx | Cloudflare deploys (wrangler), and most projects' own tests and builds | `node --version` |
| wrangler 4 | `deploy` to Cloudflare Pages and Workers; the project's own when it is in its `devDependencies`, else fetched by `npx --yes wrangler@4` | `npx wrangler --version` in the code folder |
| Playwright for Python with Chromium (optional) | `browser-check`: screenshots at two widths, console errors, the spec's states. Without it only the HTML checks run | `python -c "import playwright"`; install with `python -m pip install playwright` and `python -m playwright install chromium` |
| OpenSSH `sftp` and the person's SSH key | `deploy` to HostUp; the public key imported once in the hosting account's cPanel, under SSH Access | `sftp` on PATH (Windows has it in `System32\OpenSSH`) |
| git | commits per page | `git --version` |
| The Bitwarden CLI and the [Bitwarden tool](../tools/bitwarden/tool.md) | every key a deploy needs, handed over for one run | `bw --version` |

## Keys, by name only

No key is ever written in a file. Each project's `08-development/publishing.yaml` names the Bitwarden items its deploy needs (`keys:`), and the variables they go into (`env:`). The usual ones:

| Item | Variable | Scope |
|---|---|---|
| A Cloudflare API token for the account that holds the site | `CLOUDFLARE_API_TOKEN` | Workers Scripts Edit and Workers Routes Edit on the account, Cloudflare Pages Edit, DNS Edit on the zone. A token that cannot list accounts is fine when the deploy finds the account through the zone |
| The site's own secrets (an OAuth app's client secret and the like) | named by the project | set with the project's own script, never through a PowerShell pipe |

HostUp needs no item: the deploy logs in with the person's SSH key, and a key's passphrase stays in the person's SSH agent.

**Permissions** the host should allow in the Heim, so the work does not stop for a click: reading and writing the project's code, `tasks/`, `07-design/` (read only) and `08-development/`; running `python agents/heim/tools/{test-run,browser-check,live-check,deploy,heim-floor,project-log}/*.py`; `npm`, `npx` and the project's test command in its code folder; `git add` and `git commit`. `deploy.py --yes` is allowed without a click only where the Heim's governance lets production deploys go out without a person; elsewhere it asks. `heim-sync` writes these into the host's settings when Mimir is woken (story 5.6).
