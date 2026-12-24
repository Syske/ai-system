#!/usr/bin/env python3
"""P119 W1：`aic run-log draft` 测试。

Run:
    python3 -m unittest cli.tests.test_run_log_cli
"""

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import run_log  # noqa: E402
from cli.services import run_log_cli  # noqa: E402

NOW = datetime(2026, 12, 24, 10, 0, 0)


def _git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {result.stderr}")
    return result.stdout.strip()


def _init_repo(path):
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "config", "user.email", "t@example.com")
    _git(path, "config", "user.name", "tester")
    (path / "a.txt").write_text("a1\n", encoding="utf-8")
    _git(path, "add", "a.txt")
    _git(path, "commit", "-q", "-m", "base")
    return _git(path, "rev-parse", "HEAD")


class RunLogCliTestBase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.ai_root = self.workspace / "ai-system"
        self.ai_root.mkdir(parents=True)
        self.repo = Path(self.tmp.name) / "repo"
        self.base_sha = _init_repo(self.repo)

    def start(self, **kwargs):
        params = {
            "kind": "workflow",
            "name": "review",
            "workspace_root": self.workspace,
            "ai_system_root": self.ai_root,
            "now": NOW,
        }
        params.update(kwargs)
        return run_log.start_run(**params)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = run_log_cli.main(argv)
        return code, out.getvalue(), err.getvalue()


class TestRunLogDraft(RunLogCliTestBase):

    def test_skeleton_has_required_sections_and_run_id_line(self):
        run = self.start()
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo)]
        )
        self.assertEqual(code, 0, err)
        section_lines = {line.strip() for line in out.splitlines()}
        for section in run_log.REQUIRED_SECTIONS:
            self.assertIn(section, section_lines)
        run_id_lines = [
            line for line in out.splitlines()
            if run_log._RUN_ID_LINE_RE.fullmatch(line.strip())
        ]
        self.assertEqual(len(run_id_lines), 1)
        self.assertEqual(
            run_log._RUN_ID_LINE_RE.fullmatch(run_id_lines[0].strip()).group(1),
            run.run_id,
        )

    def test_dry_run_does_not_write_file(self):
        self.start()
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo), "--dry-run"]
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(out.strip())
        self.assertFalse((self.workspace / "logs").exists())

    def test_write_creates_default_named_log_scanned_by_run_logs(self):
        run = self.start()
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo), "--write"]
        )
        self.assertEqual(code, 0, err)
        logs_dir = self.workspace / "logs"
        files = list(logs_dir.glob("*.md"))
        self.assertEqual(len(files), 1)
        path = files[0]
        self.assertTrue(path.name.startswith("review-"))
        self.assertRegex(path.name, r"^review-\d{8}-\d{6}\.md$")
        # 文件名前缀必须能被 run_logs 主链前缀扫描到
        from tools.checks.run_logs import main_chain_logs
        self.assertIn(path, main_chain_logs(logs_dir))
        text = path.read_text(encoding="utf-8")
        self.assertIn(f"- Run ID: `{run.run_id}`", text)

    def test_write_refuses_to_overwrite_existing_file(self):
        self.start()
        target = Path(self.tmp.name) / "out" / "draft.md"
        code, _out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo), "--write", str(target)]
        )
        self.assertEqual(code, 0, err)
        original = target.read_text(encoding="utf-8")
        target.write_text("keep me\n", encoding="utf-8")
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo), "--write", str(target)]
        )
        self.assertEqual(code, 2)
        self.assertIn("refuse to overwrite", err)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep me\n")
        self.assertNotEqual(original, "keep me\n")

    def test_write_after_check_diagnostic_complete(self):
        run = self.start()
        target = self.workspace / "logs" / f"{run.run_id}.md"
        code, _out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo), "--write", str(target)]
        )
        self.assertEqual(code, 0, err)
        check = run_log.check_diagnostic(run)
        self.assertEqual(check.status, "complete")

    def test_git_derivation_includes_uncommitted_and_committed_added(self):
        self.start()
        # 提交新增 b.txt（相对 base 是 A），再制造未提交修改与未跟踪新增
        (self.repo / "b.txt").write_text("b\n", encoding="utf-8")
        _git(self.repo, "add", "b.txt")
        _git(self.repo, "commit", "-q", "-m", "add b")
        (self.repo / "a.txt").write_text("a2\n", encoding="utf-8")
        (self.repo / "c.txt").write_text("c\n", encoding="utf-8")
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo), "--base", self.base_sha]
        )
        self.assertEqual(code, 0, err)
        modified_part = out.split("## 修改文件", 1)[1].split("## 新建文件", 1)[0]
        added_part = out.split("## 新建文件", 1)[1].split("## 偏差 (L1/L2)", 1)[0]
        self.assertIn("- M a.txt", modified_part)
        self.assertIn("- A b.txt", modified_part)
        self.assertIn("- A b.txt", added_part)
        self.assertIn("- ?? c.txt", added_part)

    def test_default_base_is_head_without_upstream(self):
        self.start()
        (self.repo / "b.txt").write_text("b\n", encoding="utf-8")
        _git(self.repo, "add", "b.txt")
        _git(self.repo, "commit", "-q", "-m", "add b")
        (self.repo / "a.txt").write_text("a2\n", encoding="utf-8")
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo)]
        )
        self.assertEqual(code, 0, err)
        modified_part = out.split("## 修改文件", 1)[1].split("## 新建文件", 1)[0]
        self.assertIn("- M a.txt", modified_part)
        self.assertNotIn("b.txt", modified_part)

    def test_draft_requires_git_repo(self):
        self.start()
        not_repo = Path(self.tmp.name) / "not-repo"
        not_repo.mkdir()
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(not_repo)]
        )
        self.assertEqual(code, 2)
        self.assertIn("not a git repository", err)
        self.assertEqual(out, "")

    def test_draft_fails_without_any_run(self):
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo)]
        )
        self.assertEqual(code, 2)
        self.assertIn("no run log found", err)

    def test_draft_picks_latest_run_file(self):
        first = self.start()
        second = self.start(name="verify")
        code, out, err = self.run_cli(
            ["draft", "--workspace", str(self.workspace),
             "--repo", str(self.repo)]
        )
        self.assertEqual(code, 0, err)
        self.assertIn(f"- Run ID: `{second.run_id}`", out)
        self.assertNotIn(first.run_id, out)

    def test_default_output_path_format(self):
        path = run_log_cli.default_output_path(
            self.workspace, "review", NOW
        )
        self.assertEqual(
            path, self.workspace / "logs" / "review-20261224-100000.md"
        )

    def test_build_skeleton_deterministic(self):
        content = run_log_cli.build_skeleton(
            "run-123", "review", project_id="p1", task_id="T-001",
            modified=["- M a.txt"], added=["- ?? c.txt"], now=NOW,
        )
        self.assertIn("# review 运行诊断 — 2026-12-24 10:00", content)
        self.assertIn("- Run ID: `run-123`", content)
        self.assertIn("- Project: `p1`", content)
        self.assertIn("- Task: `T-001`", content)
        self.assertIn("- M a.txt", content)
        self.assertIn("- ?? c.txt", content)

    def test_cli_dispatch_via_main(self):
        run = self.start()
        result = subprocess.run(
            [
                sys.executable, str(REPO_ROOT / "cli" / "main.py"),
                "run-log", "draft", "--workspace", str(self.workspace),
                "--repo", str(self.repo),
            ],
            capture_output=True, text=True, cwd=str(REPO_ROOT),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"- Run ID: `{run.run_id}`", result.stdout)


if __name__ == "__main__":
    unittest.main()
