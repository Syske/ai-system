#!/usr/bin/env python3
"""P90-E3/E4 — 目标过滤**行为**测试（V2：selection 过滤矩阵）。

背景：`cli/tests/test_menu_config.py` 覆盖的是**配置读取**（accessor 层），
不覆盖过滤是否真的发生。`_select_target()` 的目标可见性判定此前**从无测试**
——P90-E3 的对称过滤、E4 的 `workspace_required` 改名都落在这一层。

本测试直接驱动 `_select_target()`（真实 `config/menu.yaml` +
真实 `config/workflow-registry.yaml` + 真实 `cli/commands/*.md` 清单），
只 mock 交互层 `choose()`：断言在**两种上下文**（未选定 / 已选定工作区）
下可见目标集合的**互补性**。

**不变量**（P90-E3 的对称性命题）：

- 未选定工作区 → `workspace_required` 目标全部不可见；`workspace_excluded` 目标全部可见
- 已选定工作区 → 恰好相反（对称）
- 两侧不相交（否则某目标在两种上下文下都不可见 = 静默丢失）
- `其他流程` / `其他命令` 兜底段与 recency 默认项**不得泄漏**被隐藏目标（P90-E3 §5-3）
- 提示行（Q5）只在确有系统级目标被隐藏时出现

Run:
    python -m unittest cli.tests.test_wizard_target_filter
"""

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services.menu_config import MenuConfig  # noqa: E402
from cli.services.wizard.analysis import WizardAnalysis  # noqa: E402
from cli.services.wizard.base import WizardConfigAccess  # noqa: E402
from cli.services.wizard.output import WizardOutput  # noqa: E402
from cli.services.wizard.selection import WizardSelection  # noqa: E402

# 生产配置声明的两侧目标（config/menu.yaml）。测试刻意**不复用** accessor
# 取值来构造期望集合——否则 accessor 退化为空集会让整套断言恒真
# （「负例失败≠该检查被覆盖」，同 gate-self-verification 纪律）。
REQUIRED = {
    "spec", "dev-setup", "develop", "review", "verify", "release", "trace",
}

EXCLUDED = {
    "maintain", "workflow", "command", "skill",
    "skill-source", "extensions-init", "env-init",
}


class Harness(
    WizardSelection,
    WizardConfigAccess,
    WizardAnalysis,
    WizardOutput,
):
    """最小 WizardSelection 表面：真实 config / registry / commands 清单，
    只把交互层 `choose()` 换成捕获器。不经过 Wizard.__init__（避免写
    机器层 .aic-state.yaml）。

    混入 WizardOutput 仅为取得 `_dirs()`（`_recommend_workflow` 在无
    last_action 时按容器 openspec/changes 推断推荐）；`_dirs()` 只读目录。
    """

    def __init__(self, root, state=None, workspaces=None):
        self.root = root
        self.config = MenuConfig(root)
        self.state = state if state is not None else {}
        # `_recommend_workflow` 在无 last_action/last_workflow 时按容器
        # openspec/changes 推断；指向不存在的目录 → changes=[] → 推荐
        # prepare，使测试只关心「过滤」不掺入推荐推断的外部依赖。
        self.workspaces = (
            workspaces
            if workspaces is not None
            else Path(os.devnull).parent / "__no_such_workspaces__"
        )


class TestVisibility(unittest.TestCase):
    """P90-E3 对称过滤矩阵 + Q5 提示行。"""

    @classmethod
    def setUpClass(cls):
        cls.h = Harness(REPO_ROOT)

    def _run(self, project):
        captured = {}

        def fake_choose(
            title, options, default=0, allow_skip=False,
            header=None, note=None, max_visible=None
        ):
            captured["options"] = list(options)
            captured["default"] = default
            captured["note"] = note
            return 0

        import cli.services.wizard.selection as sel

        original = sel.choose
        sel.choose = fake_choose
        try:
            self.h._select_target(header=None, project=project)
        finally:
            sel.choose = original

        return captured

    def _names(self, captured):
        """从 options（labels）中解出可见目标名集合。

        labels 由 `_select_target` 的 `add()` 构造：
          f"{icon}{[number. ]}{name}" + (kind==command → " (command)") + " — desc"
        icon 来自配置（emoji + 空格），前缀的 ⭐ / 🕘 为推荐/最近标记。
        目标名是「首个不含空格且不含 (command)/— 的片段」。
        """
        from cli.utils.menu import Section

        known = REQUIRED | EXCLUDED
        names = set()

        for opt in captured["options"]:
            if isinstance(opt, Section):
                continue

            for token in str(opt).split(" "):
                name = token.rstrip(".")

                if name in known:
                    names.add(name)
                    break

        return names

    # --- 未选定工作区：开发主链隐藏，系统级可见 ---

    def test_no_workspace_hides_required_targets(self):
        captured = self._run(None)
        names = self._names(captured)
        self.assertFalse(
            REQUIRED & names,
            f"未选定工作区时开发主链目标不应可见，实际泄漏：{REQUIRED & names}",
        )

    def test_no_workspace_shows_system_level_targets(self):
        captured = self._run(None)
        names = self._names(captured)
        self.assertEqual(
            EXCLUDED - names,
            set(),
            "未选定工作区时系统级目标必须全部可见（对称过滤的基准面）",
        )

    def test_no_workspace_no_note(self):
        captured = self._run(None)
        self.assertIsNone(
            captured["note"],
            "未选定工作区时不应出现「系统级目标已隐藏」提示",
        )

    # --- 已选定工作区：系统级隐藏，对称 ---

    def test_selected_workspace_hides_system_level_targets(self):
        captured = self._run("202609-example-ws")
        names = self._names(captured)
        self.assertEqual(
            EXCLUDED & names,
            set(),
            f"已选定工作区时系统级目标不应可见，实际泄漏：{EXCLUDED & names}",
        )

    def test_selected_workspace_shows_required_targets(self):
        captured = self._run("202609-example-ws")
        names = self._names(captured)
        self.assertEqual(
            REQUIRED - names,
            set(),
            "已选定工作区时开发主链目标必须可见",
        )

    def test_selected_workspace_shows_note(self):
        captured = self._run("202609-example-ws")
        self.assertIsNotNone(
            captured["note"],
            "Q5：已选定工作区且隐藏了系统级目标时须给可发现性提示行",
        )

    def test_note_from_i18n_not_hardcoded(self):
        """提示行须来自 config/i18n/zh.yaml（用户可本地化），不是硬编码串。"""
        captured = self._run("202609-example-ws")
        self.assertIn(
            "已选定工作区",
            captured["note"],
        )
        self.assertEqual(
            captured["note"],
            self.h.config.t("menu.workspace_excluded_note"),
            "提示行须与 i18n 配置一致（防硬编码漂移）",
        )

    # --- 对称性不变量 ---

    def test_two_sides_are_disjoint(self):
        req_wf, req_cmd = self.h.config.workspace_required()
        exc_wf, exc_cmd = self.h.config.workspace_excluded()
        self.assertFalse(req_wf & exc_wf)
        self.assertFalse(req_cmd & exc_cmd)

    def test_no_target_hidden_in_both_contexts(self):
        """核心不变量：任一目标在「选定 / 未选定」两侧**至少一侧可见**。
        这是 E3 的可用性底线 —— 两侧相交 = 目标永久不可达。"""
        no_ws = self._names(self._run(None))
        with_ws = self._names(self._run("202609-example-ws"))

        all_targets = REQUIRED | EXCLUDED

        unreachable = {
            t for t in all_targets
            if t not in no_ws and t not in with_ws
        }

        self.assertEqual(
            unreachable,
            set(),
            f"以下目标在两种上下文下都不可见（永久丢失）：{unreachable}",
        )

    # --- 兜底段（其他流程 / 其他命令）不泄漏 ---

    def test_fallback_sections_do_not_leak_excluded(self):
        """被隐藏的 system 级目标不得从「其他流程/其他命令」兜底段复现。"""
        captured = self._run("202609-example-ws")
        flat = " ".join(
            str(o) for o in captured["options"]
        )
        for name in sorted(EXCLUDED):
            self.assertNotIn(
                f" {name} ",
                f" {flat} ",
                f"兜底段泄漏被隐藏目标：{name}",
            )

    def test_recency_default_not_a_hidden_required_target(self):
        """recency 默认项（🕘）不得指向**在当前上下文被隐藏**的目标。

        未选定工作区时 recency 若指向 develop（开发主链，已被
        workspace_required 隐藏），用户按 Enter 会落到一个菜单里
        根本不存在的选项上 —— 既有 `if key in targets` 守卫的职责，
        本测试锁定它。
        """
        harness = Harness(REPO_ROOT, state={
            "last_target": {"name": "develop", "kind": "workflow"},
        })
        captured = {}

        def fake_choose(
            title, options, default=0, allow_skip=False,
            header=None, note=None, max_visible=None
        ):
            captured["options"] = list(options)
            captured["default"] = default
            captured["note"] = note
            return 0

        import cli.services.wizard.selection as sel

        original = sel.choose
        sel.choose = fake_choose
        try:
            harness._select_target(header=None, project=None)
        finally:
            sel.choose = original

        default_label = str(captured["options"][captured["default"]])

        self.assertNotIn(
            " develop",
            f" {default_label} ",
            "recency 默认项不得指向未选定工作区时被隐藏的开发主链目标",
        )

    def test_default_always_lands_on_visible_target_with_recommend(self):
        """选定工作区 + 容器有 last_action 时，推荐默认项必须落在**可见**
        目标上。

        `_recommend_workflow` 的结果经 `targets.index(...)` 求默认项；
        若推荐项已被 E3 过滤掉，index 抛 ValueError 后回落 0 —— 该回落
        必须仍指向一个真实可见项，而不是崩在异常路径上。
        """
        harness = Harness(REPO_ROOT, state={
            "projects": {
                "202609-example-ws": {
                    "last_action": {"name": "develop", "kind": "workflow"},
                },
            },
        })
        captured = {}

        def fake_choose(
            title, options, default=0, allow_skip=False,
            header=None, note=None, max_visible=None
        ):
            captured["options"] = list(options)
            captured["default"] = default
            captured["note"] = note
            return 0

        import cli.services.wizard.selection as sel

        original = sel.choose
        sel.choose = fake_choose
        try:
            harness._select_target(header=None, project="202609-example-ws")
        finally:
            sel.choose = original

        options = captured["options"]
        default_idx = captured["default"]

        self.assertTrue(
            0 <= default_idx < len(options),
            f"默认项下标越界：{default_idx} / {len(options)}",
        )


if __name__ == "__main__":
    unittest.main()