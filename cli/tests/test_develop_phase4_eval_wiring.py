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
AIC_INVOKE = REPO / "tools" / "aic-invoke.py"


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
        # P115-P3：调用经统一入口，但 evaluator 本体仍是唯一判定器。
        self.assertIn("tools/contract-eval.py", self.p4)
        self.assertIn("--capability contract-eval", self.p4)
        self.assertEqual(
            set(re.findall(r"tools/[a-z-]*eval[a-z-]*\.py", self.p4)),
            {"tools/contract-eval.py"},
        )
        self.assertEqual(
            len(re.findall(
                r"python3 ai-system/tools/aic-invoke\.py --capability contract-eval",
                self.p4,
            )), 1,
            "Phase 4 必须恰有一条可执行调用，其余只允许引用",
        )
        self.assertNotIn("python3 ai-system/tools/contract-eval.py", self.p4,
                         "Phase 4 不得再直调 evaluator")

    def test_all_cli_arguments_are_explicit_and_exist(self):
        """六个参数必须显式给出，且必须都是 argparse 里真实存在的选项。"""
        for flag in ("--project", "--change", "--task", "--workflow", "--phase"):
            with self.subTest(flag=flag):
                self.assertIn(flag, self.p4)
        declared = set(re.findall(r'add_argument\("(--[a-z]+)"',
                                  EVAL.read_text(encoding="utf-8")))
        declared |= set(re.findall(r'add_argument\("(--[a-z]+)"',
                                   AIC_INVOKE.read_text(encoding="utf-8")))
        used = set(re.findall(r"(--[a-z]+)", self.p4))
        self.assertTrue(used <= declared,
                        f"接引用到未定义参数：{sorted(used - declared)}")

    def test_no_json_flag_is_invented(self):
        """V1 无 --json（机器面是审计记录，不是 stdout）。"""
        self.assertNotIn("--json", self.p4)

    def test_exit_code_semantics_are_pinned(self):
        self.assertRegex(self.p4, r"\|\s*`0`\s*\|")
        self.assertRegex(self.p4, r"\|\s*`1`\s*\|")
        self.assertRegex(self.p4, r"\|\s*`2`\s*\|")
        self.assertIn("execution-failed", self.p4)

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
    """B1/Q2 边界：判定**要求**进 prompt，判定**规则正文**仍只在 runtime 全文。

    本类替换了 S-a 时期的断言「prompt 不得出现 contract-eval」。那条断言把「指令
    按需读取」当成优化，实际后果是 Phase 4 判定在提示词中完全不可见（H1 根因：
    contract-eval 生产记录 6 条 / logs 中 develop 运行 34 次，近一个月 0 条）。
    新边界更窄也更具体：要求行必须在，完整调用块与三态表必须不在。
    """

    def test_requirement_is_delivered_but_full_rules_are_not(self):
        import sys
        sys.path.insert(0, str(REPO))
        from cli.services.prompt_builder import PromptBuilder

        prompt = PromptBuilder().build("develop", {})
        # 要求：必须经统一入口执行 + 必须记录 command/verdict
        self.assertIn("tools/aic-invoke.py --capability contract-eval", prompt)
        self.assertIn("Before reporting completion", prompt)
        # 规则正文：只允许在 runtime 全文里按需读取
        for rule_body in (
            "contract-eval.jsonl",
            "never from parsing stdout",
            "mtime >= run start",
            "earlier run also reads as `completed`",
        ):
            self.assertNotIn(rule_body, prompt, f"判定规则正文不得进 prompt: {rule_body}")
        # 预算护栏：要求行约 800 字符 + criterion 列约 150；完整 Phase 4 正文约
        # 4.5K——一旦整段塞回 prompt，长度会跳到 13K 以上。
        self.assertLess(len(prompt), 9800, f"prompt 膨胀到 {len(prompt)} 字符")


if __name__ == "__main__":
    unittest.main()
