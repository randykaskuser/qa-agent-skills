#!/usr/bin/env python3
"""Tests for report_test_results.py: the ticket example builds, and a ticket spec without the ticket-test format is refused.

    python3 test_report_test_results.py

Needs no Chrome or Pillow (no --png). CI runs it from .github/scripts/check_plugin.py.
"""
import copy, json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "report_test_results.py")
EXAMPLE = os.path.join(HERE, "spec.example.json")
EXAMPLE_ALT = os.path.join(HERE, "spec.example.id.json")


def build(spec, *extra):
    """Build spec in a temp folder that links the example images, return (exit code, output, page)."""
    with tempfile.TemporaryDirectory() as tmp:
        os.symlink(os.path.join(HERE, "example"), os.path.join(tmp, "example"))
        path = os.path.join(tmp, "spec.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(spec, fh)
        out = os.path.join(tmp, "page.html")
        r = subprocess.run([sys.executable, SCRIPT, path, out, *extra], capture_output=True, text=True)
        page = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
    return r.returncode, r.stdout + r.stderr, page


class TicketFormat(unittest.TestCase):
    def setUp(self):
        with open(EXAMPLE, encoding="utf-8") as fh:
            self.spec = json.load(fh)

    def refused(self, spec, words):
        code, out, page = build(spec)
        self.assertNotEqual(code, 0, out)
        self.assertEqual(page, "", "a refused spec must write no page")
        self.assertIn(words, out)

    def test_example_builds_in_two_languages(self):
        code, out, page = build(self.spec, "--alt", EXAMPLE_ALT)
        self.assertEqual(code, 0, out)
        for text in ("All checks", "Before and after", "Seen on staging", "3 checks passed", "Semua cek", "3 cek lolos",
                     'class="kind change">SHOP-28'):
            self.assertIn(text, page)
        self.assertNotIn(">QA passed<", page, "a ticket run's pill counts the checks shown, not the whole ticket")

    def test_no_tickets_is_refused(self):
        s = copy.deepcopy(self.spec); del s["tickets"]
        self.refused(s, "tickets [{id, title, note, url}]")

    def test_change_row_without_kind_label_is_refused(self):
        s = copy.deepcopy(self.spec); del s["rows"][0]["kind_label"]
        self.refused(s, "row 1 (Reopen a saved address): a change item names its ticket")

    def test_regression_row_needs_no_kind_label(self):
        self.assertNotIn("kind_label", self.spec["rows"][4])
        self.assertEqual(build(self.spec)[0], 0)

    def test_no_retest_is_refused(self):
        s = copy.deepcopy(self.spec); del s["retest"]
        self.refused(s, "retest [{id, title, sub, checks}]")

    def test_no_retest_with_reason_builds(self):
        s = copy.deepcopy(self.spec); del s["retest"]
        s["no_retest"] = "API only: no check has a screen"
        code, out, _ = build(s)
        self.assertEqual(code, 0, out)

    def test_retest_only_ticket_run_is_still_checked(self):
        s = copy.deepcopy(self.spec); del s["rows"]; del s["tickets"]
        self.refused(s, "tickets [{id, title, note, url}]")

    def test_fix_retest_keeps_qa_passed_pill(self):
        s = {"retest": self.spec["retest"]}
        code, out, page = build(s)
        self.assertEqual(code, 0, out)
        self.assertIn(">QA passed<", page)


if __name__ == "__main__":
    unittest.main(verbosity=1)
