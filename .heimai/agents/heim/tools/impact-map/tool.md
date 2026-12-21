---
tool: impact-map
used_by: [saga]
skills: [impact-map]
tools: [heim/heim-floor]
needs: Python 3.10+, PyYAML
version: 0.1.1
---

# impact-map

Checks an impact map's content in `impact-map.yaml` and ranks each persona's driving forces, so the map can be trusted before the glass draws it (open-glass FR34). It replaces the checks and the one threshold definition of the earlier trigger-map render; there is no render tool, since the glass draws the map from the file. Without a path it checks the Heim's `impact-map.yaml`, in the folder the floor plan's `impact_map:` names (else the first `*impact-map/` under heimdocs), found through the floor plan ([heim-floor](../heim-floor/tool.md)). This is story 5.1 in the [PRD](../../../../../prd/prd.md).

## Commands

```bash
python agents/heim/tools/impact-map/new.py --project "Ekdala Bageri" --person "Åsa"
python agents/heim/tools/impact-map/new.py impact-map --workshop "The goals"
```

**`new.py [folder]`** starts a map from [the template folder](../../templates/impact-map/): `impact-map.yaml` with the project, person and date filled and every place `[needed: …]`, in the folder given, else the Heim's impact map folder (heim-floor; an old `02-impact-map/` is found too), else `impact-map/` under heimdocs (no number in the name, open-glass story 8.8 AC6). `--workshop "topic"` adds the next `workshop-<n>-<topic>.md` note. It never overwrites (`skipped`), says when the floor plan does not point at the folder (add `impact_map:` to it, or the glass and scenario-index do not find the map), and ends with `validate.py` on the result, so the agent sees every `[needed: …]` it fills. The workshops fill the content; the folder and its names are the script's (story 5.21 AC6).

Checking:

```bash
python agents/heim/tools/impact-map/validate.py impact-map
python agents/heim/tools/impact-map/validate.py impact-map/impact-map.yaml
python agents/heim/tools/impact-map/validate.py --heim <folder>
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/impact-map/validate.py`.

## What it checks

Errors make the map invalid:

- the YAML does not parse;
- `goals` missing or empty; a goal without `id`, `name` or `objectives`; an objective without `target`;
- an id used twice anywhere in the map: the goals' `G1`, the personas' `P1` and the forces' `F1` are one set, since a scenario's step links to a persona or force by its id (open-glass 3.23 AC2);
- `personas` missing or empty; a persona without `name`, `priority`, `goals` or `forces`, or naming a goal id that does not exist;
- a force whose `dir` is not `+` or `-`, without `what`, `why` or `when`, or whose `f`, `i` or `fit` is not a whole number 1-5.

Warnings do not:

- more than three goals, or more than three objectives in a goal: above the default of three, not an error;
- a goal, a persona or a force whose name is still `[needed: …]`: a place from [the template](../../templates/impact-map/impact-map.yaml) not yet filled, one warning per goal or persona (its targets and its forces are not counted again);
- a target that is still `[needed: …]`;
- fewer than three or more than five forces in a direction;
- a persona or a force without `id`: no scenario step can link to it (a map from before the ids still holds);
- a `{{placeholder}}` left from the template.

## What it prints

The project, its status and how many goals and personas; the errors; the warnings; every `[needed: …]` marker with where it is (`goals[G1].objectives[0].target`); then per persona, by its id and name, its forces with their ids ranked by `f + i + fit`, labelled with the one threshold definition at the top of the script: 13-15 high, 10-12 medium, below 10 low. The last line is `Result: valid` or `Result: INVALID` with the counts.

## Exit codes

0 valid (warnings allowed), 1 invalid, 2 the file cannot be read or PyYAML is missing.
