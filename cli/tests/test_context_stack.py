#!/usr/bin/env python3
"""P1-1 / F01 —— 上下文固定栈可见化测试。

覆盖：
- `tools/prompt-metrics.py --stack --workflow develop` 输出三段（编译提示词 /
  always-load 逐文件 / runtime 全文）各自的 chars/lines/token 与合计；合计与
  01 报告的 91,216 字符量级一致（±10% 内，差异来自审计后文档增长）；
- token 估算口径显式写出（CJK 感知 ascii/4 + cjk/1.5，并保留 chars/4 列）；
- `checks/context_stack.py` 默认 **report-only**：即使阈值被人为压到极小，也**只
  产生 warn/info，不产生 error**，且 `run_all` 仍 PASS；
- 显式 `AI_CONTEXT_STACK_GATE=1` 时才会 error（阈值开关存在但默认关闭）。
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
import pathlib
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import run_all  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.context_stack import (  # noqa: E402
    DEFAULT_THRESHOLD,
    always_load_files,
    check_context_stack,
    compute_context_stack,
)

REPORT_TOTAL = 91_216  # 01 报告 F01 的固定栈合计（字符）

# P1-6：常驻集固定为 6 项。原 9 项中 REPOSITORY_FIRST / REFLECTION_RULES /
# LANGUAGE_CONVENTION 已移入 `### On Demand (reference only)`，见
# loaders/standards-loader.md。断言精确集合，防止静默退化。
RESIDENT_SIX = [
    "governance/AI_OPERATING_RULES.md",
    "governance/SOURCE_OF_TRUTH.md",
    "governance/CONTEXT_LOADING.md",
    "governance/standards/common/ai-coding-rules.md",
    "governance/standards/common/output-discipline.md",
    "governance/standards/common/artifact-hygiene.md",
]
DEMOTED_THREE = [
    "governance/REPOSITORY_FIRST.md",
    "governance/REFLECTION_RULES.md",
    "governance/LANGUAGE_CONVENTION.md",
]


def _run_stack_json(workflow="develop"):
    out = subprocess.run(
        [sys.executable, str(REPO / "tools" / "prompt-metrics.py"),
         "--stack", "--workflow", workflow, "--json"],
        capture_output=True, text=True, timeout=120,
    )
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


class TestStackTool(unittest.TestCase):

    def test_stack_has_three_segments_with_numbers(self):
        data = _run_stack_json("develop")
        self.assertEqual("develop", data["workflow"])
        seg = data["segments"]
        self.assertEqual(
            {"compiled_prompt", "always_load", "runtime_full"}, set(seg)
        )
        for key in ("compiled_prompt", "always_load", "runtime_full"):
            for field in ("chars", "lines", "tokens_chars4", "tokens_cjk"):
                self.assertIn(field, seg[key], key)
                self.assertGreaterEqual(seg[key][field], 0, (key, field))
        # 三段都非空：develop 有骨架、有 always-load、有 runtime 全文
        self.assertGreater(seg["compiled_prompt"]["chars"], 1000)
        self.assertGreater(seg["always_load"]["chars"], 1000)
        self.assertGreater(seg["runtime_full"]["chars"], 1000)

    def test_always_load_is_per_file(self):
        seg = _run_stack_json("develop")["segments"]["always_load"]
        files = seg["files"]
        self.assertGreaterEqual(len(files), 1)
        rels = [f["path"] for f in files]
        self.assertEqual(sorted(rels), sorted(RESIDENT_SIX))
        for demoted in DEMOTED_THREE:
            self.assertNotIn(demoted, rels)
        # 明细之和 == 段合计（逐文件统计不得自相矛盾）
        self.assertEqual(seg["chars"], sum(f["chars"] for f in files))
        self.assertEqual(seg["lines"], sum(f["lines"] for f in files))

    def test_total_matches_01_report_order_of_magnitude(self):
        total = _run_stack_json("develop")["total"]
        self.assertEqual(
            total["chars"],
            sum(s["chars"] for s in _run_stack_json("develop")["segments"].values()),
        )
        # 01 报告 91,216 字符；±10%（审计后文档自然增长，实际约 +3~4%）
        self.assertLess(
            abs(total["chars"] - REPORT_TOTAL) / REPORT_TOTAL, 0.10,
            f"stack={total['chars']} vs report={REPORT_TOTAL}",
        )

    def test_token_caliber_is_documented(self):
        data = _run_stack_json("develop")
        self.assertIn("cjk-aware", data["token_caliber"])
        self.assertIn("chars/4", data["token_caliber"])
        # 两个口径都给：chars/4 供与 01 报告对比，主口径为 cjk 感知
        self.assertIn("tokens_chars4", data["total"])
        self.assertIn("tokens_cjk", data["total"])

    def test_text_output_has_three_segments_and_total(self):
        out = subprocess.run(
            [sys.executable, str(REPO / "tools" / "prompt-metrics.py"),
             "--stack", "--workflow", "develop"],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(0, out.returncode, out.stderr[-800:])
        self.assertIn("[1] compiled prompt", out.stdout)
        self.assertIn("[2] always-load", out.stdout)
        self.assertIn("[3] runtime full", out.stdout)
        self.assertIn("TOTAL", out.stdout)
        self.assertIn("Token caliber:", out.stdout)


class TestContextStackCheckReportOnly(unittest.TestCase):

    def test_parses_always_load_from_standards_loader(self):
        files = always_load_files(REPO)
        self.assertIn("governance/AI_OPERATING_RULES.md", files)
        self.assertEqual(sorted(files), sorted(RESIDENT_SIX))
        for demoted in DEMOTED_THREE:
            self.assertNotIn(demoted, files)

    def test_current_repo_is_under_default_threshold(self):
        stack = compute_context_stack("develop")
        self.assertEqual(DEFAULT_THRESHOLD, stack["threshold_chars"])
        self.assertLess(stack["total"]["chars"], DEFAULT_THRESHOLD)

    def test_over_threshold_is_warn_only_never_error(self):
        c = Checker()
        with mock.patch.dict(os.environ, {"AI_CONTEXT_STACK_THRESHOLD": "1"}):
            os.environ.pop("AI_CONTEXT_STACK_GATE", None)
            check_context_stack(c)
        self.assertEqual([], c.errors, "report-only 绝不能产生 error")
        self.assertEqual(1, len(c.warnings))
        self.assertIn("report-only", c.warnings[0])
        self.assertTrue(getattr(c, "infos", None), "应记录一条 info 数字")

    def test_gate_switch_is_off_by_default(self):
        c = Checker()
        with mock.patch.dict(os.environ, {"AI_CONTEXT_STACK_THRESHOLD": "1"}):
            os.environ.pop("AI_CONTEXT_STACK_GATE", None)
            check_context_stack(c)
        self.assertEqual([], c.errors)

    def test_explicit_gate_switch_can_escalate(self):
        c = Checker()
        env = {"AI_CONTEXT_STACK_THRESHOLD": "1", "AI_CONTEXT_STACK_GATE": "1"}
        with mock.patch.dict(os.environ, env):
            check_context_stack(c)
        self.assertEqual(1, len(c.errors), "显式 GATE=1 时才 error（开关存在）")
        self.assertIn("explicit gate mode", c.errors[0])

    def test_run_all_still_passes_with_context_stack(self):
        entries = [("context_stack", {"repo": lambda c: check_context_stack(c)})]
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"AI_CONTEXT_STACK_THRESHOLD": "1"}):
            os.environ.pop("AI_CONTEXT_STACK_GATE", None)
            with contextlib.redirect_stdout(buf):
                code = run_all(scope="repo", entries=entries, profile="full")
        out = buf.getvalue()
        self.assertEqual(0, code, out[-600:])
        self.assertIn("PASS: 0 error(s)", out)
        self.assertIn("context-stack (report-only", out)


if __name__ == "__main__":
    unittest.main()
