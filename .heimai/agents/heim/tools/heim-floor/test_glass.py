"""Open-glass story 8.2 (decision 62): a tool finds a folder by the app that runs it, never by its name."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import floor  # noqa: E402

PLAN = """heimai: 2
name: T
glass:
  documentation: { form: heading }
  documentation/impact-map: { apps: [impact-map] }
  projects/sans/karta: { apps: [impact-map, presentation] }
"""


class GlassApps(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        for p in ("documentation/impact-map", "projects/sans/karta"):
            (self.d / ".heimai" / p).mkdir(parents=True)
        (self.d / ".heimai/heimai.yaml").write_text(PLAN, encoding="utf-8")
        self.f = floor.load(heim=self.d)

    def rel(self, p):
        return p.relative_to(self.d).as_posix() if p else None

    def test_owner_is_the_nearest_with_apps(self):
        self.assertEqual(floor.owner_of(self.f, "projects/sans/karta/research"), "impact-map")
        self.assertEqual(floor.owner_of(self.f, "documentation"), "folder")

    def test_every_folder_of_an_app(self):
        self.assertEqual([self.rel(p) for p in floor.app_folders(self.f, "impact-map")],
                         [".heimai/documentation/impact-map", ".heimai/projects/sans/karta"])

    def test_the_nearest_and_a_tie(self):
        self.assertEqual(self.rel(floor.app_folder(self.f, "impact-map", near=self.d / ".heimai/projects/sans")), ".heimai/projects/sans/karta")
        self.assertIsNone(floor.app_folder(self.f, "impact-map"))
        self.assertIsNone(floor.app_folder(self.f, "calendar"))

    def test_no_glass_keeps_the_key(self):
        (self.d / ".heimai/heimai.yaml").write_text("heimai: 2\nname: T\nimpact_map: .heimai/documentation/impact-map/\n", encoding="utf-8")
        f = floor.load(heim=self.d)
        self.assertIsNone(floor.glass_of(f))
        self.assertEqual(self.rel(floor.impact_map_folder(f)), ".heimai/documentation/impact-map")


if __name__ == "__main__":
    unittest.main()
