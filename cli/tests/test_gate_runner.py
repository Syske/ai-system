#!/usr/bin/env python3
"""Gate Runner Contract V1 测试（附八，frozen 2026-09-30）。

**本文件先于实现落地** —— 目的是把 Contract 钉成可执行断言，
而不是「实现完再补测试」。

## 被测契约（摘要）

- `execution_status` 三态：`executed` / `not-participating` / `execution-failed`
- E1–E6 分类；**`execution-failed` 不得伪造 Gate Result**（`result` 缺失）
- `on_failed` 只参与聚合，**绝不改变 gate 原始 `outcome`**
- exit：`0` 完成且不阻断 / `1` 完成但聚合阻断 / `2` Runner 自身失败
- Runner 输出**单行 JSON**，**不提供 `--json` 开关**
- 执行顺序 = Registry 顺序；一个 gate 失败不改变后续 gate 的输入或语义
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("gate_runner", REPO / "tools" / "gate-runner.py")
gr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gr)

# 不含 gate —— 由 FakeSpawn 按 argv 注入真实 gate 名（真实 gate 自报其名）
VALID_RESULT = {"stage": "check", "outcome": "passed",
                "facts": {}, "diagnostics": {}}


class FakeSpawn:
    """可注入的进程边界替身：让 Contract 测试不依赖真实 gate。"""

    def __init__(self, results=None, default=None, spawn_error_on=()):
        self.results = results or {}
        self.default = default
        self.spawn_error_on = set(spawn_error_on)
        self.calls = []

    def __call__(self, argv, cwd=None):
        self.calls.append(list(argv))
        name = _gate_name(argv)
        if name in self.spawn_error_on:
            raise gr.SpawnError(f"无法启动 {name}")
        payload = self.results.get(name, self.default)
        if payload is None:
            return 0, "", ""            # 无 JSON -> 应触发 E5
        if isinstance(payload, str):
            return 0, payload, ""       # 原始 stdout（测试不可解析等场景）
        # 真实 gate 会自报自己的名字；替身同样补上。
        # 放在 **payload 之前，使测试可显式指定错名以触发 E5。
        payload = {"gate": name, **payload}
        return 0, json.dumps(payload), ""


def _gate_name(argv):
    """从 argv 反推被调用的 gate 名（仅测试替身用）。"""
    joined = " ".join(argv)
    for name, tool in (("format-check", "format-check.py"),
                       ("comment-lint", "comment-lint.py"),
                       ("format-jdt", "format-jdt-gate.py")):
        if tool in joined:
            return name
    return argv[0]


def _registry(tmp, gates):
    root = Path(tmp)
    (root / "config").mkdir(parents=True, exist_ok=True)
    body = ["version: 1", "capabilities: {}", "gates:", "  develop:"]
    for g in gates:
        body.append(f"    - name: {g['name']}")
        body.append(f"      cmd: \"{g['cmd']}\"")
        body.append(f"      enabled: {str(g.get('enabled', True)).lower()}")
        body.append(f"      optional: {str(g.get('optional', False)).lower()}")
        if g.get("supports_json") is not None:      # None = 完全不写该键
            body.append(f"      supports_json: {str(g['supports_json']).lower()}")
        body.append(f"      execution_policy: {{on_failed: {g.get('on_failed', 'block')}}}")
        body.append("      env: test")
    (root / "config" / "main-chain-capabilities.yaml").write_text(
        "\n".join(body) + "\n", encoding="utf-8")
    return root


def _gate(name="format-check", **kw):
    d = {"name": name,
         "cmd": f"python3 tools/{name}.py {{src}} --json",
         "enabled": True, "optional": False, "supports_json": True,
         "on_failed": "block"}
    d.update(kw)
    return d


class RunnerContractTestBase(unittest.TestCase):

    def _run(self, gates, spawn, inputs=None, options=None, not_participating=None):
        with tempfile.TemporaryDirectory() as td:
            root = _registry(td, gates)
            reg = gr.load_registry(root)
            return gr.run(reg, "develop",
                          inputs=inputs if inputs is not None else {"src": "/wt/src"},
                          options=options or {},
                          not_participating=not_participating or {},
                          spawn=spawn)


# ======================================================================
# 1. Registry 载入与契约校验（E1）
# ======================================================================

class TestRegistryContract(RunnerContractTestBase):

    def test_e1_enabled_gate_without_supports_json_is_execution_failed(self):
        exit_code, res = self._run([_gate(supports_json=None)], FakeSpawn())
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "E1")
        self.assertEqual(exit_code, 2)

    def test_e1_does_not_fabricate_gate_result(self):
        # 钉死点：execution-failed 时不得制造 stage/outcome 冒充 Gate 结果
        _, res = self._run([_gate(supports_json=None)], FakeSpawn())
        g = res["gates"][0]
        self.assertNotIn("result", g)
        self.assertNotIn("stage", g)
        self.assertNotIn("outcome", g)

    def test_disabled_gate_is_not_in_the_gate_list(self):
        exit_code, res = self._run([_gate(enabled=False)], FakeSpawn())
        self.assertEqual(res["gates"], [])
        self.assertEqual(exit_code, 0)


# ======================================================================
# 2. 参与判定（not-participating）
# ======================================================================

class TestParticipation(RunnerContractTestBase):

    def test_optional_gate_can_be_declared_not_participating(self):
        spawn = FakeSpawn()
        _, res = self._run([_gate("format-jdt", optional=True)], spawn,
                           not_participating={"format-jdt": "JDT 工具链未就绪"})
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "not-participating")
        self.assertEqual(g["diagnostics"]["reason"], "JDT 工具链未就绪")
        self.assertNotIn("result", g)
        self.assertEqual(spawn.calls, [], "not-participating 的 gate 不得被调用")

    def test_mandatory_gate_cannot_be_declared_not_participating(self):
        # optional 是参与资格；mandatory gate 无资格退出执行集合
        _, res = self._run([_gate("format-check", optional=False)], FakeSpawn(),
                           not_participating={"format-check": "想跳过"})
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "participation-denied")

    def test_not_participating_reason_is_required(self):
        _, res = self._run([_gate("format-jdt", optional=True)], FakeSpawn(),
                           not_participating={"format-jdt": ""})
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "participation-reason-missing")

    def test_not_participating_does_not_contribute_to_blocking(self):
        exit_code, _ = self._run([_gate("format-jdt", optional=True)], FakeSpawn(),
                                 not_participating={"format-jdt": "环境未就绪"})
        self.assertEqual(exit_code, 0)


# ======================================================================
# 3. Interpreter 失败（E2 / E3）
# ======================================================================

class TestInterpreterFailures(RunnerContractTestBase):

    def test_e2_template_invalid(self):
        _, res = self._run([_gate(cmd="python3 g.py {nope}")], FakeSpawn())
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E2")
        self.assertEqual(res["gates"][0]["execution_status"], "execution-failed")

    def test_e3_input_missing(self):
        _, res = self._run([_gate()], FakeSpawn(), inputs={})
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E3")
        self.assertEqual(res["gates"][0]["execution_status"], "execution-failed")

    def test_e2_e3_do_not_spawn(self):
        spawn = FakeSpawn()
        self._run([_gate(cmd="python3 g.py {nope}")], spawn)
        self._run([_gate()], spawn, inputs={})
        self.assertEqual(spawn.calls, [])


# ======================================================================
# 4. 进程与 Result 契约（E4 / E5 / E6）
# ======================================================================

class TestResultContract(RunnerContractTestBase):

    def test_e4_spawn_failed(self):
        _, res = self._run([_gate("format-check")], FakeSpawn(spawn_error_on={"format-check"}))
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "E4")
        self.assertNotIn("result", g)

    def test_e5_no_json_on_stdout(self):
        _, res = self._run([_gate()], FakeSpawn(default=None))
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5")

    def test_e5_unparseable_json(self):
        _, res = self._run([_gate()], FakeSpawn(default="{not json"))
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5")

    def test_e5_wrong_key_set(self):
        payload = {"gate": "x", "stage": "check", "outcome": "passed"}   # 缺 facts/diagnostics
        _, res = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5")

    def test_e5_gate_name_mismatch(self):
        payload = dict(VALID_RESULT, gate="other-gate")
        _, res = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5")

    def test_e5_multiline_json_is_rejected(self):
        # Result Contract 必须单行；多行意味着 Runner 不得不做文本拼接解析（违反 R2）。
        # 用「首行合法 JSON + 尾随噪声」以隔离行数检查本身 ——
        # 若只用 indent=2，首行是 "{" 会先解析失败，走不到行数检查。
        payload = json.dumps(dict(VALID_RESULT, gate="format-check")) + "\nTRAILING NOISE"
        _, res = self._run([_gate()], FakeSpawn(default=payload))
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "E5")
        self.assertIn("单行", g["diagnostics"]["detail"])

    def test_e5_pretty_printed_json_is_rejected(self):
        payload = json.dumps(dict(VALID_RESULT, gate="format-check"), indent=2)
        _, res = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5")

    def test_e5_enum_out_of_range(self):
        for bad in ({"stage": "nope"}, {"outcome": "nope"}):
            _, res = self._run([_gate()], FakeSpawn(default=dict(VALID_RESULT, **bad)))
            self.assertEqual(res["gates"][0]["diagnostics"]["error"], "E5", bad)

    def test_e6_unclassified_stage(self):
        payload = dict(VALID_RESULT, stage="unclassified", outcome="failed")
        _, res = self._run([_gate()], FakeSpawn(default=payload))
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "E6")
        self.assertNotIn("result", g, "E6 不得把 unclassified 当作合法 Result 透传")

    def test_executed_keeps_gate_result_verbatim(self):
        payload = dict(VALID_RESULT, facts={"FAIL": 2}, diagnostics={"x": 1})
        _, res = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(res["gates"][0]["result"],
                         dict(payload, gate="format-check"),
                         "Runner 不得裁剪 / 重算 / 重命名 gate 的 Result")

    def test_executed_accepts_not_applicable(self):
        payload = dict(VALID_RESULT, outcome="not-applicable")
        exit_code, res = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(res["gates"][0]["execution_status"], "executed")
        self.assertEqual(exit_code, 0)


# ======================================================================
# 5. 聚合与 on_failed
# ======================================================================

class TestAggregation(RunnerContractTestBase):

    def test_passed_gives_exit_0(self):
        exit_code, res = self._run([_gate()], FakeSpawn(default=VALID_RESULT))
        self.assertEqual(res["decision"], "pass")
        self.assertEqual(exit_code, 0)

    def test_warned_gives_exit_0(self):
        payload = dict(VALID_RESULT, outcome="warned")
        exit_code, _ = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(exit_code, 0)

    def test_failed_with_block_gives_exit_1(self):
        payload = dict(VALID_RESULT, outcome="failed")
        exit_code, res = self._run([_gate()], FakeSpawn(default=payload))
        self.assertEqual(res["decision"], "block")
        self.assertEqual(exit_code, 1)

    def test_failed_with_continue_gives_exit_0(self):
        # 钉死：on_failed=continue 只改变聚合，不改变 gate 原始 outcome
        payload = dict(VALID_RESULT, outcome="failed")
        exit_code, res = self._run([_gate(on_failed="continue")], FakeSpawn(default=payload))
        self.assertEqual(res["gates"][0]["result"]["outcome"], "failed",
                         "gate 原始 outcome 必须仍为 failed")
        self.assertEqual(res["decision"], "pass")
        self.assertEqual(exit_code, 0)

    def test_execution_failure_gives_exit_2_and_overrides_block(self):
        # Runner 自身失败优先于任何聚合结果
        payload = dict(VALID_RESULT, outcome="failed")
        exit_code, res = self._run(
            [_gate("format-check", on_failed="continue"),
             _gate("comment-lint", cmd="python3 tools/comment-lint.py {src} --json")],
            FakeSpawn(results={"format-check": payload}, spawn_error_on={"comment-lint"}))
        self.assertEqual(exit_code, 2)
        self.assertEqual(res["decision"], "error")

    def test_all_gates_run_even_after_one_fails(self):
        # 规则 8：跑完再聚合；一个 gate 失败不改变后续 gate
        spawn = FakeSpawn(default=dict(VALID_RESULT, outcome="failed"))
        self._run([_gate("format-check"), _gate("comment-lint",
                 cmd="python3 tools/comment-lint.py {src} --json")], spawn)
        self.assertEqual(len(spawn.calls), 2)

    def test_execution_preserves_registry_order(self):
        spawn = FakeSpawn(default=VALID_RESULT)
        _, res = self._run([_gate("format-check"),
                            _gate("comment-lint", cmd="python3 tools/comment-lint.py {src} --json")],
                           spawn)
        self.assertEqual([g["gate"] for g in res["gates"]], ["format-check", "comment-lint"])


# ======================================================================
# 6. Runner Result 形状与 exit 语义
# ======================================================================

class TestRunnerResultShape(RunnerContractTestBase):

    def test_result_has_four_elements_only(self):
        _, res = self._run([_gate()], FakeSpawn(default=VALID_RESULT))
        self.assertEqual(set(res), {"runner", "decision", "gates", "diagnostics"})

    def test_gate_entry_shape_when_executed(self):
        _, res = self._run([_gate()], FakeSpawn(default=VALID_RESULT))
        self.assertEqual(set(res["gates"][0]), {"gate", "execution_status", "result"})

    def test_gate_entry_shape_when_not_participating(self):
        _, res = self._run([_gate("format-jdt", optional=True)], FakeSpawn(),
                           not_participating={"format-jdt": "无环境"})
        self.assertEqual(set(res["gates"][0]),
                         {"gate", "execution_status", "diagnostics"})

    def test_gate_entry_shape_when_execution_failed(self):
        _, res = self._run([_gate()], FakeSpawn(spawn_error_on={"format-check"}))
        self.assertEqual(set(res["gates"][0]),
                         {"gate", "execution_status", "diagnostics"})
        self.assertNotIn("result", res["gates"][0])

    def test_exit_code_three_states(self):
        cases = [
            (VALID_RESULT, "block", 0),
            (dict(VALID_RESULT, outcome="failed"), "block", 1),
            (dict(VALID_RESULT, outcome="failed"), "continue", 0),
        ]
        for payload, on_failed, expected in cases:
            code, _ = self._run([_gate(on_failed=on_failed)], FakeSpawn(default=payload))
            self.assertEqual(code, expected, (payload["outcome"], on_failed))


# ======================================================================
# 7. 端到端：真实 gate
# ======================================================================

class TestEndToEnd(unittest.TestCase):
    """对照真实 Registry 跑一次三个 V1 gate（真进程，不替身）。"""

    def test_real_registry_all_gates_run(self):
        reg = gr.load_registry(REPO)
        spawn = gr.subprocess_spawn
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text("class A {\n}\n", encoding="utf-8")
            exit_code, res = gr.run(reg, "develop", inputs={"src": str(src)},
                                    options={}, not_participating={}, spawn=spawn)
        self.assertIn(exit_code, (0, 1))
        self.assertEqual(len(res["gates"]), 3)
        for g in res["gates"]:
            self.assertEqual(g["execution_status"], "executed", g)
            self.assertEqual(set(g["result"]),
                             {"gate", "stage", "outcome", "facts", "diagnostics"})

    def test_real_registry_result_is_single_line(self):
        reg = gr.load_registry(REPO)
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text("class A {\n}\n", encoding="utf-8")
            line = gr.render(gr.run(reg, "develop", inputs={"src": str(src)},
                                    options={}, not_participating={},
                                    spawn=gr.subprocess_spawn)[1])
        self.assertEqual(len(line.strip().splitlines()), 1)
        json.loads(line)


if __name__ == "__main__":
    unittest.main()
