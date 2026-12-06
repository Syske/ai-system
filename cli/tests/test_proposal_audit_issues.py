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
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# `checks` 是 tools/ 下的包（与 test_check_scopes / test_issue_pointers 同一约定）
sys.path.insert(0, str(REPO_ROOT / "tools"))

spec = importlib.util.spec_from_file_location(
    "proposal_audit", REPO_ROOT / "tools" / "proposal-audit.py")
pa = importlib.util.module_from_spec(spec)
sys.modules["proposal_audit"] = pa
spec.loader.exec_module(pa)


def _registry(*statuses):
    """构造只含给定 Status 值的最小注册表（None 表示不写 Status 行）。"""

    blocks = ["# Issues Registry\n"]
    for n, status in enumerate(statuses, start=1):
        blocks.append(f"\n## ISSUE-20260101-{n:02d} — case {n}\n")
        blocks.append("\n| Field | Value |\n|---|---|\n")
        if status is not None:
            blocks.append(f"| Status | {status} |\n")
    return "".join(blocks)


def _audit_statuses(tmpdir, *statuses):
    """对临时注册表跑真实 audit()，返回其中的 issue 类 errors。"""

    path = Path(tmpdir) / "ISSUES.md"
    path.write_text(_registry(*statuses), encoding="utf-8")
    issues = pa.scan_issues(path=path)
    return [
        f"ISSUES.md: {iid} has invalid Status '{st}'"
        for iid, st in pa._invalid_issue_statuses(issues)
    ]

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


class TestStatusVocabulary(unittest.TestCase):
    """W3-B：Status 冻结词表校验（issue-policy §2）。

    非法值 → ERROR；合法未关闭值（open/triaged/fixing）**不得**产生本类 ERROR。
    """

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)

    def test_vocab_matches_frozen_policy_vocabulary(self):
        """词表与 issue-policy §2 完全一致 —— 不多不少（不得为兼容历史错误而扩大）。"""
        self.assertEqual(
            pa.ISSUE_STATUS_VOCAB,
            {"open", "triaged", "fixing", "fixed", "wontfix", "duplicate"},
        )

    def test_each_legal_status_passes(self):
        """六种合法 Status 均不产生 vocabulary error。"""
        for status in ("open", "triaged", "fixing", "fixed", "wontfix", "duplicate"):
            with self.subTest(status=status):
                self.assertEqual(_audit_statuses(self._td.name, status), [])

    def test_case_and_whitespace_are_normalized(self):
        """沿用既有 .strip().lower()：大小写与两侧空白不报错。"""
        for raw in ("OPEN", " Fixed ", "TRIAGED"):
            with self.subTest(raw=raw):
                self.assertEqual(_audit_statuses(self._td.name, raw), [])

    def test_illegal_statuses_are_reported_with_id_and_value(self):
        """非法值逐个被识别，错误信息含文件 + Issue ID + 实际值。"""
        illegal = ["-", "in_progress", "fixed（2026-10-22 已修复）", "`fixed`"]
        errors = _audit_statuses(self._td.name, *illegal)
        self.assertEqual(len(errors), len(illegal))
        for n, raw in enumerate(illegal, start=1):
            with self.subTest(raw=raw):
                self.assertIn(
                    f"ISSUES.md: ISSUE-20260101-{n:02d} has invalid Status '{raw}'",
                    errors,
                )

    def test_empty_status_is_illegal(self):
        """`| Status |  |`（空值）→ 已规范化但不在词表 → 报错。"""
        errors = _audit_statuses(self._td.name, "")
        self.assertEqual(len(errors), 1)
        self.assertIn("has invalid Status ''", errors[0])

    def test_missing_status_field_is_not_a_vocabulary_error(self):
        """缺 Status 行保持既有行为：status=None，本校验不插手（不重复报错）。"""
        path = Path(self._td.name) / "ISSUES.md"
        path.write_text(_registry(None), encoding="utf-8")
        issues = pa.scan_issues(path=path)
        self.assertIsNone(issues[0]["status"])
        self.assertEqual(pa._invalid_issue_statuses(issues), [])

    def test_legal_unclosed_statuses_raise_no_error(self):
        """合法未关闭（open/triaged/fixing）数量再多也不产生 vocabulary error。"""
        errors = _audit_statuses(
            self._td.name, "open", "open", "triaged", "fixing", "open")
        self.assertEqual(errors, [])

    def test_illegal_status_does_not_change_closed_semantics(self):
        """非法值不被当成 closed，也不被自动纠正为 open —— 关闭集合语义不变。"""
        path = Path(self._td.name) / "ISSUES.md"
        path.write_text(_registry("in_progress"), encoding="utf-8")
        issue = pa.scan_issues(path=path)[0]
        self.assertEqual(issue["status"], "in_progress")
        self.assertNotIn(issue["status"], pa.ISSUE_CLOSED_STATUSES)
        self.assertEqual(
            pa.ISSUE_CLOSED_STATUSES, {"fixed", "wontfix", "duplicate"})


class TestRealRegistryVocabulary(unittest.TestCase):
    """真实 reports/ISSUES.md 必须零非法 Status（W3-A 已修复历史数据）。"""

    def test_real_registry_has_no_illegal_status(self):
        issues = pa.scan_issues()
        self.assertEqual(len(issues), 20)
        self.assertEqual(pa._invalid_issue_statuses(issues), [])

    def test_real_registry_status_distribution(self):
        """by-status 与 unclosed 随 reports/ISSUES.md 实际数据同步（快照断言）。

        2026-11-10：新增 ISSUE-20261110-01（Status=fixing）→ fixing 1→2、unclosed 12→13；
        同批实现后该记录由 fixing 转 fixed（commit 218045b93193d2f99b1c37bb634e5df25eba8006）→
        fixing 2→1、fixed 4→5、unclosed 13→12。审计规则与本类的严格性不变。
        2026-11-24：新增 ISSUE-20261119-01/02/03（Status=triaged，Disposition=defer）→
        triaged 0→3、unclosed 12→15、记录数 17→20。
        """
        import collections
        issues = pa.scan_issues()
        self.assertEqual(
            dict(collections.Counter(i["status"] for i in issues)),
            {"open": 11, "fixing": 1, "fixed": 5, "triaged": 3},
        )
        self.assertEqual(
            sum(1 for i in issues if i["status"] not in pa.ISSUE_CLOSED_STATUSES),
            15,
        )

    def test_real_audit_emits_no_issue_status_error(self):
        result = pa.audit()
        self.assertEqual(
            [e for e in result["errors"] if "invalid Status" in e], [])


class TestIllegalStatusReachesCheckerError(unittest.TestCase):
    """端到端：非法 Status 必须能真的让 check.py 的 Checker.error() 生效。

    用真实 tools/proposal-audit.py + 临时 reports/ISSUES.md（经 misc.ROOT 改根），
    走 check_proposal_audit() 实路径，而不是只测一个孤立函数。
    """

    def setUp(self):
        from checks import misc
        self.misc = misc
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.root = Path(self._td.name)
        (self.root / "tools").mkdir()
        (self.root / "reports").mkdir()
        shutil.copy2(
            REPO_ROOT / "tools" / "proposal-audit.py",
            self.root / "tools" / "proposal-audit.py",
        )
        (self.root / "reports" / "ISSUES.md").write_text(
            _registry("in_progress"), encoding="utf-8")

    def _run(self):
        from checks.base import Checker
        c = Checker()
        original = self.misc.ROOT
        self.misc.ROOT = self.root
        try:
            self.misc.check_proposal_audit(c)
        finally:
            self.misc.ROOT = original
        return c

    def test_error_is_propagated_to_checker(self):
        c = self._run()
        self.assertEqual(
            c.errors,
            ["proposal: ISSUES.md: ISSUE-20260101-01 has invalid Status 'in_progress'"],
        )

    def test_proposal_audit_cli_exits_nonzero(self):
        """同一临时树跑 CLI：errors 非空 → exit 1（与 leftover 无关）。"""
        done = subprocess.run(
            [sys.executable, str(self.root / "tools" / "proposal-audit.py")],
            cwd=str(self.root), capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, msg=done.stdout + done.stderr)
        self.assertIn("invalid Status 'in_progress'", done.stdout)


if __name__ == "__main__":
    unittest.main()
