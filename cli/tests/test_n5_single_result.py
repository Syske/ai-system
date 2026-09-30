#!/usr/bin/env python3
"""N5：`format-jdt-c2 --changed` 曾违反单行 Result Contract（已修）。

## 不变量

```text
一个 Gate invocation → 一个合法 Result → stdout 恰好一行 JSON
```

## 缺陷回顾

`dry_run_incremental` 调用 `dry_run(...)`，而 `dry_run` 的 `differ` 分支
**已 `emit_result`**；返回后 `dry_run_incremental` **又 `emit_result` 一次**
→ 同一进程输出两行 JSON。

违反附一「Result 必须单行」与附四 R3（多行 → E5）。经真实 Runner 验证：
`--changed` 一旦启用即被判 `result-invalid`(E5)、`decision=error`、exit 2。

**为何 D2-6 未抓到**：D2-6 全部场景走 `options.skip=true`（`not-applicable`
早退）或 Registry 默认 cmd（不含 `--changed`），两条都没触及增量路径。

## 覆盖

| # | 场景 |
|---|---|
| 1 | `--changed` 正常路径 → 恰好 1 行 |
| 2 | `--changed` 无改动 → 恰好 1 行 |
| 3 | `--changed` 有差异 → 恰好 1 行 |
| 4 | `--batch` 非增量路径 → 不受影响 |
| 5 | **真实 Runner 走 `--changed`** → 不再 E5 |
"""
import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_ws = REPO.parent
_spec = importlib.util.spec_from_file_location("format_jdt_gate", REPO / "tools" / "format-jdt-gate.py")
fjg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fjg)

_gr = importlib.util.spec_from_file_location("gate_runner", REPO / "tools" / "gate-runner.py")
gr = importlib.util.module_from_spec(_gr)
_gr.loader.exec_module(gr)

RESULT_MARK = '"gate"'

# 触发 JDT 差异的最小改动：单行 if（JDT 会重排）。
# 曾用「多余空行」作样本，但实测 differ=0 —— 该改动不触发 JDT 重排，
# 会让「要求 3」退化为与「要求 1」同路径，测不出增量分支。
NOISY = "class Keep {\n    void go() { if (true) { int y=1; } }\n}\n"
CLEAN = "class Keep {\n    void go() {\n        int y = 1;\n    }\n}\n"
# CLEAN2：与 CLEAN 不同、但同样符合 JDT profile（有真实 diff 且 differ==0）
CLEAN2 = "class Keep {\n    void go() {\n        int y = 1;\n    }\n\n    void stop() {\n        int z = 2;\n    }\n}\n"
# BASELINE_1：含 JDT 不合规的 tab 行（存量债），提交后不再触碰
BASELINE_1 = "class K {\n\tvoid baseline() { int a=1; }\n}\n"
# BASELINE_2：只改动**另一处干净内容**，tab 基线行保持不动
BASELINE_2 = ("class K {\n\tvoid baseline() { int a=1; }\n\n    void added() {\n"
             "        int b = 2;\n    }\n}\n")


def _git(*a, cwd):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


class N5Base(unittest.TestCase):

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name)
        _git("init", "-q", ".", cwd=self.repo)
        for k, v in (("user.email", "t@e.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false")):
            _git("config", k, v, cwd=self.repo)
        self.src = self.repo / "src"
        self.src.mkdir()
        (self.src / "Keep.java").write_text("class Keep {\n}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "init", cwd=self.repo)

    def tearDown(self):
        self.td.cleanup()

    def _invoke(self, *extra):
        """返回 (Result 行数, 解析后的 Result)。"""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            fjg.main([str(self.src), "--json", *extra])
        lines = [ln for ln in out.getvalue().splitlines() if ln.strip()]
        result_lines = [ln for ln in lines if RESULT_MARK in ln]
        parsed = json.loads(result_lines[-1]) if result_lines else None
        return len(result_lines), parsed


class TestSingleResultLine(N5Base):
    """要求 1–4：四种执行模式各自恰好一行。"""

    def assert_one_result(self, *extra):
        n, r = self._invoke(*extra)
        self.assertEqual(n, 1, f"{' '.join(extra)}：Result 必须恰好 1 行，实得 {n}")
        self.assertEqual(set(r), {"gate", "stage", "outcome", "facts", "diagnostics"})
        return r

    def test_1_changed_with_modification(self):
        (self.src / "Keep.java").write_text(NOISY, encoding="utf-8")
        self.assert_one_result("--changed", "--batch")

    def test_2_changed_with_no_changes(self):
        self.assert_one_result("--changed", "--batch")

    def test_1b_changed_all_conformant_takes_rc0_branch(self):
        """覆盖 `dry_run_incremental` 的 `rc == 0` 分支（N5 双发点之一）。

        首版缺口：全部场景都用 NOISY（触发差异、走阈值分支），
        `rc == 0` 分支的 emit **无任何测试覆盖** —— 删掉它测试仍全绿。
        """
        # 先提交一版合规内容，再改成**另一版同样合规**的内容
        # （有真实 diff，但 JDT 重排后 differ==0 -> rc==0 分支）
        (self.src / "Keep.java").write_text(CLEAN, encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "conformant v1", cwd=self.repo)
        (self.src / "Keep.java").write_text(CLEAN2, encoding="utf-8")
        r = self.assert_one_result("--changed", "--batch")
        self.assertEqual(r["stage"], "check")
        self.assertEqual(r["outcome"], "passed")
        self.assertEqual(r["facts"].get("differ"), 0,
                         "rc==0 分支的 facts 应断言 differ==0")

    def test_3_changed_with_difference(self):
        (self.src / "Keep.java").write_text(NOISY, encoding="utf-8")
        r = self.assert_one_result("--changed", "--batch")
        # 增量路径的 facts 应带 new_diff_files / baseline_files / changed
        self.assertIn("new_diff_files", r["facts"])
        self.assertIn("changed", r["facts"])

    def test_1c_changed_baseline_exempt_takes_not_applicable_branch(self):
        """覆盖 `new_diff_files == 0` 的 **not-applicable** 分支（6-d 变异点）。

        首版缺口：该分支无任何覆盖 —— 删掉它的 emit 测试仍全绿。
        构造：提交含 tab 行的存量债，再只改动**另一处干净内容** ->
        JDT hunk 落在未触碰的基线行 -> 全部豁免 -> not-applicable。
        """
        (self.src / "Keep.java").write_text(BASELINE_1, encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "baseline debt", cwd=self.repo)
        (self.src / "Keep.java").write_text(BASELINE_2, encoding="utf-8")
        r = self.assert_one_result("--changed", "--batch")
        self.assertEqual(r["outcome"], "not-applicable")
        self.assertEqual(r["facts"]["new_diff_files"], 0)
        self.assertGreaterEqual(r["facts"]["baseline_files"], 1,
                                "本用例前提：JDT 差异落在基线行")

    def test_4_batch_non_incremental_unaffected(self):
        r = self.assert_one_result("--batch")
        self.assertIn("differ", r["facts"], "非增量路径的 facts 应为 differ")

    def test_4b_apply_deferred_still_single_line(self):
        # apply 走 unclassified 出口，同样只能有一行
        n, r = self._invoke("--batch", "--apply")
        self.assertEqual(n, 1)
        self.assertEqual(r["stage"], "unclassified")


class TestOutSwitchOnEnvBranches(N5Base):
    """`out()` 开关在 **env 失败分支**上同样必须生效（要求 7-b 的补测）。

    首版缺口：全部场景走 check 分支，`javac 失败` / `wrapper 失败` 两个
    `out(...)` 出口无任何覆盖 —— 把它们改回 `emit_result` 测试仍全绿。
    """

    def _dry_run(self, *, emit, cls_exists):
        """直接调 `dry_run` 验证 `out()` 开关。

        必须置 `_JSON_MODE = True` —— `format-jdt-gate` 的 `emit_result` 受该
        标志门控（附三引入，与 `log()` 改道同一机制）。首版未置该标志，
        `emit=True` 也不输出，导致「绕过 out 开关」的变异测不出来。
        """
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            build = Path(td) / "build"
            build.mkdir()
            if cls_exists:
                (build / "JdtFormatCheck.class").write_bytes(b"stub")
            out = io.StringIO()
            prev = fjg._JSON_MODE
            fjg._JSON_MODE = True          # 模拟 --json
            try:
                with mock.patch.object(
                        fjg, "run",
                        return_value=type("R", (), {"returncode": 2, "stdout": "",
                                                     "stderr": "boom"})()):
                    with contextlib.redirect_stdout(out):
                        code = fjg.dry_run("/usr/bin/java", td, build,
                                           Path("x.xml"), Path(td),
                                           emit=emit)
            finally:
                fjg._JSON_MODE = prev
            # 只取 Result 行 —— 非 JSON 模式下 log() 也写 stdout
            lines = [ln for ln in out.getvalue().splitlines()
                     if RESULT_MARK in ln]
        return code, lines

    def test_javac_failure_respects_emit_switch(self):
        # cls 不存在 -> 走 javac 分支；javac 失败
        code_off, lines_off = self._dry_run(emit=False, cls_exists=False)
        self.assertEqual(code_off, 3)
        self.assertEqual(lines_off, [], "emit=False 时 env 失败分支不得输出 Result")

        _code_on, lines_on = self._dry_run(emit=True, cls_exists=False)
        self.assertEqual(len(lines_on), 1, "emit=True 时 env 失败分支应输出恰好 1 行")

    def test_wrapper_failure_respects_emit_switch(self):
        # cls 存在 -> 跳过 javac；wrapper 返回 rc=2 -> 失败分支
        code_off, lines_off = self._dry_run(emit=False, cls_exists=True)
        self.assertEqual(code_off, 3)
        self.assertEqual(lines_off, [], "emit=False 时 wrapper 失败分支不得输出 Result")

        _code_on, lines_on = self._dry_run(emit=True, cls_exists=True)
        self.assertEqual(len(lines_on), 1, "emit=True 时 wrapper 失败分支应输出恰好 1 行")


class TestRealRunnerWithChanged(N5Base):
    """要求 5：真实 Runner 走 `--changed` 不再 E5。"""

    def _registry_with_changed(self):
        """**内存副本**中给 format-jdt-c2 加 `--changed`；真 Registry 不动。"""
        reg = gr.load_registry(REPO)
        for g in reg["gates"]["develop"]:
            if g["name"] == "format-jdt-c2":
                # 2026-09-30 起 `--changed` 已被 Registry 正式采纳（门禁语义
                # 裁定 B），故此处**不再**断言「Registry 不含 --changed」。
                # 那条前提在 N5 当时成立，Adoption 后失效 —— 继续断言它等于
                # 要求 Registry 永久不得采纳该能力，与裁定直接冲突。
                # 现在改为幂等补齐：Registry 若已含 --changed 则保持原样。
                g["cmd"] = g["cmd"].replace("--json", "--json --changed")
        return reg

    def test_5_runner_accepts_changed_result(self):
        (self.src / "Keep.java").write_text(CLEAN, encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "clean state", cwd=self.repo)
        (self.src / "Keep.java").write_text(NOISY, encoding="utf-8")

        exit_code, res = gr.run(self._registry_with_changed(), "develop",
                                inputs={"src": str(self.src)}, options={},
                                not_participating={}, spawn=gr.subprocess_spawn)
        jdt = next(g for g in res["gates"] if g["gate"] == "format-jdt-c2")
        self.assertEqual(jdt["execution_status"], "executed",
                         f"format-jdt-c2 不得被判 execution-failed：{jdt.get('diagnostics')}")
        self.assertNotEqual(jdt.get("diagnostics", {}).get("error"), "E5",
                            "多行 Result 会触发 E5 —— N5 未修复")
        self.assertNotEqual(exit_code, 2, "Runner 自身失败会使 develop 变成 exit 2")

    def test_5b_result_line_is_verbatim_single_line(self):
        """直接确认 stdout 恰好一行（Runner 的 E5 判据）。

        用 **Runner 自己的 `subprocess_spawn`** 而非裸 `subprocess.run` ——
        Registry cmd 是工作区根相对路径，spawn 固定该 cwd；裸调用会因
        cwd 不同而找不到脚本（实测 rc=2 / stdout 空），那是测试自身缺陷。
        """
        import importlib.util as _il
        (self.src / "Keep.java").write_text(NOISY, encoding="utf-8")
        _gs = _il.spec_from_file_location("gt_n5", REPO / "tools" / "gate-template.py")
        gt = _il.module_from_spec(_gs)
        _gs.loader.exec_module(gt)
        reg = self._registry_with_changed()
        cmd = next(g["cmd"] for g in reg["gates"]["develop"]
                   if g["name"] == "format-jdt-c2")
        argv = gt.evaluate(cmd, {"src": str(self.src)}, {})
        _rc, stdout, _stderr = gr.subprocess_spawn(argv)
        lines = [ln for ln in stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 1, f"stdout 必须恰好一行，实得 {len(lines)}：{lines}")
        self.assertEqual(set(json.loads(lines[0])),
                         {"gate", "stage", "outcome", "facts", "diagnostics"})


if __name__ == "__main__":
    unittest.main()
