---
tool: scenario-index
used_by: [freya]
skills: [ux-scenarios, ux-design]
needs: Python 3.10+, PyYAML
version: 0.1.1
---

# scenario-index

Lists a project's scenarios and their steps with the usage goal each step serves, checks every tag against the impact map and every step against the page and state it calls, and writes the index the glass and ux-design read. A tag is `Persona / Force`, as the persona and the force are named in `impact-map.yaml` (a persona may be named by its first name alone); several are separated by `;`. It replaces the earlier scenario-writer index mode. The Heim, its projects and the map are found through the floor plan ([heim-floor](../heim-floor/tool.md)). This is story 5.2 in the [PRD](../../../../../prd/prd.md), with the pages and states of story 5.15.

## Starting a scenario

```bash
python agents/heim/tools/scenario-index/new.py camp "Book a camp" --persona Hanna --force "Safe booking"
```

**`new.py <project> "<Title>" --persona <name> --force <name>`** writes `07-design/scenarios/NN-<slug>.md` from [the template](../../templates/scenario.md), numbered after the highest in the folder (`00-index.md` is not counted), with the persona's full name, the `Persona / Force` goal and the language (`--lang`, else the floor plan's `language:`, else `en`) filled and every place the persona walks `[needed: …]`, printed with its line. When the project's or the Heim's impact map exists the persona and force must be on it, or it stops with exit 2 and the nearest names; an older `C-UX-Scenarios/` is only read, never added to. It never overwrites. Then fill the steps and run `check` below (story 5.21 AC6).

## Commands

```bash
python agents/heim/tools/scenario-index/index.py list walkies
python agents/heim/tools/scenario-index/index.py check
python agents/heim/tools/scenario-index/index.py write walkies
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/scenario-index/index.py`. `--heim <folder>` names the Heim when the command runs outside it.

`<project>` is a folder name under the projects folder(s), a path to a project folder, or `heim` for the Heim's own heimdocs. Without it, `list` and `check` go through every project that has scenarios.

**What it reads.** The scenarios are `<project>/07-design/scenarios/*.md` (decision 26), each from [the template](../../templates/scenario.md); `00-index.md` is skipped. An older project's `C-UX-Scenarios/` is read too, never written. From each file: `title`, `persona`, `goal` and `status` from the front matter (else the first heading and a `**Persona:**` line), and the table under `## Steps` with the columns `#`, `Page`, `State`, what they do and `Serves`: the Page cell links to `../pages/<path>.md`, the State cell to the state in it, `../pages/<path>.md#<state>`. The older table under `## Screens` (`#`, `Screen`, a description, `Serves`, a screen linking to `../pages/<page>/spec.md` or named by its name) and the older numbered list form (`1. **Name**`, without tags) are read too, without states.

**The pages** are `<project>/07-design/pages/**/*.md`, each from [the page template](../../templates/page.md), and the older `pages/<page>/spec.md`. From each: the states in its `.states` block (`#### Name {#id}`, with the object in its Marker row, the step links in its Steps row, `../scenarios/NN-x.md#sN`, and its show marks), the object ids in its `.objects` block (or the older `Object id` rows), and its sketch blocks (`::: {#id .block}`). The map is `*impact-map/impact-map.yaml` in the project, else the Heim's, at the floor plan's `impact_map:` (heim-floor's `impact_map_folder`), since a project inherits the Heim's map until it has its own.

**`list`** prints, per project, the scenarios folder and the map it used, then each scenario with its persona, goal and status, each step with its page and state, its tags and `page` when the page is designed, and the pages as a tree with their states. `--json` gives the same as data, with each page's states, markers, step links, sketches and objects. **`check`** prints only the problems. Both end with the problems and a summary line ending `Every tag is on the map.` or `Not on the map.`

Errors (the map cannot be trusted to match the design):

- no scenarios folder, or no impact map in the project or the Heim;
- a scenario's persona that is not on the map;
- a tag (on a step, or the scenario's `goal`) that is not `Persona / Force`, names a persona not on the map, or a force that persona does not have; the nearest name is suggested;
- a step on a page that exists, with no state or a state the page does not have; the nearest state is suggested.

Warnings: a step with no tag, a step on a page not designed yet, a state that does not link back to a step that calls it, a state's step link to a step that does not exist or calls another state, a marker on an object the page's Objects do not have, a state a step calls with no sketch, a show mark whose sketch block is missing, a sketch block no state shows, the same screen twice in one scenario (the older form only: in the new form a page may come back), a scenario with no steps or more than 15 (split it), and a goal that is a force away.

**`write <project>`** writes `07-design/scenarios/00-index.md`: a table of the scenarios, the pages as a tree, each with its states and the steps that call them, its tags and a link to the page or `not yet`, and every force on the map with the pages that answer it, so the design can be read backwards from the map and a force nobody designs for shows. It refuses while there is an error, in an older `C-UX-Scenarios/`, and over a `00-index.md` it did not write (it recognises its own by the first line); otherwise it rewrites its own file. It prints `wrote` or `updated` and the path.

## Exit codes

0 no errors (warnings allowed), 1 an error in the scenarios or a refusal, 2 no Heim, or a file or map that cannot be read.
