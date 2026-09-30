#!/usr/bin/env python3
"""tools/checkstyle/checkstyle-gate.py 单元测试（H2 增量门禁，2026-09-03）。

覆盖：changed 提取（仅 .java）/ 干净仓快速 PASS / 增量 dry-run-list 相对路径 /
违规检出 exit=1（依赖本机 JRE17+jar，缺失时跳过）。运行：
    python -m unittest cli.tests.test_checkstyle_gate
"""
import importlib.util
import pathlib
import subprocess
import tempfile
import unittest
import unittest.mock

REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = REPO / "tools" / "checkstyle" / "checkstyle-gate.py"
CONFIG = REPO / "tools" / "checkstyle" / "checkstyle.xml"

spec = importlib.util.spec_from_file_location("checkstyle_gate", _TOOL)
cg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cg)

JRE = pathlib.Path.home() / ".local" / "jre17" / "bin" / "java"
JAR_DIR = pathlib.Path.home() / ".local" / "lib" / "checkstyle"
HAVE_ENV = JRE.exists() and any(JAR_DIR.glob("checkstyle-*-all.jar")) if JAR_DIR.is_dir() else False


def _mk_repo():
    td = tempfile.TemporaryDirectory()
    root = pathlib.Path(td.name)
    subprocess.run(["git", "init", "-q", td.name], check=True)
    subprocess.run(["git", "-C", td.name, "config", "user.email", "t@e"], check=True)
    subprocess.run(["git", "-C", td.name, "config", "user.name", "t"], check=True)
    return td, root


def _commit(root, rel, content):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "feat: T-001 init"], check=True)


GOOD = "package x;\npublic class Good {\n    public void ok() {\n    }\n}\n"
BAD = "package x;\nimport java.util.List;\npublic class Bad {\n    public void ok() {\n    }\n}\n"


class TestCheckstyleGate(unittest.TestCase):

    def test_changed_files_only_java(self):
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            (root / "note.txt").write_text("hi")
            subprocess.run(["git", "-C", td.name, "add", "-A"], check=True)
            (root / "src/main/java/x/New.java").write_text(GOOD, encoding="utf-8")
            rels = cg.changed_java_files(str(root), root / "src")
            self.assertEqual(rels, ["src/main/java/x/New.java"])
        finally:
            td.cleanup()

    def test_renamed_java_uses_new_path(self):
        # 2026-09-21 外部盲检 T4：rename 行形如 "old.java -> new.java"，
        # 原守卫 `not p.endswith(" -> ")` 恒真 → 整串被当作路径（非法）。
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Old.java", GOOD)
            subprocess.run(
                ["git", "-C", td.name, "mv",
                 "src/main/java/x/Old.java", "src/main/java/x/Renamed.java"],
                check=True,
            )
            rels = cg.changed_java_files(str(root), root / "src")
            self.assertEqual(rels, ["src/main/java/x/Renamed.java"])
        finally:
            td.cleanup()

    def test_clean_repo_pass(self):
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            self.assertEqual(cg.main([str(root / "src"), "--config", str(CONFIG)]), 0)
        finally:
            td.cleanup()

    def test_dry_run_list_incremental(self):
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            (root / "src/main/java/x/Bad.java").write_text(BAD, encoding="utf-8")
            rc = cg.main([str(root / "src"), "--config", str(CONFIG), "--dry-run-list"])
            self.assertEqual(rc, 0)
        finally:
            td.cleanup()

    def test_no_assets_skip(self):
        # 未基线仓（仓根无 checkstyle.xml 资产）且无 --config → SKIP（exit 0）
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            self.assertEqual(cg.main([str(root / "src")]), 0)
        finally:
            td.cleanup()

    def test_clean_repo_pass_without_env(self):
        # CI/无环境回归：clean 短路不依赖 JRE/jar（mock 探测返回 None 仍应 0）
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            with unittest.mock.patch.object(cg, "_find_java", return_value=None), \
                 unittest.mock.patch.object(cg, "_find_jar", return_value=None):
                self.assertEqual(cg.main([str(root / "src"), "--config", str(CONFIG)]), 0)
        finally:
            td.cleanup()

    def test_dry_run_list_without_env(self):
        # 无环境：dry-run-list 不依赖 JRE/jar
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            (root / "src/main/java/x/Bad.java").write_text(BAD, encoding="utf-8")
            with unittest.mock.patch.object(cg, "_find_java", return_value=None), \
                 unittest.mock.patch.object(cg, "_find_jar", return_value=None):
                self.assertEqual(
                    cg.main([str(root / "src"), "--config", str(CONFIG), "--dry-run-list"]), 0)
        finally:
            td.cleanup()

    @unittest.skipUnless(HAVE_ENV, "本机无 JRE17/checkstyle jar，跳过真实运行")
    def test_violation_exit_1(self):
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Good.java", GOOD)
            (root / "src/main/java/x/Bad.java").write_text(BAD, encoding="utf-8")
            rc = cg.main([str(root / "src"), "--config", str(CONFIG)])
            self.assertEqual(rc, 1)
        finally:
            td.cleanup()

    @unittest.skipUnless(HAVE_ENV, "本机无 JRE17/checkstyle jar，跳过真实运行")
    def test_clean_after_fix(self):
        td, root = _mk_repo()
        try:
            _commit(root, "src/main/java/x/Bad.java", BAD)
            (root / "src/main/java/x/Bad.java").write_text(GOOD, encoding="utf-8")
            self.assertEqual(cg.main([str(root / "src"), "--config", str(CONFIG)]), 0)
        finally:
            td.cleanup()


# ======================================================================
# changed-file 枚举缺陷族 —— checkstyle-gate 侧
#
# 缺陷：`git status --porcelain` 默认把**未跟踪目录**折叠成单条目录条目
# （`?? newmod/`），`changed_java_files` 按 .java 后缀过滤会整条丢弃 ——
# 全新目录中的 .java 逃过门禁（实测修复前返回 []）。
#
# 与 format-check / format-jdt-gate / comment-lint 同属一个缺陷族。
# 场景 D（deleted / renamed）**只验证现状**，不改变 N3a/N3b 语义。
# 另：本文件**不处理** B2-03（引号路径解析），那是独立缺陷。
# ======================================================================


def _init_repo(root):
    root = pathlib.Path(root)
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    for k, v in (("user.email", "t@example.com"), ("user.name", "t"),
                 ("commit.gpgsign", "false")):
        subprocess.run(["git", "-C", str(root), "config", k, v], check=True, capture_output=True)
    (root / "README.md").write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "init"], check=True, capture_output=True)
    return root


class TestChangedFileEnumeration(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = _init_repo(self.tmp.name)
        self.src = self.repo / "src"
        self.src.mkdir(exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _git(self, *a):
        return subprocess.run(["git", "-C", str(self.repo), *a], check=True,
                              capture_output=True, text=True)

    def _rels(self):
        got = cg.changed_java_files(self.repo, self.src)
        return sorted(pathlib.Path(r).name for r in got) if got is not None else None

    # A：tracked + modified
    def test_a_tracked_modified(self):
        (self.src / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._git("add", "-A"); self._git("commit", "-qm", "add A")
        (self.src / "A.java").write_text("class A { int x; }\n", encoding="utf-8")
        self.assertEqual(self._rels(), ["A.java"])

    # B：untracked + Java（**回归：修复前未跟踪目录内返回 []**）
    def test_b_untracked_java_in_untracked_dir(self):
        d = self.src / "newmod"
        d.mkdir()
        (d / "C.java").write_text("class C {}\n", encoding="utf-8")
        (d / "note.txt").write_text("x\n", encoding="utf-8")
        self.assertEqual(self._rels(), ["C.java"],
                         "未跟踪目录中的 .java 必须被枚举")

    def test_b2_untracked_java_at_root_of_target(self):
        (self.src / "B.java").write_text("class B {}\n", encoding="utf-8")
        self.assertEqual(self._rels(), ["B.java"])

    # C：staged new
    def test_c_staged_new(self):
        (self.src / "S.java").write_text("class S {}\n", encoding="utf-8")
        self._git("add", "-A")
        self.assertEqual(self._rels(), ["S.java"])

    # D：deleted / renamed —— 只验证现状（N3a/N3b 语义不因本次修复改变）
    def test_d_deleted_java_is_excluded(self):
        # N3a 已裁定：deleted 不进入检查对象（文件已不存在）。
        # 原为「只验证现状」，现断言新 Contract。
        (self.src / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._git("add", "-A"); self._git("commit", "-qm", "add A")
        (self.src / "A.java").unlink()
        self.assertEqual(self._rels(), [], "deleted 必须被排除（N3a Contract）")

    def test_d2_renamed_java_uses_new_path(self):
        (self.src / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._git("add", "-A"); self._git("commit", "-qm", "add A")
        self._git("mv", "src/A.java", "src/B.java")
        self.assertEqual(self._rels(), ["B.java"],
                         "rename 取新路径（现状语义）")

    def test_non_git_returns_none(self):
        with tempfile.TemporaryDirectory() as td:
            (pathlib.Path(td) / "X.java").write_text("class X {}\n", encoding="utf-8")
            self.assertIsNone(cg.changed_java_files(pathlib.Path(td), pathlib.Path(td)))


if __name__ == "__main__":
    unittest.main()