#!/usr/bin/env python3
"""maintain-delta / maintain-report 工具测试（Q1：增量巡检 + 报告骨架）。

覆盖：
- maintain-delta: FIRST_RUN / NO_CHANGES / CHANGED 三态判定 + --record
- maintain-report: 渲染含四节骨架、非破坏（已存在不覆盖）

Run:
    python -m unittest cli/tests/test_maintain_tools.py
"""

import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

TOOLS = REPO_ROOT / "tools"


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name.replace("-", "_"),
        TOOLS / f"{name}.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestMaintainDelta(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.delta = _load("maintain-delta")
        # 状态文件隔离到临时目录
        self._orig_state = self.delta.STATE
        self.delta.STATE = Path(self._tmp.name) / "state.json"

    def tearDown(self):
        self.delta.STATE = self._orig_state
        self._tmp.cleanup()

    def test_first_run(self):
        v = self.delta.check_verdict()
        self.assertEqual(v["verdict"], "FIRST_RUN")

    def test_no_changes_after_record(self):
        head = self.delta.current_head()
        self.delta.save_state(head, "2026-08-23")
        v = self.delta.check_verdict()
        self.assertEqual(v["verdict"], "NO_CHANGES")

    def test_changed_detects_areas(self):
        # 打桩判定逻辑（不依赖 git 历史深度——CI 为 shallow checkout，
        # rev-list --max-parents=0 会返回浅边界=HEAD 自身，无法取真实根提交）
        self.delta.save_state("old-head", "2026-08-22")
        self.delta.current_head = lambda: "new-head"
        self.delta.changed_areas = lambda old, new: (["cli", "tools"], ["cli/a.py"])
        v = self.delta.check_verdict()
        self.assertEqual(v["verdict"], "CHANGED")
        self.assertEqual(v["areas"], ["cli", "tools"])
        self.assertTrue(v["suggested_tools"])

    def test_state_roundtrip(self):
        self.delta.save_state("abc123", "2026-08-23")
        state = json.loads(
            self.delta.STATE.read_text(encoding="utf-8")
        )
        self.assertEqual(state["head"], "abc123")
        self.assertEqual(state["date"], "2026-08-23")


class TestMaintainReport(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.report = _load("maintain-report")

    def tearDown(self):
        self._tmp.cleanup()

    def test_render_has_four_sections(self):
        content = self.report.render("2099-01-01")
        for header in (
            "工具校验结果",
            "指标对比",
            "quick-check 趋势",
            "提案状态",
            "巡检发现",
        ):
            self.assertIn(header, content)

    def test_non_destructive(self):
        # 目标已存在 → 不覆盖
        self.report.REPORTS = Path(self._tmp.name) / "reports"
        self.report.REPORTS.mkdir(parents=True)
        target = self.report.REPORTS / "maintenance" / "MAINTENANCE-2099-01-01.md"
        target.parent.mkdir(parents=True)
        target.write_text("existing", encoding="utf-8")

        sys.argv = ["maintain-report.py", "--date", "2099-01-01",
                    "--force", "--reason", "unit test"]
        rc = self.report.main()
        self.assertEqual(rc, 0)
        self.assertEqual(
            target.read_text(encoding="utf-8"),
            "existing",
        )

    def test_generates_when_missing(self):
        self.report.REPORTS = Path(self._tmp.name) / "reports"
        self.report.REPORTS.mkdir(parents=True)
        sys.argv = ["maintain-report.py", "--date", "2099-01-02",
                    "--force", "--reason", "unit test"]
        rc = self.report.main()
        self.assertEqual(rc, 0)
        target = self.report.REPORTS / "maintenance" / "MAINTENANCE-2099-01-02.md"
        self.assertTrue(target.exists())
        self.assertIn("工具校验结果", target.read_text(encoding="utf-8"))


class TestMaintainReportMetricsDiff(unittest.TestCase):
    """指标对比：上期快照选择 + 真实增量（2026-09-21 修复的回归测试）。

    修复前缺陷：维护状态旁路文件 maintain-delta-state.json 无 timestamp，
    被当作「上期快照」→ 上期列全为 ?；且变化列硬编码 '='。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.report = _load("maintain-report")
        self.report.METRICS = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _snap(self, name, ts, **metrics):
        data = {"timestamp": ts}
        for k, v in metrics.items():
            data[k] = {"count": v}
        (self.report.METRICS / name).write_text(
            json.dumps(data), encoding="utf-8"
        )

    def test_picks_latest_older_snapshot_and_computes_delta(self):
        self._snap("maintain-2099-03-01.json", "2099-03-01T10:00:00", skills=10, workflows=5)
        self._snap("maintain-2099-03-05.json", "2099-03-05T10:00:00", skills=12, workflows=5)
        self._snap("maintain-2099-03-08.json", "2099-03-08T10:00:00", skills=13, workflows=5)
        out = self.report.metrics_diff_section("2099-03-08")
        self.assertIn("| Skills | 12 | 13 | +1 |", out)
        self.assertIn("| Workflows | 5 | 5 | = |", out)
        self.assertIn("2099-03-05T10:00:00", out)

    def test_delta_state_file_is_not_used_as_previous(self):
        # 旁路状态文件（无 timestamp）必须先于已存在的方法被跳过
        (self.report.METRICS / "maintain-delta-state.json").write_text(
            json.dumps({"head": "abc", "skills": {"count": 999}}), encoding="utf-8"
        )
        self._snap("maintain-2099-03-01.json", "2099-03-01T10:00:00", skills=10)
        self._snap("maintain-2099-03-08.json", "2099-03-08T10:00:00", skills=13)
        out = self.report.metrics_diff_section("2099-03-08")
        self.assertIn("| Skills | 10 | 13 | +3 |", out)
        self.assertNotIn("999", out)

    def test_decrease_shows_signed_delta(self):
        self._snap("maintain-2099-03-01.json", "2099-03-01T10:00:00", templates=24)
        self._snap("maintain-2099-03-08.json", "2099-03-08T10:00:00", templates=22)
        out = self.report.metrics_diff_section("2099-03-08")
        self.assertIn("| Templates | 24 | 22 | -2 |", out)

    def test_no_previous_snapshot_marks_unknown(self):
        self._snap("maintain-2099-03-08.json", "2099-03-08T10:00:00", skills=13)
        out = self.report.metrics_diff_section("2099-03-08")
        self.assertIn("| Skills | ? | 13 | ? |", out)
        self.assertIn("未找到可用的上期快照", out)

    def test_missing_current_snapshot(self):
        out = self.report.metrics_diff_section("2099-03-08")
        self.assertIn("缺失", out)

    def test_accepts_flat_numeric_metric(self):
        # 兼容裸数值形态（非 {'count': N}）
        (self.report.METRICS / "maintain-2099-03-01.json").write_text(
            json.dumps({"timestamp": "2099-03-01T10:00:00", "rfc": 14}),
            encoding="utf-8",
        )
        self._snap("maintain-2099-03-08.json", "2099-03-08T10:00:00", rfc=15)
        out = self.report.metrics_diff_section("2099-03-08")
        self.assertIn("| RFC | 14 | 15 | +1 |", out)


class TestQuickCheckSectionEscaping(unittest.TestCase):
    """B6 回归（2026-10-19）：quick-check 节的单元格必须转义 `|`。

    ​`lint_summary` 形如 `Skills: 39 | Files: 39 | BLOCKERS: 0 | ...`，未转义会把一行
    拆成多列（10-12 报告曾就地手改，但生成器未改 → 10-19 复现；本轮根治）。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.report = _load("maintain-report")
        self.report.METRICS = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_pipes_in_lint_summary_are_escaped(self):
        (self.report.METRICS / "quick-check-2099-01-02.json").write_text(
            json.dumps({
                "verdict": "OK",
                "finding_count": 0,
                "lint_summary": "Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 200",
                "path_summary": "OK: no broken path dependencies",
                "extensions_summary": "Summary: 0 errors, 0 warnings",
            }),
            encoding="utf-8",
        )
        out = self.report.quick_check_section("2099-01-02")
        lint_line = [l for l in out.splitlines() if l.startswith("| lint |")][0]
        # 行内必须只剩 3 个**未转义** `|`（行首 / key|value 分隔 / 行尾）；
        # 值内部的 4 个 `|` 全为 `\|`，否则一行会被拆成 7 列。
        unescaped = re.findall(r"(?<!\\)\|", lint_line)
        self.assertEqual(len(unescaped), 3, lint_line)
        self.assertIn("WARNINGS: 200", lint_line)


class TestGovernanceCountExcludesInbox(unittest.TestCase):
    """B2 回归（2026-10-19）：governance 计数排除 git-ignored 的 Experience Inbox。

    `governance/memory/drafts/` 是 P71 未核验候选暂存区，不是治理资产；计入会使
    governance 计数随草稿增删抖动（2026-10-15 §9.5 建议；10-19 74→68 波动证实）。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        # collect_metrics → count_skills 会 `import skill_index`（同 tools/ 目录）
        sys.path.insert(0, str(TOOLS))
        self.addCleanup(sys.path.remove, str(TOOLS))
        (self.root / "governance" / "memory" / "drafts").mkdir(parents=True)
        (self.root / "governance" / "policies").mkdir(parents=True)
        (self.root / "governance" / "AI_OPERATING_RULES.md").write_text("x", encoding="utf-8")
        (self.root / "governance" / "policies" / "issue-policy.md").write_text("x", encoding="utf-8")
        (self.root / "governance" / "memory" / "coding-memory.md").write_text("x", encoding="utf-8")
        for i in range(3):
            (self.root / "governance" / "memory" / "drafts" / f"20990101-c{i}.md").write_text("x", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_drafts_excluded_from_count(self):
        rm = _load("repo-metrics")
        self.assertEqual(rm.count_md_files(self.root, "governance"), 6)
        self.assertEqual(
            rm.count_md_files(self.root, "governance", exclude=("memory/drafts",)), 3
        )

    def test_collect_metrics_governance_ignores_drafts(self):
        rm = _load("repo-metrics")
        self.assertEqual(rm.collect_metrics(self.root)["governance"]["count"], 3)


class TestFrontmatterQualitySingleEnumeration(unittest.TestCase):
    """R3 (2026-11-02): frontmatter 质量统计必须与 `count_skills` 同口径。

    缺陷：原实现用 `skills_dir.iterdir()` 只扫第一层 —— 容器目录（自身无
    SKILL.md）被计为 missing，其下嵌套技能被漏计（实测 33 valid / 1 missing
    vs `count_skills` 的 40）。修复后两处都读 `tools/skill_index.py`。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        # get_frontmatter_quality → `import skill_index`（同 tools/ 目录）
        sys.path.insert(0, str(TOOLS))
        self.addCleanup(sys.path.remove, str(TOOLS))

        skills = self.root / "skills"
        (skills / "leaf").mkdir(parents=True)
        (skills / "leaf" / "SKILL.md").write_text(
            "---\nname: leaf\ndescription: d\n---\nbody\n", encoding="utf-8"
        )
        (skills / "no-desc").mkdir()
        (skills / "no-desc" / "SKILL.md").write_text(
            "---\nname: no-desc\n---\n", encoding="utf-8"
        )
        (skills / "bad").mkdir()
        (skills / "bad" / "SKILL.md").write_text("# no frontmatter\n", encoding="utf-8")
        (skills / "group" / "nested").mkdir(parents=True)
        (skills / "group" / "nested" / "SKILL.md").write_text(
            "---\nname: nested\ndescription: d\n---\n", encoding="utf-8"
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_container_not_counted_as_missing_nested_counted(self):
        rm = _load("repo-metrics")
        self.assertEqual(
            rm.get_frontmatter_quality(self.root),
            {"valid": 3, "missing": 1, "no_desc": 1},
        )

    def test_same_denominator_as_count_skills(self):
        rm = _load("repo-metrics")
        n_skills, _names = rm.count_skills(self.root)
        quality = rm.get_frontmatter_quality(self.root)
        self.assertEqual(n_skills, quality["valid"] + quality["missing"])


class TestQuickCheckSeverityCollection(unittest.TestCase):
    """quick-check 严重度采集（2026-09-21 外部盲检 T4）。

    缺陷：白名单 ("[WARN]", "[ERROR]", "[FAIL]") 不含 "[BLOCKER]"，且 repo-lint
    冗余模式输出 `[WARNING ]`/`[INFO    ]`（severity.ljust(8) 填充）——
    → BLOCKER 漏采（verdict 可能在有 blocker 时仍报 OK）。
    """

    def setUp(self):
        self.qc = _load("quick-check")

    def _run_with(self, lint_out, path_out="", ext_out=""):
        def fake_run(cmd):
            joined = " ".join(cmd)
            if "repo-lint" in joined:
                return lint_out
            if "path-audit" in joined:
                return path_out
            return ext_out

        self.qc._run = fake_run
        return self.qc.run_checks()

    def test_blocker_is_collected_and_flips_verdict(self):
        r = self._run_with(
            "Skills: 1 | BLOCKERS: 1 | ERRORS: 0 | WARNINGS: 0\n  [BLOCKER] boom"
        )
        self.assertEqual(r["verdict"], "ISSUES")
        self.assertEqual(r["finding_count"], 1)
        self.assertEqual(r["findings"][0]["severity"], "BLOCKER")

    def test_error_label_is_collected(self):
        r = self._run_with("  [ERROR] bad")
        self.assertEqual(r["verdict"], "ISSUES")
        self.assertEqual(r["findings"][0]["severity"], "ERROR")

    def test_padded_warning_is_counted_not_a_finding(self):
        # 存量 28 条 WARN 不应使每次会话起点都报 ISSUES
        r = self._run_with("  [WARNING ] something\n  [INFO    ] note")
        self.assertEqual(r["verdict"], "OK")
        self.assertEqual(r["finding_count"], 0)
        self.assertEqual(r["warning_count"], 1)

    def test_clean_output_is_ok(self):
        r = self._run_with("Skills: 1 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 0")
        self.assertEqual(r["verdict"], "OK")
        self.assertEqual(r["finding_count"], 0)

    def test_path_audit_broken_path_is_error(self):
        r = self._run_with("", path_out="BROKEN (1):\n  some/missing/path")
        self.assertEqual(r["verdict"], "ISSUES")
        self.assertEqual(r["findings"][0]["severity"], "ERROR")


class TestPromptMetrics(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pm = _load("prompt-metrics")
        self._orig_metrics = self.pm.METRICS
        self.pm.METRICS = Path(self._tmp.name)

    def tearDown(self):
        self.pm.METRICS = self._orig_metrics
        self._tmp.cleanup()

    def test_measure_returns_summary(self):
        import yaml

        registry = yaml.safe_load(
            (REPO_ROOT / "config" / "workflow-registry.yaml")
            .read_text(encoding="utf-8")
        )["workflows"]
        data = self.pm.measure(registry, [])
        s = data["summary"]
        self.assertGreater(s["prompts"], 0)
        self.assertGreater(s["total_chars"], 0)
        # 前缀稳定：同工作流不同输入静态前缀一致
        self.assertEqual(
            s["prefix_stable_count"],
            len(registry),
        )

    def test_main_records_json(self):
        sys.argv = ["prompt-metrics.py", "--date", "2099-01-01"]
        rc = self.pm.main()
        self.assertEqual(rc, 0)
        target = self.pm.METRICS / "prompt-2099-01-01.json"
        self.assertTrue(target.exists())
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertIn("summary", data)
        self.assertIn("rows", data)


class TestPromptNoDanglingExtensionPaths(unittest.TestCase):
    """提示词不注入悬空 extensions 路径（2026-08-25 用户诉求）。

    extensions 仓缺失时，生成提示词不得包含 `extensions/<name>` 悬空引用；
    存在的能力（skills/...）正常保留绝对路径。
    """

    def setUp(self):
        self.builder = _load_prompt_builder()

    def test_dangling_extension_caps_skipped(self):
        import re

        for wf in ("prepare", "spec", "develop"):
            prompt = self.builder.build(wf, {})
            # 设计意图（已确认）：已存在的扩展以解析后的绝对路径形式注入
            # （如 /mnt/.../extensions/<name>）。本测试只拦截「悬空相对引用」泄漏
            # （未解析为绝对路径的裸 `extensions/<name>`）。负向后行（路径分隔符）
            # 确保已解析绝对路径里的 `extensions/<name>` 子串（前面是 `/` 或 `\`）
            # 不被误判——只有裸相对引用才会命中。
            dangling = re.findall(
                r"(?<![\\/])extensions/[a-zA-Z0-9_-]+",
                prompt,
            )
            self.assertEqual(
                dangling,
                [],
                f"{wf}: dangling extensions refs injected: {dangling}",
            )

    def test_existing_skill_path_resolved_absolute(self):
        # wayfinder 注册于 skills/（ai-system 内，存在）→ 保留绝对路径
        prompt = self.builder.build("prepare", {})
        self.assertIn(
            "/skills/wayfinder",
            prompt,
        )

    def test_resolve_ref_none_when_missing(self):
        # _resolve_ref 对不存在的引用返回 None（不返回悬空相对路径）
        missing = self.builder._resolve_ref(
            "extensions/no-such-extension-dir"
        )
        self.assertIsNone(missing)

    def test_resolve_ref_absolute_when_exists(self):
        existing = self.builder._resolve_ref(
            "skills/wayfinder"
        )
        self.assertTrue(existing)
        self.assertNotIn("extensions/", existing)
        self.assertTrue(existing.startswith("/"))


def _load_prompt_builder():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "prompt_builder",
        REPO_ROOT / "cli" / "services" / "prompt_builder.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(REPO_ROOT / "cli"))
    spec.loader.exec_module(mod)
    return mod.PromptBuilder()


if __name__ == "__main__":
    unittest.main()
