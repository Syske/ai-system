#!/usr/bin/env python3
"""P103-T2 ai-notify 自动化冒烟（Spec = P103 §6.1；用户验收清单 8 项中无需桌面的项）。

覆盖：
- 退出码契约：非法事件 → 2；参数数量 → 2；Linux 缺 notify-send → 1；
  notify-send 失败传播 → 1；notify-send 成功（stub）→ 0。
- 参数校验优先级：非法事件在**后端缺失**（隔离 PATH，无 pwsh.exe/notify-send）
  时仍先返回 2（约束 1）。
- 平台入口：bin/ai-notify 参数转发（stub notify-send 收到完整参数）；Linux
  映射完整性（notify.sh 四事件 → 四标题，agent.idle ≠ task.completed）；
  Windows 家族映射完整性（notify.ps1 LABELS 源级契约测试）+ 隔离 PSModulePath
  模拟 BurntToast 缺失 → exit 1（**不卸载**机器已装模块）。
- 业务隔离（约束 2，两个层级分别覆盖）：调用方隔离模式测试（业务退出码
  不被通知退出码覆盖）；Gate 零交互契约测试（gate-runner / contract-eval /
  machine_calls 源码零通知引用）。

真实 Toast / 点击行为 = 提案 §6.2 人工验收，不在本文件。
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_NOTIFY = REPO_ROOT / "tools" / "ai-notify"
ENTRY = TOOLS_NOTIFY / "bin" / "ai-notify"
WIN_PS1 = TOOLS_NOTIFY / "windows" / "notify.ps1"
LINUX_SH = TOOLS_NOTIFY / "linux" / "notify.sh"
BASH = "/usr/bin/bash"

EVENTS = ("task.completed", "decision.required", "task.failed", "agent.idle")


def _find_pwsh():
    """当前环境是否存在 pwsh.exe（决定 Windows 相关用例是否执行）。"""
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = Path(d) / "pwsh.exe"
        if p.exists():
            return str(p)
    return None


PWSH = _find_pwsh()


class TestExitCodeContract(unittest.TestCase):
    """退出码契约（验收清单 1）+ 参数校验优先级（2）。"""

    def test_invalid_event_exits_2(self):
        r = subprocess.run([BASH, str(ENTRY), "bogus.event"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown event", r.stderr)

    def test_arg_count_exits_2(self):
        for argv in ([], ["a", "b", "c", "d"]):
            r = subprocess.run([BASH, str(ENTRY), *argv],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, argv)
            self.assertIn("expected 1..3", r.stderr)

    def test_invalid_event_exits_2_even_without_backend(self):
        """参数校验优先级（约束 1）：隔离 PATH（无 pwsh.exe / notify-send）→
        后端完全缺失，非法事件仍必须返回 2 而非 1。"""
        env = dict(os.environ)
        env["PATH"] = str(self._empty_dir())
        r = subprocess.run([BASH, str(ENTRY), "bogus.event"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2, r.stderr)

    @staticmethod
    def _empty_dir():
        import tempfile
        d = tempfile.mkdtemp(prefix="ai-notify-empty-path-")
        return d

    def test_legal_event_without_any_backend_exits_1(self):
        env = dict(os.environ)
        env["PATH"] = self._empty_dir()
        r = subprocess.run([BASH, str(ENTRY), "task.completed"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no notification backend", r.stderr)


class TestLinuxBackend(unittest.TestCase):
    """Linux 后端：stub notify-send 隔离测试（不依赖桌面，验收清单 1/7）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.stub_dir = Path(self.tmp.name) / "stub"
        self.stub_dir.mkdir()
        # 从 PATH 中剔除 WindowsApps（隐藏 pwsh.exe），保留 /usr/bin 等并前置 stub
        self.paths = [str(self.stub_dir)] + [
            p for p in os.environ.get("PATH", "").split(os.pathsep)
            if p and "WindowsApps" not in p
        ]
        self.env = dict(os.environ, PATH=os.pathsep.join(self.paths))

    def tearDown(self):
        self.tmp.cleanup()

    def _write_stub(self, exit_code):
        stub = self.stub_dir / "notify-send"
        stub.write_text(f"#!/bin/sh\nexit {exit_code}\n", encoding="utf-8")
        stub.chmod(0o755)

    def test_notify_send_success_propagates_0(self):
        self._write_stub(0)
        r = subprocess.run([BASH, str(ENTRY), "task.completed",
                            "Demo", "冒烟摘要"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_notify_send_failure_propagates_1(self):
        self._write_stub(3)
        r = subprocess.run([BASH, str(ENTRY), "task.completed"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("notify-send failed", r.stderr)

    def test_entry_forwards_project_and_summary(self):
        """参数转发：stub 收到完整位置参数（验收清单 7 参数转发项）。"""
        seen = self.stub_dir / "seen.txt"
        stub = self.stub_dir / "notify-send"
        stub.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$@\" > " + str(seen) + "\nexit 0\n",
            encoding="utf-8")
        stub.chmod(0o755)
        r = subprocess.run([BASH, str(ENTRY), "decision.required",
                            "CoolCollege", "等待接口方案确认"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        forwarded = seen.read_text(encoding="utf-8").splitlines()
        self.assertEqual(forwarded[0], "--urgency=normal")
        self.assertEqual(forwarded[1], "--")
        self.assertEqual(forwarded[2], "等待人工决策")   # Linux 映射（notify.sh 权威）
        self.assertEqual(forwarded[3], "CoolCollege - 等待接口方案确认")

    def test_mapping_integrity_linux(self):
        """事件语义隔离（验收清单 6）：notify.sh 四事件 → 四标题，
        agent.idle ≠ task.completed。"""
        import re
        text = LINUX_SH.read_text(encoding="utf-8")
        for ev, title in (("task.completed", "AI 任务完成"),
                          ("decision.required", "等待人工决策"),
                          ("task.failed", "AI 任务失败"),
                          ("agent.idle", "AI 会话空闲")):
            self.assertRegex(text, rf'{re.escape(ev)}\)\s+TITLE="{title}"')
        # agent.idle 与 task.completed 的标题互斥（事件语义隔离）
        self.assertNotRegex(text, r'agent\.idle\)\s+TITLE="AI 任务完成"')


@unittest.skipUnless(PWSH, "pwsh.exe not available on this machine")
class TestWindowsBackend(unittest.TestCase):
    """Windows 家族：隔离 PSModulePath 模拟 BurntToast 缺失（验收清单 3，
    不卸载机器已装模块）+ 映射完整性（源级契约测试，验收清单 6）。"""

    def test_missing_burnttoast_isolated_psmodulepath_exits_1(self):
        win_ps1 = subprocess.run(["wslpath", "-w", str(WIN_PS1)],
                                 capture_output=True).stdout.decode(
                                     "utf-8", "replace").strip()
        cmd = (
            "$env:PSModulePath = 'Z:\\nonexistent-ai-notify-probe'; "
            f"& '{win_ps1}' 'task.completed' 'Demo' 'probe'; "
            "exit $LASTEXITCODE"
        )
        r = subprocess.run([PWSH, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                           capture_output=True)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(b"Notification failed", r.stderr)

    def test_invalid_event_exits_2(self):
        win_ps1 = subprocess.run(["wslpath", "-w", str(WIN_PS1)],
                                 capture_output=True).stdout.decode(
                                     "utf-8", "replace").strip()
        r = subprocess.run([PWSH, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", win_ps1,
                            "bogus.event"], capture_output=True)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn(b"unknown event", r.stderr)

    def test_mapping_integrity_windows(self):
        """事件语义隔离（验收清单 6）：notify.ps1 LABELS 四事件 → 四标题，
        agent.idle 的标题不得与 task.completed 相同。"""
        import re
        text = WIN_PS1.read_text(encoding="utf-8")
        for ev, title in (("task.completed", "AI 任务完成"),
                          ("decision.required", "等待人工决策"),
                          ("task.failed", "AI 任务失败"),
                          ("agent.idle", "AI 会话空闲")):
            self.assertRegex(text, rf'"{re.escape(ev)}"\s*=\s*"{title}"')
        self.assertNotRegex(text, r'"agent\.idle"\s*=\s*"AI 任务完成"')


class TestBusinessIsolation(unittest.TestCase):
    """约束 2：通知失败与业务结果隔离（两个层级分别覆盖）。"""

    def test_caller_preserves_business_exit_code(self):
        """调用方隔离模式：业务退出码 3 在通知失败（非法事件 → 2）后仍被保留 ——
        通知工具退出码与调用方业务退出码分层（验收清单 4）。"""
        snippet = (
            "biz() { return 3; }\n"
            "biz\n"
            "BIZ_RC=$?\n"
            f"{ENTRY} bogus.event >/dev/null 2>&1\n"
            "NOTIFY_RC=$?\n"
            f"[ \"$NOTIFY_RC\" -eq 2 ] || exit 91\n"
            "exit $BIZ_RC\n"
        )
        r = subprocess.run([BASH, "-c", snippet],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)   # 业务码保留，未被通知码(2)覆盖

    def test_gate_chain_has_zero_notification_references(self):
        """Gate 三态隔离（验收清单 5）：Gate 判定链与通知零交互 ——
        gate-runner / contract-eval / P102-P1 调用层源码零通知引用；
        三态判定不因通知存在与否改变。"""
        for rel in ("tools/gate-runner.py", "tools/contract-eval.py",
                    "cli/services/machine_calls.py"):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            for needle in ("ai-notify", "notify-send", "BurntToast"):
                self.assertNotIn(needle, text, f"{rel} must not reference {needle}")

    def test_agent_idle_never_maps_to_completed(self):
        """事件语义隔离（验收清单 6，契约级）：两个权威映射中 agent.idle 与
        task.completed 的标题/语义完全隔离。"""
        import re
        ps1 = WIN_PS1.read_text(encoding="utf-8")
        sh = LINUX_SH.read_text(encoding="utf-8")
        self.assertRegex(ps1, r'"agent\.idle"\s*=\s*"AI 会话空闲"')
        self.assertRegex(ps1, r'"task\.completed"\s*=\s*"AI 任务完成"')
        self.assertRegex(sh, r'agent\.idle\)\s+TITLE="AI 会话空闲"')
        self.assertRegex(sh, r'task\.completed\)\s+TITLE="AI 任务完成"')


class TestDeploymentArtifacts(unittest.TestCase):
    """验收清单 7/8：平台入口与部署/EOL 工件。"""

    def test_cmd_shim_self_locating(self):
        text = (TOOLS_NOTIFY / "windows" / "ai-notify.cmd").read_text(
            encoding="utf-8")
        self.assertIn("%~dp0notify.ps1", text)      # 自定位，不依赖 cwd
        self.assertNotIn("wslpath", text)           # 纯 Windows 不依赖 WSL
        self.assertNotIn("bash", text)

    def test_wsl_entry_resolves_symlink_and_forwards(self):
        text = ENTRY.read_text(encoding="utf-8")
        self.assertIn("readlink -f", text)          # symlink 解析（部署传播）
        self.assertIn("wslpath -w", text)           # 仓库脚本 → Windows 路径
        self.assertNotIn("AI 任务完成", text)        # 入口不维护 Windows 标题映射

    def test_gitattributes_covers_new_scripts(self):
        ga = (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("*.ps1  text eol=crlf", ga)   # 既有 P23 策略
        self.assertIn("*.cmd  text eol=crlf", ga)   # T2 补充（与 .bat 同规）
        self.assertIn("*.sh   text eol=lf", ga)     # 既有策略


if __name__ == "__main__":
    unittest.main()
