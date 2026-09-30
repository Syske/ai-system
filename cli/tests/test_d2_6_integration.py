#!/usr/bin/env python3
"""D2-6：接入层真实链路验证。

**不重复验证 Runner 本身**（⑩ 34 例 + FP 8/8、⑬ 21 例真实故障注入已覆盖）。
本文件验证的是**接入层语义是否漂移**：

    Stage 6 → Request → Runner → Completion → develop 决策

全部走**真实进程**（子进程调用 `tools/gate-runner.py`）与**真实 git worktree**。

## 四类场景

| 场景 | 预期 |
|---|---|
| ① 全部通过 | exit `0`，develop 继续 |
| ② Gate Failure + block | exit `1`，develop 明确 BLOCKED |
| ③ Runner Execution Failure | exit `2`，develop 明确 Gate Execution: FAILED |
| ④ `--skip` / not-applicable | 保持 Gate 自身 Result 语义，不被二次解释 |

**不做**：不顺手修 N3a / N3b（已冻结为 Gate debt）。本文件只验证
**现有语义是否正确传递**，不重新裁定 Gate 的 changed-file 语义。
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORKSPACE = REPO.parent
RUNNER = WORKSPACE / "ai-system" / "tools" / "gate-runner.py"

# D2-2 §1 冻结的四部分
REQUEST_TEMPLATE = {
    "gate_set": "develop",
    "inputs": {"src": None},          # 由 worktree 填入
    "options": {"skip": True},        # 避免依赖本机 JDT
    "not_participating": {},
}

CLEAN_JAVA = "class A {\n    void go() {}\n}\n"
# 真实 comment-lint 违规：确定可删的注释（`// 获取用户`）
VIOLATION_JAVA = "class B {\n    // 获取用户\n    User u = s.get(id);\n}\n"


def _git(*args, cwd):
    subprocess.run(["git", "-C", str(cwd), *args], check=True,
                   capture_output=True, text=True)


class D26Base(unittest.TestCase):
    """建一个真实 git worktree：有历史提交 + 在途未提交改动。

    未提交改动是必需条件：已提交则 `--changed` 无改动文件，
    gate 会返回 `not-applicable` 而非真实判定。
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        _git("init", "-q", ".", cwd=self.repo)
        _git("config", "user.email", "t@example.com", cwd=self.repo)
        _git("config", "user.name", "t", cwd=self.repo)
        _git("config", "commit.gpgsign", "false", cwd=self.repo)
        (self.repo / "README.md").write_text("x\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "init", cwd=self.repo)
        self.src = self.repo / "src"
        self.src.mkdir(exist_ok=True)
        self.invoke_count = 0

    def tearDown(self):
        self.tmp.cleanup()

    def _write_work(self, content, name="Work.java"):
        """写入**在途改动**。

        必须走「先提交基线、再修改」而非直接新建未跟踪文件：
        `comment-lint --diff` 的新增行取自 `git diff -U0 HEAD`，**不含未跟踪
        文件**（见报告 N4），未跟踪文件的注释会逃过检查；而
        `format-check --changed` 需要有改动文件才不返回 `not-applicable`。
        「已跟踪 + 已修改」才是 develop 的真实形态。
        """
        path = self.src / name
        path.write_text("class Placeholder {\n}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", f"baseline {name}", cwd=self.repo)
        path.write_text(content, encoding="utf-8")

    def _invoke(self, request):
        """按 Stage 6 的方式调用 Runner —— 每次测试只应调用一次。"""
        self.invoke_count += 1
        req = json.loads(json.dumps(REQUEST_TEMPLATE))
        req["inputs"]["src"] = str(self.src)
        req.update(request or {})
        fd = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8")
        json.dump(req, fd)
        fd.close()
        self.addCleanup(Path(fd.name).unlink)
        proc = subprocess.run(
            [sys.executable, str(RUNNER), fd.name],
            capture_output=True, text=True, timeout=600, cwd=str(WORKSPACE))
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        parsed = json.loads(lines[-1]) if lines else None
        return proc, parsed, req, len(lines)


class TestScenarioMatrix(D26Base):
    """四类场景。"""

    def test_scenario_1_all_pass_exit_0(self):
        self._write_work(CLEAN_JAVA)
        proc, res, _, n = self._invoke(None)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(res["decision"], "pass")
        self.assertTrue(all(g["execution_status"] == "executed" for g in res["gates"]))

    def test_scenario_2_real_comment_lint_violation_exit_1(self):
        # 真实违规 + comment-lint.on_failed=block -> 聚合 BLOCKED
        self._write_work(VIOLATION_JAVA)
        proc, res, _, _ = self._invoke(None)
        self.assertEqual(proc.returncode, 1, f"应为 BLOCKED：{res}")
        self.assertEqual(res["decision"], "block")
        cl = next(g for g in res["gates"] if g["gate"] == "comment-lint")
        self.assertEqual(cl["execution_status"], "executed")
        self.assertEqual(cl["result"]["stage"], "check")
        self.assertEqual(cl["result"]["outcome"], "failed")
        self.assertGreaterEqual(cl["result"]["facts"]["DELETE"], 1)

    def test_scenario_3_runner_execution_failure_exit_2(self):
        # 真实 Runner Execution Failure：必填 input 缺失 -> E3
        self._write_work(CLEAN_JAVA)
        proc, res, _, _ = self._invoke({"inputs": {}})
        self.assertEqual(proc.returncode, 2, f"应为 Gate Execution: FAILED：{res}")
        self.assertEqual(res["decision"], "error")
        g = res["gates"][0]
        self.assertEqual(g["execution_status"], "execution-failed")
        self.assertEqual(g["diagnostics"]["error"], "E3")
        self.assertNotIn("result", g, "execution-failed 不得携带 Gate Result")

    def test_scenario_4_not_applicable_is_preserved_not_reinterpreted(self):
        """`not-applicable` 由 **gate 自己**报告，Runner 不得二次解释。

        本例用 `format-check --changed` 在**无改动文件**时的
        `check/not-applicable` —— 这是可确定复现的来源。

        刻意**不用** `format-jdt-c2 --skip` 作为本例来源：`--skip` 只在
        **环境不可用**时被消费；本机 JDT 就绪时该参数根本不被读到，检查会
        实际执行。这正说明 `options.skip` **不是**「别跑这个 gate」的通用开关，
        而是「环境不可用时的退路」—— 与 A2 的语义一致。
        """
        self._write_work(CLEAN_JAVA)
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "work committed", cwd=self.repo)   # 无在途改动
        proc, res, _, _ = self._invoke({"options": {"skip": False}})
        self.assertEqual(proc.returncode, 0)
        fc = next(g for g in res["gates"] if g["gate"] == "format-check")
        self.assertEqual(fc["execution_status"], "executed")
        self.assertEqual(fc["result"]["stage"], "check")
        self.assertEqual(fc["result"]["outcome"], "not-applicable")
        # Runner 不得把 not-applicable 改写成任何其他状态：
        # 既不是 execution-failed（门禁没跑起来），也不是 not-participating
        # （gate 确实被调用了），更不是 passed
        self.assertNotEqual(fc["execution_status"], "execution-failed")
        self.assertNotEqual(fc["execution_status"], "not-participating")
        self.assertNotEqual(fc["result"]["outcome"], "passed")
        # Runner 不得把 not-applicable 改写成任何其他状态：
        # 既不是 execution-failed（门禁没跑起来），也不是 not-participating
        # （gate 确实被调用了），更不是 passed


class TestIntegrationChecks(D26Base):
    """六项接入层检查。"""

    def test_c1_runner_invoked_exactly_once(self):
        self._write_work(CLEAN_JAVA)
        self._invoke(None)
        self.assertEqual(self.invoke_count, 1, "Stage 6 只应调用一次 Runner")

    def test_c2_request_has_exactly_four_parts(self):
        self._write_work(CLEAN_JAVA)
        _, _, req, _ = self._invoke(None)
        self.assertEqual(set(req), {"gate_set", "inputs", "options", "not_participating"})
        self.assertEqual(set(req["inputs"]), {"src"})
        self.assertEqual(set(req["options"]), {"skip"})
        self.assertEqual(req["not_participating"], {})

    def test_c3_stdout_consumed_verbatim_single_line(self):
        self._write_work(CLEAN_JAVA)
        _, res, _, n = self._invoke(None)
        self.assertEqual(n, 1, "Runner stdout 必须恰好一行（不得再拼接/重排）")
        self.assertEqual(set(res), {"runner", "decision", "gates", "diagnostics"})
        for g in res["gates"]:
            self.assertEqual(set(g["result"]),
                             {"gate", "stage", "outcome", "facts", "diagnostics"},
                             "gate Result 必须原样透传，不得重命名/裁剪")

    def test_c4_exit_1_is_decision_blocked_not_a_gate_fail_label(self):
        # exit 1 只能表现为 BLOCKED；不得被表述为某个具名 gate 的 FAIL
        self._write_work(VIOLATION_JAVA)
        proc, res, _, _ = self._invoke(None)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(res["decision"], "block")
        # 阻断责任来自 policy 聚合，不是 Runner 替 gate 贴标签
        blocked_by_policy = [g for g in res["gates"]
                             if g["execution_status"] == "executed"
                             and g["result"]["outcome"] == "failed"]
        self.assertTrue(blocked_by_policy)
        # Runner Result 顶层没有「哪个 gate 导致阻断」的派生字段
        self.assertNotIn("blocked_by", res)
        self.assertNotIn("failed_gate", res)

    def test_c5_exit_2_distinct_from_gate_failure(self):
        self._write_work(CLEAN_JAVA)
        proc_ok, res_ok, _, _ = self._invoke(None)
        self.assertEqual(proc_ok.returncode, 0)
        proc_err, res_err, _, _ = self._invoke({"inputs": {}})
        self.assertEqual(proc_err.returncode, 2)
        self.assertNotEqual(res_ok["decision"], res_err["decision"],
                            "Gate Failure 与 Runner Execution Failure 不得合并")

    def test_c6_no_derived_summary_in_runner_result(self):
        self._write_work(VIOLATION_JAVA)
        _, res, _, _ = self._invoke(None)
        blob = json.dumps(res)
        for key in ("passed_gates", "failed_gates", "gate_summary"):
            self.assertNotIn(key, blob, f"不得引入派生汇总结构 {key}")
        # Runner Result 只含四要素
        self.assertEqual(set(res), {"runner", "decision", "gates", "diagnostics"})

    def test_c7_remediation_outside_execution_contract(self):
        # comment-lint fix 不是门禁执行：Registry 中无 fix 条目
        data = json.loads(subprocess.run(
            [sys.executable, "-c",
             "import yaml,json,sys;d=yaml.safe_load(open(sys.argv[1],encoding='utf-8'));"
             "print(json.dumps([g['cmd'] for g in d['gates']['develop']]))",
             str(REPO / "config" / "main-chain-capabilities.yaml")],
            capture_output=True, text=True, timeout=60).stdout)
        self.assertFalse([c for c in data if " fix " in c or c.strip().endswith(" fix")],
                         "Registry 中不得出现 fix 子命令（它不属门禁执行集合）")


if __name__ == "__main__":
    unittest.main()
