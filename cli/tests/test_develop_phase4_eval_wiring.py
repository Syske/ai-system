#!/usr/bin/env python3
"""Phase 4 判定接线守卫（S-a）——测**接线契约是否还在**，不测 Evaluator。

`tools/contract-eval.py` 本体由 `test_contract_eval.py`（39 例）覆盖；本文件只回答
一个问题：`runtime-develop.md` 的 Phase 4 是否仍然**按既有 CLI 契约调用**判定器，
并把三态区分建立在机器审计记录上而不是 stdout 文本上。

存在理由（与 `test_develop_gate_integration.py` 同族）：本仓已发生过「契约文本漂移」
（gate 改名 / 已禁用 gate 仍被描述为可执行）。接线一旦静默消失，Phase 4 会退回
纯 AI 自述，而**没有任何其他门禁会发现**——所以这里用反向断言钉住边界。
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = REPO / "templates" / "runtime" / "runtime-develop.md"
EVAL = REPO / "tools" / "contract-eval.py"


def phase4_section():
    """Phase 4 段落正文（从 `## Phase 4` 到下一个 `## ` 标题）。"""
    text = TEMPLATE.read_text(encoding="utf-8")
    start = text.find("## Phase 4")
    assert start >= 0, "runtime-develop.md 不再包含 Phase 4 段落"
    end = text.find("\n## ", start + 1)
    return text[start:end if end > 0 else len(text)]


class TestPhase4CallsTheEvaluator(unittest.TestCase):

    def setUp(self):
        self.p4 = phase4_section()

    def test_calls_the_existing_evaluator(self):
        self.assertIn("tools/contract-eval.py", self.p4)
        # 不得引入第二套判定器
        self.assertEqual(len(re.findall(r"tools/[a-z-]*eval[a-z-]*\.py", self.p4)), 1)

    def test_all_cli_arguments_are_explicit_and_exist(self):
        """六个参数必须显式给出，且必须都是 argparse 里真实存在的选项。"""
        for flag in ("--project", "--change", "--task", "--workflow", "--phase"):
            with self.subTest(flag=flag):
                self.assertIn(flag, self.p4)
        declared = set(re.findall(r'ap\.add_argument\("(--[a-z]+)"',
                                  EVAL.read_text(encoding="utf-8")))
        used = set(re.findall(r"(--[a-z]+)", self.p4))
        self.assertTrue(used <= declared,
                        f"接引用到未定义参数：{sorted(used - declared)}")

    def test_no_json_flag_is_invented(self):
        """V1 无 --json（机器面是审计记录，不是 stdout）。"""
        self.assertNotIn("--json", self.p4)

    def test_exit_code_semantics_are_pinned(self):
        self.assertRegex(self.p4, r"\|\s*`0`\s*\|")
        self.assertRegex(self.p4, r"\|\s*`1`\s*\|")
        self.assertIn("any other", self.p4)

    def test_three_states_come_from_the_audit_record_not_stdout(self):
        self.assertIn("contract-eval.jsonl", self.p4)
        self.assertIn("not-satisfied", self.p4)
        self.assertIn("undetermined", self.p4)
        # 反向断言：不得把 stdout 当机器协议解析
        self.assertIn("never from parsing stdout", self.p4)

    def test_unattributable_record_is_not_a_pass(self):
        """记录缺失/上下文不匹配 → 必须按 undetermined 处理（不可静默通过）。"""
        self.assertRegex(self.p4, r"no new record")
        self.assertIn("cannot be attributed to this run", self.p4)

    def test_historical_report_limitation_is_disclosed(self):
        self.assertIn("mtime >= run start", self.p4)
        self.assertIn("earlier run also reads as `completed`", self.p4)


class TestWiringStaysOutOfThePrompt(unittest.TestCase):
    """接线靠 runtime 按需读取，不得把指令塞进骨架化 prompt 抬高预算。"""

    def test_prompt_stays_within_budget_and_does_not_embed_the_calls(self):
        import sys
        sys.path.insert(0, str(REPO))
        from cli.services.prompt_builder import PromptBuilder

        prompt = PromptBuilder().build("develop", {})
        self.assertLess(len(prompt), 9000)
        self.assertNotIn("contract-eval", prompt)


if __name__ == "__main__":
    unittest.main()
