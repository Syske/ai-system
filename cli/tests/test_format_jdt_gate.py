#!/usr/bin/env python3
"""tools/format-jdt-gate.py 单元测试（C2 环境感知逻辑，2026-09-02）。

覆盖：JDK 探测优先序（--java 显式 > env.yaml > JAVA_HOME > ~/.jdks）/
闭包完整性判定 / exit code 映射逻辑。不真正执行 java（环境无关）。
"""
import contextlib
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("format_jdt_gate", REPO / "tools" / "format-jdt-gate.py")
fjg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fjg)


CLEAN_JAVA = "package x;\npublic class Good {\n    public void ok() {\n    }\n}\n"


def _mk_clean_git_repo():
    import subprocess as sp
    td = tempfile.TemporaryDirectory()
    root = pathlib.Path(td.name)
    sp.run(["git", "init", "-q", td.name], check=True)
    sp.run(["git", "-C", td.name, "config", "user.email", "t@e"], check=True)
    sp.run(["git", "-C", td.name, "config", "user.name", "t"], check=True)
    (root / "src").mkdir(parents=True)
    (root / "src" / "A.java").write_text(CLEAN_JAVA, encoding="utf-8")
    sp.run(["git", "-C", td.name, "add", "-A"], check=True)
    sp.run(["git", "-C", td.name, "commit", "-qm", "feat: T-001 init"], check=True)
    return td, root


class TestJdtGate(unittest.TestCase):

    def test_closure_ready_missing(self):
        self.assertFalse(fjg._closure_ready(pathlib.Path("/no/such/lib")))

    def test_closure_ready_names(self):
        # 只要所有必需 jar 文件名在目录中就绪（不校验内容）
        with mock.patch.object(pathlib.Path, "is_dir", return_value=True), \
             mock.patch.object(pathlib.Path, "glob", return_value=[
                 pathlib.Path(n) for _, n in fjg.JDT_JARS]):
            self.assertTrue(fjg._closure_ready(pathlib.Path("/fake/lib")))

    def test_find_java_explicit_wins(self):
        explicit = pathlib.Path("/usr/bin/java")
        with mock.patch.object(pathlib.Path, "exists", return_value=True), \
             mock.patch.object(pathlib.Path, "is_dir", return_value=False), \
             mock.patch("os.access", return_value=True):
            self.assertEqual(fjg.find_java(str(explicit)), explicit)

    def test_find_java_none(self):
        # 环境解耦：clear=True 清掉 CI runner 预设的 JAVA_HOME；exists mock 阻断
        # 任何真实 JDK 路径命中（GitHub runner 预装 temurin-17 于 /usr/lib/jvm）
        with mock.patch.object(fjg, "_read_env_yaml", return_value={}), \
             mock.patch.dict("os.environ", {}, clear=True), \
             mock.patch("shutil.which", return_value=None), \
             mock.patch("pathlib.Path.is_dir", return_value=False), \
             mock.patch("pathlib.Path.glob", return_value=[]), \
             mock.patch("pathlib.Path.exists", return_value=False):
            self.assertIsNone(fjg.find_java(None))

    def test_dry_run_exit_mapping(self):
        # wrapper rc=0 时判定为 PASS(0)
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=0, stdout="JdtFormatCheck: files=2 differ=0 diffLines=0", stderr="")), \
             mock.patch.object(pathlib.Path, "exists", return_value=True):
            self.assertEqual(fjg.dry_run("/j", "/lib", "/build", "/x.xml", "/src"), 0)
        # wrapper rc=1（差异）→ WARN/FAIL 按 differ 数
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=1, stdout="JdtFormatCheck: files=2 differ=1 diffLines=5", stderr="")), \
             mock.patch.object(pathlib.Path, "exists", return_value=True):
            self.assertEqual(fjg.dry_run("/j", "/lib", "/build", "/x.xml", "/src"), 1)
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=1, stdout="JdtFormatCheck: files=2 differ=9 diffLines=100", stderr="")), \
             mock.patch.object(pathlib.Path, "exists", return_value=True):
            self.assertEqual(fjg.dry_run("/j", "/lib", "/build", "/x.xml", "/src"), 2)
        # wrapper 非 0/1 → ENV(3)
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=2, stdout="", stderr="boom")), \
             mock.patch.object(pathlib.Path, "exists", return_value=True):
            self.assertEqual(fjg.dry_run("/j", "/lib", "/build", "/x.xml", "/src"), 3)


    def test_dry_run_files_list_writes_list_file(self):
        # --files-list：files-list.txt 写入 build_dir 且 cmd 带 --files-file；子集生效
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            build = pathlib.Path(td)
            with mock.patch.object(fjg, "run", return_value=mock.Mock(
                    returncode=0, stdout="JdtFormatCheck: files=1 differ=0 diffLines=0",
                    stderr="")), \
                 mock.patch.object(pathlib.Path, "exists", return_value=True):
                rc = fjg.dry_run("/j", td, str(build), "/x.xml", "/src",
                                 files_list=["a.java", "b/c.java"])
                self.assertEqual(rc, 0)
                cmd = fjg.run.call_args[0][0]
                self.assertIn("--files-file", cmd)
            txt = (build / "files-list.txt").read_text(encoding="utf-8")
            self.assertIn("a.java", txt)
            self.assertIn("b/c.java", txt)

    def test_main_files_list_parsed(self):
        # main 参数解析：--files-list 逗号/空格分隔 → 传给 dry_run
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(fjg, "dry_run", return_value=0) as dr, \
                 mock.patch.object(fjg, "find_java", return_value="/j"), \
                 mock.patch.object(fjg, "find_lib_dir", return_value=("/lib", "/build")), \
                 mock.patch.object(fjg, "_closure_ready", return_value=True):
                rc = fjg.main([td, "--batch", "--files-list", "a.java,b.java c.java"])
                self.assertEqual(rc, 0)
                self.assertEqual(dr.call_args.kwargs.get("files_list"),
                                 ["a.java", "b.java", "c.java"])

class TestJdtGateIncremental(unittest.TestCase):
    """P51 增量差分：hunk 解析 / 交集判定 / 改动行范围 / dry_run_incremental 出口映射。"""

    def test_parse_hunk_ranges(self):
        txt = "@@ -10 +10,5 @@\n@@ -1,3 +1,3 @@\n@@ -5 +6 @@\n"
        self.assertEqual(fjg._parse_hunk_ranges(txt, "old"), [(10, 10), (1, 3), (5, 5)])
        self.assertEqual(fjg._parse_hunk_ranges(txt, "new"), [(10, 14), (1, 3), (6, 6)])

    def test_overlaps(self):
        self.assertTrue(fjg._overlaps([(10, 15)], [(14, 20)]))
        self.assertTrue(fjg._overlaps([(10, 15)], [(15, 15)]))
        self.assertFalse(fjg._overlaps([(10, 15)], [(16, 20)]))
        self.assertFalse(fjg._overlaps([], [(1, 5)]))

    def test_changed_line_ranges_tracked(self):
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=0, stdout="@@ -10 +10,5 @@\n", stderr="")):
            self.assertEqual(fjg._changed_line_ranges("/src", "A.java", 100), [(10, 14)])

    def test_changed_line_ranges_untracked_full(self):
        # git diff HEAD 空（未跟踪）→ git status ?? → 整文件视为新增
        seq = [
            mock.Mock(returncode=0, stdout="", stderr=""),                 # git diff HEAD
            mock.Mock(returncode=0, stdout="?? src/A.java\n", stderr=""),  # git status
        ]
        with mock.patch.object(fjg, "run", side_effect=seq):
            self.assertEqual(fjg._changed_line_ranges("/src", "src/A.java", 42), [(1, 42)])

    def test_changed_line_ranges_no_head_full(self):
        # 无 HEAD 提交（git diff HEAD 报错）→ 整文件保守拦截
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=128, stdout="", stderr="fatal: ambiguous")):
            self.assertEqual(fjg._changed_line_ranges("/src", "A.java", 7), [(1, 7)])

    def test_dry_run_incremental_new_diff_blocks(self):
        # dry_run 报 differ；dumped 存在且 JDT hunk 命中改动行 → NEW-DIFF → WARN(1)
        def fake_dry_run(_j, _l, _b, _x, src_dir, **kw):
            dump = kw["dump_dir"]
            (dump / "A.java").write_text("line1\nline2\nline3\n", encoding="utf-8")
            return 1
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            src = root / "src"; src.mkdir()
            (src / "A.java").write_text("line1\nline2\nline3\n", encoding="utf-8")
            with mock.patch.object(fjg, "dry_run", side_effect=fake_dry_run), \
                 mock.patch.object(fjg, "_changed_line_ranges", return_value=[(2, 2)]), \
                 mock.patch.object(fjg, "_jdt_diff_hunks", return_value=[(1, 2)]):
                rc = fjg.dry_run_incremental("/j", "/lib", "/build", "/x.xml", str(src), ["A.java"])
        self.assertEqual(rc, 1)

    def test_dry_run_incremental_baseline_exempt(self):
        # JDT hunk 未触碰改动行 → BASELINE 豁免 → PASS(0)
        def fake_dry_run(_j, _l, _b, _x, src_dir, **kw):
            dump = kw["dump_dir"]
            (dump / "A.java").write_text("line1\nline2\nline3\n", encoding="utf-8")
            return 1
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            src = root / "src"; src.mkdir()
            (src / "A.java").write_text("line1\nline2\nline3\n", encoding="utf-8")
            with mock.patch.object(fjg, "dry_run", side_effect=fake_dry_run), \
                 mock.patch.object(fjg, "_changed_line_ranges", return_value=[(10, 12)]), \
                 mock.patch.object(fjg, "_jdt_diff_hunks", return_value=[(1, 2)]):
                rc = fjg.dry_run_incremental("/j", "/lib", "/build", "/x.xml", str(src), ["A.java"])
        self.assertEqual(rc, 0)

    def test_dry_run_incremental_clean_pass(self):
        # dry_run 全一致（0）→ 直接 PASS
        with mock.patch.object(fjg, "dry_run", return_value=0):
            rc = fjg.dry_run_incremental("/j", "/lib", "/build", "/x.xml", "/src", ["A.java"])
        self.assertEqual(rc, 0)

    def test_dry_run_incremental_env(self):
        with mock.patch.object(fjg, "dry_run", return_value=3):
            rc = fjg.dry_run_incremental("/j", "/lib", "/build", "/x.xml", "/src", ["A.java"])
        self.assertEqual(rc, 3)


    def test_dry_run_apply_flag(self):
        # --apply 透传：apply=True 命令追加 --apply，且返回 0（写回完成即成功）
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=0,
                stdout="JdtFormatCheck: files=2 differ=1 diffLines=9 [apply 完成]", stderr="")), \
             mock.patch.object(pathlib.Path, "exists", return_value=True):
            self.assertEqual(fjg.dry_run("/j", "/lib", "/build", "/x.xml", "/src", apply=True), 0)
            cmd = fjg.run.call_args[0][0]
            self.assertIn("--apply", cmd)

    def test_changed_clean_repo_shortcut(self):
        # --changed 且无改动：环境探测前短路，无需 JDK/JDT（应 0）
        td, root = _mk_clean_git_repo()
        try:
            args = [str(root / "src"), "--batch", "--changed"]
            self.assertEqual(fjg.main(args), 0)
        finally:
            td.cleanup()

    def test_changed_non_git_falls_back(self):
        # 非 git 目录：--changed 不短路（继续环境流程；无 JDK → batch skip/3）
        import unittest.mock as mock
        with tempfile.TemporaryDirectory() as td:
            (pathlib.Path(td) / "src").mkdir()
            with mock.patch.object(fjg, "dry_run", return_value=0) as dr:
                args = [str(pathlib.Path(td) / "src"), "--batch", "--changed"]
                fjg.main(args)
                dr.assert_called_once()  # 回退：仍然走到 dry_run

    def test_dry_run_ignore_file_flag(self):
        # --ignore-file 透传：ignore_file 非空时命令追加
        with mock.patch.object(fjg, "run", return_value=mock.Mock(
                returncode=0, stdout="JdtFormatCheck: files=2 differ=0 diffLines=0", stderr="")), \
             mock.patch.object(pathlib.Path, "exists", return_value=True):
            self.assertEqual(fjg.dry_run("/j", "/lib", "/build", "/x.xml", "/src",
                                         ignore_file="/ig.txt"), 0)
            cmd = fjg.run.call_args[0][0]
            self.assertIn("--ignore-file", cmd)
            self.assertEqual(cmd[cmd.index("--ignore-file") + 1], "/ig.txt")

# ======================================================================
# Gate Result Contract V1（frozen 2026-09-30）— Failure-Proof
#
# 目的：证明 Result Contract 是真实出口，而非装饰。
# 若有人改动检查规则、exit 语义、stage/outcome 绑定或删掉任一路径的 Result，
# 以下测试必挂。
#
# 硬约束（见 reports/P79-CONTRACT-EVALUATOR-V1.md 附节）：
#   exit code 是进程通信机制，不是 Result Contract -> 不得用 exit 反推 outcome
#   stage 与 outcome 正交
#   facts 是判定依据（Runner 可依赖），diagnostics 仅审计（Runner 不得依赖）
#   stage=unclassified 是 Contract Gap 的显式机器状态，不得被猜测映射
# ======================================================================


def _json_result(argv):
    """运行 --json 并返回 (exit_code, Result dict)。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = fjg.main(argv)
    lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
    assert lines, "stdout 无结构化结果 —— Result Contract 出口缺失"
    return code, json.loads(lines[-1])


def _reset_json_mode():
    fjg._JSON_MODE = False


class TestGateResultContract(unittest.TestCase):

    def setUp(self):
        _reset_json_mode()

    def tearDown(self):
        _reset_json_mode()

    # ---- Schema 形状 ----

    def test_schema_shape_is_exact(self):
        _, r = _json_result(["/no/such/dir-xyz", "--json"])
        self.assertEqual(set(r), {"gate", "stage", "outcome", "facts", "diagnostics"})
        self.assertEqual(r["gate"], "format-jdt-c2")
        self.assertIn(r["stage"], {"input", "check", "env", "unclassified"})
        self.assertIn(r["outcome"], {"passed", "warned", "failed", "not-applicable"})

    def test_json_mode_keeps_human_output_off_stdout(self):
        # stdout 只能有 JSON —— 否则 Runner 必须解析文本，正是硬约束禁止的
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            fjg.main(["/no/such/dir-xyz", "--json"])
        for line in buf.getvalue().splitlines():
            if line.strip():
                json.loads(line)  # 非 JSON 行会直接抛错

    # ---- input 路径（与 check 路径同为 exit 2，由 stage 消歧）----

    def test_input_path_is_stage_input(self):
        code, r = _json_result(["/no/such/dir-xyz", "--json"])
        self.assertEqual(code, 2)
        self.assertEqual((r["stage"], r["outcome"]), ("input", "failed"))

    def test_exit2_is_not_ambiguous_between_input_and_check(self):
        # 硬约束直接反证：exit 2 同时出现在 input 与 check(failed) 两条路径
        c1, r1 = _json_result(["/no/such/dir-xyz", "--json"])
        self.assertEqual(c1, 2)
        # check 侧的 exit 2 由 dry_run 的 differ 阈值产生（下方 threshold 测试覆盖），
        # 此处断言 input 侧的 facts 为空 —— 二者不共享同一 facts 形状
        self.assertEqual(r1["facts"], {})

    # ---- env 路径 ----

    def test_env_failed_when_java_missing(self):
        with mock.patch.object(fjg, "find_java", return_value=None), \
             mock.patch.object(fjg, "_closure_ready", return_value=True):
            code, r = _json_result(["/tmp", "--json", "--batch"])
        self.assertEqual(code, 3)
        self.assertEqual((r["stage"], r["outcome"]), ("env", "failed"))

    def test_env_failed_when_closure_incomplete(self):
        with mock.patch.object(fjg, "find_java", return_value="/usr/bin/java"), \
             mock.patch.object(fjg, "_closure_ready", return_value=False):
            code, r = _json_result(["/tmp", "--json", "--batch"])
        self.assertEqual(code, 3)
        self.assertEqual((r["stage"], r["outcome"]), ("env", "failed"))

    def test_skip_yields_not_applicable(self):
        with mock.patch.object(fjg, "find_java", return_value=None), \
             mock.patch.object(fjg, "_closure_ready", return_value=True):
            code, r = _json_result(["/tmp", "--json", "--batch", "--skip"])
        self.assertEqual(code, 0)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "not-applicable"))

    # ---- unclassified：Contract Gap 的显式机器状态 ----

    def test_user_abort_is_unclassified_not_env(self):
        # 用户主动中止既非输入错误、非质量失败、非环境失败 —— 不得塞进 env/check
        with mock.patch.object(fjg, "find_java", return_value=None), \
             mock.patch.object(fjg, "interact", return_value="a"):
            code, r = _json_result(["/tmp", "--json"])
        self.assertEqual(code, 3)
        self.assertEqual(r["stage"], "unclassified")
        self.assertEqual(r["outcome"], "failed")

    def test_apply_with_json_is_marked_deferred_not_invented(self):
        # apply 的 Result Contract 已延后 —— 必须显式标记 unclassified，
        # 不得编造 stage/outcome，也不得谎报 passed
        code, r = _json_result(["/tmp", "--json", "--apply"])
        self.assertEqual(r["stage"], "unclassified")
        self.assertEqual(r["outcome"], "failed")
        self.assertIn("deferred", r["diagnostics"])
        self.assertEqual(code, 2)

    # ---- check 路径：differ 阈值（0 / 1..5 / >5）----

    def _differ_result(self, differ):
        """让真实 dry_run 跑完 differ 解析（只 mock 进程边界 run()）。"""
        tmp = tempfile.mkdtemp()
        build = pathlib.Path(tmp) / "build"
        build.mkdir()
        # 预置 class 文件，dry_run 才会跳过 javac 直接调 wrapper
        (build / "JdtFormatCheck.class").write_bytes(b"stub")
        with mock.patch.object(fjg, "find_java", return_value="/usr/bin/java"), \
             mock.patch.object(fjg, "_closure_ready", return_value=True), \
             mock.patch.object(fjg, "find_lib_dir", return_value=(tmp, build)), \
             mock.patch.object(fjg, "run") as m:
            m.return_value = mock.Mock(returncode=0 if not differ else 1,
                                       stdout=f"differ={differ}\nfiles=\n", stderr="")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                fjg.main(["/tmp", "--json"])
            lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
            assert lines, "stdout 无结构化结果"
            return json.loads(lines[-1])

    def test_differ_zero_is_passed(self):
        r = self._differ_result(0)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "passed"))
        self.assertEqual(r["facts"], {"differ": 0})

    def test_differ_within_threshold_is_warned(self):
        r = self._differ_result(5)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "warned"))
        self.assertEqual(r["facts"], {"differ": 5})

    def test_differ_above_threshold_is_failed(self):
        r = self._differ_result(6)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "failed"))
        self.assertEqual(r["facts"], {"differ": 6})

    def _wrapper_broken_result(self, rc, stdout):
        """wrapper 自身失败的路径（rc 非 0/1，或 stdout 缺 files=）。"""
        tmp = tempfile.mkdtemp()
        build = pathlib.Path(tmp) / "build"
        build.mkdir()
        (build / "JdtFormatCheck.class").write_bytes(b"stub")
        with mock.patch.object(fjg, "find_java", return_value="/usr/bin/java"), \
             mock.patch.object(fjg, "_closure_ready", return_value=True), \
             mock.patch.object(fjg, "find_lib_dir", return_value=(tmp, build)), \
             mock.patch.object(fjg, "run") as m:
            m.return_value = mock.Mock(returncode=rc, stdout=stdout, stderr="boom")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                fjg.main(["/tmp", "--json"])
            lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
            assert lines, "stdout 无结构化结果"
            return json.loads(lines[-1])

    def test_wrapper_rc2_is_env_failed(self):
        # wrapper 仅退出 0/1/2；rc=2 是用法错误 -> 工具启动/执行异常，非代码质量
        r = self._wrapper_broken_result(2, "files=\n")
        self.assertEqual((r["stage"], r["outcome"]), ("env", "failed"))
        self.assertEqual(r["facts"], {"wrapper_rc": 2})

    def test_wrapper_missing_files_marker_is_env_failed(self):
        # stdout 缺 files= 亦判 wrapper 失败（:314 第二个条件）
        r = self._wrapper_broken_result(0, "differ=0\n")
        self.assertEqual((r["stage"], r["outcome"]), ("env", "failed"))

    def test_threshold_boundary_is_five(self):
        # 阈值常量被改动时必挂（DIFF_WARN_MAX_FILES=5）
        self.assertEqual(fjg.DIFF_WARN_MAX_FILES, 5)

    # ---- 死代码留档：wrapper rc=3 不存在 ----

    def test_wrapper_never_exits_three(self):
        # 核验依据：JdtFormatCheck.java 的 System.exit 仅 2 处（:35 -> 2 用法错误、
        # :135 -> 0/1），故 format-jdt-gate.py 中 `if rc == 3` 永不可达。
        # 若 wrapper 将来新增 exit 3，本测试提醒重新评估 :227 的死代码与 schema。
        src = (REPO / "tools" / "jdt-format-gate" / "JdtFormatCheck.java").read_text(encoding="utf-8")
        exits = [ln.strip() for ln in src.splitlines() if "System.exit" in ln]
        self.assertEqual(len(exits), 2, f"wrapper 退出点数量变化，需重新评估：{exits}")

    # ---- setup 失败不得返回成功（独立 bugfix 的 Failure-Proof）----

    def test_setup_environment_checksum_mismatch_returns_falsy(self):
        # 根因回归：checksum 不匹配曾 return 3 —— 3 是真值，
        # 会让 `0 if ok else 3` 退出 0（报成功）、让 `lib, build = res` 抛 TypeError。
        tmp = tempfile.mkdtemp()
        lib = pathlib.Path(tmp) / "lib"
        lib.mkdir()
        _, fname = fjg.JDT_JARS[0]
        target = lib / fname
        target.with_name(target.name + ".sha256").write_text("deadbeef\n", encoding="utf-8")

        def fake_urlretrieve(_url, dest):
            pathlib.Path(dest).write_bytes(b"payload")

        import urllib.request
        with mock.patch.object(fjg, "LIB_DIR", lib), \
             mock.patch.object(urllib.request, "urlretrieve", side_effect=fake_urlretrieve), \
             mock.patch.object(fjg, "run",
                               return_value=mock.Mock(returncode=0, stdout="", stderr="")):
            res = fjg.setup_environment("/usr/bin/java")
        self.assertIsNone(res)
        self.assertFalse(res, "checksum 失败必须为假值，否则调用方会误判成功")

    def test_setup_failure_exits_nonzero(self):
        # 用户可见不变量：--setup 失败必须非 0 退出
        with mock.patch.object(fjg, "find_java", return_value="/usr/bin/java"), \
             mock.patch.object(fjg, "setup_environment", return_value=None):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fjg.main(["/tmp", "--setup"])
        self.assertEqual(code, 3)

    def test_setup_truthy_non_tuple_is_not_success(self):
        # 防御：真值但非二元组不得被当作成功（3 / "" 之外的意外值同样安全）
        with mock.patch.object(fjg, "find_java", return_value="/usr/bin/java"), \
             mock.patch.object(fjg, "setup_environment", return_value=3):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fjg.main(["/tmp", "--setup", "--json"])
            lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
            result = json.loads(lines[-1])
        self.assertEqual(code, 3)
        self.assertEqual((result["stage"], result["outcome"]), ("env", "failed"))

    def test_setup_success_still_exits_zero(self):
        # 回归：修复不得影响成功路径
        with mock.patch.object(fjg, "find_java", return_value="/usr/bin/java"), \
             mock.patch.object(fjg, "setup_environment", return_value=("/l", "/b")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fjg.main(["/tmp", "--setup"])
        self.assertEqual(code, 0)

    # ---- 回归防护：新增出口不得改变既有 exit 行为 ----

    def test_json_flag_does_not_change_exit_semantics(self):
        with mock.patch.object(fjg, "find_java", return_value=None), \
             mock.patch.object(fjg, "_closure_ready", return_value=True):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                plain = fjg.main(["/tmp", "--batch"])
            code_json, _ = _json_result(["/tmp", "--json", "--batch"])
        self.assertEqual(plain, code_json)



# ======================================================================
# 审计 N1（独立 Gate fix）：--changed 采集必须展开未跟踪目录
# 与 format-check 同一缺陷、同一修法（`-uall`）。同时按**现有**语义
# 记录两处不同缺陷（N3a / N3b），本次不修。
# ======================================================================


class TestJdtChangedFileCollection(unittest.TestCase):

    def setUp(self):
        import subprocess as sp
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        for cmd in (["git", "init", "-q", str(self.root)],
                    ["git", "-C", str(self.root), "config", "user.email", "t@example.com"],
                    ["git", "-C", str(self.root), "config", "user.name", "t"],
                    ["git", "-C", str(self.root), "config", "commit.gpgsign", "false"]):
            sp.run(cmd, check=True, capture_output=True)
        (self.root / "README.md").write_text("x\n", encoding="utf-8")
        sp.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "commit", "-qm", "init"],
               check=True, capture_output=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _rels(self):
        return fjg._changed_java_files(str(self.root))

    def test_1_java_inside_untracked_directory_is_collected(self):
        # 回归 N1：修复前返回 []（`?? newmod/` 整条被 .java 过滤丢弃）
        # 注意本 gate 的契约：返回**相对 src_dir** 的路径（见其 docstring）。
        # 此处 src_dir == 仓根，故 newmod/C.java 的相对路径即 newmod/C.java。
        d = self.root / "newmod"
        d.mkdir()
        (d / "C.java").write_text("class C {}\n", encoding="utf-8")
        self.assertEqual(self._rels(), ["newmod/C.java"])

    def test_1b_relative_to_subdirectory_src_dir(self):
        # src_dir 为子目录时，路径应相对该子目录
        d = self.root / "newmod"
        d.mkdir()
        (d / "C.java").write_text("class C {}\n", encoding="utf-8")
        self.assertEqual(fjg._changed_java_files(str(d)), ["C.java"])

    def test_2_untracked_single_java(self):
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        self.assertEqual(sorted(self._rels()), ["A.java"])

    def test_3_tracked_modified_java(self):
        import subprocess as sp
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        sp.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "commit", "-qm", "add A"],
               check=True, capture_output=True)
        (self.root / "A.java").write_text("class A { int x; }\n", encoding="utf-8")
        self.assertEqual(sorted(self._rels()), ["A.java"])

    def test_4_deleted_java_is_collected_n3a_not_fixed(self):
        """**现有**语义：`format-jdt-c2` 不检查 p.exists()，会采集已删除文件。

        与 `format-check.py:519`（含 `p.exists()`）不同。已删除的路径会被写入
        `--files-list`，wrapper 可能因此失败并报 env/failed（假阻断）。
        不在 N1 范围内，本次不修 —— 单列为 N3a。
        """
        import subprocess as sp
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        sp.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "commit", "-qm", "add A"],
               check=True, capture_output=True)
        (self.root / "A.java").unlink()
        self.assertIn("A.java", self._rels(), "N3a 现有语义：已删除文件仍被采集（未修）")

    def test_5_staged_rename_yields_garbage_rel_n3b_not_fixed(self):
        """**现有**语义：已暂存重命名返回 `A.java -> C.java` 这一非路径字符串。

        会被写入 `--files-list`。不在 N1 范围内，本次不修 —— 单列为 N3b。
        """
        import subprocess as sp
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        sp.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "commit", "-qm", "add A"],
               check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "mv", "A.java", "C.java"],
               check=True, capture_output=True)
        self.assertIn("A.java -> C.java", self._rels(), "N3b 现有语义（原样记录）")

    def test_6_non_git_returns_none(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(fjg._changed_java_files(td))


if __name__ == "__main__":
    unittest.main()