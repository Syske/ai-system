#!/usr/bin/env python3
"""P74 S2: path-audit checks local Markdown links under reports/."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "path_audit_reports", REPO_ROOT / "tools" / "path-audit.py")
path_audit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(path_audit)


class ReportsMarkdownLinkTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        (self.root / "reports" / "proposals").mkdir(parents=True)
        (self.root / "reports" / "README.md").write_text(
            "[proposal](proposals/P1-EXAMPLE.md)\n", encoding="utf-8")
        (self.root / "reports" / "proposals" / "P1-EXAMPLE.md").write_text(
            "# proposal\n", encoding="utf-8")

    def tearDown(self):
        self._td.cleanup()

    def test_existing_relative_category_link_passes(self):
        self.assertEqual(path_audit.reports_markdown_link_errors(self.root), [])

    def test_broken_relative_category_link_is_reported(self):
        (self.root / "reports" / "README.md").write_text(
            "[missing](proposals/P2-MISSING.md)\n", encoding="utf-8")
        errors = path_audit.reports_markdown_link_errors(self.root)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("reports/README.md:1", errors[0][0])
        self.assertIn("P2-MISSING.md", errors[0][0])

    def test_root_anchored_reports_link_passes(self):
        (self.root / "reports" / "README.md").write_text(
            "[proposal](reports/proposals/P1-EXAMPLE.md)\n", encoding="utf-8")
        self.assertEqual(path_audit.reports_markdown_link_errors(self.root), [])

    def test_external_fragment_and_code_fence_links_are_ignored(self):
        (self.root / "reports" / "README.md").write_text(
            "[external](https://example.com/a.md) [section](#top)\n"
            "```md\n[example](not-real.md)\n```\n", encoding="utf-8")
        self.assertEqual(path_audit.reports_markdown_link_errors(self.root), [])

    def test_real_reports_links_are_clean(self):
        self.assertEqual(
            path_audit.reports_markdown_link_errors(REPO_ROOT), [],
        )


if __name__ == "__main__":
    unittest.main()
