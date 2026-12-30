import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aire_autofix import apply, plan
from aire_repair import capture

def html(body="", attrs="", head=""):
    return ('<!doctype html><html' + attrs + '><head><title>Unique page</title>'
            '<meta name="description" content="Demo">' + head +
            '</head><body>' + body + '</body></html>')

class AutoFixTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "site"
        self.root.mkdir()
        self.file = self.root / "index.html"
        self.output = self.base / "fixed"

    def write(self, text):
        self.file.write_bytes(text.encode("utf-8"))

    def test_plan_is_read_only(self):
        self.write(html())
        original = self.file.read_bytes()
        p = plan(self.root, "en")
        self.assertEqual(p["candidate_edits"], 2)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertFalse(self.output.exists())

    def test_apply_preserves_original_and_copies_assets(self):
        self.write(html('<a href="guide.TXT">Guide</a><img src="logo.png">'))
        (self.root / "Guide.txt").write_text("Guide")
        (self.root / "logo.png").write_bytes(b"sample")
        original = self.file.read_bytes()
        r = apply(self.root, self.output, "hi-IN")
        self.assertTrue(r["passed"])
        case_sensitive = not (self.root / "guide.TXT").exists()
        self.assertEqual(r["candidate_edits"], 3 if case_sensitive else 2)
        self.assertEqual(r["verification"]["resolved_targets"], 3 if case_sensitive else 2)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual((self.output / "logo.png").read_bytes(), b"sample")
        new = (self.output / "index.html").read_text()
        self.assertIn('lang="hi-IN"', new)
        self.assertIn('href="Guide.txt"' if case_sensitive else 'href="guide.TXT"', new)
        self.assertIn('initial-scale=1', new)
        self.assertIn("IMAGE_ALT", [g["code"] for g in capture(self.output)["groups"]])
        self.assertEqual(plan(self.output, "hi-IN")["candidate_edits"], 0)

    def test_without_language_does_not_guess(self):
        self.write(html())
        self.assertEqual(plan(self.root)["candidate_edits"], 1)
        report = apply(self.root, self.output)
        self.assertTrue(report["passed"])
        self.assertIn("LANG", [g["code"] for g in capture(self.output)["groups"]])

    def test_no_overwrite_or_nested_destination(self):
        self.write(html())
        self.output.mkdir()
        with self.assertRaises(ValueError):
            apply(self.root, self.output)
        with self.assertRaises(ValueError):
            apply(self.root, self.root / "new")

    def test_invalid_language_is_rejected(self):
        self.write(html())
        with self.assertRaises(ValueError):
            plan(self.root, 'en" onclick="x')

    def test_existing_metadata_preserved_and_noop(self):
        self.write(html(attrs=' lang="fr"', head='<meta name="viewport" content="width=device-width">'))
        original = self.file.read_bytes()
        r = apply(self.root, self.output, "en")
        self.assertEqual(r["status"], "no_safe_changes")
        self.assertFalse(self.output.exists())
        self.assertEqual(self.file.read_bytes(), original)

    def test_script_comment_template_are_not_edited(self):
        body = '<!-- <a href="guide.txt"> --> <script>const x=\'<a href="guide.txt">\';</script><template><a href="guide.txt">T</a></template>'
        self.write(html(body))
        (self.root / "Guide.txt").touch()
        r = apply(self.root, self.output, "en")
        self.assertTrue(r["passed"])
        self.assertIn(body, (self.output / "index.html").read_text())

    def test_preserve_bom_crlf_and_url_suffix(self):
        self.file.write_bytes(b"\xef\xbb\xbf" + html('<a href="/Guide.TXT?x=1#part">Go</a>\r\n').encode())
        (self.root / "guide.txt").touch()
        r = apply(self.root, self.output, "en")
        self.assertTrue(r["passed"])
        data = (self.output / "index.html").read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b'href="/guide.txt?x=1#part"' if not (self.root / "Guide.TXT").exists() else b'href="/Guide.TXT?x=1#part"', data)
        self.assertIn(b"\r\n", data)

    def test_ambiguous_case_not_repaired(self):
        self.write(html('<a href="GUIDE.txt">Go</a>'))
        (self.root / "Guide.txt").touch()
        if (self.root / "guide.txt").exists():
            self.skipTest("Case-insensitive filesystem")
        (self.root / "guide.txt").touch()
        self.assertEqual(plan(self.root)["candidate_edits"], 1)

    def test_linked_path_rejected(self):
        self.write(html())
        outside = self.base / "outside.txt"
        outside.write_text("private")
        try:
            (self.root / "link.txt").symlink_to(outside)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            plan(self.root)

    def test_hidden_and_dependency_folders_are_not_copied(self):
        self.write(html())
        (self.root / ".env").write_text("private test fixture")
        (self.root / "node_modules").mkdir()
        (self.root / "node_modules" / "file").touch()
        self.assertTrue(apply(self.root, self.output)["passed"])
        self.assertFalse((self.output / ".env").exists())
        self.assertFalse((self.output / "node_modules").exists())

    def test_missing_fragment_on_corrected_link_blocks_publish(self):
        self.write(html('<a href="GUIDE.html#missing">Go</a>'))
        (self.root / "Guide.html").write_text(html().replace("Unique page", "Guide"))
        if (self.root / "GUIDE.html").exists():
            self.skipTest("Case-insensitive filesystem")
        r = apply(self.root, self.output, "en")
        self.assertFalse(r["passed"])
        self.assertFalse(self.output.exists())
        self.assertIn("GUIDE.html#missing", self.file.read_text())

    def test_unsupportable_base_rejected(self):
        self.write(html(head='<base href="/else/">'))
        with self.assertRaises(ValueError):
            plan(self.root)

    def test_changed_source_aborts(self):
        self.write(html())
        from aire_autofix import build_plan
        saved = build_plan(self.root, "en")
        self.write(html("changed"))
        with patch("aire_autofix.build_plan", return_value=saved):
            with self.assertRaises(ValueError):
                apply(self.root, self.output, "en")
        self.assertFalse(self.output.exists())

if __name__ == "__main__":
    unittest.main()
