#!/usr/bin/env python3
"""P112 check.py scope 分层契约测试（Repository / Environment）。

覆盖：
- 34 条检查无遗漏、无重复；4 条混合检查各拆成 repo / environment 两腿；
- scope 选择与默认 all 兼容、非法 scope 拒绝、`--lane` 兼容别名；
- SKIP 语义：不计 error/warn、汇总行带 skipped、整层未执行必须明示；
- cli_tests 的 repo / environment 模块计划：新模块默认进 repo，声明不陈旧，无静默排除；
- issue_pointers 两腿职责分离；
- path-audit 的 repo / cross-root 范围分离（子进程，隔离 fixture）。
"""
import contextlib
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import SCOPES, _entries, run_all  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks import misc  # noqa: E402
from checks.issue_pointers import (  # noqa: E402
    check_issue_pointers_reachability,
    check_issue_pointers_repo,
)
from checks.workflow import discover  # noqa: E402


def _run(scope, entries):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = run_all(scope=scope, entries=entries)
    return code, buf.getvalue()


class TestRegistry(unittest.TestCase):

    def setUp(self):
        self.workflows, self.commands = discover()
        self.entries = _entries(self.workflows, self.commands)

    def test_34_items_are_covered(self):
        self.assertEqual(34, len(self.entries))
        names = [name for name, _ in self.entries]
        self.assertEqual(34, len(set(names)), "检查条目名不得重复")

    def test_repo_scope_covers_every_item(self):
        repo_names = [name for name, legs in self.entries if "repo" in legs]
        self.assertEqual(34, len(repo_names))

    def test_environment_scope_is_only_the_four_split_checks(self):
        b_names = sorted(
            name for name, legs in self.entries if "environment" in legs
        )
        self.assertEqual(
            ["bugfix_modes", "cli_tests", "issue_pointers", "path_audit"],
            b_names,
        )

    def test_every_leg_is_callable(self):
        for name, legs in self.entries:
            for lane, fn in legs.items():
                self.assertIn(lane, ("repo", "environment"), name)
                self.assertTrue(callable(fn), name)

    def test_scopes_constant(self):
        self.assertEqual(("repo", "environment", "all"), SCOPES)


class TestScopeSelection(unittest.TestCase):

    def _entries(self):
        calls = []

        def make(tag, lane):
            def fn(c):
                calls.append((tag, lane))
            return fn

        return [
            ("repo_only", {"repo": make("repo_only", "repo")}),
            ("both", {"repo": make("both", "repo"),
                      "environment": make("both", "environment")}),
        ], calls

    def test_repo_scope_runs_only_repo_legs(self):
        entries, calls = self._entries()
        _run("repo", entries)
        self.assertEqual([("repo_only", "repo"), ("both", "repo")], calls)

    def test_environment_scope_runs_only_environment_legs(self):
        entries, calls = self._entries()
        _run("environment", entries)
        self.assertEqual([("both", "environment")], calls)

    def test_default_all_runs_both(self):
        entries, calls = self._entries()
        _run("all", entries)
        self.assertEqual(
            [("repo_only", "repo"), ("both", "repo"),
             ("both", "environment")], calls
        )

    def test_legacy_lane_alias_maps_to_scope(self):
        entries, calls = self._entries()
        _run("a", entries)
        self.assertEqual([("repo_only", "repo"), ("both", "repo")], calls)
        entries, calls = self._entries()
        _run("b", entries)
        self.assertEqual([("both", "environment")], calls)

    def test_invalid_scope_is_rejected(self):
        entries, _ = self._entries()
        with self.assertRaises(ValueError):
            _run("z", entries)


class TestSkipSemantics(unittest.TestCase):

    def _entries(self, *, skip=True, fail=False):
        def leg(c):
            if skip:
                c.skip("demo", "dependency absent: /nonexistent")
            if fail:
                c.error("boom")
        return [("demo", {"repo": leg})]

    def test_skip_does_not_touch_error_or_warning(self):
        c = Checker()
        c.skip("x", "reason")
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)
        self.assertEqual([("x", "reason")], c.skips)

    def test_skip_keeps_pass_but_reports_count(self):
        code, out = _run("repo", self._entries())
        self.assertEqual(0, code)
        self.assertIn("skipped=1", out)
        self.assertIn("[SKIP] demo: dependency absent: /nonexistent", out)
        self.assertIn("PASS: 0 error(s), 0 warning(s), 1 skipped", out)
        self.assertIn("nothing executed (all dependencies absent)", out)

    def test_real_failure_still_fails(self):
        code, out = _run("a", self._entries(skip=False, fail=True))
        self.assertEqual(1, code)
        self.assertIn("FAIL: 1 error(s)", out)
        self.assertIn("0 skipped", out)

    def test_skip_does_not_mask_failure(self):
        code, out = _run("a", self._entries(skip=True, fail=True))
        self.assertEqual(1, code)
        self.assertIn("FAIL: 1 error(s)", out)
        self.assertIn("1 skipped", out)


class TestCliTestModulePlan(unittest.TestCase):

    def test_new_module_defaults_to_repo_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for name in ("test_alpha", "test_gate_runner"):
                (root / f"{name}.py").write_text("", encoding="utf-8")
            repo_mods, runtime_mods, unclassified, stale = (
                misc._test_module_plan(root)
            )
        # 未在运行时清单中的新模块默认进 A；清单内的模块进 B
        self.assertEqual(["test_alpha"], repo_mods)
        self.assertEqual(["test_gate_runner"], runtime_mods)
        self.assertEqual([], unclassified)
        # 夹具只有 2 个模块 → 其余已声明但未落盘的模块应被报为 stale（不得静默）
        self.assertEqual(
            misc.ENV_DEPENDENT_TEST_MODULES - {"test_gate_runner"},
            set(stale),
        )

    def test_runtime_list_is_declared_and_real(self):
        tests_dir = REPO / "cli" / "tests"
        repo_mods, runtime_mods, unclassified, stale = (
            misc._test_module_plan(tests_dir)
        )
        self.assertEqual([], unclassified, "未分类模块不得存在")
        self.assertEqual([], stale, "运行时清单不得含不存在/拼错的模块")
        self.assertTrue(runtime_mods, "运行时清单不应为空")
        union = set(repo_mods) | set(runtime_mods)
        discovered = {p.stem for p in tests_dir.glob("test_*.py")}
        self.assertEqual(discovered, union, "任何测试模块都不得被静默排除")


class TestIssuePointerLegs(unittest.TestCase):

    def _registry(self, ws_root, tmp):
        root = pathlib.Path(tmp) / "ai-system"
        (root / "reports").mkdir(parents=True)
        (root / "reports" / "ISSUES.md").write_text(
            "## ISSUE-20260101-01 — demo\n\n"
            "| Field | Value |\n|---|---|\n"
            "| Source | `logs/run-20260101-000000.md` |\n"
            "| Evidence | `logs/run-20260101-000000.md` |\n",
            encoding="utf-8",
        )
        return root

    def test_repo_leg_ignores_missing_external_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._registry(pathlib.Path(tmp), tmp)
            c = Checker()
            check_issue_pointers_repo(c, root=root, ws_root=pathlib.Path(tmp))
            self.assertEqual([], c.errors)
            self.assertEqual([], c.skips)

    def test_reachability_leg_reports_missing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._registry(pathlib.Path(tmp), tmp)
            (pathlib.Path(tmp) / "logs").mkdir()
            # 工作区形态：workspaces/ 存在才算依赖齐备（仅 logs/ 不算）
            (pathlib.Path(tmp) / "workspaces").mkdir()
            c = Checker()
            check_issue_pointers_reachability(
                c, root=root, ws_root=pathlib.Path(tmp)
            )
            self.assertTrue(c.errors, "外部目标缺失必须报 error（environment 腿职责）")
            self.assertIn("path not found", c.errors[0])

    def test_reachability_leg_skips_without_workspace_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._registry(pathlib.Path(tmp), tmp)
            c = Checker()
            check_issue_pointers_reachability(
                c, root=root, ws_root=pathlib.Path(tmp)
            )
            self.assertEqual([], c.errors)
            self.assertEqual(1, len(c.skips))
            self.assertIn("workspace roots absent", c.skips[0][1])


class TestPathAuditScope(unittest.TestCase):
    """仓库内引用与跨根引用必须能独立判定。"""

    def _fixture(self, tmp):
        root = pathlib.Path(tmp) / "ai-system"
        (root / "config").mkdir(parents=True)
        # reports/ 在仓库内存在 → reports/... 属仓库内引用；metrics/ 不存在 → 跨根
        (root / "reports").mkdir()
        (root / "config" / "demo.yaml").write_text(
            "a: metrics/exam-20260101.json\n"
            "b: reports/MISSING-REPORT.md\n",
            encoding="utf-8",
        )
        return root

    def _run(self, root, scope):
        out = subprocess.run(
            [sys.executable, str(REPO / "tools" / "path-audit.py"),
             "--repo-root", str(root), "--scope", scope],
            capture_output=True, text=True, timeout=120,
        )
        return out.returncode, out.stdout

    def test_repo_scope_ignores_cross_root_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._fixture(tmp)
            code, out = self._run(root, "repo")
            self.assertIn("scope=repo", out)
            self.assertIn("reports/MISSING-REPORT.md", out)
            self.assertNotIn("metrics/exam-20260101.json", out)
            self.assertEqual(1, code)

    def test_cross_root_scope_ignores_repo_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._fixture(tmp)
            code, out = self._run(root, "cross-root")
            self.assertIn("metrics/exam-20260101.json", out)
            self.assertNotIn("reports/MISSING-REPORT.md", out)
            self.assertEqual(1, code)

    def test_all_scope_keeps_previous_behaviour(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._fixture(tmp)
            code, out = self._run(root, "all")
            self.assertIn("metrics/exam-20260101.json", out)
            self.assertIn("reports/MISSING-REPORT.md", out)
            self.assertEqual(1, code)


class TestArgparseCompat(unittest.TestCase):

    def _run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(REPO / "tools" / "check.py"), *args],
            capture_output=True, text=True, timeout=120,
        )

    def test_invalid_scope_exits_2(self):
        out = self._run_cli("--scope=z")
        self.assertEqual(2, out.returncode, out.stderr[-400:])

    def test_legacy_invalid_lane_exits_2(self):
        out = self._run_cli("--lane=z")
        self.assertEqual(2, out.returncode, out.stderr[-400:])

    def test_scope_and_lane_are_mutually_exclusive(self):
        out = self._run_cli("--scope=repo", "--lane=a")
        self.assertEqual(2, out.returncode, out.stderr[-400:])

    def test_scope_and_lane_documented(self):
        out = self._run_cli("--help")
        self.assertEqual(0, out.returncode)
        self.assertIn("--scope", out.stdout)
        self.assertIn("--lane", out.stdout)


if __name__ == "__main__":
    unittest.main()
