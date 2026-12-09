#!/usr/bin/env python3
"""P2-2 进程接缝钩子测试：register/emit 与异常隔离。"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.main import _launch  # noqa: E402
from cli.services import command_hooks  # noqa: E402


class TestCommandHooks(unittest.TestCase):
    def setUp(self):
        command_hooks.clear()

    def tearDown(self):
        command_hooks.clear()

    def test_register_and_emit_pre_and_post_launch(self):
        seen = []

        command_hooks.register(
            "pre_launch", lambda context: seen.append(("pre", context["tool"]))
        )
        command_hooks.register(
            "post_launch",
            lambda context: seen.append(
                ("post", context["exit_code"], context["duration_ms"])
            ),
        )

        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)

            with mock.patch("cli.main.subprocess.call", return_value=0):
                code = _launch(
                    "fake-agent",
                    workspace,
                    name="hooks",
                    ai_system_root=workspace / "ai-system",
                )

        self.assertEqual(code, 0)
        self.assertEqual(seen[0], ("pre", "fake-agent"))
        self.assertEqual(seen[1][0], "post")
        self.assertEqual(seen[1][1], 0)
        self.assertIsInstance(seen[1][2], int)

    def test_hook_exceptions_do_not_swallow_child_result(self):
        def boom(context):
            raise RuntimeError("hook boom")

        command_hooks.register("pre_launch", boom)
        command_hooks.register("post_launch", boom)

        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            stderr = io.StringIO()

            with redirect_stderr(stderr):
                with mock.patch("cli.main.subprocess.call", return_value=7):
                    code = _launch(
                        "fake-agent",
                        workspace,
                        name="hook-boom",
                        ai_system_root=workspace / "ai-system",
                    )

            self.assertEqual(code, 7)
            events = [
                line
                for line in next((workspace / "runs").glob("*.jsonl"))
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
            ]
            self.assertIn('"agent_session_closed"', events[-1])
            self.assertIn('"exit_code":7', events[-1])
            self.assertIn("pre_launch hook failed", stderr.getvalue())
            self.assertIn("post_launch hook failed", stderr.getvalue())

    def test_register_keeps_command_hook_semantics(self):
        marker = object()

        command_hooks.register("demo-command", marker)

        self.assertIs(command_hooks.get_hooks("demo-command"), marker)
        self.assertEqual(command_hooks.emit("pre_launch"), 0)

    def test_emit_rejects_unknown_event(self):
        with self.assertRaises(ValueError):
            command_hooks.emit("unknown_event")


if __name__ == "__main__":
    unittest.main()
