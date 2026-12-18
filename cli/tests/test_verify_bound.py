#!/usr/bin/env python3
"""t93 / B verify_bound 检查的语义分层测试。

覆盖：
  * 注册：verify_bound 进入 _entries() 与 CHANGE_CHECK_NAMES（走 t86 派生校验，无硬编码计数）；
  * 卡 verify 全部被同 task_id run 的 tool_observed 覆盖 → 0 WARN；
  * 少一条 → 恰 1 条 WARN 且点名缺失命令；
  * 空白归一后包含匹配（多空格/前后空白不影响）；
  * 无匹配 run / 无 verify 字段 → 0 WARN；无 runs/*.jsonl / 无 workspaces → SKIP；
  * 坏 JSON 行不崩。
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
from checks.verify_bound import check_verify_bound  # noqa: E402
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
        self.cards = self.project / "openspec" / "changes" / "chg" / "tasks" / "cards"
        self.cards.mkdir(parents=True)

    def tearDown(self):
        self._td.cleanup()

    def _write_run(self, run_id, task_id, observed, *, project="proj", change="chg",
                   exit_code=0, observed_run_id=None, declared_project=None):
        runs = self.project.parent / project / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        payload = {"kind": "command", "name": "x", "project_id": declared_project or project}
        if task_id is not None:
            payload["task_id"] = task_id
        if change is not False:
            payload["change_id"] = change
        lines = [json.dumps({"type": "run_started", "payload": payload,
                             "run_id": run_id, "certainty": "machine"})]
        for cmd in observed:
            lines.append(json.dumps({"type": "tool_observed", "certainty": "machine",
                                     "run_id": observed_run_id or run_id,
                                     "payload": {"command": cmd, "exit_code": exit_code}}))
        (runs / f"{run_id}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _write_card(self, cid, verify):
        card = {"frontmatter": {"verify": verify} if verify is not None else {}, "blocks": []}
        (self.cards / f"{cid}.json").write_text(json.dumps(card), encoding="utf-8")

    def _check(self):
        c = Checker()
        check_verify_bound(c, root=str(self.repo_root))
        return c


class TestSemantics(_Base):

    def test_all_covered_is_clean(self):
        self._write_run("r1", "T-200", ["cd ai-system && pytest cli/tests/test_x.py -q"])
        self._write_card("T-200", ["pytest cli/tests/test_x.py -q"])
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)
        self.assertIn("校验 1 张", c.infos[0])

    def test_same_task_number_in_another_project_cannot_cover_verification(self):
        self._write_card("T-001", ["pytest mine.py"])
        self._write_run("foreign", "T-001", ["pytest mine.py"], project="other")
        c = self._check()
        self.assertIn("1 张无法核验", c.infos[0])
        self.assertIn("校验 0 张", c.infos[0])

    def test_same_task_number_in_another_change_cannot_cover_verification(self):
        self._write_card("T-001", ["pytest mine.py"])
        self._write_run("own", "T-001", ["pytest unrelated.py"])
        self._write_run("foreign", "T-001", ["pytest mine.py"], change="other-change")
        c = self._check()
        self.assertEqual(1, len(c.warnings))
        self.assertIn("changes/chg/tasks/cards/T-001.json", c.warnings[0])
        self.assertIn("pytest mine.py", c.warnings[0])

    def test_missing_change_and_conflicting_directory_cannot_bind(self):
        self._write_card("T-001", ["pytest mine.py"])
        self._write_run("historic", "T-001", ["pytest mine.py"], change=False)
        self._write_run("conflict", "T-001", ["pytest mine.py"], declared_project="other")
        c = self._check()
        self.assertIn("1 张无法核验", c.infos[0])

    def test_failed_or_mismatched_observation_cannot_cover_verification(self):
        self._write_card("T-001", ["pytest mine.py"])
        self._write_run("failed", "T-001", ["pytest mine.py"], exit_code=1)
        self._write_run("unknown", "T-001", ["pytest mine.py"], exit_code=None)
        self._write_run("wrong-run", "T-001", ["pytest mine.py"], observed_run_id="foreign")
        c = self._check()
        self.assertEqual(1, len(c.warnings))
        self.assertIn("缺少同范围的成功观测", c.warnings[0])
        self._write_run("success", "T-001", ["pytest mine.py"])
        self.assertEqual([], self._check().warnings)

    def test_explicit_legacy_scope_is_separate_from_change(self):
        self._write_card("T-001", ["pytest in_change.py"])
        self.cards = self.project / "tasks" / "cards"
        self.cards.mkdir(parents=True)
        self._write_card("T-001", ["pytest legacy.py"])
        self._write_run("legacy", "T-001", ["pytest legacy.py"], change=None)
        c = self._check()
        self.assertIn("校验 1 张", c.infos[0])
        self.assertIn("1 张无法核验", c.infos[0])
        self.assertEqual([], c.warnings)

    def test_missing_command_warns_once(self):
        self._write_run("r1", "T-201", ["pytest a.py -q"])
        self._write_card("T-201", ["pytest a.py -q", "python3 tools/check.py --profile change"])
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("T-201", c.warnings[0])
        self.assertIn("python3 tools/check.py --profile change", c.warnings[0])

    def test_whitespace_normalized_contains(self):
        self._write_run("r1", "T-202", ["pytest   cli/tests/test_y.py    -q"])
        self._write_card("T-202", ["  pytest cli/tests/test_y.py -q "])
        c = self._check()
        self.assertEqual([], c.warnings)

    def test_no_matching_run_is_skipped(self):
        self._write_run("r1", "T-999", ["pytest other.py"])
        self._write_card("T-203", ["pytest mine.py"])
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)

    def test_no_verify_field_is_skipped(self):
        self._write_run("r1", "T-204", ["pytest a.py"])
        self._write_card("T-204", None)
        c = self._check()
        self.assertEqual([], c.warnings)

    def test_bad_json_line_does_not_crash(self):
        (self.runs / "r-bad.jsonl").write_text("{not json\n", encoding="utf-8")
        self._write_run("r1", "T-205", ["pytest z.py -q"])
        self._write_card("T-205", ["pytest z.py -q"])
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)


class TestSkip(_Base):

    def test_no_runs_skips(self):
        for p in self.runs.glob("*.jsonl"):
            p.unlink()
        self._write_card("T-206", ["pytest a.py"])
        c = self._check()
        self.assertTrue(any(item == "verify_bound" for item, _ in c.skips), c.skips)
        self.assertEqual([], c.warnings)

    def test_no_workspaces_skips(self):
        empty = self.tmp / "empty" / "ai-system"
        empty.mkdir(parents=True)
        c = Checker()
        check_verify_bound(c, root=str(empty))
        self.assertTrue(any(item == "verify_bound" for item, _ in c.skips), c.skips)


class TestRegistry(unittest.TestCase):

    def test_registered_and_consistent(self):
        names = [name for name, _ in _entries({}, {})]
        self.assertIn("verify_bound", names)
        self.assertIn("verify_bound", CHANGE_CHECK_NAMES)
        assert_registry_consistent(self)


if __name__ == "__main__":
    unittest.main()
