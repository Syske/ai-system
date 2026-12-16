#!/usr/bin/env python3
"""第 50 项 openspec_validate 契约测试（change 级 delta spec 必须通过 openspec-cn validate）。

覆盖：
- 无 openspec/changes → 只打印 INFO，不告警；
- `openspec-cn` 不在 PATH → SKIP（不伪装 PASS）；
- ERROR → c.error（`workspace/change: message`）、WARNING → c.warn、INFO 忽略；
- allowlist 命中 → 压住该 change 的全部 finding；
- allowlist 条目过期（change 已无 finding）→ WARN 提示删除；
- 输出不是 JSON / 调用失败 → c.error；
- 多 workspace 根并行：两个根的 issue 都进桶。

所有夹具都在 tmp 目录里造（`tmp/ai-system` 作 ROOT、`tmp` 作 workspace 根），
不读、不写真实 `workspaces/`，也不调用真实 `openspec-cn`（`_run_validate` 打桩）。
"""

import contextlib
import io
import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import openspec_validate as ov  # noqa: E402
from checks.base import Checker  # noqa: E402


class Fixture:
    """tmp 夹具：`tmp/ai-system` 作 ROOT，`tmp` 作 workspace 根。"""

    def __init__(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="openspec-validate-"))
        self.root = self.tmp / "ai-system"
        self.root.mkdir()

    def change_dir(self, workspace, change):
        path = self.tmp / "workspaces" / workspace / "openspec" / "changes" / change
        path.mkdir(parents=True, exist_ok=True)
        return path

    def allow(self, text):
        path = self.root / "config" / "openspec-validate-allow.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, payloads=None, which="/usr/bin/openspec-cn"):
        checker = Checker()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            with mock.patch.object(ov.shutil, "which", return_value=which):
                with mock.patch.object(
                    ov, "_run_validate", side_effect=self._run(payloads or {})
                ):
                    ov.check_openspec_validate(checker, root=self.root)
        return checker, out.getvalue()

    def _run(self, payloads):
        """按根目录名返回 payload；未列出的根视为「通过」（0 issue）。"""
        def _fake(root):
            name = pathlib.Path(root).name
            if name in payloads:
                value = payloads[name]
                if isinstance(value, tuple):
                    return value
                return value, None
            return {"items": [], "summary": {}}, None
        return _fake

    def cleanup(self):
        for dirpath, dirnames, filenames in os.walk(self.tmp):
            for name in dirnames + filenames:
                try:
                    os.chmod(os.path.join(dirpath, name), 0o755)
                except OSError:
                    pass
        shutil.rmtree(self.tmp, ignore_errors=True)


def payload(change, level, message):
    return {
        "items": [
            {
                "id": change,
                "type": "change",
                "valid": False,
                "issues": [{"level": level, "message": message}],
            }
        ],
        "summary": {"totals": {"items": 1, "passed": 0, "failed": 1}},
        "version": "1.0",
        "root": {"path": "/x", "source": "nearest"},
    }


class OpenspecValidateTest(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()

    def tearDown(self):
        self.fx.cleanup()

    # ---- 无输入 / 无依赖 -------------------------------------------------

    def test_no_changes_prints_info_only(self):
        checker, out = self.fx.check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("[INFO] openspec_validate:", out)
        self.assertIn("跳过", out)

    def test_cli_missing_becomes_skip(self):
        self.fx.change_dir("ws1", "c1")
        checker, _out = self.fx.check(which=None)
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertEqual(1, len(checker.skips))
        self.assertEqual("openspec_validate", checker.skips[0][0])
        self.assertIn("openspec-cn", checker.skips[0][1])

    # ---- issue 级别映射 ---------------------------------------------------

    def test_error_and_warning_levels_map_to_buckets(self):
        self.fx.change_dir("ws1", "c1")
        self.fx.change_dir("ws2", "c2")
        checker, out = self.fx.check(
            {
                "ws1": payload("c1", "ERROR", "未找到 delta 章节"),
                "ws2": payload("c2", "WARNING", "需求文本过长"),
            }
        )
        self.assertEqual(["ws1/c1: 未找到 delta 章节"], checker.errors)
        self.assertEqual(["ws2/c2: 需求文本过长"], checker.warnings)
        self.assertIn("error=1 warning=1", out)

    def test_info_level_is_ignored(self):
        self.fx.change_dir("ws1", "c1")
        checker, out = self.fx.check({"ws1": payload("c1", "INFO", "归档将拒绝此增量")})
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("info=1", out)

    # ---- allowlist --------------------------------------------------------

    def test_allowlisted_change_suppresses_findings(self):
        self.fx.change_dir("ws1", "c1")
        self.fx.allow(
            "version: 1\n"
            "allow:\n"
            "  - workspace: ws1\n"
            "    change: c1\n"
            "    why: 存量债\n"
        )
        checker, out = self.fx.check({"ws1": payload("c1", "ERROR", "未找到 delta 章节")})
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("allowlisted=1", out)

    def test_expired_allow_entry_warns(self):
        self.fx.change_dir("ws1", "c1")
        self.fx.allow(
            "version: 1\n"
            "allow:\n"
            "  - workspace: ws1\n"
            "    change: gone\n"
            "    why: 存量债\n"
        )
        checker, out = self.fx.check({"ws1": payload("c1", "ERROR", "x")})
        self.assertEqual(1, len(checker.errors))
        self.assertEqual(1, len(checker.warnings))
        self.assertIn("expired=1", out)
        self.assertIn("已无 finding", checker.warnings[0])
        self.assertIn("ws1/gone", checker.warnings[0])

    def test_broken_allowlist_warns_and_does_not_crash(self):
        self.fx.change_dir("ws1", "c1")
        self.fx.allow("allow: [not-a-list-of-dicts\n")
        checker, _out = self.fx.check({"ws1": payload("c1", "ERROR", "x")})
        self.assertEqual(1, len(checker.errors))
        self.assertTrue(
            any("allowlist ignored" in w for w in checker.warnings), checker.warnings
        )

    # ---- 失败路径 ---------------------------------------------------------

    def test_non_json_output_is_an_error(self):
        self.fx.change_dir("ws1", "c1")
        checker, _out = self.fx.check({"ws1": (None, "输出不是 JSON（exit 1）: 'boom'")})
        self.assertEqual(1, len(checker.errors))
        self.assertIn("openspec-cn 调用失败", checker.errors[0])
        self.assertIn("ws1", checker.errors[0])

    def test_real_validate_payload_shape_is_accepted(self):
        # 真实 CLI 的 --json 形（2026-12-15 实测）：items[].issues[].level 原文大写。
        self.fx.change_dir("ws1", "c1")
        real = {
            "items": [
                {
                    "id": "c1",
                    "type": "change",
                    "valid": False,
                    "issues": [
                        {"level": "ERROR", "path": "specs/a/spec.md", "message": "未找到 delta 章节"},
                        {"level": "WARNING", "path": "specs/a/spec.md", "message": "Section x"},
                    ],
                }
            ],
            "summary": {"totals": {"items": 1, "passed": 0, "failed": 1}},
            "version": "1.0",
            "root": {"path": "/x", "source": "nearest"},
        }
        checker, _out = self.fx.check({"ws1": real})
        self.assertEqual(1, len(checker.errors))
        self.assertEqual(1, len(checker.warnings))


class RegistryTest(unittest.TestCase):
    def test_entry_is_repo_leg(self):
        from checks import CHANGE_CHECK_NAMES, _entries

        entries = dict(_entries({}, {}))
        self.assertIn("openspec_validate", entries)
        self.assertEqual({"repo"}, set(entries["openspec_validate"]))
        self.assertIn("openspec_validate", CHANGE_CHECK_NAMES)


if __name__ == "__main__":
    unittest.main()