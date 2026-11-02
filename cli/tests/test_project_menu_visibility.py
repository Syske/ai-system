#!/usr/bin/env python3
"""Project menu visibility guards (2026-10-30).

Regression for: `aic` 的项目菜单看不见 syskedown。

根因不是工作区不被识别，而是**渲染层静默截断**：
`_visible_indices` 无过滤时返回 `selectable[:max_visible]`，交互菜单只渲染
这一子集，且当时没有任何"还有 N 项"的提示；项目菜单上限 10，而工作区已
13 个（+2 固定入口 = 15 项），排序靠后的 syskedown / pywechat-live-2608
直接被挤出首屏且无迹可循。

两组守卫：
1. 截断提示：只要显示数 < 总数，必须给出可见提示（不允许静默隐藏）。
2. 菜单上限：必须覆盖当前真实工作区数量（目录数 + 2 个固定入口）。
"""
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import providers
from cli.services.wizard import selection as sel
from cli.services.wizard.output import WizardOutput
from cli.utils.menu import select as menu_select


class TestTruncationHint(unittest.TestCase):
    """显示数 < 总数时必须有提示；全显示时不打扰。"""

    def test_hidden_items_produce_a_visible_hint(self):
        hint = menu_select._truncation_hint(10, 15)
        self.assertTrue(hint)
        self.assertIn("15", hint)
        self.assertIn("10", hint)

    def test_no_hint_when_everything_is_shown(self):
        self.assertEqual(menu_select._truncation_hint(15, 15), "")
        self.assertEqual(menu_select._truncation_hint(20, 15), "")

    def test_visible_indices_still_truncate_without_filter(self):
        # 提示归提示：无过滤时依旧只返回前 N 个（用提示弥补可发现性）
        options = ["p%d" % i for i in range(15)]
        selectable = list(range(15))
        self.assertEqual(
            menu_select._visible_indices(options, selectable, "", 10),
            list(range(10)),
        )
        self.assertEqual(
            len(menu_select._visible_indices(options, selectable, "p1", 10)), 6
        )


class TestProjectMenuCap(unittest.TestCase):
    """项目菜单上限必须覆盖全部工作区，且截断时用户看得见提示。"""

    def _stub_wizard(self, workspace_root):
        wizard = types.SimpleNamespace()
        wizard.workspaces = workspace_root
        wizard.state = {}
        wizard._menu_option = lambda *args, **kwargs: ""
        # 复用真实实现，不在测试里复制目录枚举逻辑
        wizard._dirs = WizardOutput._dirs
        return wizard

    def _capture_choose(self):
        captured = {}

        def fake_choose(title, options, default=0, **kwargs):
            captured["options"] = list(options)
            captured["kwargs"] = kwargs
            return 0

        return fake_choose, captured

    def test_menu_lists_every_workspace_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ["ws-%02d" % i for i in range(13)] + ["syskedown"]
            for name in names:
                (root / name).mkdir()
            (root / "archived").mkdir()
            (root / ".aic-state.yaml").write_text("projects: {}\n", encoding="utf-8")

            fake_choose, captured = self._capture_choose()
            original_choose = sel.choose
            original_repos = providers.project_repos
            sel.choose = fake_choose
            providers.project_repos = lambda wizard, project: {"available": []}
            try:
                sel.WizardSelection._select_project(
                    self._stub_wizard(root), header=None
                )
            finally:
                sel.choose = original_choose
                providers.project_repos = original_repos

            options = captured["options"]
            # 2 个固定入口 + 14 个工作区（archived 被排除、没有点开头文件）
            self.assertEqual(len(options), 16)
            joined = " ".join(options)
            self.assertIn("syskedown", joined)
            self.assertNotIn("archived", joined)
            # 上限必须够：否则最后还是靠"提示"兜底，而不是真的看得见
            self.assertGreaterEqual(captured["kwargs"]["max_visible"], 16)

    def test_real_menu_never_hides_workspaces_silently(self):
        """真实工作区集：要么全显示，要么必须提示被截断——不允许静默隐藏。

        行为断言，不读源码文本：上限改为动态值或引入窗口跟随（P1/P2）后本测试仍成立。
        """
        real = REPO_ROOT.parent / "workspaces"
        if not real.is_dir():
            self.skipTest("workspaces 不可用")

        fake_choose, captured = self._capture_choose()
        original_choose = sel.choose
        original_repos = providers.project_repos
        sel.choose = fake_choose
        providers.project_repos = lambda wizard, project: {"available": []}
        try:
            sel.WizardSelection._select_project(self._stub_wizard(real), header=None)
        finally:
            sel.choose = original_choose
            providers.project_repos = original_repos

        options = captured["options"]
        joined = " ".join(options)
        names = sorted(
            p.name for p in real.iterdir()
            if p.is_dir() and not p.name.startswith(".") and p.name != "archived"
        )
        # 1) 每个真实工作区都必须是候选（可见性的前提）
        for name in names:
            self.assertIn(name, joined)

        # 2) 上限若小于总数，必须给出截断提示（P1 落地前这是唯一防线）
        cap = captured["kwargs"].get("max_visible")
        if cap is not None:
            hint = menu_select._truncation_hint(min(cap, len(options)), len(options))
            self.assertEqual(bool(hint), len(options) > cap)


if __name__ == "__main__":
    unittest.main()
