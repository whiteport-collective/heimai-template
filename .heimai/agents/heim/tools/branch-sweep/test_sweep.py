"""branch-sweep: removing a merged worktree takes its links, never what they point to (2026-12-13)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sweep  # noqa: E402


def git(*a, cwd):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def link_dir(link: Path, target: Path):
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        os.symlink(target, link, target_is_directory=True)


class Links(unittest.TestCase):
    def test_a_worktree_with_a_link_to_node_modules_is_removed_and_the_target_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            main, wt = tmp / "main", tmp / "wt"
            main.mkdir()
            git("init", "-q", "-b", "main", cwd=main)
            (main / ".gitignore").write_text("node_modules\n")
            git("add", ".", cwd=main)
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "one", cwd=main)
            (main / "node_modules" / "pkg").mkdir(parents=True)
            (main / "node_modules" / "pkg" / "index.js").write_text("x")
            git("worktree", "add", "-q", "-b", "task", str(wt), cwd=main)
            link_dir(wt / "node_modules", main / "node_modules")
            out = sweep.clean(main, {"worktrees": [{"path": str(wt), "branch": "task"}], "branches": [], "remote": []})
            self.assertTrue(any(line.startswith("unlinked") for line in out), out)
            self.assertTrue(any(line.startswith("removed worktree") for line in out), out)
            self.assertFalse(wt.exists())
            self.assertTrue((main / "node_modules" / "pkg" / "index.js").is_file())



class LeftoverServers(unittest.TestCase):
    """Story 5.23 AC4: the sixteen Vite servers of 2026-12-08 would have been stopped; a running issue's is left."""

    def servers(self):
        old = sweep.GRACE + 3600
        return [
            {"pid": 1, "age": old, "cmd": '"node" C:/dev/Heim/HeimAI-Dev-pc-mimir/app/web/node_modules/vite/bin/vite.js'},
            {"pid": 2, "age": 3600, "cmd": '"node" C:/dev/Heim/x-pc-hei-9/app/node_modules/vite/bin/vite.js'},
            {"pid": 3, "age": old, "cmd": '"node" C:/dev/Heim/x-pc-hei-9/app/node_modules/vite/bin/vite.js'},
            {"pid": 4, "age": old, "cmd": '"node" server.js'},
        ]

    def test_old_ownerless_vite_is_a_leftover_and_the_rest_are_left(self):
        found = sweep.leftover_servers(self.servers(), ["c:/dev/heim/x-pc-hei-9"])
        self.assertEqual([p["pid"] for p in found], [1])


if __name__ == "__main__":
    unittest.main()
