"""t70：tools/aic-hooks.py 的 P2-6 原生 PreToolUse 配置契约测试。

所有安装用例都使用 --target 临时路径或临时 HOME，绝不触碰真实 ~/.claude。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "aic-hooks.py"


def _run(args, *, stdin_text=None, env=None, cwd=None):
    merged_env = dict(os.environ)
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        env=merged_env,
        cwd=str(cwd) if cwd else str(REPO_ROOT),
        check=False,
    )


def _guard(payload, *, workspace=None):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    args = ["guard", "--agent", "claude"]
    if workspace:
        args += ["--workspace", str(workspace)]
    return _run(args, stdin_text=text)


class AicHooksInstallTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_dry_run_prints_json_without_writing(self):
        target = self.root / "settings.json"
        result = _run(["install", "--agent", "claude", "--target", str(target), "--dry-run"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(target.exists())
        data = json.loads(result.stdout)
        command = data["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertIn("tools/aic-hooks.py guard --agent claude", command.replace("\\", "/"))

    def test_install_writes_backup_and_guard_command(self):
        target = self.root / "settings.json"
        target.write_text('{"keep": true}', encoding="utf-8")
        result = _run(["install", "--agent", "claude", "--target", str(target)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(Path(str(target) + ".bak").exists())
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertTrue(data["keep"])
        command = data["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertIn("tools/aic-hooks.py guard --agent claude", command.replace("\\", "/"))

    def test_install_is_idempotent(self):
        target = self.root / "settings.json"
        _run(["install", "--agent", "claude", "--target", str(target)])
        _run(["install", "--agent", "claude", "--target", str(target)])
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(len(data["hooks"]["PreToolUse"]), 1)
        self.assertEqual(len(data["hooks"]["PreToolUse"][0]["hooks"]), 1)

    def test_install_preserves_other_hooks_and_keys(self):
        target = self.root / "settings.json"
        target.write_text(json.dumps({
            "theme": "dark",
            "hooks": {
                "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "other"}]}],
                "PostToolUse": [{"matcher": "*", "hooks": []}],
            },
        }), encoding="utf-8")
        _run(["install", "--agent", "claude", "--target", str(target)])
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["theme"], "dark")
        self.assertEqual(data["hooks"]["PostToolUse"], [{"matcher": "*", "hooks": []}])
        self.assertEqual(len(data["hooks"]["PreToolUse"]), 2)

    def test_install_custom_matcher(self):
        target = self.root / "settings.json"
        _run(["install", "--agent", "claude", "--target", str(target), "--matcher", "Bash"])
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["hooks"]["PreToolUse"][0]["matcher"], "Bash")

    def test_scope_user_resolves_under_home(self):
        home = self.root / "home"
        home.mkdir()
        result = _run(["install", "--agent", "claude", "--scope", "user"], env={"HOME": str(home)})
        self.assertEqual(result.returncode, 0, result.stderr)
        target = home / ".claude" / "settings.json"
        self.assertTrue(target.exists())
        self.assertIn("guard --agent claude", target.read_text(encoding="utf-8"))

    def test_scope_project_default_target(self):
        project = self.root / "project"
        project.mkdir()
        result = _run(["install", "--agent", "claude"], cwd=project)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((project / ".claude" / "settings.json").exists())

    def test_uninstall_removes_only_our_entry(self):
        target = self.root / "settings.json"
        target.write_text(json.dumps({
            "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "other"}]}]}
        }), encoding="utf-8")
        _run(["install", "--agent", "claude", "--target", str(target)])
        result = _run(["uninstall", "--agent", "claude", "--target", str(target)])
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["hooks"]["PreToolUse"], [{"matcher": "Bash", "hooks": [{"type": "command", "command": "other"}]}])

    def test_status_reports_installed(self):
        target = self.root / "settings.json"
        _run(["install", "--agent", "claude", "--target", str(target)])
        result = _run(["status", "--agent", "claude", "--target", str(target), "--json"])
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["claude"]["installed"])
        self.assertEqual(data["claude"]["count"], 1)


class AicHooksGuardTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_deny_read_ssh(self):
        result = _guard({"tool_name": "Read", "tool_input": {"file_path": "~/.ssh/id_rsa"}})
        self.assertEqual(result.returncode, 2)
        self.assertIn("deny-read-secret-stores", result.stdout)
        self.assertIn("deny-read-secret-stores", result.stderr)

    def test_deny_write_outside_workspace(self):
        result = _guard(
            {"tool_name": "Write", "tool_input": {"file_path": str(self.root / "outside.txt")}},
            workspace=self.root / "project",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("deny-write-outside-workspace", result.stdout)

    def test_allow_write_inside_workspace(self):
        result = _guard(
            {"tool_name": "Write", "tool_input": {"file_path": "inside.txt"}},
            workspace=self.root,
        )
        self.assertEqual(result.returncode, 0)

    def test_deny_dangerous_command(self):
        result = _guard({"tool_name": "Bash", "tool_input": {"command": "rm -rf /"}})
        self.assertEqual(result.returncode, 2)
        self.assertIn("deny-dangerous-shell", result.stdout)

    def test_passthrough_benign_command(self):
        result = _guard({"tool_name": "Bash", "tool_input": {"command": "echo hello"}})
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_bad_stdin_fails_open(self):
        result = _guard("{not valid json")
        self.assertEqual(result.returncode, 0)
        self.assertIn("WARN:", result.stderr)

    def test_empty_stdin_fails_open(self):
        result = _guard("")
        self.assertEqual(result.returncode, 0)
        self.assertIn("WARN:", result.stderr)


class AicHooksCodexTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_codex_dry_run_writes_no_file(self):
        target = self.root / "hooks.codex.yaml"
        result = _run(["install", "--agent", "codex", "--target", str(target), "--dry-run"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(target.exists())
        self.assertIn("deny:", result.stdout)
        self.assertNotIn("allow", result.stdout.lower())

    def test_codex_install_only_deny_rules(self):
        target = self.root / "hooks.codex.yaml"
        result = _run(["install", "--agent", "codex", "--target", str(target)])
        self.assertEqual(result.returncode, 0, result.stderr)
        text = target.read_text(encoding="utf-8")
        self.assertIn("deny:", text)
        self.assertNotIn("allow", text.lower())
        self.assertIn("deny-dangerous-shell", text)


class AicHooksCliDispatchTest(unittest.TestCase):

    def test_aic_hooks_dispatch_equivalent(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "settings.json"
            code = (
                "import sys;"
                f"sys.argv=['aic','hooks','install','--agent','claude','--target',{str(target)!r}];"
                "from cli.main import main; main()"
            )
            result = subprocess.run(
                [sys.executable, "-c", code],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()
