#!/usr/bin/env python3
"""P119 W3：`aic evidence-pin` 测试。

Run:
    python3 -m unittest cli.tests.test_evidence_pin
"""

import hashlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))


def _load_evidence_pin():
    path = REPO_ROOT / "tools" / "evidence-pin.py"
    spec = importlib.util.spec_from_file_location("evidence_pin", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evidence_pin = _load_evidence_pin()


def _git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {result.stderr}")
    return result.stdout.strip()


def _init_repo(path):
    """建一个带两个 commit 的仓库，返回 (first_sha, content1)。"""
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "config", "user.email", "t@example.com")
    _git(path, "config", "user.name", "tester")
    content = b"alpha\nbeta\ngamma\n"
    (path / "f.txt").write_bytes(content)
    _git(path, "add", "f.txt")
    _git(path, "commit", "-q", "-m", "first")
    first = _git(path, "rev-parse", "HEAD")
    (path / "f.txt").write_bytes(b"alpha2\n")
    _git(path, "add", "f.txt")
    _git(path, "commit", "-q", "-m", "second")
    return first, content


class EvidencePinTestBase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.first_sha, self.first_content = _init_repo(self.repo)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = evidence_pin.main(argv)
        return code, out.getvalue(), err.getvalue()


class TestEvidencePinShow(EvidencePinTestBase):

    def test_show_outputs_sha256_and_first_lines(self):
        code, out, err = self.run_cli(
            ["show", self.first_sha, "f.txt", "--repo", str(self.repo),
             "--lines", "2"]
        )
        self.assertEqual(code, 0, err)
        digest = hashlib.sha256(self.first_content).hexdigest()
        self.assertIn(f"sha256: {digest}", out)
        self.assertIn(f"sha: {self.first_sha}", out)
        self.assertIn("bytes: 17", out)
        self.assertIn("lines: 3", out)
        self.assertIn("alpha", out)
        self.assertIn("beta", out)
        self.assertNotIn("gamma", out)

    def test_show_works_for_any_commit_not_only_head(self):
        code, out, err = self.run_cli(
            ["show", self.first_sha, "f.txt", "--repo", str(self.repo),
             "--lines", "0"]
        )
        self.assertEqual(code, 0, err)
        self.assertIn(f"sha256: {hashlib.sha256(self.first_content).hexdigest()}", out)
        self.assertNotIn("alpha", out)

    def test_show_rejects_missing_path(self):
        code, out, err = self.run_cli(
            ["show", self.first_sha, "missing.txt", "--repo", str(self.repo)]
        )
        self.assertEqual(code, 2)
        self.assertIn("ERROR", err)
        self.assertIn("missing.txt", err)
        self.assertEqual(out, "")

    def test_show_works_with_repo_option_from_other_cwd(self):
        result = subprocess.run(
            [
                sys.executable, str(REPO_ROOT / "cli" / "main.py"),
                "evidence-pin", "show", self.first_sha, "f.txt",
                "--repo", str(self.repo), "--lines", "1",
            ],
            capture_output=True, text=True, cwd=str(REPO_ROOT),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            f"sha256: {hashlib.sha256(self.first_content).hexdigest()}",
            result.stdout,
        )

    def test_show_rejects_non_repo(self):
        not_repo = Path(self.tmp.name) / "not-repo"
        not_repo.mkdir()
        code, out, err = self.run_cli(
            ["show", self.first_sha, "f.txt", "--repo", str(not_repo)]
        )
        self.assertEqual(code, 2)
        self.assertIn("not a git repository", err)


class TestEvidencePinCheckout(EvidencePinTestBase):

    def test_checkout_creates_clean_detached_worktree(self):
        wt = Path(self.tmp.name) / "wt"
        code, out, err = self.run_cli(
            ["checkout", self.first_sha, "--repo", str(self.repo),
             "--dir", str(wt)]
        )
        self.assertEqual(code, 0, err)
        self.assertIn(f"worktree: {wt}", out)
        self.assertIn(f"HEAD: {self.first_sha}", out)
        self.assertEqual(_git(wt, "rev-parse", "HEAD"), self.first_sha)
        self.assertEqual(_git(wt, "status", "--porcelain"), "")
        # detached HEAD：symbolic-ref 应失败
        symbolic = subprocess.run(
            ["git", "-C", str(wt), "symbolic-ref", "-q", "HEAD"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(symbolic.returncode, 0)
        self.assertEqual(
            (wt / "f.txt").read_bytes(), self.first_content
        )

    def test_checkout_refuses_existing_dir(self):
        wt = Path(self.tmp.name) / "wt-exists"
        wt.mkdir()
        code, out, err = self.run_cli(
            ["checkout", self.first_sha, "--repo", str(self.repo),
             "--dir", str(wt)]
        )
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)

    def test_checkout_without_dir_uses_temp_dir(self):
        code, out, err = self.run_cli(
            ["checkout", self.first_sha, "--repo", str(self.repo)]
        )
        self.assertEqual(code, 0, err)
        wt = None
        for line in out.splitlines():
            if "worktree: " in line:
                wt = Path(line.split("worktree: ", 1)[1].strip())
        self.assertIsNotNone(wt)
        self.addCleanup(
            lambda: subprocess.run(
                ["git", "-C", str(self.repo), "worktree", "remove", "--force",
                 str(wt)],
                capture_output=True, text=True,
            )
        )
        self.assertTrue(wt.exists())
        self.assertEqual(_git(wt, "rev-parse", "HEAD"), self.first_sha)
        self.assertTrue((wt / "f.txt").exists())


class TestEvidencePinCleanup(EvidencePinTestBase):

    def _checkout(self, name="wt"):
        wt = Path(self.tmp.name) / name
        code, _out, err = self.run_cli(
            ["checkout", self.first_sha, "--repo", str(self.repo),
             "--dir", str(wt)]
        )
        self.assertEqual(code, 0, err)
        return wt

    def test_cleanup_refuses_dirty_worktree_without_force(self):
        wt = self._checkout()
        (wt / "dirty.txt").write_text("x\n", encoding="utf-8")
        code, out, err = self.run_cli(
            ["cleanup", str(wt), "--repo", str(self.repo)]
        )
        self.assertEqual(code, 2)
        self.assertIn("--force", err)
        self.assertIn("dirty.txt", err)
        self.assertTrue(wt.exists())

    def test_cleanup_force_removes_dirty_worktree_and_echoes_contents(self):
        wt = self._checkout()
        (wt / "dirty.txt").write_text("x\n", encoding="utf-8")
        code, out, err = self.run_cli(
            ["cleanup", str(wt), "--repo", str(self.repo), "--force"]
        )
        self.assertEqual(code, 0, err)
        self.assertIn("dirty worktree contents to be removed:", out)
        self.assertIn("dirty.txt", out)
        self.assertFalse(wt.exists())

    def test_cleanup_clean_worktree(self):
        wt = self._checkout()
        code, out, err = self.run_cli(
            ["cleanup", str(wt), "--repo", str(self.repo)]
        )
        self.assertEqual(code, 0, err)
        self.assertFalse(wt.exists())

    def test_cleanup_derives_repo_from_worktree_without_repo_option(self):
        wt = self._checkout()
        # 不传 --repo：默认从 worktree 反推仓（cwd 可在别处）
        code, out, err = self.run_cli(["cleanup", str(wt)])
        self.assertEqual(code, 0, err)
        self.assertFalse(wt.exists())

    def test_cleanup_rejects_missing_dir(self):
        code, _out, err = self.run_cli(
            ["cleanup", str(Path(self.tmp.name) / "no-such"), "--repo",
             str(self.repo)]
        )
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)


if __name__ == "__main__":
    unittest.main()
