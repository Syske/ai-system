#!/usr/bin/env python3
"""t88 / A2-1 acceptance_evidence 检查的语义分层测试。

覆盖：
  * 注册：acceptance_evidence 进入 _entries() 与 CHANGE_CHECK_NAMES（走 t86 派生校验）；
  * 缺一条结果 → 恰 1 条 WARN；failed → 恰 1 条 WARN；代码完成但 pending → 恰 1 条 WARN；
  * 合规卡 → 0 WARN；无 acceptance_results → INFO 跳过、0 WARN 0 error；
  * 坏 JSON → WARN 不崩；无 workspaces/ → 整腿 SKIP。
所有用例用临时目录构造 JSON 原生卡，不依赖真实仓库卡片。"""

import json
import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "cli" / "tests"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.acceptance_evidence import check_acceptance_evidence  # noqa: E402
from check_registry import assert_registry_consistent  # noqa: E402


def _crit(text, checked=False):
    return {"axis": "acceptance", "checked": checked, "text": f"- [ ] {text}",
            "desc": text, "line": 1}


def _res(criterion, status, evidence=""):
    return {"criterion": criterion, "status": status, "evidence": evidence}


class _Base(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._td.name)
        self.repo_root = self.tmp / "ai-system"
        self.repo_root.mkdir()
        self.cards = self.tmp / "workspaces" / "proj" / "tasks" / "cards"
        self.cards.mkdir(parents=True)

    def tearDown(self):
        self._td.cleanup()

    def _write_json_card(self, cid, card):
        (self.cards / f"{cid}.json").write_text(json.dumps(card), encoding="utf-8")

    def _check(self):
        c = Checker()
        check_acceptance_evidence(c, root=str(self.repo_root))
        return c


class TestSemantics(_Base):

    def test_missing_result_warns(self):
        card = {
            "acceptance_criteria": [_crit("alpha"), _crit("beta")],
            "acceptance_results": [_res("alpha", "passed", "pytest cli/tests ok")],
            "stats": {"code_work_pending": 1},
        }
        self._write_json_card("T-101", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("T-101", c.warnings[0])
        self.assertIn("没有对应结果", c.warnings[0])
        self.assertIn("beta", c.warnings[0])

    def test_failed_result_warns(self):
        card = {
            "acceptance_criteria": [_crit("alpha")],
            "acceptance_results": [_res("alpha", "failed")],
            "stats": {"code_work_pending": 3},  # 代码未完成，隔离出「failed」这一条
        }
        self._write_json_card("T-102", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("status=failed", c.warnings[0])

    def test_code_complete_but_pending_warns(self):
        card = {
            "acceptance_criteria": [_crit("alpha", True)],
            "acceptance_results": [_res("alpha", "pending")],
            "stats": {"code_work_pending": 0},
        }
        self._write_json_card("T-103", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("代码工作已完成", c.warnings[0])

    def test_compliant_card_is_clean(self):
        card = {
            "acceptance_criteria": [_crit("alpha", True), _crit("beta", True)],
            "acceptance_results": [_res("alpha", "passed", "见 pytest 输出"), _res("beta", "passed", "见 check 输出")],
            "stats": {"code_work_pending": 0},
        }
        self._write_json_card("T-104", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)

    def test_no_results_field_is_skipped(self):
        card = {"acceptance_criteria": [_crit("alpha")], "stats": {"code_work_pending": 5}}
        self._write_json_card("T-105", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)

    def test_passed_without_evidence_warns(self):
        card = {
            "acceptance_criteria": [_crit("alpha", True)],
            "acceptance_results": [_res("alpha", "passed", "   ")],
            "stats": {"code_work_pending": 0},
        }
        self._write_json_card("T-107", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("passed 缺证据", c.warnings[0])
        self.assertIn("alpha", c.warnings[0])

    def test_code_complete_but_acceptance_unchecked_warns(self):
        card = {
            "acceptance_criteria": [_crit("alpha", False), _crit("beta", True)],
            "acceptance_results": [
                _res("alpha", "passed", "证据A"), _res("beta", "passed", "证据B"),
            ],
            "stats": {"code_work_pending": 0},
        }
        self._write_json_card("T-108", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("未勾选", c.warnings[0])
        self.assertIn("alpha", c.warnings[0])

    def test_completion_definition_all_checked_but_unchecked_warns(self):
        card = {
            "acceptance_criteria": [_crit("alpha", False)],
            "acceptance_results": [_res("alpha", "passed", "证据")],
            "completion_definition": [
                {"checked": True, "text": "- [x] done", "desc": "done", "axis": "Code Work"},
            ],
            "stats": {"code_work_pending": 4},  # 用 completion_definition 全勾判定代码完成
        }
        self._write_json_card("T-109", card)
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("未勾选", c.warnings[0])

    def test_bad_json_warns_not_crashes(self):
        (self.cards / "T-106.json").write_text("{not json", encoding="utf-8")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertTrue(any("T-106" in w and "解析失败" in w for w in c.warnings), c.warnings)


class TestSkip(_Base):

    def test_no_workspaces_dir_skips(self):
        empty = self.tmp / "empty" / "ai-system"
        empty.mkdir(parents=True)
        c = Checker()
        check_acceptance_evidence(c, root=str(empty))
        self.assertTrue(any(item == "acceptance_evidence" for item, _ in c.skips), c.skips)
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)


class TestRegistry(unittest.TestCase):

    def test_registered_and_consistent(self):
        names = [name for name, _ in _entries({}, {})]
        self.assertIn("acceptance_evidence", names)
        self.assertIn("acceptance_evidence", CHANGE_CHECK_NAMES)
        assert_registry_consistent(self)


if __name__ == "__main__":
    unittest.main()
