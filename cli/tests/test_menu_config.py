#!/usr/bin/env python3
"""MenuConfig tests: workspace target gating (2026-08-18; P90-E3/E4 2026-10-16).

Covers two symmetric gating configs:

- workspace_required (formerly project_required, P90-E4 rename): 开发主链
  targets hidden when the user selects "system (no workspace)" — only
  prepare remains as the workspace-lifecycle entry.
- workspace_excluded (P90-E3): system-level targets hidden when a workspace
  IS selected; deselect the workspace to restore them. bugfix/
  hotfix-test-doc are hidden workflows (AI/Next-triggered), not menu items.

Run:
    python -m unittest cli/tests/test_menu_config.py
"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services.menu_config import MenuConfig  # noqa: E402


def _root_with_menu(tmp, menu_text):
    root = Path(tmp)
    cfg = root / "config"
    (cfg / "i18n").mkdir(parents=True)
    (cfg / "menu.yaml").write_text(menu_text, encoding="utf-8")
    (cfg / "i18n" / "zh.yaml").write_text(
        "sections: {}\nfield_notes: {}\n",
        encoding="utf-8",
    )
    (cfg / "providers.yaml").write_text("version: 1\n", encoding="utf-8")
    (cfg / "skill-groups.yaml").write_text("version: 1\n", encoding="utf-8")
    return root


MENU = """\
version: 1
locale: zh
hidden_workflows:
  - bugfix
  - hotfix-test-doc
workspace_required:
  workflows:
    - spec
    - develop
    - review
    - verify
    - release
    - dev-setup
  commands:
    - trace
workspace_excluded:
  workflows: []
  commands:
    - maintain
    - workflow
    - command
    - skill
    - skill-source
    - extensions-init
    - env-init
sections:
  - title: flow_main
    items:
      - name: prepare
        kind: workflow
  - title: flow_analysis
    items:
      - name: code-review
        kind: workflow
      - name: change-impact
        kind: workflow
"""


class TestWorkspaceRequired(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _root_with_menu(self.tmp.name, MENU)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_workspace_required_sets(self):
        cfg = MenuConfig(self.root)
        wf, cmd = cfg.workspace_required()
        self.assertIn("spec", wf)
        self.assertIn("develop", wf)
        self.assertNotIn("prepare", wf)
        self.assertIn("trace", cmd)

    def test_bugfix_and_hotfix_hidden(self):
        cfg = MenuConfig(self.root)
        self.assertIn("bugfix", cfg.hidden_workflows())
        self.assertIn("hotfix-test-doc", cfg.hidden_workflows())

    def test_missing_workspace_required_returns_empty(self):
        root = _root_with_menu(
            str(Path(self.tmp.name) / "no-req"),
            MENU.replace("workspace_required:", "# workspace_required:").replace(
                "  workflows:", "#   workflows:"
            ).replace("    - spec", "#     - spec"),
        )
        cfg = MenuConfig(root)
        wf, cmd = cfg.workspace_required()
        self.assertEqual(wf, set())
        self.assertEqual(cmd, set())


class TestWorkspaceExcluded(unittest.TestCase):
    """P90-E3：系统级目标对称过滤配置读取。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _root_with_menu(self.tmp.name, MENU)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_workspace_excluded_sets(self):
        cfg = MenuConfig(self.root)
        wf, cmd = cfg.workspace_excluded()
        self.assertEqual(wf, set())
        self.assertEqual(
            cmd,
            {
                "maintain", "workflow", "command", "skill",
                "skill-source", "extensions-init", "env-init",
            },
        )

    def test_excluded_disjoint_from_required(self):
        """对称性不变量：同一目标不得同时出现在两侧（否则选定/未选定都被隐藏）。"""
        cfg = MenuConfig(self.root)
        req_wf, req_cmd = cfg.workspace_required()
        exc_wf, exc_cmd = cfg.workspace_excluded()
        self.assertFalse(req_wf & exc_wf)
        self.assertFalse(req_cmd & exc_cmd)

    def test_missing_workspace_excluded_returns_empty(self):
        root = _root_with_menu(
            str(Path(self.tmp.name) / "no-exc"),
            MENU.replace("workspace_excluded:", "# workspace_excluded:").replace(
                "  workflows: []", "#   workflows: []"
            ),
        )
        cfg = MenuConfig(root)
        wf, cmd = cfg.workspace_excluded()
        self.assertEqual(wf, set())
        self.assertEqual(cmd, set())


if __name__ == "__main__":
    unittest.main()
