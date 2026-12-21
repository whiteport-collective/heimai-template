"""Tests for render.py: python -m unittest test_render (from this folder). Needs jinja2."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402
from source_import import join_front_matter, split_front_matter  # noqa: E402

CUSTOM = """
[workflow]
route = "auto"
persistent_facts = []
layers = [{ id = "a", name = "A", instruction = "look" }]
"""


def run(sources, entry=None, settings=None, custom=CUSTOM):
    return render.render_skill(sources, custom, entry or {}, settings or {}, "agents/x/skills/s")


class Merge(unittest.TestCase):
    def test_rules(self):
        d = {"s": "a", "l": [1], "t": {"x": 1, "y": 2}, "k": [{"id": "a", "v": 1}]}
        o = {"s": "b", "l": [2], "t": {"y": 3}, "k": [{"id": "a", "v": 9}, {"id": "b", "v": 2}]}
        self.assertEqual(render.merge(d, o), {"s": "b", "l": [1, 2], "t": {"x": 1, "y": 3},
                                              "k": [{"id": "a", "v": 9}, {"id": "b", "v": 2}]})


class Render(unittest.TestCase):
    def test_values_and_links(self):
        out = run({"workflow.md": "{{ workflow.route }} {{ rendered('step-1.md') }}\n{{ workflow.persistent_facts }}\n",
                   "step-1.md": "{{ config.output_folder }} {{ initiative_folder }}/x\n"},
                  entry={"workflow": {"route": "oneshot"}},
                  settings={"config": {"core": {"output_folder": "08-development"}}, "initiative_folder": "tasks"})
        self.assertEqual(out["workflow.md"], "oneshot agents/x/skills/s/step-1.md\n_None._\n")
        self.assertEqual(out["step-1.md"], "08-development tasks/x\n")

    def test_layers_render_as_sections(self):
        self.assertIn("#### A (`a`)\n\nlook", run({"workflow.md": "{{ workflow.layers }}\n"})["workflow.md"])

    def test_skill_root_bound(self):
        self.assertEqual(run({"workflow.md": "{skill-root}/r.md\n"})["workflow.md"], "agents/x/skills/s/r.md\n")

    def test_halt_and_missing_stop(self):
        with self.assertRaises(render.RenderError):
            run({"workflow.md": "{{ halt('no') }}"})
        with self.assertRaises(render.RenderError):
            run({"workflow.md": "{{ workflow.nope }}"})
        with self.assertRaises(render.RenderError):
            run({"workflow.md": "{{ rendered('gone.md') }}"})

    def test_sandbox_refuses_internals(self):
        with self.assertRaises(render.RenderError):
            run({"workflow.md": "{{ ''.__class__.__mro__ }}"})

    def test_empty_output_dropped(self):
        self.assertNotIn("e.md", run({"workflow.md": "x\n", "e.md": "{% if false %}y{% endif %}"}))


class RenderInto(unittest.TestCase):
    def test_skill_md_gets_the_workflow(self):
        root = Path("/h/agents/x")
        f = root / "skills" / "s"
        files = {f / "SKILL.md": "---\nname: s\n---\nRun the renderer.\n", f / "workflow.md": "Do {{ workflow.route }}.\n",
                 f / "customize.toml": CUSTOM, f / "bmod.toml": "[skill]\n", f / "LICENSE": b"MIT"}
        applied = render.render_into(files, root, "x", {"render": [{"skill": "skills/s"}]},
                                     split_front_matter, join_front_matter)
        self.assertEqual(sorted(p.name for p in files), ["LICENSE", "SKILL.md"])
        fm, body = split_front_matter(files[f / "SKILL.md"])
        self.assertEqual((fm["name"], body.strip()), ("s", "Do auto."))
        self.assertEqual(len(applied), 1)


if __name__ == "__main__":
    unittest.main()
