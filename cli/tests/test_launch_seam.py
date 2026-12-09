#!/usr/bin/env python3
"""P2-2 进程接缝测试：退出码、产物快照、工具观测与 run log。"""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.main import _launch  # noqa: E402


class TestLaunchSeam(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        self.ai_root = self.workspace / "ai-system"

    def tearDown(self):
        self.tmp.cleanup()

    def _events(self):
        paths = sorted((self.workspace / "runs").glob("*.jsonl"))
        self.assertEqual(len(paths), 1)
        return [
            json.loads(line)
            for line in paths[0].read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_nonzero_exit_records_snapshot_and_tool_observation(self):
        (self.workspace / "seed.txt").write_text("seed", encoding="utf-8")

        def fake_call(command, cwd, shell):
            self.assertEqual(command, "fake-agent")
            self.assertEqual(Path(cwd), self.workspace)
            self.assertTrue(shell)
            (self.workspace / "created.txt").write_text(
                "created", encoding="utf-8"
            )
            return 3

        with mock.patch("cli.main.subprocess.call", side_effect=fake_call):
            code = _launch(
                "fake-agent",
                self.workspace,
                name="demo",
                ai_system_root=self.ai_root,
            )

        self.assertEqual(code, 3)

        events = self._events()
        types = [event["type"] for event in events]
        self.assertIn("artifact_snapshot", types)
        self.assertIn("tool_observed", types)
        self.assertEqual(types[-1], "agent_session_closed")

        snapshots = {
            event["payload"]["phase"]: event["payload"]["artifacts"]
            for event in events
            if event["type"] == "artifact_snapshot"
        }
        before_paths = {item["path"] for item in snapshots["before"]}
        after_paths = {item["path"] for item in snapshots["after"]}

        self.assertIn("seed.txt", before_paths)
        self.assertNotIn("created.txt", before_paths)
        self.assertIn("seed.txt", after_paths)
        self.assertIn("created.txt", after_paths)

        created = next(
            item
            for item in snapshots["after"]
            if item["path"] == "created.txt"
        )
        self.assertEqual(created["size"], len(b"created"))
        self.assertEqual(
            created["sha256"],
            hashlib.sha256(b"created").hexdigest(),
        )

        observed = [
            event["payload"]
            for event in events
            if event["type"] == "tool_observed"
        ]
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0]["command"], "fake-agent")
        self.assertEqual(observed[0]["exit_code"], 3)
        self.assertIsInstance(observed[0]["duration_ms"], int)
        self.assertGreaterEqual(observed[0]["duration_ms"], 0)

        closed = events[-1]["payload"]
        self.assertEqual(closed["exit_code"], 3)
        self.assertEqual(closed["close_reason"], "exited")

    def test_zero_exit_keeps_artifact_snapshot_minimal_fields(self):
        (self.workspace / "a.txt").write_text("a", encoding="utf-8")

        with mock.patch("cli.main.subprocess.call", return_value=0):
            code = _launch(
                "fake-agent",
                self.workspace,
                name="demo-zero",
                ai_system_root=self.ai_root,
            )

        self.assertEqual(code, 0)
        events = self._events()
        snapshots = [
            event
            for event in events
            if event["type"] == "artifact_snapshot"
        ]
        self.assertEqual(len(snapshots), 2)
        for event in snapshots:
            for item in event["payload"]["artifacts"]:
                self.assertEqual(
                    set(item),
                    {"path", "size", "sha256"},
                )


if __name__ == "__main__":
    unittest.main()
