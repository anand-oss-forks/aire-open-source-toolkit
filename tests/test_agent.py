import contextlib
import io
import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from aire_agent import baseline_ids, main, make_plan, read_baseline, to_html
from aire_check import scan


def report(findings, pages=1):
    return {"pages_checked": pages, "findings": findings}


def finding(code="BROKEN_LOCAL", file="index.html", line=4, message="Missing local href: about.html"):
    return {"file": file, "line": line, "code": code, "message": message}


class DashboardParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_payload = False
        self.payload = ""
        self.scripts = 0

    def handle_starttag(self, tag, attrs):
        if tag == "textarea" and dict(attrs).get("id") == "payload":
            self.in_payload = True
        if tag == "script":
            self.scripts += 1

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.in_payload = False

    def handle_data(self, data):
        if self.in_payload:
            self.payload += data


class AgentTest(unittest.TestCase):
    def test_priority_hints_and_policy(self):
        plan = make_plan(report([finding("DESCRIPTION"), finding(), finding("CONTROL_LABEL")]))
        self.assertEqual([f["priority"] for f in plan["findings"]], ["high", "medium", "low"])
        self.assertEqual(plan["summary"], {"pages_checked": 1, "findings": 3, "high": 1, "medium": 1, "low": 1})
        self.assertTrue(all(f["fix_hint"] and f["verify_hint"] and not f["auto_fix_safe"] for f in plan["findings"]))
        self.assertEqual(plan["mode"], "review-only")

    def test_deterministic_fingerprints_and_duplicate_occurrences(self):
        raw = report([finding(), finding()])
        a, b = make_plan(raw), make_plan(raw)
        self.assertEqual(a, b)
        self.assertEqual(len(baseline_ids(a)), 2)

    def test_baseline_counts(self):
        original = make_plan(report([finding(), finding("DESCRIPTION", line=1)]))
        changed = make_plan(report([finding(), finding("CONTROL_LABEL", line=8)]), original)
        self.assertEqual({k: changed["comparison"][k] for k in ("new", "resolved", "unchanged")},
                         {"new": 1, "resolved": 1, "unchanged": 1})

    def test_reject_bad_baseline(self):
        with self.assertRaises(ValueError):
            baseline_ids({"schema_version": "9", "findings": []})
        with self.assertRaises(ValueError):
            baseline_ids({"schema_version": "1.0", "generator": "aire-agent", "findings": [{"id": "bad"}]})

    def test_html_escapes_and_round_trip_payload(self):
        malicious = '</textarea><script>alert(1)</script>'
        plan = make_plan(report([finding(file=malicious, message=malicious)]))
        html = to_html(plan)
        self.assertNotIn(malicious, html)
        parser = DashboardParser()
        parser.feed(html)
        self.assertEqual(parser.scripts, 1)
        self.assertEqual(json.loads(parser.payload), plan)

    def test_html_empty_and_no_pages(self):
        html = to_html(make_plan(report([], pages=0)))
        self.assertIn("No HTML pages were read", html)
        self.assertIn("No findings", html)

    def test_unknown_rule_remains_review_only(self):
        item = make_plan(report([finding("FUTURE_CODE")]))["findings"][0]
        self.assertEqual(item["category"], "other")
        self.assertFalse(item["auto_fix_safe"])

    def test_cli_baseline_no_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("<html><head><title>Example</title></head><body></body></html>", encoding="utf-8")
            baseline = root / "baseline.json"
            baseline.write_text(json.dumps(make_plan(scan(root))), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([str(root), "--baseline", str(baseline), "--fail-on-new"]), 0)
            self.assertEqual(json.loads(out.getvalue())["comparison"]["new"], 0)
            (root / "index.html").write_text("<html><head><title>Example</title></head><body><input></body></html>", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([str(root), "--baseline", str(baseline), "--fail-on-new"]), 1)
            self.assertEqual(json.loads(out.getvalue())["comparison"]["new"], 1)

    def test_baseline_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "baseline.json"
            raw = json.dumps(make_plan(report([])))
            path.write_text(raw, encoding="utf-8")
            self.assertEqual(read_baseline(path), json.loads(raw))
            self.assertEqual(path.read_text(encoding="utf-8"), raw)

    def test_cli_no_pages_fails(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([tmp]), 1)


if __name__ == "__main__":
    unittest.main()
