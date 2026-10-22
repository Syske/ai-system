"""MVP-1: `Projects` 选择落地为本地 checkout（repo_target + code-review hook）。

背景：`Projects` 候选包含只有 repositories/<id>.yaml 元数据、尚未 clone 的服务
（P58 可按需 clone）。选中后值指向不存在的目录，而 code-review runtime 要求
每个项目都解析为 projects/ 下的目录 → 评审无法启动。修复只在**交互层**接线：
clone 逻辑仍归 tools/repo-ensure.py。
"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli.services import command_hooks, repo_target  # noqa: E402


class _Wizard:
    """Minimal wizard stand-in: only the roots repo_target touches."""

    def __init__(self, root):
        self.root = Path(root)
        self.projects_root = self.root / "projects"


class TestReferenceForms(unittest.TestCase):
    def test_git_url_detection_requires_remote_shape(self):
        self.assertTrue(
            repo_target.is_git_url("git@codeup.aliyun.com:org/g/qa_manage.git")
        )
        self.assertTrue(repo_target.is_git_url("https://host/g/r.git"))
        # 裸 owner/repo 不是 URL（应作为目录名/服务 id 处理）
        self.assertFalse(repo_target.is_git_url("qa_manage"))
        self.assertFalse(repo_target.is_git_url("org/qa_manage"))

    def test_directory_name_from_url(self):
        self.assertEqual(
            repo_target.url_target_name(
                "git@codeup.aliyun.com:6183/x/y/qa_manage.git"
            ),
            "qa_manage",
        )
        self.assertEqual(
            repo_target.url_target_name("https://host/g/r.git"), "r"
        )


class TestEnsureOne(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / "projects").mkdir()
        (root / "repositories").mkdir()
        (root / "projects" / "local-one").mkdir()
        self.wizard = _Wizard(root)
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def test_already_local_is_used_as_is(self):
        ok, message, name = repo_target.ensure_one(self.wizard, "local-one")
        self.assertTrue(ok)
        self.assertEqual(name, "local-one")
        self.assertIn("already local", message)

    def test_unknown_reference_reports_instead_of_raising(self):
        ok, message, name = repo_target.ensure_one(self.wizard, "no-such")
        self.assertFalse(ok)
        self.assertIsNone(name)
        self.assertIn("no metadata", message)

    def test_metadata_service_is_delegated_to_repo_ensure(self):
        """有元数据 → 交给 tools/repo-ensure.py（此处 mock，不真实 clone）。"""

        (self.root / "repositories" / "svc-x.yaml").write_text(
            "id: svc-x\nrepositories:\n  svc-x:\n    git:\n"
            "      url: git@example.com:svc-x.git\n",
            encoding="utf-8",
        )

        ensure = repo_target.load_repo_ensure()

        with mock.patch.object(
            ensure, "ensure_service", return_value=(True, "svc-x: cloned")
        ) as fake:
            ok, message, name = repo_target.ensure_one(self.wizard, "svc-x")

        self.assertTrue(ok)
        self.assertEqual(name, "svc-x")
        self.assertIn("cloned", message)
        fake.assert_called_once()
        self.assertEqual(fake.call_args[0][2], "svc-x")

    def test_url_clone_failure_is_reported(self):
        failed = mock.Mock(returncode=128, stderr="host key verification failed\n")

        with mock.patch("subprocess.run", return_value=failed):
            ok, message, name = repo_target.ensure_one(
                self.wizard, "git@host:g/new-svc.git"
            )

        self.assertFalse(ok)
        self.assertIsNone(name)
        self.assertIn("clone failed", message)
        self.assertIn("host key verification failed", message)


class TestEnsureMany(unittest.TestCase):
    def test_mixed_selection_reports_only_unresolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "projects").mkdir()
            (root / "projects" / "a").mkdir()
            wizard = _Wizard(root)

            ok, messages, unresolved = repo_target.ensure_many(
                wizard, " a , no-such "
            )

            self.assertFalse(ok)
            self.assertEqual(unresolved, ["no-such"])
            self.assertEqual(len(messages), 2)

    def test_empty_value_is_a_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            wizard = _Wizard(tmp)
            ok, messages, unresolved = repo_target.ensure_many(wizard, "")
            self.assertTrue(ok)
            self.assertEqual(messages, [])
            self.assertEqual(unresolved, [])


class TestCodeReviewHook(unittest.TestCase):
    def test_hook_registered_for_code_review(self):
        hooks = command_hooks.get_hooks("code-review")
        self.assertIsInstance(hooks, command_hooks.CodeReviewHooks)

    def test_prepare_materializes_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "projects").mkdir()
            (root / "projects" / "a").mkdir()
            wizard = _Wizard(root)
            values = {"Projects": "a"}

            out = io.StringIO()
            with redirect_stdout(out):
                command_hooks.get_hooks("code-review").prepare(wizard, values)

            self.assertIn("already local", out.getvalue())
            self.assertEqual(values["Projects"], "a")

    def test_prepare_without_projects_does_nothing(self):
        values = {}
        command_hooks.get_hooks("code-review").prepare(_Wizard(tempfile.gettempdir()), values)
        self.assertEqual(values, {})


if __name__ == "__main__":
    unittest.main()