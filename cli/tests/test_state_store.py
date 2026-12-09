#!/usr/bin/env python3
"""C1 test base — StateStore tests (no LLM / no network / no TTY).

Covers read/write, nested keys, defaults, corrupted-file recovery, and
save round-trip. Part of the CLI test foundation (CLI-STANDARDIZATION C1).

Run:
    python -m unittest discover -s cli/tests
"""

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services.state_store import StateStore  # noqa: E402


class TestStateStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "state.yaml"

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_returns_empty(self):
        store = StateStore(self.path)
        self.assertEqual(store.data, {})
        self.assertIsNone(store.get("anything"))

    def test_set_get_roundtrip(self):
        store = StateStore(self.path)
        store.set("a", value=1)
        self.assertEqual(store.get("a"), 1)

    def test_nested_keys(self):
        store = StateStore(self.path)
        store.set("outer", "inner", value="v")
        self.assertEqual(store.get("outer", "inner"), "v")
        # intermediate path is a dict
        self.assertEqual(store.get("outer"), {"inner": "v"})

    def test_default_when_missing(self):
        store = StateStore(self.path)
        self.assertEqual(store.get("nope", default="D"), "D")
        self.assertEqual(store.get("a", "b", default="D"), "D")

    def test_save_persists_to_file(self):
        store = StateStore(self.path)
        store.set("k", value="persisted")
        store.save()
        self.assertTrue(self.path.exists())
        # reload from disk
        store2 = StateStore(self.path)
        self.assertEqual(store2.get("k"), "persisted")

    def test_corrupted_file_recovers_to_empty(self):
        self.path.write_text("{ not valid yaml !!!", encoding="utf-8")
        store = StateStore(self.path)
        self.assertEqual(store.data, {})

    def test_save_never_raises_on_bad_path(self):
        store = StateStore(Path(self.tmp.name) / "no" / "such" / "dir" / "s.yaml")
        store.set("k", value=1)
        store.save()  # must not raise

    def test_save_is_atomic_under_interruption(self):
        """中断写不得留下半文件，也不得破坏已写内容。"""
        store = StateStore(self.path)
        store.set("keep", value="old")
        store.save()
        original = self.path.read_text(encoding="utf-8")

        def interrupted(path, data):
            Path(path).write_text("keep: [partial", encoding="utf-8")
            raise KeyboardInterrupt()

        store.set("keep", value="new")
        with mock.patch(
            "cli.services.state_store.save_yaml", side_effect=interrupted
        ):
            with self.assertRaises(KeyboardInterrupt):
                store.save()

        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        self.assertEqual(list(self.path.parent.glob(".*.tmp")), [])
        self.assertEqual(StateStore(self.path).get("keep"), "old")

    def test_concurrent_saves_never_leave_torn_yaml(self):
        """并发写后文件始终是某个完整版本，且无临时文件残留。"""
        writers = 12
        barrier = threading.Barrier(writers)
        errors = []

        def write(index):
            try:
                barrier.wait()
                store = StateStore(self.path)
                store.set("writer", value=index)
                store.set("payload", value=[index] * 200)
                store.save()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [
            threading.Thread(target=write, args=(index,))
            for index in range(writers)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        self.assertEqual(list(self.path.parent.glob(".*.tmp")), [])
        data = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        self.assertIn("writer", data)
        self.assertEqual(data["payload"], [data["writer"]] * 200)

    def test_session_subtree_isolated_from_wizard_preferences(self):
        store = StateStore(self.path)
        store.set("last_project", value="wizard-choice")

        session_id = store.start_session(
            "develop",
            target="T-001",
            artifacts_before=[{"path": "a", "size": 1, "sha256": "0" * 64}],
        )
        ended = store.end_session(
            session_id,
            exit_code=0,
            artifacts_after=[{"path": "b", "size": 2, "sha256": "1" * 64}],
        )

        self.assertEqual(ended["exit_code"], 0)
        self.assertEqual(ended["workflow"], "develop")
        self.assertEqual(ended["target"], "T-001")
        self.assertEqual(ended["artifacts_before"][0]["path"], "a")
        self.assertEqual(ended["artifacts_after"][0]["path"], "b")

        reloaded = StateStore(self.path)
        current = reloaded.get("session", "current")
        self.assertEqual(current["id"], session_id)
        self.assertEqual(current["exit_code"], 0)
        self.assertEqual(current["artifacts_after"][0]["path"], "b")
        # wizard 偏好字段不受 session 子树影响
        self.assertEqual(reloaded.get("last_project"), "wizard-choice")


if __name__ == "__main__":
    unittest.main()
