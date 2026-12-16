#!/usr/bin/env python3
"""第 49 项 contract_yaml 契约测试（契约 YAML 必须可解析，report-only WARN）。

覆盖：
- 合法 mapping → 0 WARN；
- 坏 YAML（反引号开头的序列项 / 块标量缩进被破坏）→ 恰 1 条 WARN，含 `相对路径:行,列`；
- 顶层是 list / 标量 → 恰 1 条 WARN；
- 文件不可读（chmod 000）→ 恰 1 条 WARN；
- 空文件 / 纯注释 → 只记 INFO，不 warn；
- 无任何契约文件 → INFO 打印跳过，不 warn；
- AUTO-GENERATED（首 10 行含标记）解析失败 → 文案追加「自动生成，需修源文件后重跑生成器」；
  手写文件不追加该句；
- 每个文件至多 1 条 WARN；递归子目录、`*.yaml` 与 `*.yml` 都覆盖；contracts 之外的同名文件不扫；
- 任何情况下 0 error（report-only），不写盘。

所有夹具都在 tmp 目录里造（`tmp/ai-system` 作 ROOT、`tmp` 作 workspace 根，与生产同形），
不读、不写真实 `workspaces/`。
"""

import contextlib
import io
import os
import pathlib
import re
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.contract_yaml import check_contract_yaml  # noqa: E402
from checks.workflow import discover  # noqa: E402

GOOD = """\
name: wecom-live
services:
  - id: wecom
    endpoints:
      - path: /v1/ping
        method: GET
interop:
  timeout_ms: 3000
"""

# 反引号开头的序列项：真实事故的同类形态（`*`/反引号让 YAML 以为要开新 token）。
BAD_BACKTICK = """\
steps:
  - `run job`
   - oops
"""

# 块标量后被破缩进的序列项 —— 与 pywechat-live-2608 真实坏文件同型
# （problem 原文：expected <block end>, but found '<block mapping start>'）。
BAD_BLOCK = """\
description: |
  hello
  world
services:
  - id: a
   name: b
"""

AUTO_HEADER = """\
# =============================================================
# 服务间交互契约 — AUTO-GENERATED
# 生成时间: 2026-07-03T16:13:45.444897
"""

LIST_TOP = """\
- id: a
- id: b
"""

SCALAR_TOP = "just-a-string\n"


class Fixture:
    """tmp 夹具：`root/ai-system` 作 ROOT，`root` 作 workspace 根。"""

    def __init__(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="contract-yaml-"))
        self.root = self.tmp / "ai-system"
        self.root.mkdir()

    def workspace_file(self, rel, text):
        """在工作区根下写一个文件（rel 相对于 workspace 根）。"""
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def contract(self, change_rel, name, text):
        """写 `workspaces/<p>/openspec/changes/<c>/contracts/<name>`。"""
        return self.workspace_file(
            f"workspaces/{change_rel}/contracts/{name}", text
        )

    def check(self):
        checker = Checker()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check_contract_yaml(checker, root=self.root)
        return checker, out.getvalue()

    def cleanup(self):
        for dirpath, dirnames, filenames in os.walk(self.tmp):
            for name in dirnames + filenames:
                try:
                    os.chmod(os.path.join(dirpath, name), 0o755)
                except OSError:
                    pass
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)


class ContractYamlTest(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()

    def tearDown(self):
        self.fx.cleanup()

    def _warns(self):
        checker, out = self.fx.check()
        return checker, out

    # ---- 正例 -------------------------------------------------------------

    def test_valid_mapping_has_no_warn(self):
        self.fx.contract("p1/openspec/changes/c1", "contract_manual.yml", GOOD)
        checker, out = self._warns()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn("files=1 ok=1 warned=0", out)

    def test_empty_directory_prints_info_only(self):
        # 有 contracts/ 目录但里面没有 yml/yaml。
        (self.fx.tmp / "workspaces/p1/openspec/changes/c1/contracts").mkdir(parents=True)
        checker, out = self._warns()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertIn("[INFO] contract_yaml:", out)
        self.assertIn("跳过", out)

    def test_no_contracts_dir_prints_info_only(self):
        checker, out = self._warns()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn("跳过", out)

    # ---- 坏 YAML ----------------------------------------------------------

    def test_bad_yaml_backtick_item_warns_once_with_line(self):
        self.fx.contract("p1/openspec/changes/c1", "contract_manual.yml", BAD_BACKTICK)
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warn = checker.warnings[0]
        self.assertTrue(
            warn.startswith("workspaces/p1/openspec/changes/c1/contracts/contract_manual.yml:2,"),
            warn,
        )
        self.assertIn("YAML 解析失败", warn)
        self.assertIn("cannot start any token", warn)  # problem 原文

    def test_bad_yaml_block_mapping_warns_with_line_column(self):
        self.fx.contract("p1/openspec/changes/c1", "interop_contract.yml", BAD_BLOCK)
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warn = checker.warnings[0]
        self.assertIn("interop_contract.yml:", warn)
        self.assertRegex(warn, r"\.yml:\d+,\d+: ")
        self.assertIn("expected <block end>", warn)

    def test_at_most_one_warn_per_file(self):
        # 一个坏文件里堆多处坏结构，仍只报 1 条。
        self.fx.contract(
            "p1/openspec/changes/c1",
            "many_bad.yml",
            "a: 1\n- x\nb: [1, 2\n- y: :\n",
        )
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)

    # ---- 顶层类型 ---------------------------------------------------------

    def test_top_level_list_warns(self):
        self.fx.contract("p1/openspec/changes/c1", "list.yml", LIST_TOP)
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("顶层必须是 mapping", checker.warnings[0])
        self.assertIn("list", checker.warnings[0])

    def test_top_level_scalar_warns(self):
        self.fx.contract("p1/openspec/changes/c1", "scalar.yaml", SCALAR_TOP)
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("str", checker.warnings[0])

    def test_empty_document_is_info_not_warn(self):
        self.fx.contract("p1/openspec/changes/c1", "empty.yml", "")
        self.fx.contract("p1/openspec/changes/c1", "comments.yml", "# only a comment\n")
        checker, out = self._warns()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn("empty=2", out)

    # ---- 不可读 -----------------------------------------------------------

    @unittest.skipIf(os.geteuid() == 0, "root 无视文件权限，无法造不可读文件")
    def test_unreadable_file_warns(self):
        path = self.fx.contract("p1/openspec/changes/c1", "locked.yml", GOOD)
        os.chmod(path, 0o000)
        try:
            checker, _out = self._warns()
        finally:
            os.chmod(path, 0o644)
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("不可读", checker.warnings[0])
        self.assertIn("locked.yml", checker.warnings[0])

    # ---- AUTO-GENERATED：自动生成标注 ---------------------------------------

    def test_auto_generated_bad_file_gets_fix_source_hint(self):
        self.fx.contract(
            "p1/openspec/changes/c1", "interop_contract.yml", AUTO_HEADER + BAD_BLOCK
        )
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("自动生成，需修源文件后重跑生成器", checker.warnings[0])

    def test_handwritten_bad_file_has_no_auto_hint(self):
        self.fx.contract("p1/openspec/changes/c1", "contract_manual.yml", BAD_BLOCK)
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertNotIn("自动生成", checker.warnings[0])

    def test_auto_marker_must_be_in_first_ten_lines(self):
        # 第 12 行才出现标记 → 不算自动生成（首 10 行口径）。
        text = "# pad\n" * 11 + "# AUTO-GENERATED\n" + BAD_BLOCK
        self.fx.contract("p1/openspec/changes/c1", "late_marker.yml", text)
        checker, _out = self._warns()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertNotIn("自动生成", checker.warnings[0])

    # ---- 扫描范围 ---------------------------------------------------------

    def test_scans_nested_subdirs_and_both_extensions(self):
        base = "p1/openspec/changes/c1/contracts"
        self.fx.workspace_file(f"workspaces/{base}/top.yml", BAD_BLOCK)
        self.fx.workspace_file(f"workspaces/{base}/nested/deep.yaml", LIST_TOP)
        self.fx.workspace_file(f"workspaces/{base}/nested/ok.yml", GOOD)
        checker, out = self._warns()
        self.assertEqual(2, len(checker.warnings), checker.warnings)
        self.assertIn("nested/deep.yaml", checker.warnings[0] + checker.warnings[1])
        self.assertIn("files=3", out)

    def test_ignores_yaml_outside_contracts_dir(self):
        # specs/ 下的 yml 不在扫描范围；contracts 目录另一个 change 仍被扫。
        self.fx.workspace_file(
            "workspaces/p1/openspec/changes/c1/specs/broken.yml", BAD_BLOCK
        )
        checker, out = self._warns()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertIn("跳过", out)

    def test_multiple_workspaces_all_scanned(self):
        self.fx.contract("p1/openspec/changes/c1", "a.yml", BAD_BLOCK)
        self.fx.contract("p2/openspec/changes/c2", "b.yml", LIST_TOP)
        checker, out = self._warns()
        self.assertEqual(2, len(checker.warnings), checker.warnings)
        self.assertIn("files=2", out)

    # ---- report-only：绝不 error、不写盘 -----------------------------------

    def test_never_produces_error(self):
        self.fx.contract("p1/openspec/changes/c1", "a.yml", BAD_BLOCK)
        self.fx.contract("p1/openspec/changes/c1", "b.yml", LIST_TOP)
        self.fx.contract("p1/openspec/changes/c1", "c.yml", "a:\n\t- x\n")
        checker, _out = self._warns()
        self.assertEqual([], checker.errors, checker.errors)
        self.assertEqual(3, len(checker.warnings), checker.warnings)

    # ---- 注册 -------------------------------------------------------------

    def test_registered_as_item_49_change_profile_repo_leg(self):
        workflows, commands = discover()
        entries = dict(_entries(workflows, commands))
        self.assertEqual(50, len(entries))
        self.assertIn("contract_yaml", entries)
        self.assertEqual({"repo"}, set(entries["contract_yaml"]))
        self.assertIn("contract_yaml", CHANGE_CHECK_NAMES)


if __name__ == "__main__":
    unittest.main()
