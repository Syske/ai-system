#!/usr/bin/env python3
"""t97 / language_gate_evidence 检查的语义分层测试。

覆盖：
  * 注册：进入 _entries() 与 CHANGE_CHECK_NAMES（走 t86 派生校验，无硬编码计数）；
  * 有 PASS 事件 → 0 WARN；有 FAIL 事件 → 恰 1 条 WARN；
  * 无任何 language-gate 事件 → 恰 1 条 WARN（缺机器证据）；
  * verdict=WARN/SKIP → 不报（待复核语义）；
  * 无匹配 run / 卡无 id（md-only）→ 0 WARN；无 runs/*.jsonl / 无 workspaces → SKIP；
  * 坏 JSON 行不崩；多条 run 取 task_id 匹配的那条。
用合成临时 jsonl + 卡夹具，不依赖真实 run 与卡。"""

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
from checks.language_gate_evidence import check_language_gate_evidence  # noqa: E402
from check_registry import assert_registry_consistent  # noqa: E402


class _Base(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._td.name)
        self.repo_root = self.tmp / "ai-system"
        self.repo_root.mkdir()
        self.project = self.tmp / "workspaces" / "proj"
        self.runs = self.project / "runs"
        self.runs.mkdir(parents=True)
        self.cards = self.project / "tasks" / "cards"
        self.cards.mkdir(parents=True)

    def tearDown(self):
        self._td.cleanup()

    def _write_run(self, run_id, task_id, diagnostics):
        """diagnostics: [(gate, verdict), ...] 或 None 表示不写 diagnostic_checked。"""
        payload = {"kind": "command", "name": "x"}
        if task_id is not None:
            payload["task_id"] = task_id
        lines = [json.dumps({"type": "run_started", "payload": payload})]
        for gate, verdict in diagnostics or []:
            lines.append(json.dumps({
                "type": "diagnostic_checked",
                "payload": {"gate": gate, "verdict": verdict, "cjk_ratio": 0.5},
            }))
        (self.runs / f"{run_id}.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")

    def _write_card(self, cid, card_id=None):
        card = {"frontmatter": {"id": card_id} if card_id else {}, "blocks": []}
        (self.cards / f"{cid}.json").write_text(json.dumps(card), encoding="utf-8")

    def _check(self):
        c = Checker()
        check_language_gate_evidence(c, root=str(self.repo_root))
        return c


class TestSemantics(_Base):

    def test_pass_event_is_clean(self):
        self._write_run("r1", "T-300", [("language-gate", "PASS")])
        self._write_card("T-300", "T-300")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)

    def test_fail_event_warns(self):
        self._write_run("r1", "T-301", [("language-gate", "FAIL")])
        self._write_card("T-301", "T-301")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("T-301", c.warnings[0])
        self.assertIn("FAIL", c.warnings[0])

    def test_missing_event_warns_once(self):
        self._write_run("r1", "T-302", None)
        self._write_card("T-302", "T-302")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("未留语言门禁机器证据", c.warnings[0])

    def test_warn_and_skip_verdicts_are_clean(self):
        self._write_run("r1", "T-303", [("language-gate", "WARN")])
        self._write_run("r2", "T-304", [("language-gate", "SKIP")])
        self._write_card("T-303", "T-303")
        self._write_card("T-304", "T-304")
        c = self._check()
        self.assertEqual([], c.warnings)

    def test_other_gate_does_not_count(self):
        self._write_run("r1", "T-305", [("repo-lint", "PASS")])
        self._write_card("T-305", "T-305")
        c = self._check()
        self.assertEqual(1, len(c.warnings), c.warnings)

    def test_no_matching_run_is_skipped(self):
        self._write_run("r1", "T-999", [("language-gate", "PASS")])
        self._write_card("T-306", "T-306")
        c = self._check()
        self.assertEqual([], c.warnings)

    def test_card_without_id_is_skipped(self):
        self._write_run("r1", "T-307", None)
        self._write_card("T-307")
        c = self._check()
        self.assertEqual([], c.warnings)

    def test_bad_json_line_does_not_crash(self):
        (self.runs / "r-bad.jsonl").write_text("{not json\n", encoding="utf-8")
        self._write_run("r1", "T-308", [("language-gate", "PASS")])
        self._write_card("T-308", "T-308")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)


class TestSkip(_Base):

    def test_no_runs_skips(self):
        for p in self.runs.glob("*.jsonl"):
            p.unlink()
        self._write_card("T-309", "T-309")
        c = self._check()
        self.assertTrue(
            any(item == "language_gate_evidence" for item, _ in c.skips), c.skips)
        self.assertEqual([], c.warnings)

    def test_no_workspaces_skips(self):
        empty = self.tmp / "empty" / "ai-system"
        empty.mkdir(parents=True)
        c = Checker()
        check_language_gate_evidence(c, root=str(empty))
        self.assertTrue(
            any(item == "language_gate_evidence" for item, _ in c.skips), c.skips)


class TestRegistry(unittest.TestCase):

    def test_registered_and_consistent(self):
        names = [name for name, _ in _entries({}, {})]
        self.assertIn("language_gate_evidence", names)
        self.assertIn("language_gate_evidence", CHANGE_CHECK_NAMES)
        assert_registry_consistent(self)


if __name__ == "__main__":
    unittest.main()