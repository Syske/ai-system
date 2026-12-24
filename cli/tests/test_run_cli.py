#!/usr/bin/env python3
"""P102 P2：`aic run record|confirm` 测试（certainty 写入路径强制）。

Run:
    python3 -m unittest cli.tests.test_run_cli
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import run_cli, run_log  # noqa: E402


class _FakeTTY(io.StringIO):
    def isatty(self):
        return True


class _FakeNotTTY(io.StringIO):
    def isatty(self):
        return False


class RunCliTestBase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.ai_root = self.workspace / "ai-system"
        self.ai_root.mkdir(parents=True)
        self.run = run_log.start_run(
            "workflow", "review", self.workspace, self.ai_root
        )
        self.path = Path(self.run.jsonl_path)

    def run_cli(self, argv, stdin=None, env=None):
        out, err = io.StringIO(), io.StringIO()
        environment = {
            key: value
            for key, value in os.environ.items()
            if key not in ("AIC_RUN_JSONL", "AIC_RUN_ID")
        }
        environment.update(env or {})
        with redirect_stdout(out), redirect_stderr(err):
            with mock.patch.dict(os.environ, environment, clear=True):
                with mock.patch.object(
                    sys, "stdin", stdin if stdin is not None else _FakeNotTTY("")
                ):
                    code = run_cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def lines(self):
        return self.path.read_text(encoding="utf-8").splitlines()

    def events(self):
        return run_log.read_events(self.path)


class TestRunRecord(RunCliTestBase):

    def test_record_writes_phase_event_with_agent_certainty(self):
        count = len(self.lines())
        code, out, err = self.run_cli(
            ["record", "--run", str(self.path),
             "--phase", "implement", "--message", "done"]
        )
        self.assertEqual(code, 0, err)
        self.assertIn("certainty=agent", out)
        events = self.events()
        self.assertEqual(len(events), count + 1)
        last = events[-1]
        self.assertEqual(last["type"], "phase_event")
        self.assertEqual(last["certainty"], "agent")
        self.assertEqual(last["run_id"], self.run.run_id)
        self.assertEqual(last["payload"], {"phase": "implement", "message": "done"})

    def test_record_uses_env_run_and_run_id(self):
        code, out, err = self.run_cli(
            ["record", "--message", "env path"],
            env={"AIC_RUN_JSONL": str(self.path), "AIC_RUN_ID": self.run.run_id},
        )
        self.assertEqual(code, 0, err)
        last = self.events()[-1]
        self.assertEqual(last["type"], "phase_event")
        self.assertEqual(last["certainty"], "agent")
        self.assertEqual(last["run_id"], self.run.run_id)

    def test_record_rejects_machine_event_types(self):
        before = self.lines()
        for event_type in ("run_started", "tool_observed", "plan_approved"):
            code, _out, err = self.run_cli(
                ["record", "--run", str(self.path),
                 "--event-type", event_type, "--message", "x"]
            )
            self.assertEqual(code, 2, event_type)
            self.assertIn("not writable by `aic run record`", err)
        self.assertEqual(self.lines(), before)

    def test_record_rejects_certainty_in_payload(self):
        before = self.lines()
        code, _out, err = self.run_cli(
            ["record", "--run", str(self.path),
             "--payload", '{"certainty": "machine"}']
        )
        self.assertEqual(code, 2)
        self.assertIn("payload must not set certainty", err)
        self.assertEqual(self.lines(), before)

    def test_record_has_no_certainty_option(self):
        err = io.StringIO()
        with redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                run_cli.main(
                    ["record", "--run", str(self.path),
                     "--message", "x", "--certainty", "machine"]
                )
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("--certainty", err.getvalue())

    def test_record_rejects_verdict_like_payload_keys(self):
        before = self.lines()
        for payload in (
            '{"verdict": "pass"}',
            '{"nested": {"conclusion": "ok"}}',
            '{"evidence": [{"approved": true}]}',
        ):
            code, _out, err = self.run_cli(
                ["record", "--run", str(self.path), "--payload", payload]
            )
            self.assertEqual(code, 2, payload)
            self.assertIn("verdict-like", err)
        self.assertEqual(self.lines(), before)

    def test_record_requires_run_context(self):
        before = self.lines()
        code, _out, err = self.run_cli(["record", "--message", "x"])
        self.assertEqual(code, 2)
        self.assertIn("no run log path", err)
        self.assertEqual(self.lines(), before)

    def test_record_rejects_missing_target_file(self):
        missing = Path(self.tmp.name) / "nope.jsonl"
        code, _out, err = self.run_cli(
            ["record", "--run", str(missing), "--message", "x"]
        )
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)
        self.assertFalse(missing.exists())

    def test_record_rejects_file_without_run_started(self):
        stray = Path(self.tmp.name) / "stray.jsonl"
        stray.write_text(
            json.dumps({"type": "tool_observed", "run_id": "r", "payload": {}}) + "\n",
            encoding="utf-8",
        )
        before = stray.read_bytes()
        code, _out, err = self.run_cli(
            ["record", "--run", str(stray), "--message", "x"]
        )
        self.assertEqual(code, 2)
        self.assertIn("no run_started", err)
        self.assertEqual(stray.read_bytes(), before)

    def test_record_rejects_run_id_mismatch(self):
        before = self.lines()
        code, _out, err = self.run_cli(
            ["record", "--run", str(self.path), "--message", "x"],
            env={"AIC_RUN_ID": "some-other-run"},
        )
        self.assertEqual(code, 2)
        self.assertIn("does not match run_started", err)
        self.assertEqual(self.lines(), before)

    def test_record_requires_payload(self):
        before = self.lines()
        code, _out, err = self.run_cli(["record", "--run", str(self.path)])
        self.assertEqual(code, 2)
        self.assertIn("phase_event requires", err)
        self.assertEqual(self.lines(), before)


class TestRunConfirm(RunCliTestBase):

    def test_confirm_refuses_non_tty(self):
        before = self.lines()
        code, _out, err = self.run_cli(
            ["confirm", "--run", str(self.path), "--message", "plan ok"],
            stdin=_FakeNotTTY("yes\n"),
        )
        self.assertEqual(code, 2)
        self.assertIn("interactive terminal required", err)
        self.assertEqual(self.lines(), before)

    def test_confirm_refuses_without_yes(self):
        before = self.lines()
        for answer in ("no\n", "\n", "y\n", "yes please\n"):
            code, _out, err = self.run_cli(
                ["confirm", "--run", str(self.path), "--message", "plan ok"],
                stdin=_FakeTTY(answer),
            )
            self.assertEqual(code, 2, repr(answer))
            self.assertIn("confirmation not given", err)
        self.assertEqual(self.lines(), before)

    def test_confirm_refuses_on_eof(self):
        before = self.lines()
        code, _out, err = self.run_cli(
            ["confirm", "--run", str(self.path), "--message", "plan ok"],
            stdin=_FakeTTY(""),
        )
        self.assertEqual(code, 2)
        self.assertIn("confirmation not given", err)
        self.assertEqual(self.lines(), before)

    def test_confirm_requires_payload(self):
        before = self.lines()
        code, _out, err = self.run_cli(
            ["confirm", "--run", str(self.path)], stdin=_FakeTTY("yes\n")
        )
        self.assertEqual(code, 2)
        self.assertIn("plan_approved requires", err)
        self.assertEqual(self.lines(), before)

    def test_confirm_writes_plan_approved_with_user_certainty(self):
        count = len(self.lines())
        code, out, err = self.run_cli(
            ["confirm", "--run", str(self.path), "--message", "plan ok"],
            stdin=_FakeTTY("yes\n"),
        )
        self.assertEqual(code, 0, err)
        self.assertIn("Type 'yes' to confirm", out)
        self.assertIn("certainty=user", out)
        events = self.events()
        self.assertEqual(len(events), count + 1)
        last = events[-1]
        self.assertEqual(last["type"], "plan_approved")
        self.assertEqual(last["certainty"], "user")
        self.assertEqual(last["run_id"], self.run.run_id)
        self.assertEqual(last["payload"], {"message": "plan ok"})

    def test_confirm_rejects_certainty_in_payload(self):
        before = self.lines()
        code, _out, err = self.run_cli(
            ["confirm", "--run", str(self.path),
             "--payload", '{"certainty": "machine"}'],
            stdin=_FakeTTY("yes\n"),
        )
        self.assertEqual(code, 2)
        self.assertIn("payload must not set certainty", err)
        self.assertEqual(self.lines(), before)


class TestRunCliDispatch(RunCliTestBase):

    def test_cli_dispatch_via_main(self):
        env = dict(os.environ)
        env["AIC_RUN_JSONL"] = str(self.path)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "cli" / "main.py"),
             "run", "record", "--message", "via main"],
            capture_output=True, text=True, cwd=str(REPO_ROOT), env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("recorded phase_event", proc.stdout)
        self.assertEqual(self.events()[-1]["type"], "phase_event")

    def test_run_subcommand_help_exits_zero(self):
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "cli" / "main.py"), "run", "--help"],
            capture_output=True, text=True, cwd=str(REPO_ROOT),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("record", proc.stdout)
        self.assertIn("confirm", proc.stdout)


if __name__ == "__main__":
    unittest.main()
