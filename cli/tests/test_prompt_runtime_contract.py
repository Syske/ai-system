#!/usr/bin/env python3
"""R2: prompt 与模板契约 —— Runtime Log 优先规则 + 注入纯函数。

只约束模板文本与纯函数行为；不启动 CLI、不创建运行态文件。
真实启动接线属于 R3。

Run:
    python3 -m unittest cli.tests.test_prompt_runtime_contract
"""

import sys
import unittest
from dataclasses import replace
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import run_log  # noqa: E402
from cli.services.prompt_builder import PromptBuilder  # noqa: E402
from cli.utils.file import read_text  # noqa: E402

PROMPTS_DIR = REPO_ROOT / "templates" / "prompts"

FALLBACK_FILENAMES = {
    "command.md": "<command>-<YYYYMMDD-HHMMSS>.md",
    "workflow.md": "<workflow>-<YYYYMMDD-HHMMSS>.md",
    "skill-launch.md": "skill-session-<YYYYMMDD-HHMMSS>.md",
}

RULE_SNIPPETS = (
    "Runtime Log",
    "`run_id`",
    "`diagnostic_path`",
    "authoritative",
    "Keep the Run ID",
    "machine-verified",
    "write failure",
)

# 完整纪律由 CLI 注入的权威块承载（builder 直出受 P75 提示词预算约束）。
BLOCK_DISCIPLINE_SNIPPETS = (
    "Do not invent a filename or timestamp",
    "Preserve the Run ID",
    "report the write failure explicitly",
    "Do not invent machine events",
    "machine-verified task completion",
)


def _run():
    """构造一个不落盘的 RunContext（纯函数测试无需真实运行态）。"""
    return run_log.RunContext(
        run_id="command-scan-20261207-210000-abcd1234",
        kind="command",
        name="scan",
        project_id=None,
        workspace_root=Path("/tmp/aic-workspace"),
        ai_system_root=Path("/tmp/ai-system"),
        cwd=Path("/tmp/aic-workspace"),
        diagnostic_path=Path(
            "/tmp/aic-workspace/logs/command-scan-20261207-210000-abcd1234.md"
        ),
        jsonl_path=Path(
            "/tmp/aic-workspace/runs/command-scan-20261207-210000-abcd1234.jsonl"
        ),
    )


class TestTemplateRuntimeRules(unittest.TestCase):
    """三个启动模板都必须声明 Runtime Log 优先规则与各自 fallback 文件名。"""

    def test_all_templates_declare_runtime_log_priority(self):
        for filename, fallback in FALLBACK_FILENAMES.items():
            with self.subTest(template=filename):
                text = read_text(PROMPTS_DIR / filename)
                for snippet in RULE_SNIPPETS:
                    self.assertIn(
                        snippet, text,
                        f"{filename}: 缺少规则片段 {snippet!r}",
                    )
                self.assertIn(
                    fallback, text,
                    f"{filename}: 缺少 fallback 文件名 {fallback}",
                )

    def test_skill_template_has_no_unresolved_slots(self):
        """_render_prompt 只替换 skill_list/task/agent；新规则不得引入新槽位。"""
        text = read_text(PROMPTS_DIR / "skill-launch.md")
        for slot in ("{{workspace_root}}", "{{ai_system_root}}"):
            self.assertNotIn(
                slot, text,
                f"skill-launch.md 引入了无法解析的槽位 {slot}",
            )


class TestRuntimeBlockDiscipline(unittest.TestCase):
    """模板受预算约束做等义压缩；完整写日志纪律由 CLI 注入块承载。"""

    def test_authoritative_block_carries_full_diagnostic_rules(self):
        block = run_log.render_runtime_block(_run())
        for snippet in BLOCK_DISCIPLINE_SNIPPETS:
            self.assertIn(snippet, block, f"Runtime Log 块缺少纪律片段 {snippet!r}")


class TestRuntimeBlockInjection(unittest.TestCase):
    """append_runtime_block 是纯函数；PromptBuilder 渲染路径不受影响。"""

    def test_append_preserves_prompt_and_adds_one_authoritative_block(self):
        prompt = "# AI Command\n\nBegin execution.\n"
        run = _run()
        out = run_log.append_runtime_block(prompt, run)
        self.assertTrue(out.startswith(prompt.rstrip("\n")))
        self.assertEqual(out.count("# Runtime Log"), 1)
        self.assertIn(run.run_id, out)
        self.assertIn(str(run.diagnostic_path), out)
        self.assertGreater(
            out.index("# Runtime Log"), out.index("Begin execution."),
        )
        self.assertTrue(out.endswith("\n"))
        self.assertEqual(prompt, "# AI Command\n\nBegin execution.\n")

    def test_append_is_idempotent_for_same_run(self):
        prompt = "Begin execution.\n"
        run = _run()
        once = run_log.append_runtime_block(prompt, run)
        self.assertEqual(run_log.append_runtime_block(once, run), once)

    def test_append_replaces_stale_block_with_new_run(self):
        prompt = "Begin execution.\n"
        run = _run()
        newer = replace(
            run,
            run_id="command-scan-20261207-210001-deadbeef",
            diagnostic_path=Path(
                "/tmp/aic-workspace/logs/command-scan-20261207-210001-deadbeef.md"
            ),
        )
        once = run_log.append_runtime_block(prompt, run)
        out = run_log.append_runtime_block(once, newer)
        self.assertEqual(out.count("# Runtime Log"), 1)
        self.assertIn(newer.run_id, out)
        self.assertNotIn(run.run_id, out)

    def test_append_rejects_non_string_prompt(self):
        with self.assertRaises(TypeError):
            run_log.append_runtime_block(None, _run())

    def test_pure_builder_render_has_no_runtime_block(self):
        """golden / --print-prompt / --answers 走 builder 直出，不注入任何块。"""
        prompt = PromptBuilder().build("scan", {"Workspace ID": "r2-probe"})
        self.assertNotIn("# Runtime Log", prompt)
        self.assertTrue(prompt.rstrip().endswith("Begin execution."))


if __name__ == "__main__":
    unittest.main()
