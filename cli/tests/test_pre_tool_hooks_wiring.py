#!/usr/bin/env python3
"""P2-6 F1 接线：PreToolUse 守卫真正生效（install 调用 + phase skills 声明）。

覆盖：
- `cli/main.py` 的 CLI 启动路径确实调用 `pre_tool_hooks.install()`；
- `install()` 幂等：多次调用只注册一个 pre_launch hook；
- 受 `config/pre-tool-hooks.yaml` 的 enabled 控制；
- 端到端：真实 workflow（develop Phase 3 声明 implement）在 enabled:true 时，
  真实 `_launch` 路径因 run log 缺 agent_launched 事件被 deny（SystemExit/exit 2，
  stderr 含缺失 skill 名）；补事件或 phase 未声明 skills 则放行；disabled 时与现状一致。
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from cli import main as cli_main  # noqa: E402
from cli.services import command_hooks, pre_tool_hooks, run_log  # noqa: E402


def _jsonl(path, events):
    path.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n", encoding="utf-8")


class _WiringBase(unittest.TestCase):
    def setUp(self):
        command_hooks.clear()
        pre_tool_hooks.reset_install_state()

    def tearDown(self):
        command_hooks.clear()
        pre_tool_hooks.reset_install_state()


class MainCallsInstallTests(_WiringBase):
    def test_cli_startup_calls_install(self):
        answers = Path(tempfile.mkdtemp()) / "answers.yaml"
        answers.write_text("workflow: develop\ncontext: {}\n", encoding="utf-8")
        with mock.patch.object(pre_tool_hooks, "install", return_value=None) as spy:
            with mock.patch.object(sys, "argv", ["aic", "--answers", str(answers)]):
                with redirect_stdout(io.StringIO()):
                    cli_main.main()
        self.assertGreaterEqual(spy.call_count, 1, "cli.main 启动路径未调用 pre_tool_hooks.install()")


class InstallIdempotencyTests(_WiringBase):
    def test_double_install_registers_one_hook(self):
        pre_tool_hooks.install(config={"enabled": False})
        pre_tool_hooks.install(config={"enabled": False})
        fired = command_hooks.emit("pre_launch")
        self.assertEqual(fired, 1, "install() 不幂等：重复调用注册了多个 pre_launch hook")

    def test_install_returns_same_hook(self):
        first = pre_tool_hooks.install(config={"enabled": False})
        second = pre_tool_hooks.install(config={"enabled": False})
        self.assertIs(first, second)


class ConfigGateTests(_WiringBase):
    def _cfg(self, text):
        path = Path(tempfile.mkdtemp()) / "pre-tool-hooks.yaml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_enabled_file_denies(self):
        pre_tool_hooks.install(config_path=self._cfg("version: 1\nenabled: true\n"))
        with self.assertRaises(pre_tool_hooks.PreToolDeny):
            command_hooks.emit("pre_launch", declared_skills=["implement"], recorded_skills=[])

    def test_disabled_file_allows(self):
        pre_tool_hooks.install(config_path=self._cfg("version: 1\nenabled: false\n"))
        fired = command_hooks.emit("pre_launch", declared_skills=["implement"], recorded_skills=[])
        self.assertEqual(fired, 1)


class LaunchEndToEndTests(_WiringBase):
    """真实 `_launch` 路径端到端（develop Phase 3 已声明 implement）。"""

    def setUp(self):
        super().setUp()
        self._dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self._dir.name)

    def tearDown(self):
        self._dir.cleanup()
        super().tearDown()

    def _new_run(self, name):
        return run_log.start_run(
            "command",
            name,
            workspace_root=self.workspace,
            ai_system_root=REPO,
            cwd=self.workspace,
        )

    def test_enabled_denies_missing_launch_event(self):
        run = self._new_run("develop")
        pre_tool_hooks.install(config={"enabled": True})
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                cli_main._launch("true", self.workspace, run=run, name="develop", ai_system_root=REPO)
        self.assertEqual(getattr(ctx.exception, "code", None), 2)
        self.assertIn("implement", err.getvalue())

    def test_enabled_allows_when_event_present(self):
        run = self._new_run("develop")
        run_log.record_agent_launched(run, "true", skills=["implement"])
        pre_tool_hooks.install(config={"enabled": True})
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = cli_main._launch("true", self.workspace, run=run, name="develop", ai_system_root=REPO)
        self.assertEqual(code, 0)

    def test_phase_without_skills_allows(self):
        run = self._new_run("no-such-workflow")
        pre_tool_hooks.install(config={"enabled": True})
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = cli_main._launch("true", self.workspace, run=run, name="no-such-workflow", ai_system_root=REPO)
        self.assertEqual(code, 0)

    def test_disabled_matches_current_behavior(self):
        run = self._new_run("develop")
        pre_tool_hooks.install(config={"enabled": False})
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = cli_main._launch("true", self.workspace, run=run, name="develop", ai_system_root=REPO)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
