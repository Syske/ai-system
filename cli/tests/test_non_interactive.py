#!/usr/bin/env python3
"""P-A 非交互化：缺必填参数 → usage + exit 2，绝不提问/读 stdin。

覆盖：
- `aic develop` / `aic workflow develop` 缺 project → exit 2 + usage 列出 --project；
- `aic spec` 缺 change → exit 2 且 usage 含 --change；
- `aic skill` / `aic chain` 缺目标参数 → exit 2 + usage，不进入问答；
- `aic`（无目标）默认启动本地 Web；`aic --no-input`（无目标）与 `--interactive`（非 TTY）→ exit 2，不读 stdin；
- `--help` 正常 exit 0；
- 参数齐全的既有调用（`--print-prompt`）行为不变，与 PromptBuilder 直出逐字相等；
- 非交互 skill 渲染走 flags，不触发 ask_text/choose。

所有子进程都用 stdin=DEVNULL + 超时，证明「关闭 stdin 也立即退出、不阻塞」。
"""

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli import main as cli_main  # noqa: E402
from cli.services.prompt_builder import PromptBuilder  # noqa: E402


def run_cli(*args, stdin=subprocess.DEVNULL):
    return subprocess.run(
        [sys.executable, "-m", "cli.main", *args],
        cwd=str(REPO_ROOT),
        stdin=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    )


class MissingInputExitsTwoTests(unittest.TestCase):
    """缺必填参数：exit 2 + usage，且不产生提示词输出。"""

    def assert_usage_exit(self, args, expected_flag):
        proc = run_cli(*args)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("usage:", proc.stderr)
        self.assertIn(expected_flag, proc.stderr)
        self.assertIn("非交互模式", proc.stderr)
        self.assertNotIn("# AI Coding Workflow", proc.stdout)

    def test_develop_requires_project(self):
        self.assert_usage_exit(["develop"], "--project")

    def test_workflow_alias_requires_project(self):
        self.assert_usage_exit(["workflow", "develop"], "--project")

    def test_spec_requires_change(self):
        self.assert_usage_exit(["spec"], "--change")

    def test_skill_requires_skill_flag(self):
        self.assert_usage_exit(["skill"], "--skill")

    def test_chain_requires_chain_name(self):
        self.assert_usage_exit(["chain"], "--chain-name")

    def test_no_target_without_tui_requires_interactive(self):
        # P-C：裸 `aic` 已改为启动 Web；显式 --no-input 仍按非交互缺参 exit 2。
        self.assert_usage_exit(["--no-input"], "--interactive")

    def test_workflow_command_requires_name(self):
        self.assert_usage_exit(["workflow"], "--workflow-name")

    def test_unknown_target_is_usage_error(self):
        proc = run_cli("no-such-workflow-xyz")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("usage:", proc.stderr)
        self.assertIn("未知 workflow/command", proc.stderr)

    def test_interactive_flag_without_tty_still_exits_two(self):
        proc = run_cli("develop", "--interactive")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--project", proc.stderr)

    def test_no_input_flag_exits_two(self):
        proc = run_cli("develop", "--no-input")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--project", proc.stderr)


class HelpStillWorksTests(unittest.TestCase):
    def test_help_exit_zero(self):
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--no-input", proc.stdout)
        self.assertIn("--interactive", proc.stdout)


class PromptPathUnchangedTests(unittest.TestCase):
    """参数齐全的既有调用逐字不变（单一来源 PromptBuilder）。"""

    def test_print_prompt_matches_builder(self):
        # 直接路径把 vars(args) 传给 builder；`project` 等 flag 键在
        # PromptBuilder._inputs 的 ignore 集合内（改前既有行为），因此 CLI 输出
        # 必须与空 context 的 builder 直出逐字相等。
        proc = run_cli("develop", "--project", "demo", "--print-prompt")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        expected = PromptBuilder(root=str(REPO_ROOT)).build("develop", {})
        self.assertEqual(proc.stdout.rstrip("\n"), expected.rstrip("\n"))

    def test_print_prompt_without_project_still_renders(self):
        # 纯渲染不需要 project（提示词本身可含待补字段），与改前一致
        proc = run_cli("develop", "--print-prompt")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# AI Coding Workflow", proc.stdout)

    def test_answers_replay_unchanged(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            answers = Path(tmp) / "answers.yaml"
            answers.write_text(
                "workflow: develop\ncontext: {}\n",
                encoding="utf-8",
            )
            proc = run_cli("--answers", str(answers), "--print-prompt")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# AI Coding Workflow", proc.stdout)


class NoInteractionTouchedTests(unittest.TestCase):
    """进程内证明：缺参路径在 Wizard/ask_text/choose 之前退出。"""

    def _main_with_argv(self, argv):
        with mock.patch.object(sys, "argv", ["aic", *argv]), \
             mock.patch.object(
                 cli_main,
                 "Wizard",
                 side_effect=AssertionError("Wizard must not run"),
             ):
            with self.assertRaises(SystemExit) as caught:
                cli_main.main()
        return caught.exception.code

    def test_missing_project_never_builds_wizard(self):
        self.assertEqual(self._main_with_argv(["develop"]), 2)

    def test_skill_missing_target_never_builds_wizard(self):
        self.assertEqual(self._main_with_argv(["skill"]), 2)


class NonInteractiveSkillTests(unittest.TestCase):
    """非交互 skill：只按 --skill 渲染，不提问。"""

    def test_skill_renders_from_flags(self):
        proc = run_cli("skill", "--skill", "implement", "--print-prompt")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("implement", proc.stdout)
        self.assertIn("# Skill Invocation", proc.stdout)

    def test_unknown_skill_exits_two(self):
        proc = run_cli("skill", "--skill", "no-such-skill-xyz", "--print-prompt")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("unknown skill", proc.stderr)


class AgentPickerGuardTests(unittest.TestCase):
    def test_pick_agent_refuses_without_input(self):
        from cli.services import agent_picker

        with mock.patch.dict(os.environ, {"AIC_NO_INPUT": "1"}):
            with self.assertRaises(agent_picker.NonInteractiveInputRequired):
                agent_picker.pick_agent(None)


if __name__ == "__main__":
    unittest.main()
