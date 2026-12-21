---
tool: heim-floor
used_by: [saga, freya, mimir, idun]
skills: [brief, impact-map, project-setup]
needs: Python 3.10+
version: 0.2.0
---

# heim-floor

Finds a Heim and its folders through its floor plan, so no tool carries a fixed path. The root is the nearest folder at or above the current folder (or `--heim`) holding `.heimai/heimai.yaml` (decision 34) or `heim.yaml` (today); when both are there, `.heimai/heimai.yaml` wins. In `heim.yaml` (`heim: 1`) `heimdocs:` is relative to the root (default `.`) and `projects:` (default `projects/`, may be a list), `sessions:` and `governance:` are relative to `heimdocs:`. In `heimai.yaml` (`heimai: 2`) every path is relative to the root and a missing key means `.heimai/<key>/` ([heimai-yaml.md](../../../../../../floor-plan/heimai-yaml.md)). The tools `brief`, `impact-map`, `project-scaffold` and `project-log` import it; it also reads small YAML (PyYAML when installed, else the flat keys of a floor plan and `feature.yaml`).

## Commands

```bash
python agents/heim/tools/heim-floor/floor.py [--heim <folder>]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/heim-floor/floor.py`.

It prints the Heim's name and root, the floor plan it read and its format, the heimdocs, projects, sessions, governance, brand and agents folders relative to the root, with `(missing)` after a folder that does not exist, and the woken agents. The brand folder is the floor plan's `brand:` key (from the root) when it exists, else `03-brand/` or `brand/` under heimdocs; `brand_target` also follows `parent:` to the parent Heim's and, when none exists, gives the planned path. The impact map folder is the floor plan's `impact_map:` (from the root in `heimai: 2`, from heimdocs in `heim: 1`), else the first `*impact-map/` under heimdocs.

**The agents.** In `heimai: 2` the agents folder is `agents:` (default `.heimai/agents/`) and the woken agents are `agents_woken:`; in `heim: 1` the woken agents are `agents:` (decision 32) and the folder is `agents/` at the root or `agents_folder:`. A list under `agents:` in a `heimai: 2` file not yet renamed is still read as the woken agents.

In a tool, from the tool's own folder:

```python
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "heim-floor"))
import floor
f = floor.load(heim=args.heim)          # raises floor.FloorError
f.root, f.name, f.heimdocs, f.projects, f.sessions, f.governance, f.agents, f.woken
floor.agents_of(config, fmt)            # (the agents folder or None, the woken agents)
floor.glass_of(f); floor.owner_of(f, key); floor.app_folders(f, app); floor.app_folder(f, app, near=None)
floor.brand_folder(f); floor.brand_target(f); floor.own_brand_target(f); floor.impact_map_folder(f); floor.templates_dir(__file__); floor.read_yaml(path)
```

`floor.add_structure_line(text, key, line)` and `floor.remove_structure_line(text, key)` edit the `structure:` block of a floor plan's text for the scripts that make or remove a folder; `floor.made(root)` reads the ledger's last field, so a script name with a space is read right.

**A folder found by its app** (open-glass story 8.2, decision 62). In a Heim whose floor plan has `glass:`, a tool asks for the folder an app runs, never for a folder's name, so the person may rename or move any folder: `floor.app_folder(f, "impact-map", near=<where the tool works>)` gives the nearest one (None when none runs it, or when two are equally near: then the tool asks), `floor.app_folders(f, app)` every one (several impact maps or briefs in one Heim), `floor.owner_of(f, key)` the app that owns a folder by its path under `.heimai/` (the nearest entry with apps above it, else `folder`). `impact_map_folder` asks the impact map app first. `glass_of` needs PyYAML for the nested map.

**The ledger** (story 5.21 AC9): `floor.stamp(path, script, kind)` appends one line, `<date> <script> <kind> <path>`, to `.heimai/made.log` in the outermost Heim of the same git checkout, the path relative to that Heim; a line already there is not written twice, and a Heim's own root is stamped as its floor plan. `floor.made(root)` returns the paths. Every script that makes a structure calls `stamp` when it writes (heim-scaffold `create`, `sub-heim` and `add-person`, project-scaffold, brief `new`, presentation `new`, thread, field, impact-map `new`, scenario `new`); `rule-check` reads the file and reports a structure with no line (`by-hand`). A script that makes a new kind of structure calls `stamp`, and `rule-check`'s `STRUCTURE_FILES` learns its marker.

Exit codes: 0 found, 2 no Heim or a floor plan that cannot be read.
