#!/usr/bin/env python3
"""P74 report ownership and category-directory contract tests."""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(REPO_ROOT))

from checks.base import Checker  # noqa: E402
from checks.reports_scope import check_reports_scope  # noqa: E402

REGISTRY = """version: 1
workflows:
  prepare: config/workflows/prepare.yaml
  bugfix: config/workflows/bugfix.yaml
  analysis: config/workflows/analysis.yaml
"""


class ReportsScopeFixture(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        (self.root / "reports").mkdir()
        (self.root / "config").mkdir()
        (self.root / "config" / "workflow-registry.yaml").write_text(
            REGISTRY, encoding="utf-8")

    def tearDown(self):
        self._td.cleanup()

    def run_gate(self):
        checker = Checker()
        check_reports_scope(checker, root=self.root)
        return checker

    def write(self, rel, content="# report\n"):
        path = self.root / "reports" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def mkdir(self, rel):
        path = self.root / "reports" / rel
        path.mkdir(parents=True, exist_ok=True)
        return path


class TestTopLevelOwnership(ReportsScopeFixture):
    def test_index_files_stay_at_top_level(self):
        for name in ("README.md", "PROPOSALS.md", "ISSUES.md"):
            self.write(name)
        self.assertEqual(self.run_gate().errors, [])

    def test_report_file_must_be_inside_category_directory(self):
        self.write("P90-EXAMPLE.md")
        checker = self.run_gate()
        self.assertTrue(any("reports/proposals/" in e for e in checker.errors), checker.errors)

    def test_business_output_directory_is_rejected_with_destination(self):
        self.mkdir("prepare-beecount-2608")
        checker = self.run_gate()
        self.assertTrue(any("workspaces/_artifacts/prepare/" in e for e in checker.errors), checker.errors)

    def test_unknown_top_level_category_is_rejected(self):
        self.mkdir("random-collection")
        checker = self.run_gate()
        self.assertTrue(any("not a declared report category" in e for e in checker.errors))


class TestCategoryContents(ReportsScopeFixture):
    def test_category_files_are_accepted(self):
        examples = {
            "proposals/P90-EXAMPLE.md": "# proposal\n",
            "proposals/EXAMPLE-PROPOSAL.md": "# proposal\n",
            "maintenance/MAINTENANCE-2026-10-14.md": "# maintenance\n",
            "assessments/ARCHITECTURE-ASSESSMENT-2026-07.md": "# assessment\n",
            "incidents/INCIDENT-2026-09-24-example.md": "# incident\n",
            "migrations/MIGRATION-PLAN-v2.md": "# migration\n",
            "decisions/VALUE-BURDEN-DECISION-example.md": "# decision\n",
            "standards/EXTENSION-STANDARDS.md": "# standards\n",
        }
        for rel, text in examples.items():
            self.write(rel, text)
        checker = self.run_gate()
        self.assertEqual(checker.errors, [], checker.errors)

    def test_analysis_and_skill_source_directories_are_accepted(self):
        self.write("analysis/analysis-2026-08-01-topic/analysis-report.md")
        self.write("skill-sources/skill-source-2026-08-17-wayfinder/skill-source-report.md")
        checker = self.run_gate()
        self.assertEqual(checker.errors, [], checker.errors)

    def test_misfiled_report_inside_category_is_rejected(self):
        self.write("proposals/MAINTENANCE-2026-10-14.md")
        checker = self.run_gate()
        self.assertTrue(any("category 'proposals'" in e for e in checker.errors), checker.errors)

    def test_nested_dirs_are_not_allowed_in_flat_categories(self):
        self.write("proposals/archive/P90-EXAMPLE.md")
        checker = self.run_gate()
        self.assertTrue(any("proposals/archive" in e for e in checker.errors), checker.errors)

    def test_non_markdown_nested_assets_are_rejected(self):
        path = self.mkdir("analysis/analysis-2026-08-01-topic") / "chart.png"
        path.write_bytes(b"png")
        checker = self.run_gate()
        self.assertTrue(any("Markdown files only" in e for e in checker.errors), checker.errors)

    def test_real_repo_is_clean(self):
        checker = Checker()
        check_reports_scope(checker, root=REPO_ROOT)
        self.assertEqual(checker.errors, [], checker.errors)


if __name__ == "__main__":
    unittest.main()
