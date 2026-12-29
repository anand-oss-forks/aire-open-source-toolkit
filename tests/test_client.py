import contextlib
import io
import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from aire_agent import make_plan
from aire_client import SERVICES_URL, main, summarize, to_html, to_markdown


def finding(code="BROKEN_LOCAL", line=14, file="private-client/secret-project.html",
            message="Missing local href: confidential.html?key=DO_NOT_SHARE"):
    return {"code": code, "line": line, "file": file, "message": message}


def plan(items, pages=1, baseline=None):
    return make_plan({"pages_checked": pages, "findings": items}, baseline)


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class ClientTest(unittest.TestCase):
    def test_aggregates(self):
        report = summarize(plan([finding(), finding("IMAGE_ALT"), finding("DESCRIPTION")]))
        self.assertEqual(report["summary"], {"pages_checked": 1, "findings": 3, "high": 1, "medium": 1, "low": 1})
        self.assertEqual([a["category"] for a in report["areas"]], ["links", "accessibility", "metadata"])

    def test_redaction_every_format(self):
        detailed = plan([finding(message="private-credential </textarea><script>evil()</script>")])
        report = summarize(detailed)
        for output in (json.dumps(report), to_html(report), to_markdown(report)):
            for secret in ("private-client", "secret-project.html", "private-credential", "evil()", detailed["findings"][0]["id"]):
                self.assertNotIn(secret, output)

    def test_unknown_rule_not_leaked(self):
        report = summarize(plan([finding("SECRET_UNEXPECTED_RULE")]))
        self.assertEqual(report["areas"][0]["category"], "other")
        self.assertNotIn("SECRET_UNEXPECTED_RULE", json.dumps(report))

    def test_reclassifies_from_trusted_rules(self):
        detailed = plan([finding()])
        detailed["findings"][0]["category"] = "PRIVATE DATA"
        detailed["findings"][0]["priority"] = "PRIVATE DATA"
        detailed["findings"][0]["fix_hint"] = "PRIVATE DATA"
        report = summarize(detailed)
        self.assertNotIn("PRIVATE DATA", json.dumps(report))
        self.assertEqual(report["summary"]["high"], 1)

    def test_url_only_opt_in(self):
        default = summarize(plan([finding()]))
        offer = summarize(plan([finding()]), include_services=True)
        self.assertIsNone(default["quote_request"])
        for render in (json.dumps, to_html, to_markdown):
            self.assertNotIn(SERVICES_URL, render(default))
            self.assertIn(SERVICES_URL, render(offer))

    def test_html_no_network_resources(self):
        for include in (False, True):
            report = summarize(plan([finding()]), include)
            parser = Markup()
            parser.feed(to_html(report))
            tags = parser.tags
            for name, attrs in tags:
                self.assertNotIn(name, ("script", "iframe", "link", "img", "form"))
                self.assertNotIn("src", attrs)
                self.assertFalse(any(k.startswith("on") for k in attrs))
            anchors = [attrs for tag, attrs in tags if tag == "a"]
            self.assertEqual(len(anchors), int(include))
            if include:
                self.assertEqual(anchors[0]["href"], SERVICES_URL)
                self.assertIn("noreferrer", anchors[0]["rel"])

    def test_comparison_is_aggregate_only(self):
        before = plan([finding(), finding("DESCRIPTION", line=2)])
        after = plan([finding(), finding("IMAGE_ALT", line=5)], baseline=before)
        report = summarize(after)
        self.assertEqual(report["comparison"], {"new": 1, "resolved": 1, "unchanged": 1})
        for item in before["findings"] + after["findings"]:
            self.assertNotIn(item["id"], json.dumps(report))

    def test_empty_scan_and_clean_scan_distinct(self):
        empty = summarize(plan([], pages=0))
        clean = summarize(plan([], pages=2))
        self.assertEqual(empty["review_status"], "no-pages")
        self.assertEqual(clean["review_status"], "no-findings")
        self.assertIn("No HTML pages scanned", to_html(empty))
        self.assertIn("No findings from these checks", to_markdown(clean))

    def test_deterministic(self):
        a = summarize(plan([finding(), finding("TITLE")]))
        b = summarize(plan([finding("TITLE"), finding()]))
        self.assertEqual(a, b)

    def test_cli_demo(self):
        out = io.StringIO()
        root = Path(__file__).resolve().parents[1] / "demo" / "site"
        with contextlib.redirect_stdout(out):
            code = main([str(root), "--format", "json", "--aire-services"])
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["summary"]["findings"], 6)
        self.assertEqual(report["quote_request"]["url"], SERVICES_URL)

    def test_cli_empty(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([tmp, "--format", "json"]), 1)
            self.assertEqual(json.loads(out.getvalue())["review_status"], "no-pages")

    def test_cli_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"
            root.mkdir()
            html = root / "index.html"
            html.write_text("<html></html>", encoding="utf-8")
            from aire_check import scan
            previous = Path(tmp) / "before.json"
            previous.write_text(json.dumps(make_plan(scan(root))), encoding="utf-8")
            html.write_text('<html lang="en"><head><title>Site</title><meta name="viewport" content="width=device-width"><meta name="description" content="Site"></head></html>', encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main([str(root), "--baseline", str(previous), "--format", "json"]), 0)
            self.assertGreater(json.loads(out.getvalue())["comparison"]["resolved"], 0)


if __name__ == "__main__":
    unittest.main()
