#!/usr/bin/env python3
"""Gate Registry Alignment 校验（Gate Execution Contract V1，附四）。

Registry 只声明能力，不承担 Runner 的推断。本文件把这条边界钉成可执行断言：

  1. supports_json: true  <=>  cmd 实际包含 --json
     两者必须同时成立。Runner 不得自行追加 --json ——
     那等于替 Gate 决定它是否支持契约，并使 Failure-Proof 无法定义。

  2. enabled: true 的 Gate 必须具备 Result Contract。
     无契约却 enabled => 规则 7 判 Contract Error，Runner 拒绝执行。

  3. 契约一致性是**可执行事实**，不是声明：每个 supports_json 的 gate
     必须真的在其 CLI 中接受 --json。

Purpose: 防止 Registry 与各 Gate 的实际能力再次漂移。
背景：附一勘误记录了 comment-lint 曾因 Schema 冻结后未回检而被误判 READY；
本文件让这类漂移在 CI 阶段即暴露，而非等到 Runner 设计时。
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]

_gr_spec = importlib.util.spec_from_file_location("gate_runner", REPO / "tools" / "gate-runner.py")
gr = importlib.util.module_from_spec(_gr_spec)
_gr_spec.loader.exec_module(gr)

_gt_spec = importlib.util.spec_from_file_location(
    "gate_template", REPO / "tools" / "gate-template.py")
gt = importlib.util.module_from_spec(_gt_spec)
_gt_spec.loader.exec_module(gt)
REGISTRY = REPO / "config" / "main-chain-capabilities.yaml"

# V1 排除的 gate：无 Result Contract，必须 enabled: false（附四 §11.1）
V1_EXCLUDED = {"checkstyle-gate"}

# supports_json 的 gate 对应的工具脚本（用于校验 --json 是真实可执行事实）
GATE_TOOL = {
    "format-check": "tools/format-check.py",
    "comment-lint": "tools/comment-lint.py",
    "format-jdt-c2": "tools/format-jdt-gate.py",
}


def _gates():
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    return {g["name"]: g for g in data["gates"]["develop"]}


class TestGateRegistryAlignment(unittest.TestCase):

    def setUp(self):
        self.gates = _gates()

    # ---- 硬约束 1：supports_json <=> cmd 含 --json ----

    def test_supports_json_iff_cmd_contains_json(self):
        for name, g in self.gates.items():
            declared = bool(g.get("supports_json", False))
            in_cmd = "--json" in g["cmd"]
            self.assertEqual(
                declared, in_cmd,
                f"{name}: supports_json={declared} 但 cmd 含 --json={in_cmd} —— "
                f"两者必须同时成立（Registry 只声明能力，不由 Runner 补全）")

    def test_no_gate_declares_supports_json_without_json_flag(self):
        for name, g in self.gates.items():
            if g.get("supports_json"):
                self.assertIn("--json", g["cmd"], f"{name} 声明 supports_json 但 cmd 无 --json")

    def test_cmd_with_json_flag_must_declare_supports_json(self):
        for name, g in self.gates.items():
            if "--json" in g["cmd"]:
                self.assertTrue(g.get("supports_json"),
                                f"{name} 的 cmd 含 --json 但未声明 supports_json")

    # ---- 硬约束 2：enabled 必须有 Result Contract ----

    def test_enabled_gate_must_declare_supports_json(self):
        for name, g in self.gates.items():
            if g.get("enabled"):
                self.assertTrue(
                    g.get("supports_json"),
                    f"{name}: enabled=true 但无 Result Contract 声明 —— "
                    f"按规则 7 属 Contract Error，Runner 将拒绝执行")

    def test_v1_excluded_gates_are_disabled(self):
        for name in V1_EXCLUDED:
            self.assertIn(name, self.gates, f"{name} 应保留在 Registry 中（不删除定义/实现）")
            self.assertFalse(self.gates[name]["enabled"],
                             f"{name} 属 V1 excluded，必须 enabled: false")
            self.assertFalse(self.gates[name].get("supports_json", False),
                             f"{name} 无 Result Contract，不得声明 supports_json")

    def test_v1_excluded_gate_keeps_its_metadata(self):
        # 移出执行集合 ≠ 删除定义：cmd / env / optional 必须保留，便于将来重新启用
        for name in V1_EXCLUDED:
            g = self.gates[name]
            self.assertTrue(g["cmd"].strip(), f"{name} 的 cmd 不应被清空")
            self.assertIn("env", g)

    # ---- 硬约束 3：契约一致性是可执行事实 ----

    def test_declared_gates_really_accept_json_flag(self):
        for name, tool in GATE_TOOL.items():
            g = self.gates.get(name)
            self.assertIsNotNone(g, f"{name} 应在 Registry 中")
            if not g.get("supports_json"):
                continue
            with tempfile.TemporaryDirectory() as td:
                proc = subprocess.run(
                    [sys.executable, str(REPO / tool), "--help"],
                    capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 0, f"{tool} --help 失败")
            self.assertIn("--json", proc.stdout,
                          f"{name} 声明 supports_json: true，但 {tool} 的 CLI 不接受 --json")

    def test_all_enabled_gates_have_a_result_contract(self):
        # enabled 集合必须全部落在 GATE_TOOL 覆盖范围内 ——
        # 出现「未登记工具的 enabled gate」时本测试失败，强制补齐
        for name, g in self.gates.items():
            if g.get("enabled"):
                self.assertIn(name, GATE_TOOL,
                              f"{name} 为 enabled 但未登记对应工具，无法校验其 Result Contract")

    # ---- Registry 模板必须通过冻结的 V1 语法（单一事实源）----

    def test_every_registry_template_passes_frozen_syntax(self):
        # 附七 T1/T2：解释器的冻结语法集合是唯一事实源。
        # Registry 里出现未知 {xxx} 或 [...] 时，本测试立即失败，
        # 而不是等到 Runner 运行时才发现模板无法求值。
        for name, g in self.gates.items():
            self.assertTrue(
                gt.syntax_ok(g["cmd"]),
                f"{name} 的 cmd 未通过冻结的 V1 模板语法：{g['cmd']!r}")

    def test_enabled_templates_are_evaluable_with_declared_inputs(self):
        # enabled gate 的模板在 inputs 齐备时可求值（不实际执行）
        inputs = {"src": "/wt/src", "repo": "/repo",
                  "checkstyle_java": "/jdk/bin/java",
                  "checkstyle_jar": "/cs/checkstyle.jar"}
        for name, g in self.gates.items():
            if not g.get("enabled"):
                continue
            argv = gt.evaluate(g["cmd"], inputs, {"skip": True, "check_commit": True})
            self.assertTrue(argv, f"{name} 求值为空")
            self.assertNotIn("{", " ".join(argv), f"{name} 仍有未替换的占位符")
            self.assertNotIn("[", " ".join(argv), f"{name} 仍有未展开的可选片段")

    # ---- D1 轻量交叉校验（不抽共享模块，只验证枚举落在 Runner 冻结集合内）----

    def test_real_gate_results_stay_within_runner_enums(self):
        """三个真 gate 的实际 (stage, outcome) 必须落在 Runner 的冻结枚举内。

        审计 D1 记录「冻结枚举无单一来源」为 V2 Debt（不抽共享模块）。
        本测试以**交叉校验**替代 SSOT：不改架构，只在 gate 产出越界时立即失败。
        """
        import tempfile as _tf
        with _tf.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text("class A {\n}\n", encoding="utf-8")
            for tool, extra in (("format-check.py", []),
                                ("comment-lint.py", ["--parser", "stdlib"]),
                                ("format-jdt-gate.py", ["--skip"])):
                proc = subprocess.run(
                    [sys.executable, str(REPO / "tools" / tool), str(src), "--json", *extra],
                    capture_output=True, text=True, timeout=300, cwd=str(REPO.parent))
                if proc.returncode not in (0, 1, 2, 3) or not proc.stdout.strip():
                    self.fail(f"{tool} 未产出 Result：rc={proc.returncode} {proc.stderr[:200]}")
                payload = json.loads(proc.stdout.strip().splitlines()[-1])
                self.assertIn(payload["stage"], gr.STAGES, f"{tool}: stage 越界")
                self.assertIn(payload["outcome"], gr.OUTCOMES, f"{tool}: outcome 越界")
                self.assertEqual(set(payload), gr.RESULT_KEYS, f"{tool}: 键集不符")

    # ---- execution_policy.on_failed（附八 裁定 1）----

    ON_FAILED = {"block", "continue"}

    def test_every_gate_declares_on_failed(self):
        for name, g in self.gates.items():
            self.assertIn("execution_policy", g, f"{name} 缺 execution_policy")
            self.assertIn("on_failed", g["execution_policy"], f"{name} 缺 on_failed")

    def test_on_failed_value_is_valid(self):
        for name, g in self.gates.items():
            v = g["execution_policy"]["on_failed"]
            self.assertIn(v, self.ON_FAILED,
                          f"{name}: on_failed={v!r} 非法（只允许 block | continue）")

    def test_enabled_gates_must_declare_on_failed(self):
        # enabled gate 若无阻断策略，Runner 将无「是否阻断」的依据
        for name, g in self.gates.items():
            if g.get("enabled"):
                self.assertIn(
                    g.get("execution_policy", {}).get("on_failed"), self.ON_FAILED,
                    f"{name}: enabled 但未声明合法 on_failed")

    def test_optional_is_not_a_policy_alias(self):
        # 硬边界：optional 是参与资格，不是失败策略。
        # 两者不得被绑成同一值（否则 optional=true 会成为绕过 failed 的后门）。
        for name, g in self.gates.items():
            if not g.get("optional"):
                continue
            self.assertNotEqual(
                g.get("execution_policy", {}).get("on_failed"), "continue",
                f"{name}: optional=true 同时 on_failed=continue —— "
                f"这会让 optional 成为绕过 failed 阻断的后门（附四规则 10）")

    # ---- 已落地 gate 的 Result 出口确实可用（端到端最小校验）----

    def test_comment_lint_json_produces_frozen_schema(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            src.mkdir()
            (src / "A.java").write_text(
                "class A {\n    // 获取用户\n    User u = s.get(id);\n}\n",
                encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(REPO / "tools" / "comment-lint.py"),
                 str(src), "--json", "--parser", "stdlib"],
                capture_output=True, text=True, timeout=120)
        payload = json.loads(proc.stdout)
        self.assertEqual(set(payload),
                         {"gate", "stage", "outcome", "facts", "diagnostics"})
        self.assertEqual(payload["gate"], "comment-lint")


if __name__ == "__main__":
    unittest.main()
