#!/usr/bin/env python3
"""Default artifact root resolution (2026-11-10 migration).

Contract (ISSUE-20261110-01): the default artifact root is
`workspaces_root / "_artifacts"`, derived from the same `workspaces_root`
value `paths()` returns; `workspace.outputs_root` (machine/workspace config
layer) still wins when present. The legacy top-level `outputs/` is frozen and
is no longer the default.

Both cases run against an isolated temporary root. `paths()` only merges the
home machine layer for the installed ai-system root (`_is_installed_root`), so
a temp root is hermetic — asserted explicitly rather than assumed.

Run:
    python3 -m unittest cli.tests.test_environment_paths
"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import environment  # noqa: E402


class TestDefaultArtifactRoot(unittest.TestCase):

    def test_t7_default_root_is_workspaces_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            self.assertFalse(
                environment._is_installed_root(root),
                "临时 root 不应被当作安装根，否则 home 机器层会污染本用例",
            )
            paths = environment.paths(root)
            self.assertEqual(
                paths["outputs_root"],
                paths["workspaces_root"] / "_artifacts",
            )
            self.assertEqual(paths["outputs_root"].name, "_artifacts")

    def test_t8_workspace_outputs_root_override_still_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            cfg = root / "config" / "environments"
            cfg.mkdir(parents=True)
            (cfg / "local.yaml").write_text(
                "workspace:\n  outputs_root: " + str(Path(tmp) / "legacy-out") + "\n",
                encoding="utf-8",
            )
            paths = environment.paths(root)
            self.assertEqual(paths["outputs_root"], Path(tmp) / "legacy-out")
            self.assertEqual(paths["workspaces_root"], Path(tmp) / "workspaces")


if __name__ == "__main__":
    unittest.main()
