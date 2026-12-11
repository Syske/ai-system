#!/usr/bin/env python3
"""t81 / P2 scope_guard 检查的语义分层测试。

覆盖：
  * 注册：scope_guard 进入 _entries() 与 CHANGE_CHECK_NAMES（由 check_registry 派生校验，无硬编码计数）；
  * 越界改动 → 恰好 1 条 WARN（含卡 id + 越界路径），0 error；
  * 合规改动（在 in_scope 或在 out_of_scope 内）→ 0 WARN；
  * 无 in_scope 字段的卡 → 跳过、0 WARN 0 error（legacy / batch2 口径）；
  * 无 workspace.yaml / 非 git / 缺 base_commit → SKIP(INFO)、绝不 error；
  * 坏 JSON 源 → 跳过并 WARN、不崩溃。
所有用例用临时目录 + 临时 git 仓构造，不依赖真实仓库卡片。"""

import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.scope_guard import check_scope_guard  # noqa: E402
sys.path.insert(0, str(REPO / "cli" / "tests"))
from check_registry import assert_registry_consistent  # noqa: E402


WS_YAML = """environment:
  repository_root: projects
repository:
  available:
  - service: svc
    path: svc
    base_commit: {base}
    dev_branch: dev
"""


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        capture_output=True, text=True, check=True,
    )


class _Base(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._td.name)
        self.repo_root = self.tmp / "ai-system"
        self.repo_root.mkdir()
        self.cards = self.tmp / "workspaces" / "proj" / "tasks" / "cards"
        self.cards.mkdir(parents=True)
        self.svc = self.tmp / "projects" / "svc"
        self.svc.mkdir(parents=True)
        _git(self.svc, "init", "-q")
        (self.svc / "README.md").write_text("base\n", encoding="utf-8")
        _git(self.svc, "add", "-A")
        _git(self.svc, "commit", "-q", "-m", "base")
        self.base = _git(self.svc, "rev-parse", "HEAD").stdout.strip()
        _git(self.svc, "checkout", "-q", "-b", "dev")
        self._write_ws_yaml(self.base)

    def tearDown(self):
        self._td.cleanup()

    def _write_ws_yaml(self, base, drop_base=False):
        text = WS_YAML.format(base=base)
        if drop_base:
            text = text.replace("    base_commit: %s\n" % base, "")
        (self.tmp / "workspaces" / "proj" / "workspace.yaml").write_text(text, encoding="utf-8")

    def _commit(self, relpath, text="x\n"):
        f = self.svc / relpath
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
        _git(self.svc, "add", "-A")
        _git(self.svc, "commit", "-q", "-m", "chg " + relpath)

    def _card(self, cid, frontmatter):
        (self.cards / f"{cid}.json").write_text(
            json.dumps({"frontmatter": frontmatter}, ensure_ascii=False), encoding="utf-8"
        )

    def _check(self):
        c = Checker()
        check_scope_guard(c, root=str(self.repo_root))
        return c


class TestSemantics(_Base):

    def test_out_of_scope_change_warns_once(self):
        self._commit("other/x.py")
        self._card("T-001", {"service": "svc", "in_scope": ["src/"], "out_of_scope": ["docs/"]})
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("T-001", c.warnings[0])
        self.assertIn("other/x.py", c.warnings[0])

    def test_in_scope_change_clean(self):
        self._commit("src/fix.py")
        self._card("T-002", {"service": "svc", "in_scope": ["src/"]})
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)

    def test_out_of_scope_field_allows_path(self):
        self._commit("docs/guide.md")
        self._card("T-003", {"service": "svc", "in_scope": ["src/"], "out_of_scope": ["docs/"]})
        c = self._check()
        self.assertEqual([], c.warnings)

    def test_no_in_scope_field_is_skipped(self):
        self._commit("whatever/x.py")
        self._card("T-004", {"service": "svc"})
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)


class TestSkips(_Base):

    def test_no_workspace_yaml_skips(self):
        (self.tmp / "workspaces" / "proj" / "workspace.yaml").unlink()
        self._commit("other/x.py")
        self._card("T-005", {"service": "svc", "in_scope": ["src/"]})
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)
        self.assertTrue(any(item == "scope_guard" for item, _ in c.skips), c.skips)

    def test_non_git_repo_skips(self):
        plain = self.tmp / "projects" / "plain"
        plain.mkdir()
        (self.tmp / "workspaces" / "proj" / "workspace.yaml").write_text(
            WS_YAML.replace("path: svc", "path: plain"), encoding="utf-8"
        )
        self._card("T-006", {"service": "svc", "in_scope": ["src/"]})
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)
        self.assertTrue(c.skips)

    def test_missing_base_commit_skips(self):
        self._write_ws_yaml(self.base, drop_base=True)
        self._card("T-007", {"service": "svc", "in_scope": ["src/"]})
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)
        self.assertTrue(c.skips)

    def test_bad_json_skips_without_crash(self):
        (self.cards / "T-008.json").write_text("{not json", encoding="utf-8")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertTrue(any("解析失败" in w for w in c.warnings), c.warnings)


class TestRegistry(unittest.TestCase):

    def test_registered_in_entries_and_change_profile(self):
        names = [name for name, _ in _entries({}, {})]
        self.assertIn("scope_guard", names)
        self.assertIn("scope_guard", CHANGE_CHECK_NAMES)

    def test_registry_consistency(self):
        assert_registry_consistent(self)


if __name__ == "__main__":
    unittest.main()
