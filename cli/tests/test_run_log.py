#!/usr/bin/env python3
"""R1: run_log pure logic — no CLI launch integration in this stage.

Run:
    python3 -m unittest cli.tests.test_run_log
"""

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import run_log  # noqa: E402

NOW = datetime(2026, 12, 7, 20, 53, 54)


def _events(run):
    return [
        json.loads(line)
        for line in run.jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class RunLogTestBase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.ai_root = self.workspace / "ai-system"
        self.ai_root.mkdir(parents=True)

    def start(self, **kwargs):
        params = {
            "kind": "workflow",
            "name": "develop",
            "workspace_root": self.workspace,
            "ai_system_root": self.ai_root,
            "now": NOW,
        }
        params.update(kwargs)
        return run_log.start_run(**params)


class TestRunIdentity(RunLogTestBase):

    def test_run_id_is_path_safe(self):
        run_id = run_log.new_run_id("command", "scan a/b:*", NOW)
        self.assertTrue(run_id.startswith("command-scan-a-b-20261207-205354-"))
        self.assertNotIn("/", run_id)
        self.assertNotIn(":", run_id)
        self.assertNotIn("*", run_id)

    def test_unsupported_kind_rejected(self):
        with self.assertRaises(ValueError):
            run_log.new_run_id("chain", "demo", NOW)

    def test_start_creates_jsonl_but_not_markdown(self):
        run = self.start()
        self.assertTrue(run.jsonl_path.exists())
        self.assertFalse(run.diagnostic_path.exists())
        self.assertEqual(run.cwd, self.workspace.resolve())
        events = _events(run)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "run_started")
        self.assertEqual(events[0]["certainty"], "machine")
        self.assertEqual(events[0]["run_id"], run.run_id)
        self.assertEqual(
            set(events[0]), {"type", "ts", "run_id", "certainty", "payload"}
        )

    def test_valid_project_uses_p102_run_location(self):
        run = self.start(project_id="demo-001")
        self.assertEqual(
            run.jsonl_path.parent,
            self.workspace / "workspaces" / "demo-001" / "runs",
        )

    def test_traversal_project_falls_back_to_global_runs(self):
        run = self.start(project_id="../escape")
        self.assertEqual(run.jsonl_path.parent, self.workspace / "runs")
        events = _events(run)
        self.assertEqual(events[0]["payload"]["project_id"], "../escape")

    def test_runtime_state_inside_repository_rejected(self):
        with self.assertRaises(ValueError):
            self.start(workspace_root=self.ai_root / "logs")

    def test_existing_run_id_is_not_overwritten(self):
        with mock.patch.object(
            run_log.secrets, "token_hex", side_effect=["aaaaaaaa", "aaaaaaaa", "bbbbbbbb"]
        ):
            first = self.start()
            second = self.start()
        self.assertNotEqual(first.run_id, second.run_id)
        self.assertEqual(len(_events(first)), 1)
        self.assertEqual(len(_events(second)), 1)

    def test_start_records_task_id_in_jsonl_payload(self):
        run = self.start(task_id="T-103")
        events = _events(run)
        self.assertEqual(events[0]["type"], "run_started")
        self.assertEqual(events[0]["payload"]["task_id"], "T-103")
        self.assertEqual(
            set(events[0]), {"type", "ts", "run_id", "certainty", "payload"}
        )

    def test_start_without_task_id_omits_or_nulls_payload_key(self):
        run = self.start()
        payload = _events(run)[0]["payload"]
        self.assertIn(payload.get("task_id"), (None, ""))
        self.assertNotIn("task_id", payload)

    def test_launch_run_passes_context_task_id(self):
        from types import SimpleNamespace
        from cli import main as cli_main

        builder = SimpleNamespace(root=self.ai_root)
        run = cli_main._start_launch_run(
            builder, "develop", {"Task ID": "T-104"}
        )
        self.assertEqual(_events(run)[0]["payload"]["task_id"], "T-104")

        run_without = cli_main._start_launch_run(builder, "develop", {})
        self.assertNotIn("task_id", _events(run_without)[0]["payload"])


class TestEventsAndPrompt(RunLogTestBase):

    def test_runtime_block_contains_authoritative_identity(self):
        run = self.start()
        block = run_log.render_runtime_block(run)
        self.assertIn("# Runtime Log", block)
        self.assertIn(f"- Run ID: `{run.run_id}`", block)
        self.assertIn(str(run.diagnostic_path), block)
        self.assertIn("Do not invent machine events", block)

    def test_prompt_hash_and_append_only_events(self):
        run = self.start()
        before = run.jsonl_path.read_text(encoding="utf-8")
        run_log.record_prompt_prepared(run, "prompt body", "clipboard+interactive")
        after = run.jsonl_path.read_text(encoding="utf-8")
        self.assertTrue(after.startswith(before))
        events = _events(run)
        self.assertEqual(events[-1]["type"], "prompt_prepared")
        self.assertEqual(
            events[-1]["payload"]["prompt_sha256"],
            run_log.hashlib.sha256(b"prompt body").hexdigest(),
        )

    def test_launch_and_close_events_do_not_claim_completion(self):
        run = self.start()
        run_log.record_prompt_prepared(run, "p", "clipboard+interactive")
        run_log.record_agent_launched(run, "fake-agent", launcher_pid=123)
        run_log.record_session_closed(run, 0, 1234, "exited")
        types = [event["type"] for event in _events(run)]
        self.assertEqual(
            types,
            ["run_started", "prompt_prepared", "agent_launched", "agent_session_closed"],
        )
        self.assertNotIn("completed", types)
        self.assertEqual(_events(run)[-1]["payload"]["exit_code"], 0)
        self.assertEqual(_events(run)[-1]["payload"]["close_reason"], "exited")

    def test_launch_failure_event_is_machine_evidence(self):
        run = self.start()
        run_log.record_agent_launch_failed(
            run, "missing-agent", OSError("not found")
        )
        event = _events(run)[-1]
        self.assertEqual(event["type"], "agent_launch_failed")
        self.assertEqual(event["certainty"], "machine")
        self.assertEqual(event["payload"]["error_type"], "OSError")

    def test_unsupported_event_rejected(self):
        run = self.start()
        with self.assertRaises(ValueError):
            run_log._append_event(
                run.jsonl_path, "completed", run.run_id, {}, create=False
            )


class TestDiagnosticChecking(RunLogTestBase):

    def _write_md(self, run, run_id=None, skip=None):
        skip = set(skip or [])
        lines = [
            "# workflow 运行诊断 — 2026-12-07 20:53:54",
            "",
            f"- Run ID: `{run_id or run.run_id}`",
            "",
        ]
        for section in run_log.REQUIRED_SECTIONS:
            if section in skip:
                continue
            lines.extend([section, "placeholder", ""])
        run.diagnostic_path.parent.mkdir(parents=True, exist_ok=True)
        run.diagnostic_path.write_text("\n".join(lines), encoding="utf-8")

    def test_missing_markdown(self):
        run = self.start()
        check = run_log.check_diagnostic(run)
        self.assertEqual(check.status, "missing")
        self.assertFalse(check.exists)
        self.assertEqual(check.size_bytes, 0)
        self.assertIn("run_id", check.missing_sections)

    def test_incomplete_markdown(self):
        run = self.start()
        self._write_md(run, skip={"## 风险"})
        check = run_log.check_diagnostic(run)
        self.assertEqual(check.status, "incomplete")
        self.assertEqual(check.missing_sections, ("## 风险",))

    def test_run_id_mismatch_is_incomplete(self):
        run = self.start()
        self._write_md(run, run_id="wrong-run")
        check = run_log.check_diagnostic(run)
        self.assertEqual(check.status, "incomplete")
        self.assertEqual(check.missing_sections, ("run_id",))

    def test_complete_markdown(self):
        run = self.start()
        self._write_md(run)
        check = run_log.check_diagnostic(run)
        self.assertEqual(check.status, "complete")
        self.assertEqual(check.missing_sections, ())
        self.assertGreater(check.size_bytes, 0)

    def test_diagnostic_checked_payload(self):
        run = self.start()
        check = run_log.check_diagnostic(run)
        run_log.record_diagnostic_checked(run, check)
        payload = _events(run)[-1]["payload"]
        self.assertEqual(payload["status"], "missing")
        self.assertEqual(payload["exists"], False)


class TestRunLogCheckCommand(RunLogTestBase):
    """P0-3: tools/run-log.py check 把「声明了 skill 但没有事件」变成退出码 1。"""

    def _check(self, run, *extra):
        import subprocess

        return subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "tools" / "run-log.py"),
                "check",
                str(run.jsonl_path),
                *extra,
            ],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )

    def _trailer(self, *extra):
        import subprocess

        return subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "tools" / "run-log.py"),
                "trailer",
                *extra,
            ],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
        )

    def test_trailer_prints_latest_run_id(self):
        run = self.start()
        result = self._trailer("--workspace", str(self.workspace))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip(), f"Aic-Run-Id: {run.run_id}"
        )

    def test_trailer_fails_without_run(self):
        result = self._trailer("--workspace", str(self.workspace))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no run log", result.stderr)

    def test_launch_writes_run_jsonl_lifecycle_events(self):
        """正常退出也要落盘 runs/<run_id>.jsonl 的完整生命周期事件。"""
        from cli.main import _launch

        run = self.start()
        _launch(
            "true",
            self.workspace,
            run=run,
            name="develop",
            ai_system_root=self.ai_root,
        )
        self.assertTrue(run.jsonl_path.exists())
        events = _events(run)
        types = [event["type"] for event in events]
        self.assertEqual(types[0], "run_started")
        self.assertIn("agent_launched", types)
        self.assertIn("agent_session_closed", types)
        launched = next(e for e in events if e["type"] == "agent_launched")
        self.assertIn("skills", launched["payload"])
        self.assertEqual(launched["payload"]["skills"], [])
        closed = events[-1]["payload"]
        self.assertEqual(closed["exit_code"], 0)
        self.assertEqual(closed["close_reason"], "exited")
        self.assertGreaterEqual(closed["duration_ms"], 0)

    def test_missing_skill_event_exits_1(self):
        run = self.start()
        run_log.record_agent_launched(run, "fake-agent")
        result = self._check(run, "--skill", "release-env-matrix")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("release-env-matrix", result.stdout)

    def test_complete_skill_events_exit_0(self):
        run = self.start()
        run_log.record_agent_launched(
            run, "fake-agent", skills=["release-env-matrix"]
        )
        result = self._check(run, "--skill", "release-env-matrix")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_read_events_accepts_run_directory(self):
        run = self.start()
        events = run_log.read_events(run.jsonl_path.parent)
        self.assertEqual(events[0]["type"], "run_started")

    def test_launch_interrupt_still_writes_session_closed(self):
        """异常路径（Ctrl-C）也必须落 agent_session_closed。"""
        from cli.main import _launch

        with mock.patch(
            "cli.main.subprocess.call", side_effect=KeyboardInterrupt
        ):
            with self.assertRaises(KeyboardInterrupt):
                _launch(
                    "fake-agent",
                    self.workspace,
                    name="demo",
                    ai_system_root=self.ai_root,
                )

        path = next((self.workspace / "runs").glob("*.jsonl"))
        events = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(events[-1]["type"], "agent_session_closed")
        self.assertEqual(events[-1]["payload"]["close_reason"], "interrupted")
        self.assertIsNone(events[-1]["payload"]["exit_code"])

    def test_launch_oserror_records_launch_failed_close_reason(self):
        """O4：子进程启动失败（OSError）必须记 launch-failed，不能混用 exited。"""
        from cli.main import _launch

        with mock.patch(
            "cli.main.subprocess.call", side_effect=OSError("cannot execute")
        ):
            with self.assertRaises(OSError):
                _launch(
                    "missing-agent",
                    self.workspace,
                    name="demo",
                    ai_system_root=self.ai_root,
                )

        path = next((self.workspace / "runs").glob("*.jsonl"))
        events = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertTrue(
            any(e["type"] == "agent_launch_failed" for e in events)
        )
        self.assertEqual(events[-1]["type"], "agent_session_closed")
        self.assertEqual(
            events[-1]["payload"]["close_reason"], "launch-failed"
        )
        self.assertIsNone(events[-1]["payload"]["exit_code"])


if __name__ == "__main__":
    unittest.main()
