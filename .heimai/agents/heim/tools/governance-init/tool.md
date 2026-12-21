---
tool: governance-init
used_by: [idun]
skills: [governance]
needs: Python 3.10+
version: 0.1.0
---

# governance-init

Starts a business's policy from the Heim default before the first question is asked, so the default is in force from the start and the dialog only confirms or adjusts it. Every file it writes has `lang: en` (the default is in English). It copies the nine files of [`templates/governance/`](../../templates/governance/) into `<governance>/<org>/` with the business's name, `Status: in progress (from the Heim default, <date>)` and `Level: organization`, and creates the reading list `<governance>/policies.md` from [`templates/heim/governance-compliance/policies.md`](../../templates/heim/governance-compliance/policies.md). The governance folder is the floor plan's `governance:` key, or `governance-compliance/` in heimdocs when the key is missing ([heim-floor](../heim-floor/tool.md)).

## Commands

```bash
python agents/heim/tools/governance-init/init.py --org northwind --name "Northwind Bakery"          # shows what it would write
python agents/heim/tools/governance-init/init.py --org northwind --name "Northwind Bakery" --yes    # writes
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/governance-init/init.py`. `--heim <folder>` points at another Heim; `--date` sets the date.

## What it does and refuses

- **Never overwrites.** A file that exists is kept and listed as kept; a policy started earlier gets only the files it lacks. `policies.md` that exists is never changed: when it does not list the business, the tool says to add section 2 by hand.
- **Refuses a synced copy:** a folder with a `.source` file is changed only in its source Heim (exit 3).
- **Refuses a private Heim** (`kind: private`): it has no governance (exit 2).
- **Refuses `heim` and `wds` as folder names,** which belong to the defaults.
- **The `governance:` key:** a `heimai.yaml` without it gets `governance: <folder>/`, in place of the template's commented line; a `heim.yaml` (format 1) gets a note to add it by hand.
- **Leaves its trace** (test 1 gaps 6 and 7, HEI-283): it adds a `governance:` line under the floor plan's `structure:` (none is started for a Heim without one; a line already there is kept) and stamps the policy folder in `.heimai/made.log` (`governance-init policy <folder>`), so `rule-check` finds neither `unplaced` nor `by-hand`. `set-kind business` starts it through this tool and leaves the same trace.
- **Notes, without acting:** a Heim default not yet synced in (`heim-sync` writes it after a yes), and an older policy folder to move into the new one with `git mv` after a yes.
- It does not commit. It prints the commit message to use.

A localized policy renames its files by hand after the first run (`framework.md` to `ramverk.md`) and updates the links between them; the tool then sees the folder as existing and adds nothing.

Exit codes: 0 done or shown, 2 refused or no Heim, 3 the folder is a synced copy.
