import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from aire_check import local_target, main, scan

GOOD = """<!doctype html><html lang="en"><head><title>Example</title>
<meta name="description" content="Example page"><meta name="viewport" content="width=device-width">
</head><body><img src="logo.png" alt=""></body></html>"""


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.addCleanup(self.temp.cleanup)

    def test_clean_page(self):
        (self.root / "index.html").write_text(GOOD)
        (self.root / "logo.png").touch()
        self.assertEqual(scan(self.root), {"pages_checked": 1, "findings": []})

    def test_missing_metadata_and_asset(self):
        (self.root / "index.html").write_text('<html><img src="missing.png"></html>')
        self.assertEqual({f["code"] for f in scan(self.root)["findings"]},
                         {"TITLE", "LANG", "VIEWPORT", "DESCRIPTION", "IMAGE_ALT", "BROKEN_LOCAL"})

    def test_external_links_never_resolved(self):
        for url in ("https://example.com/a", "//example.com/a", "mailto:a@example.org", "#top", "?x=1"):
            self.assertIsNone(local_target(self.root, self.root / "index.html", url))

    def test_root_and_percent_encoded_links(self):
        (self.root / "my file.html").touch()
        page = self.root / "nested" / "other.html"
        self.assertEqual(local_target(self.root, page, "/my%20file.html?x=1#top"),
                         self.root / "my file.html")

    def test_directory_index(self):
        (self.root / "docs").mkdir()
        self.assertEqual(local_target(self.root, self.root / "index.html", "docs/"),
                         self.root / "docs" / "index.html")

    def test_outside_root_rejected(self):
        for url in ("../private.html", "/%2e%2e/private.html"):
            with self.assertRaises(ValueError):
                local_target(self.root, self.root / "index.html", url)

    def test_linked_html_skipped(self):
        try:
            (self.root / "linked.html").symlink_to(self.root / "missing.html")
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks not available")
        self.assertEqual(scan(self.root)["findings"][0]["code"], "UNSAFE_FILE")

    def test_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root), "--json"]), 1)
            (self.root / "index.html").write_text(GOOD)
            (self.root / "logo.png").touch()
            self.assertEqual(main([str(self.root), "--json"]), 0)

    def test_whitespace_only_explicit_label_reports_control_label(self):
        html = (
            "<!doctype html><html lang='en'><head><title>Form</title>"
            "<meta name='viewport' content='width=device-width'>"
            "<meta name='description' content='Form page'></head>"
            "<body><main><h1>Form</h1>"
            "<label for='name'> </label><input id='name'>"
            "</main></body></html>"
        )
        (self.root / "index.html").write_text(html)
        codes = [f["code"] for f in scan(self.root)["findings"]]
        self.assertIn("CONTROL_LABEL", codes)

    def test_whitespace_label_with_aria_label_or_nonempty_label_passes(self):
        html = (
            "<!doctype html><html lang='en'><head><title>Form</title>"
            "<meta name='viewport' content='width=device-width'>"
            "<meta name='description' content='Form page'></head>"
            "<body><main><h1>Form</h1>"
            "<label for='a'> </label><input id='a' aria-label='Name'>"
            "<label for='b'>Email</label><input id='b'>"
            "</main></body></html>"
        )
        (self.root / "index.html").write_text(html)
        codes = [f["code"] for f in scan(self.root)["findings"]]
        self.assertNotIn("CONTROL_LABEL", codes)


if __name__ == "__main__":
    unittest.main()
