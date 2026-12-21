---
tool: heim-scaffold
used_by: [idun]
skills: [onboarding]
tools: [heim-floor, brief, impact-map]
needs: Python 3.10+
version: 0.9.0
---

# heim-scaffold

Creates a new Heim's floor plan (`.heimai/heimai.yaml`, `heimai: 2`) and folders from [`templates/heim/`](../../templates/heim/), adds a person's folder to a Heim that exists, changes an existing Heim's kind, and makes a sub-Heim. It shows what it would write and writes nothing without `--yes`; it never overwrites, and a folder that is already a Heim is refused. What it writes is the least a Heim needs, **with its brief and its impact map made at once, empty** (0.8.0, HEI-59, PRD 5.21 AC18; Mårten, 2026-12-18, on Sans: the Heim had no impact map and its brief was made at project level): after the files, `create --yes` runs `brief.py new` on the floor plan's `brief:` folder and `impact-map/new.py` on its `impact_map:` folder, so every place stands as `[needed: ...]` and the glass's Documentation shows Brief and Impact map from the first minute. They are the Heim's, never a project's. Their folders are `brief/` (with `brief.md`) and `impact-map/` (0.9.0; no numbers in names, open-glass story 8.8 AC6: `01-brief/` and `02-impact-map/` before), and in a Heim with `glass:` the brief folder gets `order: 1` and the impact map `order: 2` there (`shape.glass_orders`, the floor plan's comments kept); a new Heim is not given `glass:` by this tool. The projects and the policy are made later by the skills that own them.

## Commands

```bash
# a business's Heim in the current folder, with Idun and Saga woken
python agents/heim/tools/heim-scaffold/scaffold.py create --name "Northwind Bakery" --kind business \
  --agents idun,saga --person "Åsa Berg" --user asaberg            # shows the tree
python agents/heim/tools/heim-scaffold/scaffold.py create ... --yes                 # writes

# a person's own Heim, in a folder of its own
python agents/heim/tools/heim-scaffold/scaffold.py create --name "Åsa's Heim" --kind private --into ../asa-heim --yes

# a person joins a Heim
python agents/heim/tools/heim-scaffold/scaffold.py add-person saraek --name "Sara Ek" [--heim <folder>] --yes

# an existing Heim changes kind (private to business) and is named, described and given its language; shows the change, --yes writes it
python agents/heim/tools/heim-scaffold/scaffold.py set-kind business [--heim <folder>] [--name "Ekdala Bageri"] [--description "..."] [--language sv] --yes

# a brand or a part with its own brief, inside a Heim: its own floor plan, named by the parent's `sections:`
python agents/heim/tools/heim-scaffold/scaffold.py sub-heim "Sommarkaféet" [--heim <parent folder>] [--short-name <menu heading>] \
  [--description "..."] [--lang sv] [--into <folder from the parent's root>] [--own-users] --yes
```

`create` takes `--kind private|business|project`, and optionally `--into`, `--description`, `--organization`, `--logo`, `--heimdocs`, `--agents` (default `idun`), `--inherits <source>` (repeatable), `--lang` (default `en`), `--person`, `--user`, `--github`, `--date`.

## What `create` writes

| File | From |
|---|---|
| `.heimai/heimai.yaml` | `heimai.yaml`: `heimai: 2`, name, kind, `logo:` with `--logo`, language, every folder key from the Heim's root (`decisions:`, `brief:`, `impact_map:`, `brand:`, `progress:`, `projects:`, `users:`, `sessions:`, `tasks:`, `inbox:`), `agents_woken:`, a commented `inherits:` and, for a business, a commented `governance:` key (0.3.0; 0.2.0 wrote `heim.yaml`, `heim: 1`) |
| `AGENTS.md`, `CLAUDE.md` | `agents-md.md` (with the agents table, each agent's line from its persona) and `claude-md.md` |
| `.gitignore` | `gitignore.txt`: the note for the owner and large files stay out, the machine folder is in git, since the Watchdog commits the timeline there and the glass reads it (0.1.1; 0.1.0 left the whole machine folder out); when one exists, the lines it lacks are named, not added |
| `.gitattributes` | `gitattributes.txt`: `* text=auto eol=lf`, so git does not warn about line endings on every file in Windows (0.6.0); when one exists without `eol=lf`, the line is named, not added |
| `<heimdocs>/00-decisions.md` | `decisions.md` |
| `<heimdocs>/06-sessions/README.md` | `sessions-readme.md` |
| `<heimdocs>/users/README.md`, `users/_template/` | `users/` |
| `<heimdocs>/tasks/inbox.md` | `inbox.md` |
| `<heimdocs>/users/<user>/` | `users/_template/`, with `--user` |

**heimdocs** is `.heimai/` (decision 34), so a Heim dropped into an existing project, or into a folder of code, leaves the project's own files alone; 0.2.0 put the folders in `heimdocs/` when it found code. `--heimdocs <folder inside the Heim>` overrides it (`.` puts them at the root); every folder key in the floor plan follows it.

**Values are quoted when YAML needs it** (HEI-219 gap 4): a name, description or organization holding `: `, ` #`, a leading `-`, `[`, `"` or the like is written in double quotes, so the file always reads back as written; a plain value stays plain. `AGENTS.md` and the decisions file get the unquoted text.

**`set-kind`** (HEI-219 gap 2) changes the `kind:` line of the Heim found through heim-floor, keeping every other line and the line's comment, so a person's private Heim becomes a business's without being scaffolded again. It shows the change and writes only with `--yes`; it refuses `private` for a Heim with a `governance:` key (decision 15); the same kind changes nothing; and to `business` it starts the policy with governance-init, which also writes the floor plan's `governance:` line (test 1's third run, gap 4).

**`set-kind --name`, `--description`, `--language`** (HEI-245, the re-run's gaps 1, 2 and 12): an existing Heim is named, described and given its language by script, not by hand. Each flag rewrites its line in the floor plan, keeping the line's comment (a value YAML needs quoted is quoted), and `--name` and `--description` also rewrite `AGENTS.md`'s title and description line, the ones `create` wrote, so nothing there still says "My Heim". `--name` also rewrites decision 1 (`**<old name> is a Heim**`) and the title of `00-decisions.md`, so the Heim's own decisions do not keep the old name either (test 1 gap B, HEI-337). With `--name` alone, a description that only said the old name (or the default `<name>'s Heim`) follows the new name. The kind may stay the same: `set-kind private --name "..."` changes only the name. Without `--yes` it shows each change and writes nothing. **A business root** (`set-kind business` from another kind, with no `governance:` key) then runs `governance-init --org <the name in lowercase and hyphens> --name "<the name>"` itself and prints its result, so the policy starts at once; if that fails, it prints `[needed: …]` and the command to run by hand.

**`set-kind --organization "<name>"`** (HEI-268, test 1 gap 5) sets the `organization:` line the glass shows for the Heim, the same way as `--name` and `--language`: a client's Heim made from the template shows the client, not Whiteport, and speaks the client's language: `set-kind business --name "Ekdala Bageri" --description "…" --language sv --organization "Ekdala Bageri" --yes`.

**`--logo`** names the business's logo, an image file (svg, png, jpg, webp, gif) the agent has already saved in the Heim's documents, such as `03-brand/logo.svg`; the glass shows it beside the Heim's name in the Heim menu (open-glass, HEI-144). How the agent finds it: [business.md, The logo](../../skills/onboarding/references/business.md#the-logo).

## `sub-heim`: a Heim that must be kept apart, inside another

Story 5.21 AC4 (HEI-233; HEI-219 gaps 1, 5 and 10, evaluation 2 to 5 of heim-test). The case: several Heims in one repo that must be kept apart. A business with several parts (two brands, a department, a second business) is one Heim, and each part is a project (`project-scaffold create`), not a sub-Heim (Mårten, 2026-12-10; [structures.md](../../structures.md)). A stretch of work is a thread.

`sub-heim "<name>"` shows what it would write and writes nothing without `--yes`. With `--yes` it:

1. writes the sub-Heim's own floor plan from [`templates/heim/sub-heimai.yaml`](../../templates/heim/sub-heimai.yaml): `<slug>/.heimai/heimai.yaml`, beside the parent's `.heimai/` as Northwind's and Friends of the Coast's sub-Heims are, so the brief lies at `<slug>/.heimai/brief/` and never under a second `.heimai/` (test 1, gap 7; `--into` moves the folder, from the parent's root), `heimai: 2`, `name:` (the glass's heading, or `short_name:` when given), `description:`, `kind: project`, `language:` (the parent's unless `--lang`), **`parent:`** (the path from the sub-Heim to its parent's root, `..` for the default place) and the folder keys `brief:`, `brand:`, `progress:`, `projects:`; nothing else, no folders;
2. adds the folder to the **parent's `sections:`** (or `brands:`, which the glass reads the same way) as one line, in order, keeping every other line and comment; a `sections:` written inline (`[a, b]`) is refused until it is a list. This is the name the glass finds it by (open-glass 7.18): it reads the heading from the sub-Heim's own `short_name:`, else `name:`, so the menu says *Sommarkaféet*, not the folder's name;
3. **removes the parent's placeholder folders** (HEI-268, test 1 gap 6): when the parent's `brief:` or `impact_map:` folder holds only the template's placeholder `README.md` (the one that says to delete it when the first document is written), it is removed with its key in the floor plan (test 1's third run: the key alone kept an empty Brief in the menu), since the work lies in the sub-Heims and an empty Brief and Impact map would otherwise show in the menu and on the start page; a folder with anything else in it stays;
4. checks its own result with `brief/shape.py` (kind `sub-heim`) and prints `structure: <folder>: ok` or each finding, exit 1 on a finding, then `[needed: its brief …]`: the brief is made next by `brief.py new` in the sub-Heim.

**Its trace** (test 1 gaps 8 and 9, HEI-283): the sub-Heim's floor plan has a `structure:` of its own (`_`, brief, brand, progress, projects), so `rule-check` places its documents; when `sub-heim` removes the root's `brief:` or `impact_map:` key it removes that key's `structure:` line too; and the sub-Heim is stamped in `.heimai/made.log`. `set-kind business` leaves the policy's trace through [governance-init](../governance-init/tool.md).

**No machinery.** A sub-Heim has **no `AGENTS.md`, `CLAUDE.md`, users, sessions or inbox**: the parent's are used, so none of them shows as a document in the glass (evaluation 5). `--own-users` is the exception for a part with its own people: it adds `AGENTS.md`, `.heimai/users/` (README and `_template/`), `.heimai/06-sessions/`, `.heimai/tasks/inbox.md` and the keys for them. The structure check allows them only when the floor plan has a `users:` key.

**Refuses** (nothing written): a folder outside the parent (exit 2), a parent with a `heim: 1` floor plan (exit 2), a folder that already holds a floor plan (exit 3). Run twice, the second run changes nothing. It never makes the brief, the brand or the people: those are `brief.py new`, the brand step and `add-person`.

**The key is `sections:`, not `heims:`.** The first drafts of the story named a `heims:` key; `heims:` is the person's own Heim's list of repos (floor-plan story), and the glass has read `sections:` since open-glass 7.18, so the script writes the key the glass reads (decided by Idun, HEI-233).

**Checked** in heim-test by capability test 1 (PRD 5.21 AC11), and on friends-of-the-coast's two sub-Heims, which were made by hand (HEI-193) and now carry `parent: ..`, so the check knows them: both pass.

## Refuses

- a `--heimdocs` outside the Heim (exit 2);
- a folder that already has `heim.yaml` or `.heimai/heimai.yaml` (exit 3): show it with `heim-status` instead;
- governance for a private Heim (decision 15);
- a `--logo` that is not an image file inside the Heim's documents, or is not there yet (exit 2);
- a person whose folder exists (`add-person`, exit 3): it lists what is there.

It does not commit, create a repo or install anything; `heim-setup` creates the repo and the git tool commits. Tested in `test_scaffold.py` (`create` writes `brief/brief.md` and `impact-map/impact-map.yaml`, and `floor.impact_map_folder` finds the map; with `glass:` their order is written there) (`python -m unittest discover -s <this folder>`): the output passes `floor.py` and reads back as `heimai: 2` with a `brief:` key, a description with a colon is quoted, `set-kind` changes private to business, takes `--name`, `--description` and `--language` (class `SetKindFlags`: one test per flag, and the business root's policy started) and refuses the private-with-governance case, add-person finds the users folder, and the sub-Heim tests (`SubHeim`): its own floor plan with `parent:` and nothing else, named under `sections:` (a second one is added in order, a `brands:` list keeps its comments), `--own-users` adds the machinery and still passes, the check finds a machinery file and an unnamed sub-Heim, and a folder outside the Heim or a `heim: 1` parent is refused.
