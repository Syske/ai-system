#!/usr/bin/env python3
"""P106 待决聚合只读视图契约测试（W4 五项必测 + 聚合/快照/红线边界）。

覆盖：
- T1 缺 Created → unknown + WARN，入分源小计、不入最老
- T2 快照写失败 → WARN 不阻断
- T3 ISSUES 缺失/空 → 该源 n/a 不连坐
- T4 heuristic=0 → 口径明示「0(字面无标记,不含语义待决)」
- T5 check.py 集成 exit 0（check_proposal_audit 实路径 + CLI main）

Run:
    python -m unittest cli.tests.test_proposal_audit_pending
"""

import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))
spec = importlib.util.spec_from_file_location(
    "proposal_audit_pending", REPO_ROOT / "tools" / "proposal-audit.py")
pa = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pa
spec.loader.exec_module(pa)

SCHEMA_KEYS = {"ts", "total", "by_source", "oldest_item", "oldest_days",
               "over_21d"}

APPROVED_FIXTURE = """# Change Proposal: P90 — Fixture

| Field | Value |
|---|---|
| Status | **Approved** |
| Created | 2026-10-01 |

## Review Log

| Role | Verdict | Notes |
|---|---|---|
| User | **Approved** | fixture |
"""


def _proposal(file, status="Proposed", created="2026-10-01", markers=0):
    return {"file": file, "status": status, "created": created,
            "pending_markers": markers}


class PendingAggregateTests(unittest.TestCase):

    def test_missing_created_subtotal_not_oldest(self):
        """T1：缺 Created → WARN；入分源小计、不入最老/超 21 天。"""
        proposals = [
            _proposal("proposals/P1-A.md", created=None, markers=2),
            _proposal("proposals/P2-B.md", created="2026-10-01"),
        ]
        agg, warns = pa.aggregate_pending(
            proposals, [], [{"id": "ISSUE-20261005-01", "status": "open"}],
            today=date(2026, 10, 10))
        self.assertEqual(agg["by_source"]["open_proposals"], 2)
        self.assertEqual(agg["by_source"]["pending_markers"], 2)
        self.assertEqual(agg["oldest_item"],
                         "open_proposals:proposals/P2-B.md")
        self.assertEqual(agg["oldest_days"], 9)
        self.assertEqual(agg["over_21d"], 0)
        self.assertTrue(any(
            "proposals/P1-A.md: missing Created" in w for w in warns))

    def test_heuristic_zero_wording(self):
        """T4：heuristic 计数零值必须明示口径。"""
        agg, _ = pa.aggregate_pending(
            [_proposal("proposals/P1.md", markers=0)], [], [],
            today=date(2026, 10, 2))
        self.assertEqual(agg["by_source"]["pending_markers"], 0)
        text = "\n".join(pa.format_pending(agg))
        self.assertIn("pending_markers=0(字面无标记,不含语义待决)", text)

    def test_issues_missing_is_na(self):
        """T3：ISSUES 缺失/空 → 该源 n/a，不连坐其他源与总数。"""
        agg, _ = pa.aggregate_pending(
            [_proposal("proposals/P1.md")], [], [], today=date(2026, 10, 2))
        self.assertEqual(agg["by_source"]["open_issues"], "n/a")
        self.assertEqual(agg["total"], 1)
        self.assertIn("open_issues=n/a", "\n".join(pa.format_pending(agg)))

    def test_snapshot_write_failure_warns_not_blocks(self):
        """T2：快照写失败返回 WARN 文本、不抛异常；聚合表照常可打印。"""
        with tempfile.TemporaryDirectory() as td:
            blocker = Path(td) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            agg, _ = pa.aggregate_pending(
                [_proposal("proposals/P1.md")], [], [],
                today=date(2026, 10, 2))
            warn = pa.write_pending_snapshot(agg, metrics_dir=blocker)
            self.assertIsNotNone(warn)
            self.assertIn("pending snapshot write failed", warn)
            self.assertIn("PENDING AGGREGATE",
                          "\n".join(pa.format_pending(agg)))

    def test_snapshot_append_schema(self):
        with tempfile.TemporaryDirectory() as td:
            agg, _ = pa.aggregate_pending(
                [_proposal("proposals/P1.md")], [], [],
                today=date(2026, 10, 2))
            self.assertIsNone(pa.write_pending_snapshot(agg, metrics_dir=td))
            self.assertIsNone(pa.write_pending_snapshot(agg, metrics_dir=td))
            path = Path(td) / "pending-snapshots.jsonl"
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(set(json.loads(lines[0])), SCHEMA_KEYS)

    def test_last_snapshot_total_skips_invalid_lines(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "pending-snapshots.jsonl"
            self.assertIsNone(pa._last_snapshot_total(path))
            path.write_text('{"total": 5}\nnot-json\n', encoding="utf-8")
            self.assertEqual(pa._last_snapshot_total(path), 5)

    def test_format_pending_first_run_and_delta(self):
        agg, _ = pa.aggregate_pending(
            [_proposal("proposals/P1.md")], [], [], today=date(2026, 10, 2))
        first = "\n".join(pa.format_pending(agg))
        self.assertIn("首期无趋势", first)
        delta = "\n".join(pa.format_pending(agg, previous_total=agg["total"] - 2))
        self.assertIn("+2", delta)

    def test_closed_proposals_excluded(self):
        proposals = [
            _proposal("proposals/P1.md", status="Implemented", markers=3),
            _proposal("proposals/P2.md", status="Proposed", markers=1),
        ]
        agg, _ = pa.aggregate_pending(proposals, [], [],
                                      today=date(2026, 10, 10))
        self.assertEqual(agg["by_source"]["open_proposals"], 1)
        self.assertEqual(agg["by_source"]["pending_markers"], 1)

    def test_oldest_tie_break_and_over_21d_boundary(self):
        today = date(2026, 1, 31)
        proposals = [
            _proposal("proposals/P2.md", created="2026-01-01"),
            _proposal("proposals/P1.md", created="2026-01-01"),
            _proposal("proposals/P3.md", created="2026-01-10"),
        ]
        agg, _ = pa.aggregate_pending(proposals, [], [], today=today)
        self.assertEqual(agg["oldest_item"],
                         "open_proposals:proposals/P1.md")
        self.assertEqual(agg["oldest_days"], 30)
        self.assertEqual(agg["over_21d"], 2)

    def test_real_repo_heuristic_counts_p92_p95(self):
        """W3 口径：P92–P95 字面「待裁定」逐案计数 = 2/6/9/2。"""
        result = pa.audit()
        counts = {p["file"].rsplit("/", 1)[-1].split("-", 1)[0]:
                  p["pending_markers"] for p in result["proposals"]}
        self.assertEqual(
            [counts[k] for k in ("P92", "P93", "P94", "P95")],
            [2, 6, 9, 2])


class CheckIntegrationTests(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.root = Path(self._td.name)
        (self.root / "tools").mkdir()
        (self.root / "reports" / "proposals").mkdir(parents=True)
        shutil.copy2(REPO_ROOT / "tools" / "proposal-audit.py",
                     self.root / "tools" / "proposal-audit.py")
        (self.root / "reports" / "proposals" / "P90-FIXTURE.md").write_text(
            APPROVED_FIXTURE, encoding="utf-8")
        (self.root / "reports" / "README.md").write_text(
            "# Reports\n\n- `proposals/P90-FIXTURE.md`\n", encoding="utf-8")

    def test_check_proposal_audit_path_no_errors(self):
        """T5：check.py 的 check_proposal_audit() 实路径无 error/warning。"""
        from checks import misc
        from checks.base import Checker
        c = Checker()
        original = misc.ROOT
        misc.ROOT = self.root
        try:
            misc.check_proposal_audit(c)
        finally:
            misc.ROOT = original
        self.assertEqual(c.errors, [])
        self.assertEqual(c.warnings, [])

    def test_cli_main_exit_zero_and_snapshot_written(self):
        original_root, original_metrics = pa.ROOT, pa._metrics_dir
        original_argv = sys.argv
        pa.ROOT = self.root
        pa._metrics_dir = lambda: self.root / "metrics"
        sys.argv = ["proposal-audit.py"]
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = pa.main()
            self.assertEqual(code, 0)
            out = buf.getvalue()
            self.assertIn("PENDING AGGREGATE", out)
            self.assertIn("首期无趋势", out)
            lines = (self.root / "metrics" / "pending-snapshots.jsonl").read_text(
                encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            self.assertEqual(set(json.loads(lines[0])), SCHEMA_KEYS)
        finally:
            pa.ROOT, pa._metrics_dir = original_root, original_metrics
            sys.argv = original_argv


if __name__ == "__main__":
    unittest.main()
