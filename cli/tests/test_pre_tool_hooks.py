#!/usr/bin/env python3
"""P2-6 / F07 —— PreToolUse 事前拒绝（guard）的正/负例。

覆盖：
- 默认关闭时守卫完全 no-op（不拒绝、不改 exit code）；
- 开启后：phase 声明了 skill 但 run log 缺少 agent_launched 事件 → 拒绝（exit 非 0）；
- 开启后：事件齐全 / 未声明 skills → 放行（不误伤）；
- 通过 t32 的 command_hooks `pre_launch` 接缝接入：emit 时守卫真的能 deny；
- tools/pre-tool-guard.py 命令行入口的退出码映射。
"""

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from cli.services import command_hooks, run_log  # noqa: E402
from cli.services import pre_tool_hooks  # noqa: E402

GUARD_TOOL = REPO / "tools" / "pre-tool-guard.py"
_spec = importlib.util.spec_from_file_location("pre_tool_guard", GUARD_TOOL)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

_FRONTMATTER = """---
workflow:
  phases:
    - id: "1"
      name: "Plan"
      skills: [implement, review]
    - id: "2"
      name: "Build"
      skills: [implement]
---
# Demo workflow
"""


def _write_events(path, events):
    path.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n", encoding="utf-8")


def _run_started(name="demo"):
    return {"type": "run_started", "run_id": "demo-1", "payload": {"name": name}}


def _launched(skills):
    return {"type": "agent_launched", "payload": {"skills": list(skills)}}


class _TmpWorkflow:
    """临时 ai-system 根，仅含 workflows/demo.md。"""

    def __init__(self):
        self._dir = tempfile.TemporaryDirectory()
        self.root = Path(self._dir.name)
        (self.root / "workflows").mkdir(parents=True, exist_ok=True)
        (self.root / "workflows" / "demo.md").write_text(_FRONTMATTER, encoding="utf-8")

    def cleanup(self):
        self._dir.cleanup()


class LoadConfigTests(unittest.TestCase):
    def test_missing_file_is_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = pre_tool_hooks.load_config(root=tmp)
        self.assertFalse(cfg["enabled"])

    def test_enabled_true_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pre-tool-hooks.yaml"
            path.write_text("version: 1\nenabled: true\n", encoding="utf-8")
            cfg = pre_tool_hooks.load_config(path=path)
        self.assertTrue(cfg["enabled"])
        self.assertTrue(cfg["guard"][pre_tool_hooks.GUARD_SKILL_ARTIFACT])

    def test_malformed_config_falls_back_to_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pre-tool-hooks.yaml"
            path.write_text("enabled: [unclosed\n", encoding="utf-8")
            cfg = pre_tool_hooks.load_config(path=path)
        self.assertFalse(cfg["enabled"])


class EvaluateTests(unittest.TestCase):
    def test_missing_skill(self):
        self.assertEqual(pre_tool_hooks.evaluate(["implement"], []), (False, ["implement"]))

    def test_all_recorded(self):
        self.assertEqual(pre_tool_hooks.evaluate(["implement"], ["implement"]), (True, []))

    def test_no_declared_allows(self):
        self.assertEqual(pre_tool_hooks.evaluate([], []), (True, []))


class DeclaredSkillsTests(unittest.TestCase):
    def setUp(self):
        self.wf = _TmpWorkflow()

    def tearDown(self):
        self.wf.cleanup()

    def test_explicit_wins(self):
        got = pre_tool_hooks.declared_skills([], explicit=["x", "y"], ai_root=self.wf.root)
        self.assertEqual(got, ["x", "y"])

    def test_from_workflow_phase_id(self):
        got = pre_tool_hooks.declared_skills(
            [_run_started("demo")], phase="1", ai_root=self.wf.root
        )
        self.assertEqual(got, ["implement", "review"])

    def test_from_workflow_phase_name(self):
        got = pre_tool_hooks.declared_skills(
            [_run_started("demo")], phase="Build", ai_root=self.wf.root
        )
        self.assertEqual(got, ["implement"])

    def test_unknown_phase_raises(self):
        with self.assertRaises(ValueError):
            pre_tool_hooks.declared_skills(
                [_run_started("demo")], phase="Nope", ai_root=self.wf.root
            )

    def test_no_name_no_declared(self):
        self.assertEqual(pre_tool_hooks.declared_skills([], ai_root=self.wf.root), [])


class HookBehaviorTests(unittest.TestCase):
    def test_disabled_hook_is_noop(self):
        hook = pre_tool_hooks.make_hook(config={"enabled": False})
        # 缺事件也不拒绝
        self.assertIsNone(
            hook({"declared_skills": ["implement"], "recorded_skills": []})
        )

    def test_enabled_denies_missing_event(self):
        hook = pre_tool_hooks.make_hook(config={"enabled": True})
        with self.assertRaises(pre_tool_hooks.PreToolDeny) as ctx:
            hook({"declared_skills": ["implement"], "recorded_skills": []})
        self.assertIn("implement", ctx.exception.message)

    def test_enabled_allows_recorded(self):
        hook = pre_tool_hooks.make_hook(config={"enabled": True})
        self.assertIsNone(
            hook({"declared_skills": ["implement"], "recorded_skills": ["implement"]})
        )

    def test_enabled_allows_no_declared(self):
        hook = pre_tool_hooks.make_hook(config={"enabled": True})
        self.assertIsNone(hook({"declared_skills": [], "recorded_skills": []}))

    def test_pre_tool_deny_is_system_exit(self):
        self.assertTrue(issubclass(pre_tool_hooks.PreToolDeny, SystemExit))


class CommandHooksIntegrationTests(unittest.TestCase):
    """通过 t32 的 command_hooks `pre_launch` 接缝接入后，emit 能真的 deny。"""

    def setUp(self):
        command_hooks.clear()

    def tearDown(self):
        command_hooks.clear()

    def test_emit_denies_missing_event(self):
        pre_tool_hooks.install(config={"enabled": True})
        with self.assertRaises(SystemExit):
            command_hooks.emit(
                "pre_launch", declared_skills=["implement"], recorded_skills=[]
            )

    def test_emit_allows_recorded(self):
        pre_tool_hooks.install(config={"enabled": True})
        fired = command_hooks.emit(
            "pre_launch", declared_skills=["implement"], recorded_skills=["implement"]
        )
        self.assertEqual(fired, 1)

    def test_emit_disabled_does_not_deny(self):
        pre_tool_hooks.install(config={"enabled": False})
        fired = command_hooks.emit(
            "pre_launch", declared_skills=["implement"], recorded_skills=[]
        )
        self.assertEqual(fired, 1)


class GuardCliTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._dir.name)
        self.run_dir = self.tmp / "run"
        self.run_dir.mkdir()
        self.disabled_cfg = self.tmp / "disabled.yaml"
        self.disabled_cfg.write_text("version: 1\nenabled: false\n", encoding="utf-8")
        self.enabled_cfg = self.tmp / "enabled.yaml"
        self.enabled_cfg.write_text("version: 1\nenabled: true\n", encoding="utf-8")

    def tearDown(self):
        self._dir.cleanup()

    def _call(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = guard.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_disabled_exits_zero(self):
        _write_events(self.run_dir / "run.jsonl", [_run_started("demo")])
        code, out, _ = self._call([
            "--run", str(self.run_dir), "--skill", "implement", "--config", str(self.disabled_cfg),
        ])
        self.assertEqual(code, 0)

    def test_enabled_missing_exits_two(self):
        _write_events(self.run_dir / "run.jsonl", [_run_started("demo")])
        code, _, err = self._call([
            "--run", str(self.run_dir), "--skill", "implement", "--config", str(self.enabled_cfg),
        ])
        self.assertEqual(code, 2)
        self.assertIn("implement", err)

    def test_enabled_recorded_exits_zero(self):
        _write_events(self.run_dir / "run.jsonl", [_run_started("demo"), _launched(["implement"])])
        code, out, _ = self._call([
            "--run", str(self.run_dir), "--skill", "implement", "--config", str(self.enabled_cfg),
        ])
        self.assertEqual(code, 0)
        self.assertIn("OK", out)


class RealRunLogReadingTests(unittest.TestCase):
    """守卫也能直接从真实 run 的 jsonl 读到 recorded skill。"""

    def test_events_via_run_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.jsonl"
            _write_events(path, [_run_started("demo"), _launched(["implement"])])
            events = run_log.read_events(path)
        self.assertEqual(run_log.recorded_skills(events), ["implement"])


if __name__ == "__main__":
    unittest.main()
