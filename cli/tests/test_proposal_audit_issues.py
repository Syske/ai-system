#!/usr/bin/env python3
"""Tests for `tools/proposal-audit.py` 的 Issue 注册表扫描（P88 裁定④）。

背景：P88 Issues 机制（2026-10-14）在 proposal-audit 中新增 `scan_issues`
—— 机械解析 reports/ISSUES.md 并按既定状态统计未关闭条目。它是**报告增强，
不是门禁**：未关闭数量 >0 不改变退出码；退出判定段（`leftover = any(` 之后）
不得引用任何 Issue 数据。

本测试守护：
- 条目头 / 状态行的机械解析（跨条目不串扰、缺 Status 字段不误判）
- 终态集合（fixed / wontfix / duplicate）与未关闭集合的机械计算
- 缺失注册表 → 空列表（不抛异常）
- 真实注册表：首批 3 条可解析且都有状态与标题
- 源码级钉住：退出判定段不引用 scan_issues / open_issues（防"影子门禁"）

Run:
    python -m unittest cli.tests.test_proposal_audit_issues
"""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location(
    "proposal_audit", REPO_ROOT / "tools" / "proposal-audit.py")
pa = importlib.util.module_from_spec(spec)
sys.modules["proposal_audit"] = pa
spec.loader.exec_module(pa)

FIXTURE = """# Issues Registry

> 契约：issue-policy.md

---

## ISSUE-20261001-01 — first symptom（带 em dash 标题）

| Field | Value |
|---|---|
| Status | open |
| Target | tooling: cli/tests |

## ISSUE-20261001-02 — second symptom

| Field | Value |
|---|---|
| Status | fixed |

## ISSUE-20261002-01

| Field | Value |
|---|---|
| Status | wontfix |

## ISSUE-20261002-02 — missing status field

| Field | Value |
|---|---|
| Target | tooling: nowhere |
"""


class TestScanIssuesParsing(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.path = Path(self._td.name) / "ISSUES.md"
        self.path.write_text(FIXTURE, encoding="utf-8")

    def tearDown(self):
        self._td.cleanup()

    def test_entries_parsed_in_order(self):
        issues = pa.scan_issues(path=self.path)
        self.assertEqual(
            [i["id"] for i in issues],
            ["ISSUE-20261001-01", "ISSUE-20261001-02",
             "ISSUE-20261002-01", "ISSUE-20261002-02"],
        )

    def test_title_captured_after_em_dash(self):
        issues = pa.scan_issues(path=self.path)
        self.assertEqual(issues[0]["title"], "first symptom（带 em dash 标题）")
        self.assertEqual(issues[2]["title"], "")

    def test_status_not_leaked_across_entries(self):
        """第 1 条是 open、第 2 条是 fixed —— 状态行不得跨条目串扰。"""
        issues = pa.scan_issues(path=self.path)
        self.assertEqual(issues[0]["status"], "open")
        self.assertEqual(issues[1]["status"], "fixed")

    def test_missing_status_is_none(self):
        issues = pa.scan_issues(path=self.path)
        self.assertIsNone(issues[3]["status"])

    def test_closed_set_is_terminal_states_only(self):
        """终态集合 = {fixed, wontfix, duplicate}（issue-policy §3 状态机）。"""
        self.assertEqual(
            pa.ISSUE_CLOSED_STATUSES, {"fixed", "wontfix", "duplicate"})

    def test_open_set_computed_mechanically(self):
        issues = pa.scan_issues(path=self.path)
        open_ids = [
            i["id"] for i in issues
            if i["status"] not in pa.ISSUE_CLOSED_STATUSES
        ]
        self.assertEqual(
            open_ids, ["ISSUE-20261001-01", "ISSUE-20261002-02"])

    def test_missing_registry_returns_empty(self):
        missing = self.path.parent / "NOPE.md"
        self.assertEqual(pa.scan_issues(path=missing), [])


class TestRealRegistry(unittest.TestCase):

    def test_entries_are_mechanically_parseable(self):
        """真实 ISSUES.md：每条都按契约格式解析（缺状态 / 缺标题即漏报）。"""
        issues = pa.scan_issues()
        ids = [i["id"] for i in issues]
        for i in issues:
            self.assertIsNotNone(i["status"], i)
            self.assertTrue(i["title"], i)
        for known in ("ISSUE-20261014-01", "ISSUE-20261014-02",
                      "ISSUE-20261014-03"):
            self.assertIn(known, ids)

    def test_audit_result_carries_issues(self):
        result = pa.audit()
        self.assertIn("issues", result)
        self.assertEqual(result["issues"], pa.scan_issues())


class TestExitVerdictUnaffected(unittest.TestCase):
    """裁定④：未关闭计数是报告增强，不是门禁 —— 源码级钉住退出判定段。"""

    def setUp(self):
        self.src = (REPO_ROOT / "tools" / "proposal-audit.py").read_text(
            encoding="utf-8")

    def test_exit_segment_never_references_issue_data(self):
        tail = self.src[self.src.index("leftover = any("):]
        self.assertNotIn("scan_issues", tail)
        self.assertNotIn("open_issues", tail)
        self.assertNotIn("ISSUE_CLOSED_STATUSES", tail)

    def test_issue_section_reported_before_verdict(self):
        """报告段先于退出判定段出现（顺序即语义：先报告、后判定）。"""
        self.assertLess(
            self.src.index("ISSUES NOT CLOSED"),
            self.src.index("leftover = any("),
        )


if __name__ == "__main__":
    unittest.main()
