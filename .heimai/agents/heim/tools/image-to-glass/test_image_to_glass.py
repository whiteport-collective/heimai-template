"""Tests for image-to-glass and the importers that use it. Run: python -m unittest discover -s <this folder>"""
import hashlib
import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import image_to_glass as g  # noqa: E402

REAL_PUT_R2 = g.put_r2


def jpeg(w=4000, h=3000, color=(200, 30, 30)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (w, h), color).save(out, "JPEG", quality=95)
    return out.getvalue()


def make_repo(tmp: Path) -> Path:
    repo = tmp / "heim"
    (repo / ".heimai").mkdir(parents=True)
    (repo / "content" / "artiklar").mkdir(parents=True)
    (repo / ".heimai" / "heimai.yaml").write_text("heimai: 2\nname: T\nstorage:\n  originals:\n    name: x\n", encoding="utf-8")
    for cmd in (["init", "-q"], ["remote", "add", "origin", "https://github.com/example-org/example-heim.git"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True)
    return repo


class ImageToGlass(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = make_repo(self.tmp)
        self.doc = self.repo / "content" / "artiklar" / "vind.md"
        self.doc.write_text("# a\n", encoding="utf-8")
        self.drive = self.tmp / "drive"

    def tearDown(self):
        self._tmp.cleanup()

    def target(self, **kw):
        return g.target_for(self.doc, originals=str(self.drive), staging=str(self.tmp / "stage"), **kw)

    def test_original_to_drive_untouched_glass_and_thumb_made(self):
        data = jpeg()
        r = g.make(self.target(), self.doc, data, "Big Photo.JPG", alt="Turbiner", caption='Vid "kusten"')
        original = self.drive / "content" / "artiklar" / "vind" / "big-photo.jpg"
        self.assertEqual(original.read_bytes(), data)          # the original, byte for byte
        stage = self.tmp / "stage" / "content" / "artiklar" / "vind"
        glass, thumb = Image.open(stage / "big-photo.glass.webp"), Image.open(stage / "big-photo.thumb.webp")
        self.assertEqual(max(glass.size), g.GLASS_EDGE)
        self.assertEqual(max(thumb.size), g.THUMB_EDGE)
        self.assertEqual(r["block"], "![Turbiner](vind/big-photo.glass.webp){caption=\"Vid 'kusten'\" original=\"vind/big-photo.jpg\" "
                         f"thumb=\"vind/big-photo.thumb.webp\" sha=\"{hashlib.sha256(data).hexdigest()[:12]}\" size=\"4000x3000\"}}")
        self.assertFalse(r["uploaded"])                          # no storage Worker: nothing sent

    def test_small_image_is_not_enlarged(self):
        g.make(self.target(), self.doc, jpeg(300, 200), "s.jpg")
        glass = Image.open(self.tmp / "stage" / "content" / "artiklar" / "vind" / "s.glass.webp")
        self.assertEqual(glass.size, (300, 200))

    def test_never_over_a_different_original(self):
        t = self.target()
        g.make(t, self.doc, jpeg(color=(1, 2, 3)), "photo.jpg")
        r = g.make(t, self.doc, jpeg(color=(9, 9, 9)), "photo.jpg")
        self.assertIn("photo-", r["block"])                      # a second name, the first left alone
        self.assertEqual(len(list((self.drive / "content/artiklar/vind").glob("photo*.jpg"))), 2)

    def test_same_image_twice_is_one_file(self):
        t = self.target()
        a = g.make(t, self.doc, jpeg(), "a.jpg")
        b = g.make(t, self.doc, jpeg(), "b.jpg")
        self.assertEqual(a["block"], b["block"])

    def test_index_keeps_images_beside_it(self):
        idx = self.repo / "content" / "start" / "index.md"
        idx.parent.mkdir()
        idx.write_text("# x\n", encoding="utf-8")
        r = g.make(g.target_for(idx, originals=str(self.drive), staging=str(self.tmp / "stage")), idx, jpeg(100, 100), "p.png".replace("png", "jpg"))
        self.assertTrue(r["block"].startswith("![](p.glass.webp)"))
        self.assertTrue((self.drive / "content" / "start" / "p.jpg").exists())

    def test_dry_writes_nothing(self):
        r = g.make(self.target(dry=True), self.doc, jpeg(), "x.jpg")
        self.assertFalse(self.drive.exists())
        self.assertFalse((self.tmp / "stage").exists())
        self.assertIn("x.glass.webp", r["block"])

    def test_not_an_image_and_no_originals_are_refused(self):
        with self.assertRaises(g.ImageError):
            g.make(self.target(), self.doc, b"<svg/>", "logo.svg")
        with self.assertRaises(g.ImageError):
            g.make(self.target(), self.doc, b"not an image", "x.jpg")
        with self.assertRaises(g.ImageError):
            g.make(g.target_for(self.doc, staging=str(self.tmp / "stage")), self.doc, jpeg(10, 10), "x.jpg")

    def test_storage_address_from_the_floor_plan_and_https_only(self):
        plan = self.repo / ".heimai" / "heimai.yaml"
        plan.write_text(plan.read_text() + "  previews: https://files.example.org\n", encoding="utf-8")
        self.assertEqual(self.target().storage, "https://files.example.org")
        with self.assertRaises(g.ImageError):
            self.target(storage="http://evil.example.org")

    def test_upload_goes_through_the_worker_for_the_glass_and_thumb_only(self):
        sent = []
        g.put_r2 = lambda t, path, data: sent.append(path)
        t = self.target(storage="https://files.example.org")
        r = g.make(t, self.doc, jpeg(), "u.jpg")
        self.assertTrue(r["uploaded"])
        self.assertEqual(sorted(sent), ["content/artiklar/vind/u.glass.webp", "content/artiklar/vind/u.thumb.webp"])

    def test_requests_to_the_worker_and_r2_carry_the_tools_own_user_agent(self):
        import json
        from unittest import mock
        seen = []

        class Answer:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"url": "https://r2.example.org/put"}).encode()

        def fake(req, timeout=None):
            seen.append(req)
            return Answer()

        t = self.target(storage="https://files.example.org")
        t.token = "x"
        with mock.patch("urllib.request.urlopen", fake):
            REAL_PUT_R2(t, "a.webp", b"x")
        self.assertEqual(len(seen), 2)
        for req in seen:
            self.assertEqual(req.get_header("User-agent"), "heim-image-to-glass/1.0")

    def test_publication_formats_come_from_the_original_and_never_overwrite(self):
        import export
        t = self.target()
        r = g.make(t, self.doc, jpeg(4000, 3000), "wide.jpg", alt="a")
        self.doc.write_text("# a\n\n" + r["block"] + "\n", encoding="utf-8")
        made = export.export(self.doc, ["web", "social-square"], str(self.drive))
        self.assertEqual(len(made), 2)
        sizes = {Path(m).parent.name: Image.open(m).size for m in made}
        self.assertEqual(sizes["social-square"], (1080, 1080))
        self.assertEqual(sizes["web"], (1600, 1200))
        again = export.export(self.doc, ["web"], str(self.drive))
        self.assertTrue(again[0].endswith("wide-web-02.jpg"))
        self.assertEqual(len(export.export(self.doc, ["web"], str(self.drive), dry=True)), 1)
        self.assertEqual(len(list((self.drive / "content/artiklar/vind/export/web").glob("*.jpg"))), 2)
        (self.drive / "content/artiklar/vind/wide.jpg").unlink()
        with self.assertRaises(g.ImageError):
            export.export(self.doc, ["web"], str(self.drive))


class Importers(unittest.TestCase):
    def test_docx_keeps_images_where_they_stood(self):
        import docx
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp = Path(tmp.name)
        repo = make_repo(tmp)
        png = tmp / "i.png"
        Image.new("RGB", (1200, 800), (0, 90, 200)).save(png)
        d = docx.Document()
        d.add_paragraph("Before")
        d.add_picture(str(png))
        d.add_paragraph("After")
        buf = io.BytesIO()
        d.save(buf)
        z = tmp / "d.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("Folder/Article one.docx", buf.getvalue())
        out = repo / "content" / "imported"
        subprocess.run([sys.executable, "-I", str(HERE.parent / "docs-to-md" / "docs_to_md.py"), str(z), str(out), "--originals", str(tmp / "drive"),
                        "--staging", str(tmp / "stage")], check=True, capture_output=True)
        md = (out / "article-one.md").read_text(encoding="utf-8")
        text = [l for l in md.splitlines() if l.strip() and not l.startswith(("---", "title:", "source:", "modified:", "lang:", "kind:"))]
        self.assertEqual(text[0], "Before")
        self.assertTrue(text[1].startswith("![](article-one/image1.glass.webp){"), text[1])
        self.assertEqual(text[2], "After")
        self.assertTrue((tmp / "drive" / "content" / "imported" / "article-one" / "image1.png").exists())
        self.assertTrue((tmp / "stage" / "content" / "imported" / "article-one" / "image1.thumb.webp").exists())

    def test_site_keeps_images_full_size_with_alt_and_caption(self):
        import functools, http.server, threading
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp = Path(tmp.name)
        repo = make_repo(tmp)
        web = tmp / "web"
        web.mkdir()
        (web / "robots.txt").write_text("User-agent: *\n", encoding="utf-8")
        (web / "big.jpg").write_bytes(jpeg(3000, 2000))
        (web / "big-300x200.jpg").write_bytes(jpeg(300, 200))
        (web / "page").write_text('<html lang="sv"><body><main><h1>Hej</h1><p>Text.</p><figure><img src="/big-300x200.jpg" alt="Havet">'
                                  '<figcaption>Vid kusten</figcaption></figure><img src="/dot.gif" width="1" height="1"></main></body></html>', encoding="utf-8")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(web)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        root = f"http://127.0.0.1:{server.server_port}"
        (web / "sitemap.xml").write_text(f"<urlset><url><loc>{root}/page</loc></url></urlset>", encoding="utf-8")
        out = repo / "content" / "site"
        r = subprocess.run([sys.executable, "-I", str(HERE.parent / "site-to-md" / "site_to_md.py"), root, str(out), "--delay", "0", "--originals",
                            str(tmp / "drive"), "--staging", str(tmp / "stage")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        md = (out / "page.md").read_text(encoding="utf-8")
        self.assertIn("![Havet](page/big.glass.webp){caption=\"Vid kusten\" original=\"page/big.jpg\"", md)
        self.assertEqual(md.count("!["), 1)                      # the 1x1 pixel is not content
        self.assertEqual(Image.open(tmp / "drive/content/site/page/big.jpg").size, (3000, 2000))
        self.assertIn("Hej", md)


class RuleCheck(unittest.TestCase):
    def test_a_document_that_links_an_image_no_tool_made_fails(self):
        sys.path.insert(0, str(HERE.parent / "rule-check"))
        import check
        made = '![Turbiner](vind/a.glass.webp){original="vind/a.jpg" thumb="vind/a.thumb.webp" sha="0123456789ab" size="10x10"}'
        self.assertFalse(check.unmade_image("Text " + made))
        for bad in ("![x](https://example.org/a.jpg)", "![x](a.png)", "<img src='a.png'>", "![x](a.png){width=50}",
                    '![x](a.glass.webp){original="a.jpg"}'):
            self.assertTrue(check.unmade_image(bad), bad)
        self.assertFalse(check.unmade_image("Write `![alt](path)` to add one"))


if __name__ == "__main__":
    unittest.main()
