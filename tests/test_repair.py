import tempfile
import unittest
from pathlib import Path

from aire_repair import capture, replay, verify, validated_groups


def page(body):
    return ('<!doctype html><html lang="en"><head><title>Demo</title>'
            '<meta name="viewport" content="width=device-width">'
            '<meta name="description" content="Demo"></head><body>'
            + body + '</body></html>')


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.file = self.root / "index.html"

    def write(self, body):
        self.file.write_text(page(body), encoding="utf-8")

    def test_repair_passes_when_target_resolved(self):
        self.write('<img src="logo.png">')
        (self.root / "logo.png").touch()
        baseline = capture(self.root)
        self.assertEqual(baseline["groups"][0]["code"], "IMAGE_ALT")
        self.write('<img src="logo.png" alt="">')
        self.assertTrue(verify(self.root, baseline)["passed"])

    def test_line_shift_does_not_hide_bug(self):
        self.write('<input id="name">')
        baseline = capture(self.root)
        self.write('\n\n\n<input id="name">')
        result = verify(self.root, baseline)
        self.assertFalse(result["passed"])
        self.assertEqual(result["unresolved_target_ids"], [baseline["groups"][0]["id"]])
        self.assertEqual(result["new_or_increased"], [])

    def test_increased_duplicate_count_is_regression(self):
        self.write('<input id="name">')
        baseline = capture(self.root)
        self.write('<input id="name"><input id="other">')
        result = verify(self.root, baseline)
        self.assertFalse(result["passed"])
        self.assertEqual(result["new_or_increased"][0]["count_increase"], 1)

    def test_deletion_cannot_pass(self):
        self.write('<input id="name">')
        baseline = capture(self.root)
        self.file.unlink()
        (self.root / "other.html").write_text(page("OK"), encoding="utf-8")
        result = verify(self.root, baseline)
        self.assertFalse(result["passed"])
        self.assertEqual(result["missing_html_files"], ["index.html"])

    def test_new_regression_fails_even_when_target_fixed(self):
        self.write('<input id="name">')
        baseline = capture(self.root)
        self.write('<label for="name">Name</label><input id="name"><a href="missing.html">Go</a>')
        result = verify(self.root, baseline)
        self.assertFalse(result["passed"])
        self.assertEqual(result["resolved_targets"], 1)
        self.assertEqual(len(result["new_or_increased"]), 1)

    def test_selected_target_can_leave_unrelated_findings(self):
        self.write('<input id="name"><a href="missing.html">Go</a>')
        baseline = capture(self.root)
        target = next(g["id"] for g in baseline["groups"] if g["code"] == "CONTROL_LABEL")
        self.write('<label for="name">Name</label><input id="name"><a href="missing.html">Go</a>')
        self.assertTrue(verify(self.root, baseline, [target])["passed"])

    def test_unknown_target_rejected(self):
        self.write("Fine")
        with self.assertRaises(ValueError):
            verify(self.root, capture(self.root), ["0" * 64])

    def test_empty_or_unsafely_scanned_baseline_rejected(self):
        with self.assertRaises(ValueError):
            validated_groups(capture(self.root))
        self.write('<base href="example/">')
        with self.assertRaises(ValueError):
            validated_groups(capture(self.root))

    def test_report_does_not_copy_raw_evidence_or_html(self):
        self.write('<a href="private-name.html?secret=not-for-export">Go</a>')
        data = str(capture(self.root))
        self.assertNotIn("private-name.html", data)
        self.assertNotIn("not-for-export", data)

    def test_synthetic_replay_pass_and_fail(self):
        case = {"schema_version": "1.0", "generator": "aire-repair-case",
                "html": page('<input id="name">'), "expected_counts": {"CONTROL_LABEL": 1}}
        self.assertTrue(replay(case)["passed"])
        case["expected_counts"] = {}
        self.assertFalse(replay(case)["passed"])

    def test_replay_validates_expected_counts(self):
        case = {"schema_version": "1.0", "generator": "aire-repair-case",
                "html": page("OK"), "expected_counts": {"CONTROL_LABEL": -1}}
        with self.assertRaises(ValueError):
            replay(case)


if __name__ == "__main__":
    unittest.main()
