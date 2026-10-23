#!/usr/bin/env python3
"""P103-T3 通知触发接入契约测试（T3.4 设计；任务卡 `218bde4`，裁定路径乙）。

覆盖（任务卡锁定细节 + T3.6 验收映射）：
- **注入端到端**：PromptBuilder 构造 develop prompt → base 纪律 3 行 + 两节点
  命令真实进入最终 prompt（验证 @keep 注入机制，非源文件 grep）；
- **结构断言**：base 恰 3 行纪律（@keep）、develop 恰 2 节点（@keep）、顺序正确；
- **task.failed 缺席断言**（裁定 ①）：两模板无任何 task.failed 通知指令；
- **语义单一来源**：base 引用 tools/ai-notify/README.md 正本，不含事件→标题
  文案（不复制契约）；
- **行为级隔离**（锁定细节 3-②）：通知失败后正常收尾路径继续执行。
  （业务退出码保留与 Gate 零交互已有用例：test_ai_notify.py —— 此处不重复。）

 golden 基线：base 内容变化会改变 golden 提示词 → `tools/prompt-golden.py
 --update` 再生成（与实现同 commit，人工审阅 diff）。
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from cli.services.prompt_builder import PromptBuilder

REPO_ROOT = Path(__file__).resolve().parents[2]
BASE = REPO_ROOT / "templates" / "runtime" / "runtime-base.md"
DEVELOP = REPO_ROOT / "templates" / "runtime" / "runtime-develop.md"

# develop 回放上下文（与 golden 基线同源：cli/tests/fixtures/answers/develop.yaml）
DEVELOP_CONTEXT = {
    "Workspace ID": "demo-container",
    "Change ID": "202610-demo-change",
    "Change Request": "给订单批量写入加幂等校验",
}

BASE_DISCIPLINE_LINES = (
    "Notifications (P103):",
    "Contract single source:",
    "`agent.idle` is a client lifecycle event",
)


def _build_develop_prompt():
    return PromptBuilder().build("develop", dict(DEVELOP_CONTEXT))


class TestPromptInjection(unittest.TestCase):
    """@keep 注入机制端到端：纪律与节点命令真实进入最终 develop prompt。"""

    @classmethod
    def setUpClass(cls):
        cls.prompt = _build_develop_prompt()

    def test_base_discipline_injected(self):
        self.assertIn("Notifications (P103):", self.prompt)
        self.assertIn(
            "at most once per task per event (by node uniqueness and agent "
            "discipline — not a machine-enforced idempotency guarantee)",
            self.prompt)
        self.assertIn("Contract single source: `tools/ai-notify/README.md`",
                      self.prompt)
        self.assertIn(
            "missing a notification is a known, accepted limitation "
            "(non-mandatory trigger)", self.prompt)

    def test_decision_required_node_injected(self):
        self.assertIn('ai-notify decision.required "<change-id>"', self.prompt)
        self.assertIn('"development plan awaiting confirmation"', self.prompt)

    def test_task_completed_node_injected(self):
        self.assertIn('ai-notify task.completed "<change-id>"', self.prompt)

    def test_no_task_failed_instruction_injected(self):
        """裁定 ①：develop 无 task.failed 触发点 —— 注入的 prompt 亦不得出现。"""
        self.assertNotIn("ai-notify task.failed", self.prompt)


class TestTemplateStructure(unittest.TestCase):
    """结构断言：恰量、@keep 标记、顺序、task.failed 缺席、语义单一来源。"""

    def test_base_has_exactly_three_discipline_lines(self):
        lines = [ln for ln in BASE.read_text(encoding="utf-8").splitlines()
                 if "Notifications (P103):" in ln
                 or ln.startswith("Contract single source:")
                 or ln.startswith("`agent.idle` is a client lifecycle event")]
        self.assertEqual(len(lines), 3, lines)
        for ln in lines:
            self.assertIn("<!-- @keep -->", ln)

    def test_develop_has_exactly_two_notification_points(self):
        points = [ln.strip() for ln
                  in DEVELOP.read_text(encoding="utf-8").splitlines()
                  if ln.strip().startswith("Notification point (")]
        self.assertEqual(len(points), 2, points)
        self.assertTrue(all(ln.endswith("<!-- @keep -->") for ln in points))
        self.assertTrue(any("decision.required" in ln for ln in points))
        self.assertTrue(any("task.completed" in ln for ln in points))

    def test_decision_node_sits_at_plan_confirmation_pause(self):
        """decision.required 节点必须位于计划确认等待行之后（唯一暂停点）。"""
        lines = DEVELOP.read_text(encoding="utf-8").splitlines()
        wait_idx = next(i for i, ln in enumerate(lines)
                        if ln.startswith("Wait for confirmation."))
        node_idx = next(i for i, ln in enumerate(lines)
                        if "Notification point (decision.required)" in ln)
        self.assertGreater(node_idx, wait_idx)

    def test_completed_node_sits_before_return_in_phase4(self):
        lines = DEVELOP.read_text(encoding="utf-8").splitlines()
        node_idx = next(i for i, ln in enumerate(lines)
                        if "Notification point (task.completed)" in ln)
        return_idx = next(i for i, ln in enumerate(lines)
                          if ln.strip() == "Return Completion Report.")
        self.assertLess(node_idx, return_idx)

    def test_task_failed_absent_from_templates(self):
        """裁定 ①：develop 无独立失败终止节点 —— 模板不得含 task.failed 指令。"""
        for path in (BASE, DEVELOP):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("ai-notify task.failed", text, path)

    def test_base_references_contract_source_without_copying_titles(self):
        """语义单一来源：base 引用 README 正本；不得复制事件→标题文案。"""
        text = BASE.read_text(encoding="utf-8")
        self.assertIn("tools/ai-notify/README.md", text)
        for title in ("AI 任务完成", "等待人工决策", "AI 任务失败", "AI 会话空闲"):
            self.assertNotIn(title, text, "base must not copy event titles")


class TestBehaviorIsolation(unittest.TestCase):
    """锁定细节 3-②（行为级）：通知失败后，正常收尾路径继续执行。
    （业务退出码保留 / Gate 零交互：见 test_ai_notify.py 既有用例。）"""

    BASH = "/usr/bin/bash"

    def test_workflow_tail_continues_after_notify_failure(self):
        """工作流收尾模拟：业务步骤 → 通知失败（后端缺失，隔离 PATH）→
        收尾步骤仍执行、业务退出码保留。"""
        entry = REPO_ROOT / "tools" / "ai-notify" / "bin" / "ai-notify"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tail.txt"
            empty_path = Path(tmp) / "empty-path"
            empty_path.mkdir()
            snippet = (
                f"echo step-business > {out}\n"
                f"{entry} task.completed Demo 'notify will fail' >/dev/null 2>&1\n"
                f"echo step-completion >> {out}\n"
                "exit 0\n"
            )
            env = dict(os.environ)
            env["PATH"] = str(empty_path)   # 无 pwsh.exe / notify-send → 通知必败
            r = subprocess.run([self.BASH, "-c", snippet],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0)
            self.assertEqual(out.read_text(encoding="utf-8").splitlines(),
                             ["step-business", "step-completion"])


if __name__ == "__main__":
    unittest.main()
