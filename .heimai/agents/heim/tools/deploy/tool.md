---
tool: deploy
used_by: [mimir]
skills: [build]
needs: Python 3.10+; Node.js with npx for Cloudflare (wrangler 4 is fetched by npx unless the project has it); OpenSSH sftp and the person's SSH key for HostUp
version: 0.1.0
---

# deploy

Publishes a project's built site to where it lives. **A dry run unless `--yes`:** without it, the tool shows what it would build and publish, which keys it needs and whether they are there, and changes nothing. Cloudflare and HostUp are built first, since the glass and the client sites live there (skill review, question 11); WordPress and Joomla are next, and until then the tool refuses them with that reason.

## Commands

```bash
python agents/heim/tools/deploy/deploy.py --project <slug> [--plan <publishing.yaml>] [--yes] [--json]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/deploy/deploy.py`. The project is found through [heim-floor](../heim-floor/tool.md).

## The plan

The project says where and how it is published in `08-development/publishing.yaml`, its publishing plan (decision 26). Mimir writes it at the start of the work, when he finds out what going live needs, never at the end:

```yaml
target: cloudflare-pages        # cloudflare-pages | cloudflare-workers | hostup (next: wordpress, joomla)
code: projects/bakery-site/app  # relative to the Heim root; default the project folder
build: npm run build            # run before publishing (optional)
dir: dist                       # what is published, relative to code (Pages and HostUp)
url: https://bakery.example.org # the live address live-check verifies
keys: [Cloudflare API token]    # Bitwarden item names, never values
env: [CLOUDFLARE_API_TOKEN]     # the variables they go into, pair by pair
project: example-bakery         # Pages: the Pages project
branch: main                    # Pages: the branch (main is production)
config: wrangler.jsonc          # Workers: found by itself when left out
command: pwsh -File scripts/deploy.ps1  # Cloudflare: the project's own publish script, when it has one
host: mu.example-host.se        # HostUp: the server, the cPanel user, the folder and port
user: examplebakery
remote: public_html
port: 22
identity: ~/.ssh/id_ed25519     # HostUp: the key, when it is not the default
```

## What each target does

| Target | Command | Notes |
|---|---|---|
| `cloudflare-pages` | `wrangler pages deploy <dir> --project-name <project> --branch <branch>` | |
| `cloudflare-workers` | `wrangler deploy --config <config>` in the code folder | Secrets are set with the project's own script (`wrangler secret put` through a file or Node, never a PowerShell pipe, which adds a BOM: learned on the glass) |
| `hostup` | `sftp -b <batch> -o BatchMode=yes <user>@<host>`: a folder made and a `put` for every file under `dir` | Key login only, so it never waits for a password: the person's public key is imported once in cPanel, under SSH Access. Nothing on the server is deleted; a file removed from the site is removed by hand |

wrangler is the project's own when it is in its `node_modules`, else `npx --yes wrangler@4`.

## Keys

No key is read from a file or written in the plan. The plan names the Bitwarden items; the run goes through the [Bitwarden tool](../bitwarden/tool.md), which hands them over as environment variables for that run only, every key in one unlock. The dry run prints the exact line:

```powershell
& agents/heim/tools/bitwarden/bw.ps1 run -Name 'Cloudflare API token' -Env 'CLOUDFLARE_API_TOKEN' -Window -- python agents/heim/tools/deploy/deploy.py --project bakery-site --yes
```

With `--yes` and a key missing, nothing is built and the tool prints that line.

## When to use --yes

When the work serves an agreed goal, publishing is Mimir's own step and needs no new yes ([document-before-development](../../guardrails/document-before-development.md)); where the Heim's governance asks for a person's approval before a production deploy, that approval comes first. A failed build or publish exits 1 and says so: the page stays *built*, not *live* ([done-means-live](../../guardrails/done-means-live.md)). After a deploy, [live-check](../live-check/tool.md) verifies the address.

Exit codes: 0 published (or, in a dry run, ready), 1 not ready or a step failed, 2 no plan or bad input, 3 a target that is not built yet.
