#!/usr/bin/env python3
"""C1 test base — CLI services tests (no LLM / no network / no TTY).

First batch of the CLI test foundation (CLI-STANDARDIZATION C1). Covers the
pure-logic services that the command layer depends on, so later refactors
(C2 field drift, C3 docs, C4 code organization) can be done with a regression
net.

Run:
    python -m unittest discover -s cli/tests
"""

import sys
import unittest
from pathlib import Path

# Make cli/ importable from anywhere (tests may run from repo root or cli/)
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services.menu_config import MenuConfig  # noqa: E402
from cli.services.prompt_builder import PromptBuilder  # noqa: E402

ROOT = REPO_ROOT

# 骨架化提示词体积上限（理由与历次调整见 test_workflow_prompt_skeletonized）。
# 9300 → 9600（MVP-0/A2，2026-11-02）：develop 的 Phase Contract 新增三个判据
# （P2 plan / P3 gate-set / P4 三腿合取），实测 develop 8904 → 9536（+632）。
# 同时把 develop 纳入钉住集合 —— 此前只有 release/prepare 被约束，develop 超限
# 无声（与 2026-10-26 prepare 超限 65 字符无覆盖同一根因）。
#
# 测量口径（MVP-0/R1，2026-11-02）：**必须用真实 context 测**。
# 旧口径只测 `context={}`，而真实运行的提示词会插入 Project ID / Task ID /
# Related Issue 等输入值；develop 实测空 context 9536 → 两项输入 9618（**超 18**）。
# 空 context 只是**下限**，不能当上限回归的判据（与上一条 prepare 历史同根：
# 「上限存在，但测的不是真实输入后的长度」）。
# P1-3（2026-12-09）骨架化修复要求把 runtime-base 的 7 条 @keep 规则原样
# 抽成 `## Base Rules` 段（此前被追加到 Phase 4 下且因合并顺序产生碎片），
# 规则正文一字不改，develop 真实输入下由 9536 增至 9872。预算随必增内容
# 调整到 10000；断言条数只增不减（同时新增 P1-3 专项测试）。
PROMPT_BUDGET = 10000

# 真实输入取值：取实测最长真实 project id（55 字符），保证口径不偏乐观。
REAL_PROJECT_ID = "202610-public-security-storage-no-ai-parse-optimization"
REAL_TASK_ID = "T-030"
REAL_ISSUE_ID = "ISSUE-20261030-01"

# 逐场景递增的真实输入插值（R1 要求覆盖的四个场景）。
DEVELOP_BUDGET_SCENARIOS = (
    ("空 context", {}),
    ("Project ID", {"Project ID": REAL_PROJECT_ID}),
    ("Project ID + Task ID", {"Project ID": REAL_PROJECT_ID,
                              "Task ID": REAL_TASK_ID}),
    ("三项输入", {"Project ID": REAL_PROJECT_ID, "Task ID": REAL_TASK_ID,
                 "Related Issue": REAL_ISSUE_ID}),
)

# 其他主链 workflow 的**全部已声明输入**（字段名各不相同，故逐 workflow 给），
# 目的同 develop：测插值后的真实长度，而不是空 context 这个下限。
OTHER_WORKFLOW_REAL_INPUTS = {
    "release": {"Workspace ID": REAL_PROJECT_ID, "Release Version": "v1.2.0",
                "Environment": "prod"},
    "prepare": {"Change Request": "统一迁移源清理改由 resource-manager 删除，"
                                   "复用 resourceManage 队列并补齐重试与告警",
                "Change ID": REAL_PROJECT_ID,
                "Requirement Documents": "workspaces/<p>/temp/req.md",
                "Related Issues": REAL_ISSUE_ID},
    "code-review": {"Projects": "knowledge-api,resource-manager", "MR": "22",
                    "Target Theme": "storage 迁移清理",
                    "Branch Mapping": "knowledge-api:cc20260902",
                    "Base Branch": "ipd", "Review Focus": "all",
                    "Confluence Spec Page Id": "123456"},
}


class TestMenuConfig(unittest.TestCase):
    """MenuConfig: YAML loading, i18n, command_fields resolution."""

    def setUp(self):
        self.mc = MenuConfig(ROOT)

    def test_load_menu(self):
        sections = self.mc.get("sections", [])
        self.assertTrue(isinstance(sections, list))
        self.assertGreater(len(sections), 0)

    def test_locale_resolved(self):
        # menu.yaml must define a locale (i18n selector)
        locale = self.mc.get("locale", "")
        self.assertTrue(isinstance(locale, str))
        self.assertNotEqual(locale, "")

    def test_command_fields_exists(self):
        fields = self.mc.command_fields("propose")
        # propose is registered; fields may be empty or populated, but the
        # lookup must not raise and must return a list
        self.assertTrue(isinstance(fields, list))

    def test_command_fields_missing_name(self):
        fields = self.mc.command_fields("no-such-command-xyz")
        # unknown commands fall back to default_command_fields (may be empty)
        self.assertTrue(isinstance(fields, list))

    def test_i18n_resolves(self):
        # t() must return a string (default or translated) without raising
        label = self.mc.t("menu.title", default="MENU")
        self.assertTrue(isinstance(label, str))

    def test_missing_i18n_returns_default(self):
        label = self.mc.t("no.such.path", default="FALLBACK")
        self.assertEqual(label, "FALLBACK")

    def test_menu_option(self):
        opt = self.mc.menu_option("commands_changes", "propose")
        # returns a section entry dict or empty string; must not raise
        self.assertTrue(opt is None or opt == "" or isinstance(opt, dict))


class TestPromptBuilder(unittest.TestCase):
    """PromptBuilder: workflow/command prompt construction."""

    def setUp(self):
        self.pb = PromptBuilder()

    def test_build_workflow_prompt(self):
        prompt = self.pb.build(workflow="develop", context={})
        self.assertTrue(isinstance(prompt, str))
        self.assertGreater(len(prompt), 0)

    def test_build_command_prompt(self):
        prompt = self.pb.build(workflow="scan", context={})
        self.assertTrue(isinstance(prompt, str))
        self.assertGreater(len(prompt), 0)

    def test_build_unknown_raises(self):
        with self.assertRaises((RuntimeError, KeyError, ValueError)):
            self.pb.build(workflow="no-such-thing-xyz", context={})

    def test_workflow_prompt_skeletonized(self):
        # runtime 骨架化：Phase 标题保留 + 源文件引用，体积缩减
        prompt = self.pb.build(workflow="release", context={})
        self.assertIn("# Phase 1", prompt)
        self.assertIn("Full runtime template", prompt)
        # 骨架化后显著小于全量 runtime（release 原 ~16K 字符）
        # 上限 9000：P103-T3 base 通知纪律（裁定批准，+~0.7K/任务 prompt，
        # 见 reports/proposals/P103 §5.2/附一）后自 8000 调整；非漂移豁免。
        # prepare 双钉（2026-10-26）：prepare 曾超限 65 字符无测试覆盖
        # （P105-A2 注入后 9764），维护收尾修复后一并钉住。
        #
        # 9000 → 9300（B1/Q1，2026-10-31）：Phase Contract 表新增必需的
        # `Criterion` 列（每个 Phase 行 +4 字符，另加表头/caption）。实测同根
        # 增量 release +168、prepare +192，改后 9049 / 9136 超旧上限；判据仍是
        # “骨架化后远小于全量 runtime”（release 全文 ~16K，骨架 ~9K）。
        # 体积回戒下沉：不再在此处用空 context 断言预算 —— 实测口径改为**真实 context**，
        # 具体断言见下方两个预算用例（develop 四场景 / 其他主链 workflow 全输入，R1）。
        # 本用例只负责「骨架化确实生效」这两件事：Phase 标题保留 + 指向全量模板。

    def _assert_within_budget(self, workflow, label, context):
        """真实 context 下的预算回戒：超限时报出具体长度与超出量。"""
        size = len(self.pb.build(workflow=workflow, context=context))
        self.assertLess(
            size, PROMPT_BUDGET,
            f"{workflow} 提示词超限（场景：{label}）：{size} >= {PROMPT_BUDGET}"
            f"（超出 {size - PROMPT_BUDGET} 字符）—— 预算上限不得上调，"
            f"应在提示词内部做等义压缩")
        return size

    def test_develop_prompt_budget_real_contexts(self):
        """develop 预算：**逐个真实输入场景**钉住（R1 测量口径修正）。

        旧口径只测 `context={}`，而 develop 的向导会把 Project ID / Task ID /
        Related Issue 自动填入；插值后实测 9536 → 9603 / 9618 / 9651，三个场景
        均超 9600。只测空 context 等于只测下限，因此「上限回归」长期是绿的假象。

        本用例覆盖空 context → 三项输入四个递增场景；任一场景超限即失败，
        失败信息带具体长度与超出量。
        """
        for label, context in DEVELOP_BUDGET_SCENARIOS:
            with self.subTest(scenario=label):
                self._assert_within_budget("develop", label, context)

    def test_develop_phase3_gate_set_is_visible(self):
        """P1-4：develop Phase 3 的 gate-set 判据必须在提示词可见区。

        F04 回归：Phase 3 编译后曾只剩 2 行，`--capability gate-set` 命中 0；
        `@keep` 块保证该唯一会阻断的机器判据不被骨架化吃掉。
        """
        prompt = self.pb.build(workflow="develop", context={})
        phase3 = prompt.split(
            "## Phase 3 — Invoke Implement Skill", 1
        )[1].split("## Phase 4", 1)[0]
        self.assertIn(
            "Gate-set via `aic-invoke --capability gate-set`; "
            "all gates pass before Phase 3 exit.",
            phase3,
        )
        self.assertEqual(phase3.count("capability gate-set"), 1)

    def test_other_workflows_prompt_budget_real_contexts(self):
        """其他主链 workflow 同样按真实输入测（字段名各异，逐一给全值）。"""
        for workflow, context in OTHER_WORKFLOW_REAL_INPUTS.items():
            with self.subTest(workflow=workflow):
                self._assert_within_budget(workflow, "全部已声明输入", context)

    def test_workflow_prompt_prefix_stable(self):
        # 同一工作流不同输入 → 前缀稳定（缓存优化：静态前置/动态后置）
        p1 = self.pb.build(workflow="develop", context={"Project ID": "a"})
        p2 = self.pb.build(workflow="develop", context={"Project ID": "b"})
        # 动态输入在末尾（# Task 段之后）
        i1 = p1.find("# Task")
        self.assertGreater(i1, 0)
        # 前缀（# Task 之前）完全一致
        self.assertEqual(p1[:i1], p2[:i1])

    def test_command_prompt_not_skeletonized(self):
        # 命令 prompt 保留完整命令文档（不骨架化）
        prompt = self.pb.build(workflow="maintain", context={"Mode": "weekly"})
        self.assertIn("**Steps**", prompt)


if __name__ == "__main__":
    unittest.main()


class TestMenuConfigRegression(unittest.TestCase):
    """C2 regression: relative-path root and command_fields registration."""

    def test_relative_root_loads_menu(self):
        # Regression: string relative root used to silently load empty menu
        mc = MenuConfig(".")
        self.assertGreater(len(mc.menu.get("sections", [])), 0)
        self.assertIn("command_fields", mc.menu)

    def test_c2_fields_registered(self):
        # C2: propose/apply/archive/explore must have command_fields
        mc = MenuConfig(ROOT)
        for cmd in ("propose", "apply", "archive", "explore"):
            fields = mc.command_fields(cmd)
            self.assertGreater(len(fields), 0, f"{cmd} missing command_fields")

    def test_fields_shape(self):
        mc = MenuConfig(ROOT)
        for cmd in ("propose", "apply", "archive", "explore"):
            for field, required in mc.command_fields(cmd):
                self.assertIsInstance(field, str)
                self.assertIsInstance(required, bool)


class TestSkillModeRouting(unittest.TestCase):
    """Unified /aic-skill: mode routing and mode_choices."""

    def test_providers_skill_modes(self):
        # skill command offers launch/optimize modes
        from cli.services import providers
        from cli.services.menu_config import MenuConfig

        mc = MenuConfig(ROOT)

        class FakeWizard:
            target_name = "skill"

        modes = providers.mode_choices(FakeWizard(), {})
        self.assertIn("launch", modes)
        self.assertNotIn("optimize", modes)  # optimize 已归档解绑

    def test_providers_maintain_modes_unchanged(self):
        from cli.services import providers

        class FakeWizard:
            target_name = "maintain"

        modes = providers.mode_choices(FakeWizard(), {})
        self.assertEqual(modes, ["weekly", "monthly", "quarterly", "on-demand"])

    def test_run_skill_unknown_mode_falls_back(self):
        from unittest.mock import patch
        from cli.services import skill_launcher

        with patch("cli.services.skill_launcher.run", return_value=("p", "a")):
            result = skill_launcher.run_skill(None, None, "bogus")
            self.assertEqual(result, ("p", "a"))

    def test_run_skill_optimize_falls_back(self):
        """optimize mode is decoupled after archiving skill-optimizer;
        it now falls back to run (like any unknown mode)."""
        from unittest.mock import patch
        from cli.services import skill_launcher

        with patch("cli.services.skill_launcher.run", return_value=("p", "a")):
            result = skill_launcher.run_skill(None, None, "optimize")
            self.assertEqual(result, ("p", "a"))


class TestTaskCardSummaries(unittest.TestCase):
    """task_card_summaries 解析卡片标题/服务（Task ID 选项描述）。"""

    def _make(self, files):
        import tempfile
        from pathlib import Path
        tmp = Path(tempfile.mkdtemp())
        for rel, content in files.items():
            p = tmp / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        class W:
            pass
        w = W()
        w.workspaces = tmp
        return w, tmp

    def test_parses_title_and_service(self):
        w, tmp = self._make({
            "p1/openspec/changes/c1/tasks/cards/T-001.md":
                "# T-001: 迁移提交受理（权限校验 + 落库）\n\n**服务**: knowledge-api\n",
            "p1/openspec/changes/c1/tasks/cards/T-002.md":
                "# T-002: 批次状态机\n**服务**: resource-manager\n",
        })
        from cli.services import providers
        out = providers.task_card_summaries(w, {}, "p1")
        self.assertEqual(out["T-001"], "迁移提交受理（权限校验 + 落库）（knowledge-api）")
        self.assertEqual(out["T-002"], "批次状态机（resource-manager）")

    def test_fallback_to_stem_without_title(self):
        w, tmp = self._make({
            "p1/openspec/changes/c1/tasks/cards/T-009.md": "**服务**: svc-x\n",
        })
        from cli.services import providers
        out = providers.task_card_summaries(w, {}, "p1")
        self.assertEqual(out["T-009"], "T-009（svc-x）")
