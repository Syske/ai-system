#!/usr/bin/env python3
"""P-C 入口切换：裸 `aic` 默认启动本地 Web，`aic --tui` 回退终端菜单。

覆盖：
- `_is_default_web_invocation` 只把「无 workflow + 仅 --no-browser/--port」判为 Web；
- 裸 `aic --no-browser --port 0` 子进程冒烟：打印 `http://127.0.0.1:<port>/`，
  进程保持存活（服务已起），随后终止；
- `--tui` 仍进入旧 Wizard（单测 mock 证明 run() 被调用）；
- 非 TTY 下 `--tui` 仍按 t55 规则 exit 2，不阻塞读 stdin。
"""

import select
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli import main as cli_main  # noqa: E402


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "cli.main", *args],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    )


class DefaultWebInvocationTests(unittest.TestCase):
    def test_bare_aic_is_web(self):
        self.assertTrue(cli_main._is_default_web_invocation(["aic"]))

    def test_web_flags_are_web(self):
        self.assertTrue(
            cli_main._is_default_web_invocation(["aic", "--no-browser"])
        )
        self.assertTrue(
            cli_main._is_default_web_invocation(
                ["aic", "--no-browser", "--port", "0"]
            )
        )
        self.assertTrue(
            cli_main._is_default_web_invocation(["aic", "--port=0"])
        )

    def test_tui_help_and_business_flags_are_not_web(self):
        for argv in (
            ["aic", "--tui"],
            ["aic", "--interactive"],
            ["aic", "--help"],
            ["aic", "--version"],
            ["aic", "develop"],
            ["aic", "--no-input"],
            ["aic", "--project", "demo"],
            ["aic", "--port"],  # 缺值交给 ui argparse 报错，而不是静默起服务
        ):
            self.assertFalse(
                cli_main._is_default_web_invocation(argv), argv
            )


class BareAicSmokeTests(unittest.TestCase):
    def test_bare_aic_starts_web_and_prints_loopback_url(self):
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "cli.main",
                "--no-browser",
                "--port",
                "0",
            ],
            cwd=str(REPO_ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        url = ""
        try:
            deadline = time.time() + 30
            while time.time() < deadline and proc.poll() is None:
                ready, _, _ = select.select([proc.stdout], [], [], 0.2)
                if not ready:
                    continue
                line = proc.stdout.readline().strip()
                if line:
                    url = line
                    break
            self.assertTrue(
                url.startswith("http://127.0.0.1:"),
                f"unexpected first stdout line: {url!r}",
            )
            self.assertIsNone(
                proc.poll(), "server should stay alive after printing URL"
            )
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)


class TuiEntryTests(unittest.TestCase):
    def test_tui_reaches_wizard(self):
        calls = []

        class FakeWizard:
            def __init__(self, *args, **kwargs):
                calls.append("init")

            def run(self):
                calls.append("run")
                raise EOFError

        fake_stdin = mock.Mock()
        fake_stdin.isatty.return_value = True

        with mock.patch.object(cli_main, "Wizard", FakeWizard), mock.patch.object(
            cli_main, "_env_uninitialized", return_value=False
        ), mock.patch.object(
            cli_main.sys, "stdin", fake_stdin
        ), mock.patch.object(
            cli_main.sys, "argv", ["aic", "--tui"]
        ):
            cli_main.main()

        self.assertEqual(calls, ["init", "run"])

    def test_tui_without_tty_exits_two(self):
        proc = run_cli("--tui")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("--interactive", proc.stderr)

    def test_help_mentions_tui(self):
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--tui", proc.stdout)


if __name__ == "__main__":
    unittest.main()
