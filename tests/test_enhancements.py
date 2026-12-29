import contextlib
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from aire_check import main, sarif, scan
from aire_sitemap import NS, sitemap


def html(body="", title="Home", head=""):
    return (f'<!doctype html><html lang="en"><head><title>{title}</title>'
            '<meta name="description" content="Sample">'
            '<meta name="viewport" content="width=device-width">'
            f'{head}</head><body>{body}</body></html>')


class EnhancementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def put(self, path, content):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
        return file

    def codes(self):
        return [f["code"] for f in scan(self.root)["findings"]]

    def urls(self, **kwargs):
        out = sitemap(self.root, kwargs.pop("base_url", "https://example.org/"), **kwargs)
        return [e.text for e in ET.fromstring(out).findall(f".//{{{NS}}}loc")]

    def test_cross_page_and_local_fragments(self):
        self.put("index.html", html('<h1 id="home">Home</h1><a href="#home">Home</a>'
                                    '<a href="other.htm#contact">Contact</a>'))
        self.put("other.htm", html('<a name="contact">Contact</a>', title="Contact"))
        self.assertEqual(self.codes(), [])

    def test_missing_fragment_and_special_top(self):
        self.put("index.html", html('<a href="#missing">Missing</a><a href="#top">Top</a>'
                                    '<a href="#:~:text=word">Text</a><a href="#">Empty</a>'))
        self.assertEqual(self.codes(), ["BROKEN_FRAGMENT"])

    def test_encoded_fragment(self):
        self.put("index.html", html('<p id="café">Cafe</p><a href="#caf%C3%A9">Go</a>'))
        self.assertEqual(self.codes(), [])

    def test_duplicate_id(self):
        self.put("index.html", html('<div id="same"></div><div id="same"></div>'))
        self.assertEqual(self.codes(), ["DUPLICATE_ID"])

    def test_label_methods(self):
        self.put("index.html", html('<label for="n">Name</label><input id="n">'
                                    '<label>City <select><option>City</option></select></label>'
                                    '<textarea aria-label="Comments"></textarea>'
                                    '<span id="f">Phone</span><input aria-labelledby="f">'
                                    '<input type="hidden" value="x">'))
        self.assertEqual(self.codes(), [])

    def test_unlabelled_controls(self):
        self.put("index.html", html('<input placeholder="Name"><select aria-labelledby="absent"></select>'))
        self.assertEqual(self.codes(), ["CONTROL_LABEL", "CONTROL_LABEL"])

    def test_empty_explicit_label(self):
        self.put("index.html", html('<label for="name"> </label><input id="name">'))
        self.assertEqual(self.codes(), ["CONTROL_LABEL"])

    def test_blank_explicit_label_variants(self):
        self.put("index.html", html('<label for="a">\t\n</label><input id="a">'
                                    '<label for="b"></label><input id="b">'))
        self.assertEqual(self.codes(), ["CONTROL_LABEL", "CONTROL_LABEL"])

    def test_explicit_label_image_alt(self):
        self.put("icon.png", "x")
        self.put("index.html", html('<label for="name"><img src="icon.png" alt="Name"></label>'
                                    '<input id="name">'))
        self.assertEqual(self.codes(), [])

    def test_duplicate_titles(self):
        self.put("one.html", html(title="Home"))
        self.put("two.html", html(title=" home "))
        self.assertEqual(self.codes(), ["DUPLICATE_TITLE", "DUPLICATE_TITLE"])

    def test_base_href_skips_link_assumptions(self):
        self.put("index.html", html('<a href="missing.html">Link</a>',
                                    head='<base href="https://example.org/">'))
        self.assertEqual(self.codes(), ["BASE_UNSUPPORTED"])

    def test_query_value_not_reported(self):
        self.put("index.html", html('<a href="gone.html?token=synthetic-secret">X</a>'))
        report = scan(self.root)
        self.assertIn("gone.html", report["findings"][0]["message"])
        self.assertNotIn("synthetic-secret", json.dumps(report))

    def test_hidden_and_dependency_folders_skipped(self):
        self.put("index.html", html())
        self.put(".git/private.html", "<html>")
        self.put("node_modules/vendor/index.html", "<html>")
        self.assertEqual(scan(self.root)["pages_checked"], 1)
        self.assertEqual(self.urls(), ["https://example.org/"])

    def test_sarif_relative_uri(self):
        self.put("my page.html", html('<img src="missing.png">'))
        doc = sarif(scan(self.root))
        self.assertEqual(doc["version"], "2.1.0")
        results = doc["runs"][0]["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
                         "my%20page.html")

    def test_cli_format_and_ignore(self):
        self.put("index.html", html('<input>'))
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main([str(self.root), "--format", "json", "--ignore", "CONTROL_LABEL"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["findings"], [])

    def test_sitemap_sorted_and_encoded(self):
        self.put("index.html", html())
        self.put("docs/index.html", html())
        self.put("my page.htm", html())
        self.assertEqual(self.urls(base_url="https://example.org/site/"),
                         ["https://example.org/site/", "https://example.org/site/docs/",
                          "https://example.org/site/my%20page.htm"])

    def test_sitemap_excludes_noindex(self):
        self.put("index.html", html())
        self.put("private.html", html(head='<meta name="ROBOTS" content="follow, NOINDEX">'))
        self.put("none.html", html(head='<meta name="robots" content="none">'))
        self.assertEqual(self.urls(), ["https://example.org/"])

    def test_keep_index(self):
        self.put("index.html", html())
        self.assertEqual(self.urls(clean_index=False), ["https://example.org/index.html"])

    def test_bad_base_urls(self):
        self.put("index.html", html())
        for value in ("file:///tmp", "https://a:b@example.org/", "https://example.org/?x=1",
                      "https://example.org:wrong/", "https://example.org/#x"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                sitemap(self.root, value)

    def test_sitemap_with_no_pages(self):
        with self.assertRaises(ValueError):
            sitemap(self.root, "https://example.org/")

    def test_sitemap_symlink_not_listed(self):
        self.put("index.html", html())
        try:
            (self.root / "alias.html").symlink_to(self.root / "index.html")
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks not available")
        self.assertEqual(self.urls(), ["https://example.org/"])

    def test_symlink_directory_not_scanned(self):
        self.put("index.html", html())
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "outside.html").write_text("<html>")
            try:
                (self.root / "linked").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks not available")
            self.assertEqual(scan(self.root)["pages_checked"], 1)
            self.assertEqual(self.urls(), ["https://example.org/"])


if __name__ == "__main__":
    unittest.main()
