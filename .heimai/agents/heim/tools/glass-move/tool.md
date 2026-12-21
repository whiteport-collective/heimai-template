---
tool: glass-move
used_by: [idun]
skills: [manage-capabilities, glass-app]
tools: [heim-sync]
needs: Python 3.10+, PyYAML, git
version: 0.5.1
lang: en
---

# glass-move

Moves one Heim to the new glass (open-glass [story 8.8](../../../../../../open-glass/prd/prd.md#story-88-every-heim-moved-over), decision 62): its folders into the tree the menu shows, `glass:` written from the floor plan's role keys, `menu:` and `view.yaml`, and every relative link to a moved file rewritten. Idun runs it Heim by Heim, newest first, on a branch `glass/tree` of the Heim, then checks the branch in the glass beside the old glass (story 8.8 AC3 and AC4; Mårten, 2026-12-18).

```bash
python agents/heim/tools/glass-move/move.py plan --heim <root>          # what it would do
python agents/heim/tools/glass-move/move.py run  --heim <root> --yes    # does it, and writes a line in made.log
python agents/heim/tools/glass-move/move.py apps --heim <root> [--yes]  # a Heim already moved: the heimapp.yaml files it lacks
```

## What it does

- **Documentation** (`documentation/`, a heading): Progress (with the decisions file in it, as Decisions), Pitch, Brief, Impact map, SEO, Marketing, Content, Arguments and the design system, each moved from its role key (`progress:`, `brief:` …), with its old label and symbol, in the old glass's order.
- **Assets** (`assets/`, a heading): Sessions, Team (`users:`) and Communication; Governance & compliance moves there too but is hidden in the menu (Mårten, 2026-12-19).
- **What stays where it is:** the agents' copy and `tasks/`, which tools find by fixed paths, each with its label and symbol: Agents after Assets, in its group; Tasks on top, under Heim and the queue (Mårten, 2026-12-19).
- **Projects** keep their place, under a Projects heading.
- **Each folder's deck** (`presentation.html`, `overview.html`) is made a deck folder of its name (open-glass story 8.2 AC7): the page becomes `overview/index.html`, its script (`overview-script.md`, `presentation-script.md`) goes with it under its own name, hidden, and a file in the deck's folder that only the deck names (its images) goes into it at the same place; a file a document names too stays. The page's own links (`href`, `src`, `data-doc`) are rewritten one level deeper. The deck folder is the folder's Overview, first, with the presentation symbol, run by the presentation app and carrying it in `heimapp.yaml`. A document that only showed the deck (`show: presentation.html`) is removed, since the deck folder is that item now; a deck whose name is taken by a folder stays a page, with a note. The old script is not the presentation app's Manus (`script.md`), which the app writes from the slides. A folder whose `view.yaml` named the brief's template is run by the brief app. `menu: rename:` becomes a label; any other `menu:` line is named for the person.
- **No numbers that only order** (story 8.8 AC6): a one- or two-digit prefix comes off every folder and document it moves (`01-brief.md` to `brief.md`, `02-kravbild.md` to `kravbild.md`), its order kept as `order:` in `glass:`, and a deck or script beside it that names it bare (`data-doc="01-brief.md"`, `**Document:** 01-brief.md`) names it anew. An id or a date naming one object (`2026-05-14-…`, `001-01-…`) stays; a name already taken keeps its number, with a note.
- **Each folder carries its app** (open-glass story 8.2 AC9): every folder `glass:` runs by an app gets a `heimapp.yaml` naming the app that owns it and where it is fetched from, Heim's apps from the public HeimAI at the version of the Heim's copy (`source: github:whiteport-collective/HeimAI/agents/heim/apps/brief@brief-v0.4.0`), written with its cache in `glass:`. A folder that has one keeps it, noted where it names another app than the cache; an app that is not Heim's is noted for the person to write by hand. `apps` does the same for a Heim moved before this.
- **Hidden:** `made.log`, `decide.yaml`. Every `view.yaml` is removed, since the folder's app draws it now.
- The role keys in `heimai.yaml` are rewritten in place (comments kept), `menu:` taken out and `glass:` added at the end.

After it: commit on the branch, run heim-sync (which brings the folder app, the apps `glass:` names and their runtime), and check the Heim in the glass on that branch.

## Not yet

- A Heim in `heim: 1` (`heim.yaml` at the root) is refused; HeimAI-Dev's `heimdocs/` and alex-heim need their own plan.
- A link inside an HTML page is rewritten only as `href`, `src` and `data-doc` attributes, never inside a script or a style sheet.
- The brief tool still looks for `overview.html` beside the brief; in a moved Heim it does not yet find the deck folder.
