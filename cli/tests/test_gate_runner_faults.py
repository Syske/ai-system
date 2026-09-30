#!/usr/bin/env python3
"""Gate Runner V1 —— 真实故障注入 Failure-Proof（⑬）。

**全部使用真实进程与真实文件系统故障**，不使用 FakeSpawn。
目的是验证：V1 闭环在**真实操作系统故障**下是否仍保持契约语义。

## 核心原则（本阶段唯一要证明的事）

> **故障发生在哪一层，就由哪一层负责报告。**

因此两组用例必须严格区分：

| 组 | 故障层 | 报告者 | 期望 |
|---|---|---|---|
| **A** | **Runner 层**（起不了进程 / 拿不到合法 Result） | Runner | `execution-failed` + E1–E6 + exit 2 |
| **B** | **Gate 层**（gate 自己发现环境/输入/质量问题） | Gate | `executed` + `stage`/`outcome` + 由 `on_failed` 决定 exit |

**B 组是本文件的关键**：若 Runner 把 B 组误判为 E4/E5，就等于**越界替 gate 解释故障**
—— 正是「故障发生在哪一层就由哪一层报告」要防的事。

## 一个反直觉但必须钉死的边界

```text
python3 /不存在的脚本.py   -> 解释器成功启动，stdout 为空 -> E5（不是 E4）
/不存在的可执行文件        -> 连进程都没起              -> E4
```

「脚本不存在」不等于 E4 —— **E4 的定义是进程无法启动**，不是「gate 没跑成功」。
这个区分若被混淆，Runner 就会变成一个「聪明的故障解释器」。
"""
import importlib.util
import json
import os
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("gate_runner", REPO / "tools" / "gate-runner.py")
gr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gr)

TOOLS = "ai-system/tools"          # Registry cmd 的工作区根相对写法


def _stub(path, body):
    """写一个可执行的假 gate 脚本（可控 stdout）。"""
    path.write_text("#!/bin/sh\n" + textwrap.dedent(body), encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _registry(root, gates):
    body = ["version: 1", "capabilities: {}", "gates:", "  develop:"]
    for g in gates:
        body += [f"    - name: {g['name']}",
                 f"      cmd: \"{g['cmd']}\"",
                 f"      enabled: {str(g.get('enabled', True)).lower()}",
                 f"      optional: {str(g.get('optional', False)).lower()}"]
        if g.get("supports_json") is not None:
            body.append(f"      supports_json: {str(g['supports_json']).lower()}")
        body.append(f"      execution_policy: {{on_failed: {g.get('on_failed', 'block')}}}")
        body.append("      env: test")
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "main-chain-capabilities.yaml").write_text(
        "\n".join(body) + "\n", encoding="utf-8")
    return gr.load_registry(root)


def _run(gates, inputs=None, options=None, not_participating=None):
    with tempfile.TemporaryDirectory() as td:
        reg = _registry(Path(td), gates)
        return gr.run(reg, "develop",
                      inputs=inputs if inputs is not None else {"src": "/wt/src"},
                      options=options or {},
                      not_participating=not_participating or {},
                      spawn=gr.subprocess_spawn)


def _valid(gate, stage="check", outcome="passed"):
    return json.dumps({"gate": gate, "stage": stage, "outcome": outcome,
                       "facts": {}, "diagnostics": {}})


def _assert_no_fabricated_result(testcase, entry):
    """钉死：execution-failed 不得携带任何伪造的 Gate Result。"""
    testcase.assertEqual(entry["execution_status"], "execution-failed")
    testcase.assertNotIn("result", entry)
    testcase.assertNotIn("stage", entry)
    testcase.assertNotIn("outcome", entry)


# ======================================================================
# A 组：Runner 层真实故障 —— 由 Runner 报告
# ======================================================================

class TestRunnerLayerFaults(unittest.TestCase):
    """真实进程 / 文件系统故障。期望 E1–E6 + exit 2 + 不伪造 Result。"""

    def test_a1_missing_executable_is_e4(self):
        # 真正的 spawn 失败：可执行文件本身不存在
        exit_code, res = _run([{"name": "g", "cmd": "/nonexistent/gate-bin {src} --json",
                                "supports_json": True}])
        e = res["gates"][0]
        _assert_no_fabricated_result(self, e)
        self.assertEqual(e["diagnostics"]["error"], "E4")
        self.assertEqual(exit_code, 2)
        self.assertEqual(res["decision"], "error")

    def test_a2_permission_denied_is_e4(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "no-exec.sh"
            bad.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            bad.chmod(0o644)                      # 无执行位
            exit_code, res = _run([{"name": "g", "cmd": f"{bad} {{src}} --json",
                                    "supports_json": True}])
        e = res["gates"][0]
        _assert_no_fabricated_result(self, e)
        self.assertEqual(e["diagnostics"]["error"], "E4")
        self.assertEqual(exit_code, 2)

    def test_a3_missing_script_via_python_is_e5_not_e4(self):
        # 关键边界：python3 成功启动，只是脚本不存在 -> stdout 为空 -> E5
        # 若误判为 E4，等于把「gate 没输出」当成「gate 起不来」
        exit_code, res = _run([{"name": "g",
                                "cmd": f"python3 /nonexistent/script.py {{src}} --json",
                                "supports_json": True}])
        e = res["gates"][0]
        self.assertEqual(e["diagnostics"]["error"], "E5")
        self.assertIn("无结构化结果", e["diagnostics"]["detail"])
        self.assertEqual(exit_code, 2)

    def test_a4_stdout_polluted_with_logging_is_e5(self):
        with tempfile.TemporaryDirectory() as td:
            g = _stub(Path(td) / "gate.sh", f"""
                echo "[gate] starting check..."
                echo "[gate] WARN: using fallback profile"
                echo '{_valid("g")}'
                """)
            exit_code, res = _run([{"name": "g", "cmd": f"{g} {{src}}",
                                    "supports_json": True}])
        e = res["gates"][0]
        self.assertEqual(e["diagnostics"]["error"], "E5")
        self.assertEqual(exit_code, 2)

    def test_a5_trailing_content_after_json_is_e5(self):
        with tempfile.TemporaryDirectory() as td:
            g = _stub(Path(td) / "gate.sh", f"""
                echo '{_valid("g")}'
                echo "trailing noise"
                """)
            _, res = _run([{"name": "g", "cmd": f"{g} {{src}}", "supports_json": True}])
        e = res["gates"][0]
        self.assertEqual(e["diagnostics"]["error"], "E5")
        self.assertIn("单行", e["diagnostics"]["detail"])

    def test_a6_invalid_json_is_e5(self):
        with tempfile.TemporaryDirectory() as td:
            g = _stub(Path(td) / "gate.sh", """
                echo '{not json at all'
                """)
            _, res = _run([{"name": "g", "cmd": f"{g} {{src}}", "supports_json": True}])
        e = res["gates"][0]
        _assert_no_fabricated_result(self, e)
        self.assertEqual(e["diagnostics"]["error"], "E5")

    def test_a7_empty_stdout_is_e5(self):
        with tempfile.TemporaryDirectory() as td:
            g = _stub(Path(td) / "gate.sh", "exit 0\n")
            _, res = _run([{"name": "g", "cmd": f"{g} {{src}}", "supports_json": True}])
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5")

    def test_a8_gate_name_mismatch_is_e5(self):
        with tempfile.TemporaryDirectory() as td:
            g = _stub(Path(td) / "gate.sh", f"""
                echo '{_valid("some-other-gate")}'
                """)
            _, res = _run([{"name": "g", "cmd": f"{g} {{src}}", "supports_json": True}])
        e = res["gates"][0]
        self.assertEqual(e["diagnostics"]["error"], "E5")
        self.assertIn("gate 名不匹配", e["diagnostics"]["detail"])

    def test_a9_unclassified_is_e6(self):
        with tempfile.TemporaryDirectory() as td:
            g = _stub(Path(td) / "gate.sh", f"""
                echo '{_valid("g", stage="unclassified", outcome="failed")}'
                """)
            exit_code, res = _run([{"name": "g", "cmd": f"{g} {{src}}", "supports_json": True}])
        e = res["gates"][0]
        _assert_no_fabricated_result(self, e)
        self.assertEqual(e["diagnostics"]["error"], "E6")
        self.assertEqual(exit_code, 2)

    def test_a10_enabled_without_supports_json_is_e1(self):
        exit_code, res = _run([{"name": "g", "cmd": "/nonexistent/bin {src}",
                                "supports_json": None}])
        e = res["gates"][0]
        _assert_no_fabricated_result(self, e)
        self.assertEqual(e["diagnostics"]["error"], "E1")
        self.assertEqual(exit_code, 2)

    def test_a11_bad_template_is_e2(self):
        _, res = _run([{"name": "g", "cmd": "/bin/echo {unknown_placeholder}",
                        "supports_json": True}])
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E2")

    def test_a12_missing_input_is_e3(self):
        _, res = _run([{"name": "g", "cmd": "/bin/echo {src} --json",
                        "supports_json": True}], inputs={})
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E3")


# ======================================================================
# B 组：Gate 层真实故障 —— 由 Gate 自己报告，Runner 不得越界
# ======================================================================

class TestGateLayerFaults(unittest.TestCase):
    """真实 gate 在真实故障下的行为。

    **这些故障全部应由 gate 自报 `stage`/`outcome`，Runner 必须是
    `executed` 而非 `execution-failed`。** 若误判为 E4/E5，说明 Runner
    越界替 gate 解释了故障。
    """

    def _real(self, gate_name, src, options=None):
        reg = gr.load_registry(REPO)
        for g in reg["gates"]["develop"]:
            if g["name"] == gate_name:
                g["cmd"] = g["cmd"].replace("[--skip]", "").strip()
        return gr.run(reg, "develop", inputs={"src": str(src)}, options=options or {},
                      not_participating={}, spawn=gr.subprocess_spawn)

    def test_b1_format_check_nonexistent_src_is_gate_input_fault(self):
        # 输入路径不存在 -> gate 自报 stage=input / failed，**不是 E4**
        with tempfile.TemporaryDirectory() as td:
            _code, res = self._real("format-check", Path(td) / "no-such-dir")
        e = next(g for g in res["gates"] if g["gate"] == "format-check")
        self.assertEqual(e["execution_status"], "executed",
                         "gate 已启动并自报 input 故障，不得记为 execution-failed")
        self.assertEqual(e["result"]["stage"], "input")
        self.assertEqual(e["result"]["outcome"], "failed")
        self.assertEqual(_code, 1, "on_failed=block -> exit 1（这是 Gate Failure）")

    def test_b2_format_check_real_violation_is_check_fault(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text(
                "class A {\n    /** 单行 Javadoc */\n    void go() {}\n}\n", encoding="utf-8")
            code, res = self._real("format-check", src)
        e = next(g for g in res["gates"] if g["gate"] == "format-check")
        self.assertEqual(e["execution_status"], "executed")
        self.assertEqual(e["result"]["stage"], "check")
        self.assertEqual(e["result"]["outcome"], "failed")
        self.assertGreaterEqual(e["result"]["facts"]["FAIL"], 1)
        self.assertEqual(code, 1)

    @staticmethod
    def _git_repo(root):
        """在 root 建一个可用的 git 仓库（B1 后 --check-commit 无条件携带）。"""
        for cmd in (["git", "init", "-q", str(root)],
                    ["git", "-C", str(root), "config", "user.email", "t@example.com"],
                    ["git", "-C", str(root), "config", "user.name", "t"],
                    ["git", "-C", str(root), "config", "commit.gpgsign", "false"]):
            subprocess.run(cmd, check=True, capture_output=True)
        return root

    def test_b3_format_check_clean_is_passed(self):
        # 审计 B1 修复后 --check-commit 无条件携带：在非 git 目录下它会产生
        # WARN finding（无法检查最近提交）。故本例在真实 develop 语境（git 仓库）中运行。
        with tempfile.TemporaryDirectory() as td:
            root = self._git_repo(Path(td))
            # 先有一次提交，使 --check-commit 有「最近提交」可查
            (root / "README.md").write_text("x\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "init"],
                           check=True, capture_output=True)
            # A.java 已跟踪且已修改 —— develop 的真实语境是在途改动。
            # 不用未跟踪文件：`git status --porcelain` 会把未跟踪**目录**折叠成
            # `?? src/`，format-check 的解析器据此取不到 .java（既有缺陷，
            # 已单列为新审计项 N1，与本用例意图无关）。
            src = root / "src"
            src.mkdir()
            (src / "A.java").write_text("class A {\n}\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "add A"],
                           check=True, capture_output=True)
            (src / "A.java").write_text("class A {\n    int x;\n}\n", encoding="utf-8")
            code, res = self._real("format-check", src)
        e = next(g for g in res["gates"] if g["gate"] == "format-check")
        self.assertEqual(e["result"]["outcome"], "passed")
        self.assertEqual(code, 0)

    def test_b4_jdt_unavailable_is_gate_env_fault_not_e4(self):
        # **本组最关键**：JDT/JDK 不可用时 gate 成功启动、自报 env/failed。
        # Runner 若记为 E4，等于把「环境不可用」误判为「进程起不来」。
        with tempfile.TemporaryDirectory() as td:
            reg = gr.load_registry(REPO)
            for g in reg["gates"]["develop"]:
                if g["name"] == "format-jdt-c2":
                    g["cmd"] = (g["cmd"].replace("[--skip]", "")
                                .replace("--json", "--json --java /nonexistent/java"))
            code, res = gr.run(reg, "develop", inputs={"src": td}, options={},
                               not_participating={}, spawn=gr.subprocess_spawn)
        e = next(g for g in res["gates"] if g["gate"] == "format-jdt-c2")
        self.assertEqual(e["execution_status"], "executed",
                         "JDT 不可用是 gate 自报的 env 故障，不是 spawn 失败")
        self.assertEqual(e["result"]["stage"], "env")
        self.assertEqual(e["result"]["outcome"], "failed")
        self.assertEqual(code, 1, "on_failed=block -> exit 1（Gate Failure，非 E4 的 exit 2）")

    def test_b5_comment_lint_deletable_comment_is_check_fault(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text(
                "class A {\n    // 获取用户\n    User u = s.get(id);\n}\n", encoding="utf-8")
            code, res = self._real("comment-lint", src)
        e = next(g for g in res["gates"] if g["gate"] == "comment-lint")
        self.assertEqual(e["execution_status"], "executed")
        self.assertEqual(e["result"]["stage"], "check")
        self.assertEqual(e["result"]["outcome"], "failed")
        self.assertGreaterEqual(e["result"]["facts"]["DELETE"], 1)
        self.assertEqual(code, 1)

    def test_b6_not_applicable_is_executed_not_execution_failed(self):
        # gate 跑了但无对象可判 -> Result Contract 的 not-applicable
        with tempfile.TemporaryDirectory() as td:
            reg = gr.load_registry(REPO)
            for g in reg["gates"]["develop"]:
                if g["name"] == "format-jdt-c2":
                    g["cmd"] = (g["cmd"].replace("[--skip]", "[--skip]")
                                .replace("--json", "--json --java /nonexistent/java"))
            code, res = gr.run(reg, "develop", inputs={"src": td},
                               options={"skip": True}, not_participating={},
                               spawn=gr.subprocess_spawn)
        e = next(g for g in res["gates"] if g["gate"] == "format-jdt-c2")
        self.assertEqual(e["execution_status"], "executed")
        self.assertEqual(e["result"]["outcome"], "not-applicable")
        self.assertEqual(code, 0, "not-applicable 不阻断")

    def test_b7_all_real_gates_run_and_classify_without_fabrication(self):
        # 一次跑三个真 gate：全部 executed，且没有任何伪造 Result
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text("class A {\n}\n", encoding="utf-8")
            _code, res = gr.run(gr.load_registry(REPO), "develop", inputs={"src": str(src)},
                                options={"skip": True}, not_participating={},
                                spawn=gr.subprocess_spawn)
        self.assertEqual(len(res["gates"]), 3)
        for e in res["gates"]:
            if e["execution_status"] == "executed":
                self.assertEqual(set(e["result"]),
                                 {"gate", "stage", "outcome", "facts", "diagnostics"})
            else:
                self.assertNotIn("result", e,
                                 f"{e['gate']} 非 executed 不得携带 Result")


# ======================================================================
# C 组：exit 与输出契约在真实故障下仍成立
# ======================================================================

class TestOutputContractUnderFaults(unittest.TestCase):

    def test_single_line_json_even_with_multiple_faults(self):
        # 多个 gate 同时故障 -> Runner Result 仍必须是单行
        with tempfile.TemporaryDirectory() as td:
            bad = _stub(Path(td) / "noisy.sh", "echo 'garbage'\n")
            exit_code, res = _run([
                {"name": "format-check", "cmd": "/nonexistent/bin {src}",
                 "supports_json": True},
                {"name": "comment-lint", "cmd": f"{bad} {{src}}", "supports_json": True},
            ])
            line = gr.render(res)
        self.assertEqual(exit_code, 2)
        self.assertEqual(len(line.strip().splitlines()), 1)
        parsed = json.loads(line)
        self.assertEqual(parsed["decision"], "error")
        self.assertEqual([g["execution_status"] for g in parsed["gates"]],
                         ["execution-failed", "execution-failed"])

    def test_exit_code_precedence_execution_failure_over_block(self):
        # 一个 gate 正常 failed（block） + 一个 gate 契约失败 -> exit 2 而非 1
        with tempfile.TemporaryDirectory() as td:
            failing = _stub(Path(td) / "failing.sh", f"""
                echo '{_valid("failing", outcome="failed")}'
                """)
            exit_code, res = _run([
                {"name": "failing", "cmd": f"{failing} {{src}}",
                 "supports_json": True, "on_failed": "block"},
                {"name": "broken", "cmd": "/nonexistent/bin {src}", "supports_json": True},
            ])
        self.assertEqual(exit_code, 2, "Runner 自身失败优先于聚合阻断")
        self.assertEqual(res["decision"], "error")


if __name__ == "__main__":
    unittest.main()
