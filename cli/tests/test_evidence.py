#!/usr/bin/env python3
"""AIC 第 47 项的证据 schema v1 —— `tools/evidence.py` 纯函数单测。

契约把「完成」的证据语义固定成三层：
  * `validate(item)`：单条目自洽（method/verdict 枚举、pass 必须有 command 或
    artifact、exit_code 与 verdict 不得互相矛盾、pass 不得带 missing）；
  * `aggregate(items)`：卡级聚合（全 pass 且无 missing ⇒ pass，任一 fail ⇒ fail，
    否则 undetermined —— undetermined 明确 ≠ pass）；
  * 路径判定 `is_artifact_path` / `exit_code_of` / `evidence_text` 等访问器：
    三类负例（空证据、退出码矛盾、产物不存在）全靠它们识别。

本文件只测纯函数边界：不碰 check.py、不碰卡文件、零依赖。

    python3 -m pytest cli/tests/test_evidence.py -q
"""

import importlib.util
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "evidence_schema", REPO_ROOT / "tools" / "evidence.py"
)
evidence = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evidence)


class ValidateShapeTests(unittest.TestCase):
    """`validate` 的硬性形状：枚举、必填证据、非 dict 输入。"""

    def test_non_dict_is_one_problem_not_a_crash(self):
        for bad in (None, "passed", ["passed"], 3):
            problems = evidence.validate(bad)
            self.assertEqual(len(problems), 1, bad)
            self.assertIn("必须是对象", problems[0])

    def test_unknown_method_rejected(self):
        problems = evidence.validate(
            {"method": "guess", "verdict": "pass", "command": "pytest -q", "exit_code": 0}
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("method", problems[0])

    def test_unknown_verdict_rejected(self):
        problems = evidence.validate({"method": "run", "verdict": "green", "command": "x"})
        self.assertEqual(len(problems), 1)
        self.assertIn("verdict", problems[0])

    def test_missing_verdict_rejected(self):
        problems = evidence.validate({"method": "run", "command": "x"})
        self.assertEqual(len(problems), 1)
        self.assertIn("verdict", problems[0])

    def test_all_four_methods_accepted(self):
        for method in evidence.METHODS:
            item = {"method": method, "verdict": "pass", "command": "pytest -q", "exit_code": 0}
            self.assertEqual([], evidence.validate(item), method)

    def test_status_alias_is_read(self):
        """存量卡写 `status: passed`；schema v1 的 verdict 必须能读它。"""
        item = {"method": "run", "status": "passed", "command": "pytest -q", "exit_code": 0}
        self.assertEqual("pass", evidence.verdict_of(item))
        self.assertEqual([], evidence.validate(item))


class EvidenceRequiredTests(unittest.TestCase):
    """verdict=pass 必须指向命令或产物；空证据一律不通过。"""

    def test_pass_without_command_or_artifact_rejected(self):
        problems = evidence.validate({"method": "run", "verdict": "pass"})
        self.assertEqual(len(problems), 1)
        self.assertIn("command", problems[0])

    def test_pass_with_blank_evidence_rejected(self):
        problems = evidence.validate(
            {"method": "manual", "verdict": "pass", "evidence": "   "}
        )
        self.assertEqual(len(problems), 1)

    def test_pass_with_command_accepted(self):
        item = {"method": "run", "verdict": "pass", "command": "python3 tools/check.py", "exit_code": 0}
        self.assertEqual([], evidence.validate(item))

    def test_pass_with_existing_artifact_path_is_shape_ok(self):
        """存在性由检查器判（validate 是纯函数、不碰文件系统），形状只认路径声明。"""
        item = {"method": "read", "verdict": "pass", "artifact": "ai-system/tools/evidence.py"}
        self.assertEqual([], evidence.validate(item))

    def test_fail_needs_no_evidence(self):
        self.assertEqual([], evidence.validate({"method": "run", "verdict": "fail", "exit_code": 1}))
        self.assertEqual([], evidence.validate({"method": "manual", "verdict": "fail"}))

    def test_undetermined_needs_no_evidence(self):
        self.assertEqual([], evidence.validate({"method": "manual", "verdict": "undetermined"}))


class ExitCodeContradictionTests(unittest.TestCase):
    """⚠ 第 2 类负例：`commands_run` 说 passed 却带着非 0 退出码。"""

    def test_pass_with_nonzero_exit_code_rejected(self):
        problems = evidence.validate(
            {"method": "run", "verdict": "pass", "command": "pytest -q", "exit_code": 1}
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("exit_code=1", problems[0])

    def test_fail_with_zero_exit_code_rejected(self):
        problems = evidence.validate(
            {"method": "run", "verdict": "fail", "command": "pytest -q", "exit_code": 0}
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("exit_code=0", problems[0])

    def test_pass_with_absent_exit_code_accepted(self):
        """没有退出码可查不等于矛盾（读产物/mannual 就没有退出码）。"""
        self.assertEqual(
            [], evidence.validate({"method": "read", "verdict": "pass", "artifact": "a/b.md"})
        )

    def test_camel_case_and_string_exit_codes_are_read(self):
        self.assertEqual(2, evidence.exit_code_of({"exitCode": "2"}))
        self.assertEqual(0, evidence.exit_code_of({"exit_code": 0}))
        self.assertIsNone(evidence.exit_code_of({"exit_code": True}))
        self.assertIsNone(evidence.exit_code_of({"exit_code": "n/a"}))
        self.assertIsNone(evidence.exit_code_of({}))


class MissingTests(unittest.TestCase):
    """pass 不得带未解决项（missing / gaps）。"""

    def test_pass_with_missing_rejected(self):
        for key in ("missing", "gaps"):
            problems = evidence.validate(
                {"method": "run", "verdict": "pass", "command": "x", "exit_code": 0, key: ["未覆盖"]}
            )
            self.assertEqual(len(problems), 1, key)
            self.assertIn("missing", problems[0])

    def test_missing_helper_flattens_blank_entries(self):
        self.assertEqual(["a"], evidence.missing_of({"missing": ["a", "  "]}))
        self.assertEqual([], evidence.missing_of({"missing": []}))


class AggregateTests(unittest.TestCase):
    """卡级聚合口径：undetermined 明确 ≠ pass。"""

    def test_empty_is_undetermined(self):
        self.assertEqual("undetermined", evidence.aggregate([]))

    def test_all_pass_without_missing_is_pass(self):
        items = [
            {"method": "run", "verdict": "pass", "command": "a", "exit_code": 0},
            {"method": "read", "verdict": "pass", "artifact": "x/y.md"},
        ]
        self.assertEqual("pass", evidence.aggregate(items))

    def test_any_fail_is_fail(self):
        items = [
            {"method": "run", "verdict": "pass", "command": "a", "exit_code": 0},
            {"method": "run", "verdict": "fail", "command": "b", "exit_code": 1},
        ]
        self.assertEqual("fail", evidence.aggregate(items))

    def test_pass_plus_missing_is_undetermined_not_pass(self):
        items = [{"method": "run", "verdict": "pass", "command": "a", "exit_code": 0, "missing": ["x"]}]
        self.assertEqual("undetermined", evidence.aggregate(items))

    def test_undetermined_plus_pass_is_undetermined(self):
        items = [
            {"method": "manual", "verdict": "undetermined"},
            {"method": "run", "verdict": "pass", "command": "a", "exit_code": 0},
        ]
        self.assertEqual("undetermined", evidence.aggregate(items))

    def test_non_dict_item_forces_undetermined(self):
        self.assertEqual("undetermined", evidence.aggregate(["passed"]))

    def test_status_alias_aggregates_the_same(self):
        items = [{"method": "run", "status": "passed", "command": "a", "exitCode": 0}]
        self.assertEqual("pass", evidence.aggregate(items))


class ArtifactPathTests(unittest.TestCase):
    """⚠ 第 3 类负例的入口判定：什么才算「产物路径」。"""

    def test_relative_and_absolute_paths_are_artifact_paths(self):
        for value in ("release/report.md", "./x/y.md", "workspaces/p/openspec/changes/c/t.md"):
            self.assertTrue(evidence.is_artifact_path(value), value)

    def test_commands_and_urls_are_not_artifact_paths(self):
        for value in ("pytest -q", "python3 tools/check.py", "https://example.com/a/b", "--out a/b"):
            self.assertFalse(evidence.is_artifact_path(value), value)

    def test_plain_word_is_not_an_artifact_path(self):
        for value in ("", "   ", "report.md", "-"):
            self.assertFalse(evidence.is_artifact_path(value), value)


if __name__ == "__main__":
    unittest.main()