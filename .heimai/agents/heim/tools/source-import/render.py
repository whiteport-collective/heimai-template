"""render: turn a source's templated workflow into plain files an agent reads (story 5.24).

Some sources ship a skill as templates that their own installer renders in each project
(BMad 7: workflow.md and step files as Jinja2, values from customize.toml and a _bmad/ config).
A Heim has no such installer. source-import renders them once, at import, with the values the
recipe gives, so the skill in the Heim is plain Markdown. The source's code is never run: the
templates are rendered in Jinja2's sandbox, against values this module builds.

A recipe's `render:` list, each entry:

    - skill: skills/build            # a folder the take step produced
      workflow: {review: quick}      # merged over customize.toml's [workflow]
      agent: {}                      # merged over customize.toml's [agent]

and `render_config:` once for all of them:

    config: {core: {output_folder: "...", project_name: "..."}}
    initiative_folder: "..."
    skill_root: "agents/{source}/{skill}"   # what {skill-root} becomes; the default

Merge rules (as the source's own): a string replaces, a list appends, a table merges key by key,
a list of tables merges by `id` or `code` (a match replaces, a new one appends).
"""
from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any


class RenderError(Exception):
    pass


# ---------------------------------------------------------------- merging

def _keyed(items: list) -> str | None:
    for key in ("id", "code"):
        if items and all(isinstance(i, dict) and key in i for i in items):
            return key
    return None


def merge(default: Any, override: Any) -> Any:
    if isinstance(default, dict) and isinstance(override, dict):
        out = dict(default)
        for k, v in override.items():
            out[k] = merge(default[k], v) if k in default else v
        return out
    if isinstance(default, list) and isinstance(override, list):
        key = _keyed(default) or _keyed(override)
        if key:
            out = list(default)
            for item in override:
                hit = next((n for n, d in enumerate(out) if d.get(key) == item.get(key)), None)
                if hit is None:
                    out.append(item)
                else:
                    out[hit] = item
            return out
        return default + override
    return override


# ---------------------------------------------------------------- values as the templates see them

def _md_list(items: list[str]) -> str:
    if not items:
        return "_None._"
    lines = []
    for item in items:
        first, *rest = (item.splitlines() or [""])
        lines.append("- " + first)
        lines.extend("  " + r for r in rest)
    return "\n".join(lines)


class _List(list):
    def __str__(self) -> str:
        if self and all(isinstance(i, dict) for i in self):
            if all("code" in i for i in self):
                return _md_list(["\n".join(f"{k}: {v}" for k, v in t.items()) for t in self])
            active = [t for t in self if str(t.get("instruction", "")).strip()]
            if not active:
                return "No active review layers. HALT with blocking condition `no active review layers`."
            parts = []
            for t in active:
                head = f"#### {t.get('name', t.get('id'))} (`{t.get('id')}`)"
                when = f"\n\nRun only when: {t['when']}" if t.get("when") else ""
                parts.append(f"{head}{when}\n\n{t['instruction'].strip()}")
            return "\n\n".join(parts)
        return _md_list([str(i) for i in self])


class _Table:
    def __init__(self, data: dict, path: str, root: dict | None = None):
        self._data, self._path, self._root = data, path, root

    def _find(self, data: Any, key: str) -> list:
        hits = []
        if isinstance(data, dict):
            for k, v in data.items():
                if k == key and not isinstance(v, (dict, list)):
                    hits.append(v)
                hits += self._find(v, key)
        return hits

    def _get(self, name: str) -> Any:
        if name in self._data:
            return wrap(self._data[name], f"{self._path}.{name}")
        if self._root is not None:  # config.key finds a scalar anywhere in the config, as the source does
            hits = set(map(str, self._find(self._root, name)))
            if len(hits) == 1:
                return hits.pop()
            if len(hits) > 1:
                raise RenderError(f"ambiguous config value `{name}`")
        raise RenderError(f"missing value `{self._path}.{name}`")

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self._get(name)

    def __getitem__(self, name: str) -> Any:
        return self._get(name)

    def __str__(self) -> str:
        raise RenderError(f"`{self._path}` is a table, not a value")


def wrap(value: Any, path: str) -> Any:
    if isinstance(value, dict):
        return _Table(value, path)
    if isinstance(value, list):
        return _List(value)
    return value


# ---------------------------------------------------------------- rendering one skill

def _bind(value: Any, root: str) -> Any:
    if isinstance(value, str):
        return value.replace("{skill-root}", root)
    if isinstance(value, list):
        return [_bind(v, root) for v in value]
    if isinstance(value, dict):
        return {k: _bind(v, root) for k, v in value.items()}
    return value


def render_skill(sources: dict[str, str], customize: str | None, entry: dict, settings: dict,
                 skill_root: str) -> dict[str, str]:
    """Render a skill's Markdown sources (name relative to the skill -> text). Returns name -> rendered
    text, with workflow.md's output under SKILL.md's body key `workflow.md` and empty outputs dropped."""
    import jinja2
    from jinja2.sandbox import SandboxedEnvironment

    if "workflow.md" not in sources:
        raise RenderError("render: the skill has no workflow.md")
    defaults = tomllib.loads(customize) if customize else {}
    workflow = merge(defaults.get("workflow", {}), entry.get("workflow") or {})
    agent = merge(defaults.get("agent", {}), entry.get("agent") or {})
    config = settings.get("config") or {}

    def rendered(name: str) -> str:
        if name not in sources:
            raise RenderError(f"rendered() names a file the skill does not have: {name}")
        return f"{skill_root}/{'SKILL.md' if name == 'workflow.md' else name}"

    def halt(message: Any) -> str:
        raise RenderError(f"the template halts: {message}")

    variables = {
        "config": _Table(_bind(config, skill_root), "config", root=_bind(config, skill_root)),
        "workflow": _Table(_bind(workflow, skill_root), "workflow"),
        "agent": _Table(_bind(agent, skill_root), "agent"),
        "initiative_folder": settings.get("initiative_folder", ""),
        "rendered": rendered,
        "halt": halt,
    }
    bound = {n: t.replace("{skill-root}", skill_root) for n, t in sources.items()}
    env = SandboxedEnvironment(loader=jinja2.DictLoader(bound), undefined=jinja2.StrictUndefined,
                               autoescape=False, keep_trailing_newline=True, trim_blocks=True, lstrip_blocks=True)
    out = {}
    for name in sources:
        try:
            text = env.get_template(name).render(variables)
        except RenderError as e:
            raise RenderError(f"{name}: {e}") from None
        except jinja2.TemplateError as e:
            raise RenderError(f"{name}: {type(e).__name__}: {e}") from None
        if text.strip():
            out[name] = text
    return out


def render_into(files: dict[Path, Any], root: Path, source: str, recipe: dict,
                split_front_matter, join_front_matter) -> list[str]:
    """The import step: render each `render:` entry in place in `files` (target path -> content).
    SKILL.md keeps its front matter and gets the rendered workflow as its body; workflow.md,
    customize.toml and the source's module file go. Returns the report lines. The front-matter
    functions are source_import's, passed in so there is one copy of them."""
    settings = recipe.get("render_config") or {}
    applied = []
    for entry in recipe.get("render") or []:
        folder = root / entry["skill"]
        name = folder.name
        skill_root = settings.get("skill_root", "agents/{source}/{skill}").format(source=source, skill=entry["skill"])
        texts = {p: (c if isinstance(c, str) else c.decode("utf-8")) for p, c in files.items()
                 if p.suffix == ".md" and p.name != "SKILL.md" and folder in p.parents}
        sources = {p.relative_to(folder).as_posix(): t for p, t in texts.items()}
        custom = files.get(folder / "customize.toml")
        out = render_skill(sources, custom if isinstance(custom, str) or custom is None else custom.decode(),
                           entry, settings, skill_root)
        for p in texts:
            files.pop(p)
        for rel, text in out.items():
            if rel != "workflow.md":
                files[folder / rel] = text
        stub = files.get(folder / "SKILL.md")
        fm, _ = split_front_matter(stub if isinstance(stub, str) else "")
        files[folder / "SKILL.md"] = join_front_matter(fm, out.get("workflow.md", ""))
        for extra in entry.get("drop", ["customize.toml", "bmod.toml"]):
            files.pop(folder / extra, None)
        applied.append(f"rendered `{entry['skill']}`: {len(out)} templates with the recipe's values, "
                       f"the workflow as SKILL.md")
    return applied
