#!/usr/bin/env python3
"""产物目录服务的契约测试。

钉住三件事，因为它们是「产物能不能稳定落盘」的全部前提：

1. 根只有一个来源（`environment.paths()`），不从别处猜；
2. 目录名可预测（`{yyMMdd}-{descriptor}`），同日重跑追加 `-N` 而不覆写；
3. 非法 domain / descriptor 直接拒绝——**不静默纠正**，否则拼写错误会变成
   既成事实的目录名。
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI = REPO_ROOT / "tools" / "artifacts.py"
sys.path.insert(0, str(REPO_ROOT))

from cli.services import artifacts  # noqa: E402


def _fake_root(tmp):
    """最小的 ai-system 替身根：只需被识别为「非安装根」，避免读到本机 env.yaml。"""
    root = Path(tmp) / "ai-system"
    (root / "config" / "environments").mkdir(parents=True, exist_ok=True)
    return root


class RootResolutionTests(unittest.TestCase):
    def test_root_is_workspace_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            self.assertEqual(artifacts.artifacts_root(root),
                             Path(tmp) / "workspaces" / "_artifacts")

    def test_root_is_not_created_by_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            artifacts.artifacts_root(root)
            self.assertFalse((Path(tmp) / "workspaces").exists(),
                             "只解析路径时不应产生目录")


class SessionDirectoryTests(unittest.TestCase):
    def test_new_session_creates_dated_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            path = artifacts.new_session("deepseek-share-to-md", "share-export", root=root)
            self.assertTrue(path.is_dir())
            self.assertEqual(path.parent.name, "deepseek-share-to-md")
            self.assertRegex(path.name, r"^\d{6}-share-export$")

    def test_same_day_rerun_appends_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            first = artifacts.new_session("scan", "full", root=root)
            second = artifacts.new_session("scan", "full", root=root)
            self.assertNotEqual(first, second)
            self.assertEqual(second.name, first.name + "-2")
            self.assertTrue(first.is_dir() and second.is_dir(),
                            "追加 -N 不得删除或复用上一次目录")

    def test_missing_descriptor_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            path = artifacts.new_session("skill", None, root=root)
            self.assertRegex(path.name, r"^\d{6}-artifact$")


class NameValidationTests(unittest.TestCase):
    def test_domain_rejects_uppercase_and_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            for bad in ("Scan", "deep seek", "../etc", ""):
                with self.assertRaises(artifacts.ArtifactPathError):
                    artifacts.new_session(bad, "x", root=root)

    def test_descriptor_length_is_capped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            with self.assertRaises(artifacts.ArtifactPathError):
                artifacts.new_session("scan", "x" * 31, root=root)


class CommandLineTests(unittest.TestCase):

    def _run(self, *argv):
        proc = subprocess.run([sys.executable, str(CLI)] + list(argv),
                              capture_output=True, timeout=120)
        return proc.returncode, proc.stdout.decode().strip(), proc.stderr.decode()

    def test_new_prints_usable_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            code, out, _err = self._run("--root", str(root), "new", "deepseek-share-to-md",
                                        "share-export")
            self.assertEqual(code, 0)
            self.assertTrue(Path(out).is_dir(), "命令必须打印可直接写入的目录")

    def test_invalid_domain_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            code, out, err = self._run("--root", str(root), "new", "BadName")
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertIn("domain", err)


def _add_skill(root, name, produces, target=None):
    lines = ["name: %s" % name, "produces: %s" % produces]
    if target:
        lines.append("artifact_target: %s" % target)
    path = Path(root) / "skills" / name / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n%s\n---\n\n# %s\n" % ("\n".join(lines), name), encoding="utf-8")


def _git(args, cwd):
    import subprocess

    subprocess.run(["git"] + args, cwd=str(cwd), check=True,
                   capture_output=True, text=True)


class VerifyTests(unittest.TestCase):
    """「这次运行到底有没有产物」——闭合分类 + 不误报。"""

    def test_report_with_empty_dir_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            _add_skill(root, "demo", "report", "artifacts")
            session = Path(tmp) / "session"
            session.mkdir()
            out = artifacts.verify_skill_artifact("demo", path=str(session), root=root)
        self.assertEqual("no-artifact-produced", out["classification"])

    def test_report_with_content_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            _add_skill(root, "demo", "report", "artifacts")
            session = Path(tmp) / "session"
            session.mkdir()
            (session / "report.md").write_text("# r\n", encoding="utf-8")
            out = artifacts.verify_skill_artifact("demo", path=str(session), root=root)
        self.assertEqual("artifact-found", out["classification"])

    def test_report_without_path_is_input_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            _add_skill(root, "demo", "report", "reports")
            out = artifacts.verify_skill_artifact("demo", root=root)
        self.assertEqual("missing-artifact-path", out["classification"])

    def test_code_with_clean_tree_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            _add_skill(root, "demo", "code")
            wd = Path(tmp) / "work"
            wd.mkdir()
            _git(["init", "-q"], wd)
            (wd / "a.txt").write_text("x\n", encoding="utf-8")
            _git(["add", "."], wd)
            _git(["-c", "user.email=a@b", "-c", "user.name=t", "commit", "-qm", "init"], wd)
            out = artifacts.verify_skill_artifact("demo", workdir=str(wd), root=root)
        self.assertEqual("no-change-produced", out["classification"])

    def test_code_with_changes_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            _add_skill(root, "demo", "code")
            wd = Path(tmp) / "work"
            wd.mkdir()
            _git(["init", "-q"], wd)
            (wd / "a.txt").write_text("x\n", encoding="utf-8")
            (wd / "b.txt").write_text("y\n", encoding="utf-8")
            out = artifacts.verify_skill_artifact("demo", workdir=str(wd), root=root)
        self.assertEqual("artifact-found", out["classification"])

    def test_none_is_not_applicable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            _add_skill(root, "demo", "none")
            out = artifacts.verify_skill_artifact("demo", root=root)
        self.assertEqual("artifact-not-applicable", out["classification"])

    def test_unknown_skill_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fake_root(tmp)
            out = artifacts.verify_skill_artifact("no-such-skill", root=root)
        self.assertEqual("skill-unknown", out["classification"])


if __name__ == "__main__":
    unittest.main()
