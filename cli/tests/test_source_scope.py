"""② Scope Contract 落地：源码根解析与 Stage 6 传递。

## 冻结的语义

> `src` = 源码树；单模块 `<worktree>/src`，多模块各 `<module>/src`；
> 含 `src/test/java`；不限定 `src/main/java`。

## 本文件最关键的一条

**不**只断言「Runner exit 0」，而是断言 **Gate 实际收到的 argv 里的源码根
== Context 解析出的集合**。

原因：仓根作为 scope 时门禁**能正常 pass** —— 它只是范围偏宽。
**失败模式是「假通过」而非「报错」**，因此只断言退出码会把这个缺陷
一起放过。
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from checks.source_scope import (ScopeResolutionError,  # noqa: E402
                                discover, is_empty_scope, validate)

_spec = importlib.util.spec_from_file_location("tpl_scope", REPO / "tools/gate-template.py")
TPL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TPL)

EMPTY_HOME = "/tmp/opencode/scope-empty-home"
GR_WS_ROOT = REPO.parent          # 工作区根（Registry cmd 相对它）
tpl_missing_input = TPL.MissingInputError


def _spawn(argv, cwd=None):
    """cwd 必须与真实 Runner 一致 = **工作区根**。

    Registry 的 cmd 是工作区根相对的（`ai-system/tools/...`）；
    在 ai-system 下 spawn 会找不到可执行文件，表现为「Gate 未产出 Result」。
    """
    import os
    env = {k: v for k, v in os.environ.items() if k != "JAVA_HOME"}
    env["HOME"] = EMPTY_HOME
    p = subprocess.run(argv, cwd=str(cwd or GR_WS_ROOT), env=env,
                       capture_output=True, text=True, shell=False, timeout=900)
    return p.returncode, p.stdout, p.stderr


_gr = importlib.util.spec_from_file_location("gr_scope", REPO / "tools/gate-runner.py")
GR = importlib.util.module_from_spec(_gr)
_gr.loader.exec_module(GR)


def _git(*a, cwd):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


class ScopeBase(unittest.TestCase):

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.wt = Path(self.td.name)
        _git("init", "-q", ".", cwd=self.wt)
        for k, v in (("user.email", "t@e.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false")):
            _git("config", k, v, cwd=self.wt)
        Path(EMPTY_HOME).mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.td.cleanup()

    def mk(self, rel, marker="main/java"):
        d = self.wt / rel / marker
        d.mkdir(parents=True, exist_ok=True)
        (d / "X.java").write_text("class X {}\n", encoding="utf-8")
        return self.wt / rel


class TestDiscovery(ScopeBase):

    def test_single_module(self):
        self.mk("src")
        roots = discover(self.wt)
        self.assertEqual(roots, [(self.wt / "src").resolve()],
                         "单模块应解析为一个 <worktree>/src")

    def test_multi_module(self):
        for m in ("module-a", "module-b", "module-c"):
            self.mk(f"{m}/src")
        roots = discover(self.wt)
        self.assertEqual(len(roots), 3)
        self.assertEqual([r.relative_to(self.wt).as_posix() for r in roots],
                         ["module-a/src", "module-b/src", "module-c/src"])

    def test_scope_is_src_not_main_java(self):
        """scope 是 `src`，**不是** `src/main/java`。"""
        self.mk("module-a/src")
        roots = discover(self.wt)
        self.assertEqual(roots[0].name, "src")

    def test_test_sources_are_in_scope(self):
        """`src/test/java` **必须在范围内**（单模块下 <worktree>/src 本就含 test）。"""
        self.mk("module-a/src", "test/java")
        roots = discover(self.wt)
        self.assertEqual([r.relative_to(self.wt).as_posix() for r in roots],
                         ["module-a/src"], "仅含 test/java 的模块也必须被识别为源码根")

    def test_non_source_directory_excluded(self):
        """非源码目录（无 src/ 或 src/ 下无 main/test java）不得进入集合。"""
        self.mk("module-a/src")
        (self.wt / "docs").mkdir()
        (self.wt / "docs" / "Sample.java").write_text("class S {}\n", encoding="utf-8")
        (self.wt / "scripts").mkdir()
        (self.wt / "scripts" / "src").mkdir()          # 空 src，无 main/test java
        roots = discover(self.wt)
        self.assertEqual([r.relative_to(self.wt).as_posix() for r in roots],
                         ["module-a/src"], "非源码目录被纳入了")

    def test_dotdirs_ignored(self):
        self.mk("module-a/src")
        (self.wt / ".hidden").mkdir()
        (self.wt / ".hidden" / "src").mkdir()
        roots = discover(self.wt)
        self.assertEqual(len(roots), 1)

    def test_unresolvable_raises_instead_of_falling_back_to_repo_root(self):
        """**仓根绝不能作为隐式替代** —— 失败模式是假通过。"""
        (self.wt / "README.md").write_text("x", encoding="utf-8")
        with self.assertRaises(ScopeResolutionError) as cm:
            discover(self.wt)
        self.assertIn("不得回退到仓根", str(cm.exception))

    def test_repo_root_is_rejected_by_validate(self):
        self.mk("module-a/src")
        with self.assertRaises(ScopeResolutionError) as cm:
            validate([self.wt], self.wt)
        self.assertIn("仓根", str(cm.exception))


class TestEmptyScopeRejected(unittest.TestCase):
    """空 src 不得作为「扫描全部 worktree」的 fallback。"""

    def test_empty_values_are_empty_scope(self):
        for v in (None, "", "   ", "\t"):
            self.assertTrue(is_empty_scope(v), f"{v!r} 应被识别为空 scope")

    def test_real_path_is_not_empty_scope(self):
        self.assertFalse(is_empty_scope("/repo/src"))

    def test_empty_root_list_raises(self):
        with self.assertRaises(ScopeResolutionError):
            validate([], "/tmp")


class TestGateReceivesExactlyTheResolvedSet(ScopeBase):
    """**本文件最关键的一类**：断言 Gate 实际收到的 argv。"""

    def _argv_for(self, root):
        reg = GR.load_registry(REPO)
        jdt = next(g for g in reg["gates"]["develop"]
                   if g["name"] == "format-jdt-c2")
        return TPL.evaluate(jdt["cmd"], inputs={"src": str(root)}, options={})

    def test_argv_carries_exactly_one_resolved_root(self):
        for m in ("module-a", "module-b"):
            self.mk(f"{m}/src")
        roots = validate(discover(self.wt), self.wt)
        for r in roots:
            argv = self._argv_for(r)
            self.assertIn(str(r), argv,
                          f"Gate argv 未携带解析出的源码根 {r}：{argv}")
            self.assertNotIn(str(self.wt) + "/module-a/src/main/java", argv,
                             "argv 携带了 main/java 而非 src —— scope 语义被改写")

    def test_gate_argv_differs_per_root(self):
        """不同源码根 → 不同 argv（不能被同一个仓根顶替）。"""
        self.mk("module-a/src")
        self.mk("module-b/src")
        roots = validate(discover(self.wt), self.wt)
        argvs = {tuple(self._argv_for(r)) for r in roots}
        self.assertEqual(len(argvs), 2,
                         "两个源码根产生了相同 argv —— 范围被合并/顶替了")

    def test_repo_root_never_appears_as_scope(self):
        """仓根不出现在任何 argv 中（Context 解析结果不含它）。"""
        for m in ("module-a", "module-b"):
            self.mk(f"{m}/src")
        roots = validate(discover(self.wt), self.wt)
        for r in roots:
            argv = self._argv_for(r)
            self.assertNotIn(str(self.wt), argv,
                             "Gate 收到仓根作为 scope —— 假通过风险")


class TestInvalidScopeFailsLoudly(unittest.TestCase):
    """空 src / 不存在路径 —— 明确失败，不静默扩大范围。"""

    def _run_gates(self, src_value):
        reg = GR.load_registry(REPO)
        code, res = GR.run(reg, "develop", inputs={"src": src_value},
                           options={"skip": True}, not_participating={},
                           spawn=_spawn)
        return code, res

    def test_empty_src_is_rejected_before_reaching_gate(self):
        """空 src 由 Context 层拒绝 —— 不进入 Gate。"""
        self.assertTrue(is_empty_scope(""))
        with self.assertRaises(ScopeResolutionError):
            validate([], str(REPO))

    def test_nonexistent_path_yields_input_failed(self):
        code, res = self._run_gates("/tmp/opencode/definitely-not-here-xyz")
        fcs = [g for g in res["gates"] if g["gate"] == "format-check"]
        r = fcs[0].get("result")
        self.assertIsNotNone(r, "Gate 未产出 Result")
        self.assertEqual((r["stage"], r["outcome"]), ("input", "failed"),
                         "不存在的路径必须 input/failed，不得静默扩大范围")
        self.assertNotEqual(code, 0)

    def test_empty_src_is_already_rejected_by_interpreter(self):
        """**更正**：空 src **并非**退化为全量扫描 —— Interpreter 已拒绝。

        更正前我以为空值会让 Gate 扫 cwd；实测 `""`/`None` 触发
        MissingInputError -> E3 -> exit 2。那次真实运行里 `src` 并不是空串，
        而是 `<workspace_root>/` —— 一个**有效但范围错误**的路径。
        """
        with self.assertRaises(tpl_missing_input):
            TPL.evaluate("python3 x.py {src} --json", inputs={"src": ""}, options={})
        code, res = self._run_gates("")
        for g in res["gates"]:
            self.assertEqual(g["execution_status"], "execution-failed")
            self.assertEqual(g["diagnostics"]["error"], "E3")
        self.assertEqual(code, 2)

    def test_valid_but_wrong_path_is_the_real_danger(self):
        """**真正的风险**是有效但范围错误的路径 —— 仓根/工作区根。

        它们**不会**被 Interpreter 拦下，会静默扫开整个范围。
        这正是 Scope Contract 要防的「假通过」。
        """
        for wrong in (str(REPO), str(REPO.parent) + "/"):
            argv = TPL.evaluate("python3 x.py {src} --json",
                                inputs={"src": wrong}, options={})
            self.assertIn(wrong, argv,
                          "前提失效：仓根被 Interpreter 拦下了")
        # Context 层必须拒绝仓根
        with self.assertRaises(ScopeResolutionError):
            validate([REPO], REPO.parent)


class TestStage6DoesNotGuessModules(ScopeBase):
    """Stage 6 不得自行猜模块 —— 模板措辞 + 契约声明。"""

    def test_stage6_template_declares_context_resolved_scope(self):
        """runtime-develop.md 是**英文**文档 —— 断言须匹配其实际措辞。"""
        t = (REPO / "templates/runtime/runtime-develop.md").read_text(encoding="utf-8")
        self.assertIn("source-root set", t, "Stage 6 未声明 src 为源码根集合")
        self.assertIn("only the single-module example", t,
                      "未标注 <worktree>/src 仅为单模块示例")

    def test_template_forbids_guessing(self):
        t = (REPO / "templates/runtime/runtime-develop.md").read_text(encoding="utf-8")
        self.assertRegex(t, r"must not guess modules",
                         "Stage 6 未禁止自行猜模块")

    def test_template_forbids_empty_fallback(self):
        t = (REPO / "templates/runtime/runtime-develop.md").read_text(encoding="utf-8")
        self.assertIn("empty string", t, "Stage 6 未禁止用空字符串表示自动发现")

    def test_template_forbids_worktree_root(self):
        t = (REPO / "templates/runtime/runtime-develop.md").read_text(encoding="utf-8")
        self.assertIn("Never pass the worktree root", t,
                      "Stage 6 未禁止用仓根作为 scope（假通过风险）")
        self.assertIn("false pass", t, "未说明仓根的失败模式是假通过")


if __name__ == "__main__":
    unittest.main()