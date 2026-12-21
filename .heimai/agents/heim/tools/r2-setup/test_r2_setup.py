"""Tests for r2-setup against a stand-in for Cloudflare's API that answers in the shapes its documentation shows
(Cloudflare's own answers, kept in fixtures.json; no network, no account).

    python -m unittest test_r2_setup.py        (from this folder)
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import r2_setup

HERE = Path(__file__).resolve().parent
FX = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
ACCOUNT = "a" * 32
SECRET_VALUE = "cf-token-value-never-printed"


def ok(result):
    return 200, {"success": True, "errors": [], "result": result}


def err(status, code, message):
    return status, {"success": False, "errors": [{"code": code, "message": message}], "result": None}


class FakeCloudflare:
    """A small Cloudflare: buckets, CORS rules, tokens, Workers. It records every call."""

    def __init__(self, r2_enabled=True, subdomain="example", scopes_ok=True):
        self.buckets, self.cors, self.tokens, self.workers = {}, {}, {}, {}
        self.r2_enabled, self.subdomain, self.scopes_ok = r2_enabled, subdomain, scopes_ok
        self.calls = []

    def request(self, method, path, body=None, headers=None):
        self.calls.append((method, path, body, headers or {}))
        if not self.scopes_ok:
            return FX["auth_error"]["status"], FX["auth_error"]["body"]
        p = path.split(f"/accounts/{ACCOUNT}")[-1] if f"/accounts/{ACCOUNT}" in path else path
        if p == "/accounts":
            return ok([{"id": ACCOUNT, "name": "Test"}])
        if p.startswith("/r2/buckets") and not self.r2_enabled:
            return FX["r2_not_enabled"]["status"], FX["r2_not_enabled"]["body"]
        if method == "POST" and p == "/r2/buckets":
            self.buckets[body["name"]] = {"name": body["name"], "jurisdiction": (headers or {}).get("cf-r2-jurisdiction", "default")}
            return ok(self.buckets[body["name"]])
        if p.startswith("/r2/buckets/") and p.endswith("/cors"):
            name = p.split("/")[3]
            if method == "PUT":
                self.cors[name] = body["rules"]
                return ok({})
            return ok({"rules": self.cors[name]}) if name in self.cors else err(404, 10059, "The CORS configuration does not exist")
        if p.startswith("/r2/buckets/"):
            name = p.split("/")[3]
            return ok(self.buckets[name]) if name in self.buckets else (FX["bucket_missing"]["status"], FX["bucket_missing"]["body"])
        if p == "/tokens/permission_groups":
            return ok(FX["permission_groups"])
        if p == "/tokens" and method == "GET":
            return ok([{"id": i, "name": t["name"]} for i, t in self.tokens.items()])
        if p == "/tokens" and method == "POST":
            tid = f"tok{len(self.tokens) + 1}".ljust(32, "0")
            self.tokens[tid] = body
            return ok({"id": tid, "name": body["name"], "value": SECRET_VALUE})
        if method == "DELETE" and p.startswith("/tokens/"):
            self.tokens.pop(p.split("/")[2], None)
            return ok({"id": p.split("/")[2]})
        if p.startswith("/workers/scripts/") and p.endswith("/settings"):
            name = p.split("/")[3]
            return ok({"bindings": self.workers[name]}) if name in self.workers else (404, {"success": False, "errors": [{"code": 10007}]})
        if p == "/workers/subdomain":
            return ok({"subdomain": self.subdomain})
        raise AssertionError(f"unexpected {method} {path}")


class FakeVault:
    def __init__(self):
        self.keys, self.stored = {}, []

    def has(self, key):
        return key in self.keys

    def store(self, key, item, value, note):
        self.keys[key] = value
        self.stored.append(item)


class FakeDeployer:
    def __init__(self, cf):
        self.cf, self.deploys = cf, []

    def deploy(self, token, account, worker, variables, keys, key_names):
        self.deploys.append((worker, variables, keys))
        self.cf.workers[worker] = [{"type": "plain_text", "name": k, "text": v} for k, v in variables.items()] + [
            {"type": "secret_text", "name": "R2_KEY_ID"}, {"type": "secret_text", "name": "R2_SECRET"}]


class R2SetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".heimai").mkdir()
        self.plan = self.root / ".heimai" / "heimai.yaml"
        self.plan.write_text("heimai: 2\nname: Test Heim\n\nstorage:   # large files\n  originals:\n    name: test\n", encoding="utf-8")
        self.cf, self.vault = FakeCloudflare(), FakeVault()
        self.deployer = FakeDeployer(self.cf)
        self.out = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *extra, cf=None):
        argv = ["--heim", str(self.root), "--repo", "owner/test-heim", "--account", ACCOUNT, *extra]
        return r2_setup.main(argv, cf=cf or self.cf, vault=self.vault, deployer=self.deployer, out=self.out.append)

    def text(self):
        return "\n".join(self.out)

    def test_one_storage_for_several_repos(self):
        argv = ["--heim", str(self.root), "--repo", "whiteport-collective/*", "--repo", "owner/test-heim", "--name", "whiteport", "--account", ACCOUNT]
        self.assertEqual(r2_setup.main(argv, cf=self.cf, vault=self.vault, deployer=self.deployer, out=self.out.append), 0)
        self.assertIn("whiteport-previews", self.cf.buckets)
        self.assertIn("r2-whiteport-secret", self.vault.keys)
        worker, variables, keys = self.deployer.deploys[0]
        self.assertEqual(worker, "storage-whiteport")
        self.assertEqual(variables["REPOS"], "whiteport-collective/*,owner/test-heim")
        self.out.clear()
        self.assertEqual(r2_setup.main(argv, cf=self.cf, vault=self.vault, deployer=self.deployer, out=self.out.append), 0)
        self.assertEqual(len(self.deployer.deploys), 1)
        bad = ["--heim", str(self.root), "--repo", "../x", "--account", ACCOUNT]
        self.assertEqual(r2_setup.main(bad, cf=self.cf, vault=self.vault, deployer=self.deployer, out=self.out.append), 5)

    def test_one_run_makes_everything(self):
        self.assertEqual(self.run_tool(), 0)
        self.assertIn("test-heim-previews", self.cf.buckets)
        self.assertEqual(self.cf.buckets["test-heim-previews"]["jurisdiction"], "eu")
        rule = self.cf.cors["test-heim-previews"][0]
        self.assertEqual(rule["allowed"]["origins"], ["https://heim.heimai.org"])
        self.assertEqual(len(self.cf.tokens), 1)
        tok = next(iter(self.cf.tokens.values()))
        self.assertEqual(tok["policies"][0]["permission_groups"], [{"id": FX["permission_groups"][1]["id"]}])
        self.assertIn(f"com.cloudflare.edge.r2.bucket.{ACCOUNT}_eu_test-heim-previews", tok["policies"][0]["resources"])
        # the key id is the token's id and the secret is SHA-256 of its value, stored in the vault, never printed
        self.assertEqual(self.vault.keys["r2-test-heim-secret"], hashlib.sha256(SECRET_VALUE.encode()).hexdigest())
        self.assertNotIn(self.vault.keys["r2-test-heim-secret"], self.text())
        self.assertNotIn(SECRET_VALUE, self.text())
        worker, variables, keys = self.deployer.deploys[0]
        self.assertEqual(worker, "storage-test-heim")
        self.assertEqual(variables["REPOS"], "owner/test-heim")
        self.assertEqual(variables["R2_JURISDICTION"], "eu")
        self.assertEqual(keys["R2_SECRET"], self.vault.keys["r2-test-heim-secret"])
        plan = self.plan.read_text(encoding="utf-8")
        self.assertIn("  previews: https://storage-test-heim.example.workers.dev", plan)
        self.assertIn("originals:", plan)
        self.assertIn("# large files", plan)

    def test_a_second_run_changes_nothing(self):
        self.run_tool()
        before = self.plan.read_text(encoding="utf-8")
        n = len(self.cf.calls)
        self.out.clear()
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.plan.read_text(encoding="utf-8"), before)
        self.assertEqual(len(self.deployer.deploys), 1)
        self.assertEqual(len(self.vault.stored), 2)
        writes = [c for c in self.cf.calls[n:] if c[0] != "GET"]
        self.assertEqual(writes, [])
        self.assertIn("Done: 0 made, 5 already in place.", self.text())

    def test_dry_makes_nothing(self):
        self.assertEqual(self.run_tool("--dry"), 0)
        self.assertEqual([c for c in self.cf.calls if c[0] != "GET"], [])
        self.assertEqual(self.vault.keys, {})
        self.assertEqual(self.deployer.deploys, [])
        self.assertNotIn("previews:", self.plan.read_text(encoding="utf-8"))
        self.assertIn("would make", self.text())
        self.assertIn("DRY RUN", self.text())

    def test_r2_not_enabled_is_one_line_for_the_person(self):
        self.assertEqual(self.run_tool(cf=FakeCloudflare(r2_enabled=False)), 2)
        lines = [l for l in self.out if l.startswith("PERSON:")]
        self.assertEqual(len(lines), 1)
        self.assertIn("enable", lines[0].lower())

    def test_a_token_without_the_scopes_names_them(self):
        self.assertEqual(self.run_tool(cf=FakeCloudflare(scopes_ok=False)), 2)
        self.assertIn("Workers R2 Storage Edit", self.text())

    def test_no_workers_dev_name_asks_the_person_once(self):
        self.assertEqual(self.run_tool(cf=FakeCloudflare(subdomain=None)), 2)
        self.assertIn("workers.dev name", self.text())

    def test_a_key_in_cloudflare_but_not_on_the_device_is_not_guessed(self):
        self.run_tool()
        self.vault.keys.clear()
        self.out.clear()
        self.assertEqual(self.run_tool(), 2)
        self.assertIn("--rotate", self.text())
        self.assertEqual(len(self.cf.tokens), 1)

    def test_rotate_replaces_the_key_and_the_worker_gets_it(self):
        self.run_tool()
        self.assertEqual(self.run_tool("--rotate"), 0)
        self.assertEqual(len(self.cf.tokens), 1)
        self.assertEqual(len(self.deployer.deploys), 2)

    def test_a_vault_that_fails_leaves_no_orphan_key(self):
        class Broken(FakeVault):
            def store(self, *a):
                raise r2_setup.Stop("Bitwarden did not save it.", 3)
        self.vault = Broken()
        self.assertEqual(self.run_tool(), 3)
        self.assertEqual(self.cf.tokens, {})
        self.assertEqual(self.deployer.deploys, [])

    def test_bad_glass_is_refused(self):
        self.assertEqual(self.run_tool("--glass", "http://example.com/path"), 5)

    def test_changed_cors_is_set_again(self):
        self.run_tool()
        self.cf.cors["test-heim-previews"][0]["allowed"]["origins"] = ["https://other.example"]
        self.out.clear()
        self.run_tool()
        self.assertEqual(self.cf.cors["test-heim-previews"][0]["allowed"]["origins"], ["https://heim.heimai.org"])
        self.assertIn("cors: set", self.text())


class FloorPlanTest(unittest.TestCase):
    def test_adds_under_an_existing_block_keeping_comments(self):
        t, ch = r2_setup.set_previews("name: x\nstorage:  # big\n  originals:\n    name: a\nother: 1\n", "https://w.dev")
        self.assertTrue(ch)
        self.assertEqual(t, "name: x\nstorage:  # big\n  previews: https://w.dev\n  originals:\n    name: a\nother: 1\n")

    def test_same_line_is_unchanged_and_a_different_one_replaced(self):
        t = "storage:\n  previews: https://w.dev   # mine\n"
        self.assertEqual(r2_setup.set_previews(t, "https://w.dev"), (t, False))
        t2, ch = r2_setup.set_previews(t, "https://v.dev")
        self.assertTrue(ch)
        self.assertEqual(t2, "storage:\n  previews: https://v.dev   # mine\n")

    def test_adds_a_block_when_there_is_none(self):
        t, ch = r2_setup.set_previews("name: x", "https://w.dev")
        self.assertTrue(ch)
        self.assertTrue(t.endswith("storage:\n  previews: https://w.dev\n"))


if __name__ == "__main__":
    unittest.main()
