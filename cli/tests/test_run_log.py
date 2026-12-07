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


if __name__ == "__main__":
    unittest.main()
