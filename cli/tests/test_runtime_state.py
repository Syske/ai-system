#!/usr/bin/env python3
"""R1: runtime_state path facade keeps legacy behaviour and honors environment.

Run:
    python3 -m unittest cli.tests.test_runtime_state
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from tools import runtime_state  # noqa: E402


class TestRuntimeStatePaths(unittest.TestCase):

    def test_no_argument_defaults_to_repository_parent(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AI_SYSTEM_WORKSPACE_ROOT", None)
            self.assertEqual(runtime_state.workspace_root(), runtime_state.AIS.parent)

    def test_no_argument_environment_override_is_dynamic(self):
        with tempfile.TemporaryDirectory() as tmp:
            override = Path(tmp) / "override-workspace"
            with mock.patch.dict(
                os.environ, {"AI_SYSTEM_WORKSPACE_ROOT": str(override)}
            ):
                self.assertEqual(runtime_state.workspace_root(), override.resolve())
                self.assertEqual(runtime_state.log_dir(), override.resolve() / "logs")
                self.assertEqual(
                    runtime_state.metrics_dir(), override.resolve() / "metrics"
                )

    def test_root_argument_reuses_environment_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            ai_root = workspace / "ai-system"
            cfg = ai_root / "config" / "environments"
            cfg.mkdir(parents=True)
            (cfg / "local.yaml").write_text(
                "workspace:\n  root: " + str(workspace) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                runtime_state.workspace_root(ai_root, "local"), workspace.resolve()
            )
            self.assertEqual(
                runtime_state.log_dir(ai_root, "local"), workspace.resolve() / "logs"
            )
            self.assertEqual(
                runtime_state.metrics_dir(ai_root, "local"),
                workspace.resolve() / "metrics",
            )

    def test_root_argument_defaults_to_repository_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ai-system"
            root.mkdir()
            self.assertEqual(runtime_state.workspace_root(root), Path(tmp).resolve())

    def test_none_environment_uses_local_environment_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            ai_root = Path(tmp) / "ai-system"
            cfg = ai_root / "config" / "environments"
            cfg.mkdir(parents=True)
            (cfg / "local.yaml").write_text(
                "workspace:\n  root: " + str(workspace) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                runtime_state.workspace_root(ai_root, None), workspace.resolve()
            )


if __name__ == "__main__":
    unittest.main()
