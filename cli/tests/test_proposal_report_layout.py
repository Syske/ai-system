#!/usr/bin/env python3
"""P74 S2: proposal scanning and index generation remain live after nesting."""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "proposal_audit_layout", REPO_ROOT / "tools" / "proposal-audit.py")
pa = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pa
spec.loader.exec_module(pa)

PROPOSAL = """# Change Proposal: P90 — Nested Proposal Fixture

| Field | Value |
|---|---|
| Status | **Proposed** |
| Created | 2026-10-01 |

## Review Log

| Role | Verdict | Notes |
|---|---|---|
| User | **Pending** | fixture |

## 1. Problem

- [ ] nested open action
"""


class ProposalReportLayoutTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        reports = self.root / "reports"
        (reports / "proposals").mkdir(parents=True)
        (reports / "maintenance").mkdir()
        (reports / "proposals" / "P90-NESTED-FIXTURE.md").write_text(
            PROPOSAL, encoding="utf-8")
        (reports / "maintenance" / "MAINTENANCE-2026-10-14.md").write_text(
            "# Maintenance\n\n- [ ] nested maintenance item\n", encoding="utf-8")
        (reports / "README.md").write_text(
            "# Reports\n\n- `proposals/P90-NESTED-FIXTURE.md`\n"
            "- `maintenance/MAINTENANCE-2026-10-14.md`\n", encoding="utf-8")
        (reports / "PROPOSALS.md").write_text(
            "# Proposals Index\n\n## 提案清单\n\nold\n\n## 当前遗留\n", encoding="utf-8")
        self.original_root = pa.ROOT
        pa.ROOT = self.root

    def tearDown(self):
        pa.ROOT = self.original_root
        self._td.cleanup()

    def test_audit_discovers_nested_proposal_and_open_items(self):
        result = pa.audit()
        self.assertEqual([p["file"] for p in result["proposals"]],
                         ["proposals/P90-NESTED-FIXTURE.md"])
        self.assertEqual(
            {(item["file"], item["item"]) for item in result["open_items"]},
            {("proposals/P90-NESTED-FIXTURE.md", "nested open action"),
             ("maintenance/MAINTENANCE-2026-10-14.md", "nested maintenance item")},
        )
        self.assertEqual(result["warnings"], [])

    def test_refresh_index_writes_relative_category_path(self):
        rows = pa.refresh_index()
        self.assertEqual(rows[0][3], "proposals/P90-NESTED-FIXTURE.md")
        index = (self.root / "reports" / "PROPOSALS.md").read_text(encoding="utf-8")
        self.assertIn("`proposals/P90-NESTED-FIXTURE.md`", index)


if __name__ == "__main__":
    unittest.main()
