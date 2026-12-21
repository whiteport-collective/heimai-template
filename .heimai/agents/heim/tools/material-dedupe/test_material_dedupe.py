"""Tests for material-dedupe on small made-up fixtures, built in a temp folder (no network, no real material).

    python -m unittest test_material_dedupe.py        (from this folder)
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import material_dedupe as md

HERE = Path(__file__).resolve().parent
VOCAB = ("vind turbin buller ljud mark skog fågel kommun plan tillstånd ström nät pris år meter höjd "
         "älv sjö hus by väg damm dal berg kraft park samråd yttrande beslut miljö prövning län").split()


def text(seed: int, n: int = 200) -> str:
    r = random.Random(seed)
    return " ".join(r.choice(VOCAB) for _ in range(n))


def front(title: str) -> str:
    return f"---\ntitle: \"{title}\"\nmodified: 2026-12-15\n---\n\n"


def build(base: Path) -> dict[str, Path]:
    a, b, c = text(1), text(2), text(3)
    new, ex_md, ex_files = base / "new", base / "existing-md", base / "existing-files"
    for d in (new / "files", new / "md", ex_md, ex_files / "old"):
        d.mkdir(parents=True)
    (ex_md / "report.md").write_text(front("Rapport") + a, encoding="utf-8")
    (new / "md" / "a-copy.md").write_text(front("Kopia") + "# Rubrik\n\n" + a, encoding="utf-8")
    (new / "md" / "half.md").write_text(" ".join(a.split()[:100] + b.split()[:100]), encoding="utf-8")
    (new / "md" / "fresh.md").write_text(c, encoding="utf-8")
    (new / "md" / "fresh-again.md").write_text(front("Igen") + c, encoding="utf-8")
    (new / "md" / "short.md").write_text("Kort text om vind och älv.", encoding="utf-8")
    (new / "md" / "index.md").write_text(a, encoding="utf-8")  # docs-to-md's own index: never compared
    (new / "files" / "x.pdf").write_bytes(b"%PDF-1.4 the same bytes")
    (new / "files" / "y.pdf").write_bytes(b"%PDF-1.4 the same bytes")
    (new / "files" / "z.bin").write_bytes(b"only one of these in the new material")
    (ex_files / "old" / "z-copy.bin").write_bytes(b"only one of these in the new material")
    (ex_files / "old" / "other.bin").write_bytes(b"different")
    return {"new": new, "ex_md": ex_md, "ex_files": ex_files}


def by_name(res: dict) -> dict[str, dict]:
    return {Path(d["path"]).name: d for d in res["documents"]}


class Dedupe(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.p = build(self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def result(self, **kw) -> dict:
        return md.run([str(self.p["new"])], kw.get("ex_md", [str(self.p["ex_md"])]),
                      kw.get("ex_files", [str(self.p["ex_files"])]), 0.8, 0.4)

    def test_text_statuses(self):
        docs = by_name(self.result())
        self.assertNotIn("index.md", docs)
        self.assertEqual(docs["a-copy.md"]["status"], "duplicate")
        self.assertEqual(docs["a-copy.md"]["where"], "existing")
        self.assertEqual(Path(docs["a-copy.md"]["closest"]).name, "report.md")
        self.assertEqual(docs["half.md"]["status"], "overlap")
        self.assertTrue(0.4 <= docs["half.md"]["share"] < 0.8)
        self.assertEqual(docs["fresh-again.md"]["status"], "unique")  # the earlier of the pair
        self.assertEqual(docs["fresh.md"]["status"], "duplicate")     # told once, on the later one
        self.assertEqual(docs["fresh.md"]["where"], "new")
        self.assertEqual(docs["short.md"]["status"], "too-short")

    def test_exact_copies(self):
        res = self.result()
        pairs = {(Path(e["new"]).name, Path(e["same_as"]).name, e["where"]) for e in res["exact"]}
        self.assertEqual(pairs, {("y.pdf", "x.pdf", "new"), ("z.bin", "z-copy.bin", "existing")})
        self.assertEqual(res["counts"]["exact_against_existing"], 1)

    def test_existing_folder_holding_the_new_root_does_not_match_itself(self):
        docs = by_name(self.result(ex_md=[str(self.base)], ex_files=[str(self.base)]))
        self.assertEqual(Path(docs["a-copy.md"]["closest"]).name, "report.md")
        res = self.result(ex_md=[str(self.base)], ex_files=[str(self.base)])
        self.assertFalse(any(e["new"] == e["same_as"] for e in res["exact"]))

    def test_plain_folder_as_a_new_root(self):
        plain = self.base / "plain"
        plain.mkdir()
        (plain / "note.md").write_text(text(1), encoding="utf-8")
        (plain / "scan.pdf").write_bytes(b"%PDF-1.4 the same bytes")
        res = md.run([str(plain)], [str(self.p["ex_md"])], [str(self.p["new"] / "files")], 0.8, 0.4)
        self.assertEqual(by_name(res)["note.md"]["status"], "duplicate")
        self.assertEqual(res["counts"]["files"], 1)  # the .md is text, not a file to hash
        self.assertEqual(res["counts"]["exact_against_existing"], 2)  # x.pdf and y.pdf

    def test_cli_writes_utf8_report_and_json_and_is_stable_across_processes(self):
        outs = []
        for seed in ("1", "2"):
            rep, js = self.base / f"r{seed}.md", self.base / f"r{seed}.json"
            env = dict(os.environ, PYTHONHASHSEED=seed)
            cmd = [sys.executable, "-P", str(HERE / "material_dedupe.py"), "--new", str(self.p["new"]),
                   "--existing-md", str(self.p["ex_md"]), "--existing-files", str(self.p["ex_files"]),
                   "--report", str(rep), "--json", str(js)]
            run = subprocess.run(cmd, capture_output=True, env=env)
            self.assertEqual(run.returncode, 0, run.stderr.decode("utf-8", "replace"))
            self.assertIn("duplicate 2", run.stdout.decode("utf-8"))
            self.assertIn("· unique", rep.read_text(encoding="utf-8"))
            outs.append(json.loads(js.read_text(encoding="utf-8"))["documents"])
        self.assertEqual(outs[0], outs[1])

    def test_cli_refuses_a_missing_folder(self):
        code = md.main(["--new", str(self.base / "nope"), "--report", str(self.base / "r.md")])
        self.assertEqual(code, 2)
        self.assertFalse((self.base / "r.md").exists())


if __name__ == "__main__":
    unittest.main()
