#!/usr/bin/env python3
"""P91 issue pointer check —— 四态判定 / Q4 命令边界 / 真实注册表守卫。

契约：`reports/proposals/P91-ISSUE-POINTER-REFERENCE-FRAME.md` §9
（完备 = 仓库+提交号 → 有效；过渡 = 仓库+worktree/分支 → warn；不足 → warn；
违反 → error；未覆盖与无法判定为独立诊断计数，不映射 warn/error）。

每个样例对应一条冻结规则；语义改动必须连同本文件一并评审。

Run:
    python -m unittest cli/tests/test_issue_pointers.py
"""

import contextlib
import io
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from checks.base import Checker                # noqa: E402
from checks import issue_pointers              # noqa: E402


def _git(repo, *args):
    subprocess.run(
        ["git", *args], cwd=str(repo), check=True,
        capture_output=True, text=True,
    )


class WorkspaceFixture:
    """临时 ai-workspace：ws_root/ai-system（检测根）+ projects/ + workspaces/。"""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws_root = Path(self._tmp.name)
        self.root = self.ws_root / "ai-system"
        (self.root / "reports").mkdir(parents=True)

    def cleanup(self):
        self._tmp.cleanup()

    def _commit(self, repo, files):
        for rel, content in files.items():
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "-c", "user.email=t@t", "-c", "user.name=t",
             "-c", "commit.gpgsign=false", "commit", "-q", "-m", "seed")

    def head(self, repo):
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(repo),
            capture_output=True, text=True, check=True,
        ).stdout.strip()

    def add_repo(self, name, files=None):
        repo = self.ws_root / "projects" / name
        repo.mkdir(parents=True)
        _git(repo, "init", "-q", "-b", "main")
        self._commit(repo, files or {"README.md": "seed\n"})
        return repo, self.head(repo)

    def add_worktree(self, repo, branch, ws_id="demo"):
        wt = (self.ws_root / "workspaces" / ws_id / "worktrees"
              / f"{repo.name}-{branch}")
        wt.parent.mkdir(parents=True)
        _git(repo, "worktree", "add", "-b", branch, str(wt))
        return wt

    def write_registry(self, records):
        body = "\n".join(records) + "\n"
        (self.root / "reports" / "ISSUES.md").write_text(
            body, encoding="utf-8")

    def run_check(self):
        checker = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            issue_pointers.check_issue_pointers(
                checker, root=self.root, ws_root=self.ws_root)
        return checker, buf.getvalue()


def record(rid, source, evidence):
    return (
        f"## {rid} — symptom\n\n"
        "| Field | Value |\n"
        "|---|---|\n"
        f"| Source | {source} |\n"
        f"| Evidence | {evidence} |\n"
    )


VALID_SOURCE = "review（`ai-system/reports/ISSUES.md`）"


class TestCompleteLocator(unittest.TestCase):

    def setUp(self):
        self.fx = WorkspaceFixture()
        repo, _ = self.fx.add_repo("acme")
        wt = self.fx.add_worktree(repo, "feat-x")
        self.fx._commit(wt, {"src/App.java": "class App {}\n"})
        self.sha = self.fx.head(wt)
        self.wt_rel = "workspaces/demo/worktrees/acme-feat-x"

    def tearDown(self):
        self.fx.cleanup()

    def test_repository_plus_commit_passes(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"**修复提交**：`acme` 仓库 · worktree `{self.wt_rel}/` · "
            f"分支 `feat-x` · 提交 `{self.sha}`（`src/App.java:1`）",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("records=1", info)
        self.assertIn("covered=2", info)
        self.assertIn("uncovered=0", info)
        self.assertIn("unverifiable=0", info)

    def test_commit_verifies_in_main_checkout_too(self):
        # 提交号在声明仓库的任一 checkout（projects/<repo> 或 worktree）可解析。
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"仓库 `acme` · 提交 `{self.sha}`",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("unverifiable=0", info)


class TestGradedStates(unittest.TestCase):

    def setUp(self):
        self.fx = WorkspaceFixture()
        repo, _ = self.fx.add_repo("acme")
        wt = self.fx.add_worktree(repo, "feat-x")
        self.wt_rel = "workspaces/demo/worktrees/acme-feat-x"
        self.wt = wt

    def tearDown(self):
        self.fx.cleanup()

    def test_transitional_locator_warns(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"仓库 `acme` · worktree `{self.wt_rel}/` · 分支 `feat-x`",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual(1, len(checker.warnings))
        self.assertIn("transitional locator —", checker.warnings[0])

    def test_repository_only_is_insufficient(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE, "仓库 `acme`",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual(1, len(checker.warnings))
        self.assertIn("insufficient locator —", checker.warnings[0])

    def test_internal_frame_is_violation(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "复现见 `reports/proposals/P87-ENVIRONMENT-CONTEXT-ATTRIBUTION.md`",
        )])
        checker, _ = self.fx.run_check()
        self.assertTrue(any(
            "root-frame violation" in e for e in checker.errors))

    def test_missing_root_path_is_violation(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "证据 `ai-system/reports/does-not-exist.md`",
        )])
        checker, _ = self.fx.run_check()
        self.assertTrue(any("path not found" in e for e in checker.errors))

    def test_commit_without_repository_warns(self):
        repo, _ = self.fx.add_repo("beta")
        sha = self.fx.head(repo)
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE, f"提交 `{sha}`",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertTrue(any(
            "lacks a declared repository" in w for w in checker.warnings))

    def test_missing_commit_in_existing_repo_is_violation(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "仓库 `acme` · 提交 `deadbeef1`",
        )])
        checker, _ = self.fx.run_check()
        self.assertTrue(any(
            "not verifiable" in e for e in checker.errors))

    def test_unresolvable_checkout_is_undecidable(self):
        # 声明仓库在任何已知位置都无 checkout → 环境不可核验，不判 error。
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "仓库 `ghost` · 提交 `deadbeef1`",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("unverifiable=1", info)


class TestRepoOwnership(unittest.TestCase):
    """M2 围栏：提交必须验证在**所声明仓库**的 checkout，而非任意 checkout。"""

    def setUp(self):
        self.fx = WorkspaceFixture()
        repo, _ = self.fx.add_repo("acme")
        wt = self.fx.add_worktree(repo, "feat-x")
        self.fx._commit(wt, {"src/App.java": "class App {}\n"})
        self.sha = self.fx.head(wt)
        self.fx.add_repo("other")
        self.wt_rel = "workspaces/demo/worktrees/acme-feat-x"

    def tearDown(self):
        self.fx.cleanup()

    def test_commit_in_other_worktree_does_not_satisfy_declared_repo(self):
        # worktree 归属 acme；声明仓库为 other；提交只在 acme 存在 → error。
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"仓库 `other` · worktree `{self.wt_rel}/` · 提交 `{self.sha}`",
        )])
        checker, _ = self.fx.run_check()
        self.assertTrue(any(
            "not verifiable" in e for e in checker.errors))

    def test_matching_repo_passes(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"仓库 `acme` · worktree `{self.wt_rel}/` · 提交 `{self.sha}`",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("unverifiable=0", info)


class TestWorktreeRelativePath(unittest.TestCase):

    def setUp(self):
        self.fx = WorkspaceFixture()
        repo, _ = self.fx.add_repo("acme")
        wt = self.fx.add_worktree(repo, "feat-x")
        self.fx._commit(wt, {"src/App.java": "class App {}\n"})
        self.sha = self.fx.head(wt)
        self.wt_rel = "workspaces/demo/worktrees/acme-feat-x"

    def tearDown(self):
        self.fx.cleanup()

    def test_existing_relative_path_in_declared_worktree_passes(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"仓库 `acme` · worktree `{self.wt_rel}/` · "
            f"提交 `{self.sha}`；`src/App.java:1`",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)

    def test_missing_relative_path_in_declared_worktree_is_violation(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            f"仓库 `acme` · worktree `{self.wt_rel}/`；`src/Gone.java`",
        )])
        checker, _ = self.fx.run_check()
        self.assertTrue(any(
            "declared worktree" in e for e in checker.errors))

    def test_relative_path_without_declared_worktree_is_undecidable(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE, "`src/App.java:1`",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("unverifiable=1", info)


class TestLineRangeAnchor(unittest.TestCase):
    """行区间锚点 `:start,end` 与单行 `:line` 必须等价解析（2026-10-18）。

    缺陷背景：`ANCHOR = r":\\d+$"` 只剥离单行锚点，`file.md:107,624`
    剥离后仍带 `:107,624` → 文件明明存在却判 `path not found`（ERROR）。
    症状是**引用越精确越被判违规**，会反向训练作者删掉行号。
    """

    def setUp(self):
        self.fx = WorkspaceFixture()
        self.fx.add_repo("acme")
        target = self.fx.ws_root / "workspaces" / "demo" / "contracts.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("a\nb\nc\n", encoding="utf-8")
        self.rel = "workspaces/demo/contracts.md"

    def tearDown(self):
        self.fx.cleanup()

    def test_line_range_anchor_resolves(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE, f"`{self.rel}:1,2`",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)

    def test_single_line_anchor_still_resolves(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE, f"`{self.rel}:2`",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)

    def test_missing_file_with_range_anchor_still_errors(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "`workspaces/demo/gone.md:1,2`",
        )])
        checker, _ = self.fx.run_check()
        self.assertTrue(any("path not found" in e for e in checker.errors))


class TestCommandBoundary(unittest.TestCase):
    """Q4：命令文本不是指针；仅反引号内根帧候选进入路径解析。"""

    def setUp(self):
        self.fx = WorkspaceFixture()
        self.fx.add_repo("acme")

    def tearDown(self):
        self.fx.cleanup()

    def test_command_arguments_are_not_pointers(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "`python3 -m unittest discover -s cli/tests -p 'test_x.py'`；"
            "`PYTHONPATH=tools`",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("uncovered=1", info)

    def test_root_frame_token_inside_command_is_resolved(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "`grep -nE 'x' ai-system/reports/ISSUES.md` 零命中",
        )])
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)

    def test_plain_prose_slash_is_not_a_pointer(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "详见 foo/bar 与 src/App.java 处（未以反引号包裹 → 不进入解析）",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertIn("uncovered=1", info)


class TestUncoveredEvidenceAndParsing(unittest.TestCase):

    def setUp(self):
        self.fx = WorkspaceFixture()

    def tearDown(self):
        self.fx.cleanup()

    def test_evidence_without_pointers_is_uncovered(self):
        self.fx.write_registry([record(
            "ISSUE-20260101-01", VALID_SOURCE,
            "`Ran 13 tests` / `FAILED (errors=1)`（2026-01-01 实测复现）",
        )])
        checker, info = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        self.assertIn("covered=1", info)
        self.assertIn("uncovered=1", info)

    def test_escaped_pipe_and_extra_rows_parsed(self):
        text = (
            "## ISSUE-20260101-01 — x\n\n"
            "| Field | Value |\n"
            "|---|---|\n"
            "| Source | `ai-system/reports/ISSUES.md` |\n"
            "| Evidence | 命令 `grep -nE 'a\\|b' x.md` 零命中 |\n"
            "| Target | `tooling: x` |\n"
        )
        records = issue_pointers._parse_records(text)
        self.assertEqual(1, len(records))
        self.assertEqual("ISSUE-20260101-01", records[0]["id"])
        fields = dict(records[0]["fields"])
        self.assertEqual({"source", "evidence"}, set(fields))
        self.assertIn("a\\|b", fields["evidence"])

    def test_missing_registry_skips_with_warning(self):
        checker, _ = self.fx.run_check()
        self.assertEqual([], checker.errors)
        self.assertTrue(any(
            "skipped" in w for w in checker.warnings))


class TestRealRegistry(unittest.TestCase):

    def test_current_registry_has_no_findings(self):
        checker = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            issue_pointers.check_issue_pointers_repo(checker)
        info = buf.getvalue()
        text = (REPO_ROOT / "reports" / "ISSUES.md").read_text(
            encoding="utf-8")
        headings = [
            line for line in text.splitlines()
            if line.startswith("## ISSUE-")
        ]
        self.assertEqual([], checker.errors)
        self.assertEqual([], checker.warnings)
        # 防假绿：解析出的记录数与真实标题数一致，每个记录两个检测字段。
        self.assertIn(f"records={len(headings)}", info)
        self.assertIn(f"fields={2 * len(headings)}", info)
        # uncovered 是内容相关的诊断计数（当前 2 = 1 个无指针记录 + 1 个 Source
        # 字段只写文字、未带反引号路径的记录）。数值随注册表内容变化，新增记录
        # 时须同步；保留精确值是为让解析能力的变化可见。
        self.assertIn("uncovered=2", info)
        # unverifiable 是**诊断计数**，不是 finding（P91 §docstring：未覆盖与
        # 无法判定为独立计数，不映射 warn/error）。当前值 4 = 3 处相对代码证据
        # （tasks/cards、mapper XML、省略号形式的 contracts）+ 1 处省略号形式的
        # completion-report；其中 mapper XML 位于未在本机检出的分支上，结构上
        # 不可判定。断言精确值仍是必要的：它把「指针解析能力」的变化暴露出来，
        # 但数值随注册表内容变化，登记新证据时须同步（2026-10-18）。
        # P112：可达性腿在无工作区环境下 SKIP，其计数不应出现在仓库腿输出中。
        self.assertNotIn("unverifiable=", info)

    def test_reachability_leg_is_clean_or_skipped(self):
        """P112：可达性腿要么真实执行且 0 error，要么因缺依赖 SKIP（不得假绿）。"""

        checker = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            issue_pointers.check_issue_pointers_reachability(checker)
        self.assertEqual([], checker.errors)
        if checker.skips:
            self.assertIn("workspace roots absent", checker.skips[0][1])
            return
        # P112：诊断计数随机器的工作区内容变化（`unverifiable` 精确断言属
        # P112 明确排除项）。此处只校验「计数被报出且为整数」，真实门禁是
        # 上面的 errors == []——否则 Repository 层无法跨机器移植。
        info = buf.getvalue()
        match = re.search(r"unverifiable=(\d+)", info)
        self.assertIsNotNone(match, info)
        self.assertGreaterEqual(int(match.group(1)), 0)


class TestWiring(unittest.TestCase):

    def test_registered_in_check_aggregate(self):
        aggregate = (REPO_ROOT / "tools" / "checks" / "__init__.py").read_text(
            encoding="utf-8")
        self.assertIn("from .issue_pointers import (", aggregate)
        self.assertIn("check_issue_pointers_repo", aggregate)
        self.assertIn("check_issue_pointers_reachability", aggregate)
        self.assertIn('"issue_pointers"', aggregate)
        entry = (REPO_ROOT / "tools" / "check.py").read_text(encoding="utf-8")
        self.assertIn("issue_pointers", entry)


if __name__ == "__main__":
    unittest.main()
