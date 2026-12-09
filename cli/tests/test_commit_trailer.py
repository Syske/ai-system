#!/usr/bin/env python3
"""t51：commit-msg 钩子 + commit_trailer 检查项测试。

覆盖：
- 消息解析：有/无 trailer、键名大小写、多行正文、空值不算；
- 豁免规则：merge / revert / [skip-trailer]；
- 临时 git 仓计数：ref..HEAD 区间缺 trailer 数；
- 安装脚本幂等 + 外来源 hook 备份；
- 端到端：缺 trailer 的提交被钩子拒绝，补 trailer 后通过；
- 检查项集成：真实仓 report-only（无 error），且 temp 仓命中 n/m。
"""

import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import commit_trailer as ct  # noqa: E402
from checks.base import Checker  # noqa: E402

HOOK = REPO / "tools" / "git-hooks" / "commit-msg"
INSTALLER = REPO / "tools" / "install-git-hooks.py"


def _load_installer():
    spec = importlib.util.spec_from_file_location("install_git_hooks", INSTALLER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo, args, env=None):
    return subprocess.run(
        ["git", "-C", str(repo)] + list(args),
        capture_output=True, text=True, env=env,
    )


def _env():
    env = os.environ.copy()
    for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        env[key] = "t51"
    for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        env[key] = "t51@example.com"
    return env


class _RepoCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        _git(self.repo, ["init", "-q"])
        self.env = _env()

    def tearDown(self):
        self._tmp.cleanup()

    def commit(self, message, extra=()):
        # 每次写入不同内容，保证有可提交的变更
        counter = len(list(self.repo.glob("f*.txt")))
        (self.repo / f"f{counter}.txt").write_text(message, encoding="utf-8")
        _git(self.repo, ["add", "-A"], env=self.env)
        return _git(self.repo, ["commit", "-m", message, *extra], env=self.env)


class TestMessageParsing(unittest.TestCase):
    def test_has_trailer(self):
        self.assertTrue(ct.has_trailer("feat: x\n\nAic-Run-Id: abc123"))
        self.assertFalse(ct.has_trailer("feat: x\n\nbody without trailer"))
        self.assertFalse(ct.has_trailer("Aic-Run-Id:\n"))  # 空值不算
        self.assertTrue(ct.has_trailer("feat: x\n\n  aic-run-id: abc"))  # 大小写+缩进
        self.assertTrue(
            ct.has_trailer("feat: x\n\nline1\nline2\nAic-Run-Id: r-1\n")
        )

    def test_is_exempt(self):
        self.assertTrue(ct.is_exempt("Merge branch 'main' into dev"))
        self.assertTrue(ct.is_exempt('Revert "feat: x"\n\nThis reverts commit abc.'))
        self.assertTrue(ct.is_exempt("feat: x\n\n[skip-trailer]"))
        self.assertFalse(ct.is_exempt("feat: x\n\nnormal body"))

    def test_subject_skips_comments_and_blanks(self):
        msg = "# comment\n\nfeat: real subject\n\nbody"
        self.assertEqual("feat: real subject", ct._subject(msg))


class TestTempRepoCounting(_RepoCase):
    def test_counts_missing_in_range(self):
        self.commit("chore: base\n\nAic-Run-Id: base-1")  # 有 trailer 的基线
        base = _git(self.repo, ["rev-parse", "HEAD"]).stdout.strip()
        for i in range(3):
            self.commit(f"feat: change {i}")
        missing, total = ct.count_missing(self.repo, base)
        self.assertEqual((3, 3), (missing, total))

    def test_exempt_commits_not_counted(self):
        self.commit("chore: base\n\nAic-Run-Id: base-1")
        base = _git(self.repo, ["rev-parse", "HEAD"]).stdout.strip()
        self.commit("feat: with trailer\n\nAic-Run-Id: r-9")
        self.commit("feat: x\n\n[skip-trailer]")
        missing, total = ct.count_missing(self.repo, base)
        self.assertEqual((0, 2), (missing, total))


class TestHookBehavior(_RepoCase):
    def _run_hook(self, message, env_extra=None):
        msg_file = self.tmp / "MSG"
        msg_file.write_text(message, encoding="utf-8")
        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            ["bash", str(HOOK), str(msg_file)],
            cwd=str(self.repo), capture_output=True, text=True, env=env,
        )

    def test_rejects_missing_trailer_with_hint(self):
        r = self._run_hook("feat: x\n")
        self.assertEqual(1, r.returncode)
        self.assertIn("Aic-Run-Id", r.stderr)
        self.assertIn("run-log.py trailer", r.stderr)

    def test_passes_with_trailer(self):
        self.assertEqual(0, self._run_hook("feat: x\n\nAic-Run-Id: abc\n").returncode)

    def test_empty_value_rejected(self):
        self.assertEqual(1, self._run_hook("feat: x\n\nAic-Run-Id:\n").returncode)

    def test_skip_env_and_markers(self):
        self.assertEqual(
            0, self._run_hook("feat: x\n", {"AIC_SKIP_TRAILER": "1"}).returncode
        )
        self.assertEqual(0, self._run_hook("Merge branch 'a'\n").returncode)
        self.assertEqual(0, self._run_hook('Revert "feat: x"\n').returncode)
        self.assertEqual(0, self._run_hook("feat: x\n\n[skip-trailer]\n").returncode)

    def test_merge_head_file_exempts(self):
        (self.repo / ".git" / "MERGE_HEAD").write_text("deadbeef\n", encoding="utf-8")
        try:
            self.assertEqual(0, self._run_hook("feat: x\n").returncode)
        finally:
            (self.repo / ".git" / "MERGE_HEAD").unlink()


class TestInstallIdempotent(_RepoCase):
    def test_install_then_idempotent(self):
        mod = _load_installer()
        status, target, backup = mod.install(self.repo)
        self.assertEqual("installed", status)
        self.assertIsNone(backup)
        self.assertTrue(target.is_file())
        self.assertTrue(os.access(target, os.X_OK))
        data = target.read_bytes()
        # 第二次：内容一致 → unchanged，不重写
        status2, target2, backup2 = mod.install(self.repo)
        self.assertEqual("unchanged", status2)
        self.assertEqual(data, target2.read_bytes())

    def test_foreign_hook_backed_up(self):
        mod = _load_installer()
        gd = mod._git_dir(self.repo)
        hooks = gd / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        (hooks / "commit-msg").write_text("#!/bin/sh\necho foreign\n", encoding="utf-8")
        status, target, backup = mod.install(self.repo)
        self.assertEqual("updated", status)
        self.assertIsNotNone(backup)
        self.assertIn("foreign", backup.read_text(encoding="utf-8"))
        self.assertIn(mod.MARKER, target.read_text(encoding="utf-8"))


class TestEndToEnd(_RepoCase):
    def test_reject_then_pass_and_check_counts(self):
        # 1) 造 3 个缺 trailer 的提交（hook 尚未安装）
        self.commit("chore: base\n\nAic-Run-Id: base-1")
        base = _git(self.repo, ["rev-parse", "HEAD"]).stdout.strip()
        for i in range(3):
            self.commit(f"feat: missing {i}")
        before = _git(self.repo, ["rev-list", "--count", "HEAD"]).stdout.strip()
        self.assertEqual("4", before)

        # 2) 安装 hook
        mod = _load_installer()
        status, _target, _ = mod.install(self.repo)
        self.assertIn(status, ("installed", "updated"))

        # 3) 缺 trailer 的提交被拒 3 次；提交数不变
        for i in range(3):
            r = self.commit(f"feat: blocked {i}")
            self.assertNotEqual(0, r.returncode, f"attempt {i} should be rejected")
        after = _git(self.repo, ["rev-list", "--count", "HEAD"]).stdout.strip()
        self.assertEqual(before, after)

        # 4) 检查报 3/3
        missing, total = ct.count_missing(self.repo, base)
        self.assertEqual((3, 3), (missing, total))
        c = Checker()
        ct.check_commit_trailer(c, root=self.repo, ref=base)
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings))
        self.assertIn("commit_trailer: 3/3 commit(s) since", c.warnings[0])
        self.assertIn("missing Aic-Run-Id", c.warnings[0])

        # 5) 补 trailer 后通过
        ok = self.commit("feat: good\n\nAic-Run-Id: r-ok")
        self.assertEqual(0, ok.returncode, ok.stderr)


class TestCheckerIntegration(unittest.TestCase):
    def test_real_repo_report_only(self):
        c = Checker()
        ct.check_commit_trailer(c)
        self.assertEqual([], c.errors)  # 绝不 error
        # 允许 warn 或 skip（取决于真实仓 git ref 情况）


if __name__ == "__main__":
    unittest.main()
