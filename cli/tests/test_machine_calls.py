#!/usr/bin/env python3
"""P102-P1 machine_calls 契约测试（Spec 附一 Draft-v2 §5，Approved 2026-10-23）。

负例全部经**公开入口**驱动并断言**最终结果**（调用链级，不止内部校验函数）：
- 三分法拒绝（unknown / empty / invalid-type）：零 spawn + 无成功语义 + legal 名单；
- Runner 错误路径（participation-reason-missing → exit 2）→ runner-error，不伪造；
- 审计关联 fail-closed 四情形（missing / corrupt / mismatch / ambiguous）→ 不判 completed。

正例：
- gate-runner 采集 stdout 与手工运行**逐字节一致**（验收④；车辆 = 全体启用门禁
  声明未参与 → 非 optional 门禁 participation-denied（Runner 附四规则 10）→
  零门禁命令执行、确定性输出 —— 采集保真度测试，不测门禁语义本身）；
- contract-eval 真实调用 → audit 尾行 execution_id 与写入方规则重算**交叉验证**
  （验收①；重算仅在测试层，运行时不重算 —— Spec §3.1 单一来源规则）。

持久化副作用（Spec §1.1）：tempfile 零残留；拒绝路径不创建任何文件；
contract-eval 路径唯一新增 = 其自身审计 JSONL。

冻结保护：test_gate_runner*.py / test_contract_eval.py 全量通过为 ISSUE-03 关闭
前置（提案验收③）；本文件不重复其断言。
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
_TOOLS = str(REPO_ROOT / "tools")
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

from cli.services import machine_calls as mc  # noqa: E402

# Runner 附四规则 10 的合法不参与声明：全体启用门禁 → 非 optional 被
# participation-denied（不执行命令）、optional 真跳过 → 零门禁命令执行。
_SKIP_ALL = {
    "format-check": "unit-test: capture-fidelity vehicle",
    "comment-lint": "unit-test: capture-fidelity vehicle",
    "format-jdt-c2": "unit-test: capture-fidelity vehicle",
}

_SUCCESS_CLASSIFICATIONS = ("passed", "eval-completed")


def _assert_no_success(result):
    """Spec §4 非成功断言义务：失败路径的最终结果不得携带任何成功语义。"""
    assert result["classification"] not in _SUCCESS_CLASSIFICATIONS, result
    if result.get("parsed"):
        assert result["parsed"].get("decision") != "pass", result


def _seed(ws, lines):
    """预置审计文件内容（fail-closed 用例的毁损/错配种子）。"""
    target = (Path(ws) / "metrics" / "by-machine" / mc._machine_id()
              / "contract-eval.jsonl")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(ln + "\n" for ln in lines), encoding="utf-8")


class TestGateSetRejection(unittest.TestCase):
    """三分法拒绝（Spec §2.1）：零 spawn + 无成功语义 + legal 名单。"""

    def _rejected(self, gate_set, **kw):
        with mock.patch.object(mc.subprocess, "run",
                               side_effect=AssertionError("spawn must not happen")):
            result = mc.invoke_gate_runner(gate_set, **kw)
        self.assertEqual(result["classification"], "rejected-pre-spawn")
        self.assertIsNone(result["exit_code"])
        _assert_no_success(result)
        return result

    def test_unknown_gate_set_rejected_with_legal_list(self):
        result = self._rejected("nonexistent-set")
        self.assertEqual(result["diagnostics"]["reason"], "unknown-gate-set")
        self.assertIn("develop", result["diagnostics"]["legal"])

    def test_empty_family_rejected(self):
        for gate_set in (None, ""):
            result = self._rejected(gate_set)
            self.assertEqual(result["diagnostics"]["reason"], "empty-gate-set")

    def test_registry_empty_list_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config"
            cfg.mkdir(parents=True)
            (cfg / "main-chain-capabilities.yaml").write_text(
                "version: 1\ncapabilities: {}\ngates:\n  develop: []\n",
                encoding="utf-8")
            result = self._rejected("develop", ai_root=tmp)
        self.assertEqual(result["diagnostics"]["reason"], "empty-gate-set")

    def test_invalid_type_family_rejected_without_coercion(self):
        for gate_set in ([], 123, {}, True):
            result = self._rejected(gate_set)
            self.assertEqual(result["diagnostics"]["reason"], "invalid-type")
            # 无隐式转换痕迹：requested 保持原值原类型
            self.assertIs(result["diagnostics"]["requested"], gate_set)

    def test_registry_unreadable_is_spawn_failed_not_input_error(self):
        result = mc.invoke_gate_runner("develop", ai_root="/nonexistent/root")
        self.assertEqual(result["classification"], "spawn-failed")
        self.assertEqual(result["diagnostics"]["reason"], "registry-unreadable")
        _assert_no_success(result)


class TestRunnerErrorPath(unittest.TestCase):
    """Runner 自身错误（exit 2）→ runner-error，不伪造判定（Spec §5 负例 4）。"""

    def test_participation_reason_missing_maps_runner_error(self):
        result = mc.invoke_gate_runner(
            "develop", not_participating={"format-check": ""})
        self.assertEqual(result["classification"], "runner-error")
        self.assertEqual(result["exit_code"], 2)
        self.assertEqual(result["parsed"]["decision"], "error")
        _assert_no_success(result)


class TestByteIdentity(unittest.TestCase):
    """验收④：模块采集 stdout 与手工运行 gate-runner 逐字节一致。"""

    def test_captured_stdout_matches_manual_run_byte_for_byte(self):
        request = {"gate_set": "develop", "not_participating": dict(_SKIP_ALL)}
        with tempfile.TemporaryDirectory() as tmp:
            request_path = Path(tmp) / "request.json"
            request_path.write_text(
                json.dumps(request, ensure_ascii=False), encoding="utf-8")
            manual = subprocess.run(
                [sys.executable, str(mc.GATE_RUNNER), str(request_path)],
                capture_output=True)
        manual_stdout = manual.stdout.decode("utf-8")

        result = mc.invoke_gate_runner("develop", not_participating=dict(_SKIP_ALL))

        self.assertEqual(manual.returncode, 2)  # participation-denied → execution-failed
        self.assertEqual(result["exit_code"], manual.returncode)
        self.assertEqual(result["stdout_raw"], manual_stdout)
        self.assertEqual(result["parsed"]["decision"], "error")
        self.assertTrue(result["parsed"]["gates"])
        self.assertGreaterEqual(result["duration_ms"], 0)


class TestContractEvalLinkage(unittest.TestCase):
    """验收①：真实调用 + audit 尾行关联；execution_id 交叉验证（测试层）。"""

    def test_real_invocation_links_audit_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = mc.invoke_contract_eval(
                "demo", "202699-nonexistent", "T-999",
                "develop", "4", workspace=tmp)
            self.assertEqual(result["classification"], "eval-undetermined")
            self.assertEqual(result["exit_code"], 1)
            record = result["audit"]
            self.assertEqual(record["verdict"], "undetermined")
            self.assertEqual(record["project"], "demo")
            self.assertEqual(record["task"], "T-999")
            # 交叉验证（仅测试层）：写入方规则重算 == 实际记录字段
            spec = importlib.util.spec_from_file_location(
                "contract_eval_mod", str(mc.CONTRACT_EVAL))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            expected = mod.execution_id("demo", "202699-nonexistent", "T-999", "4")
            self.assertEqual(record["execution_id"], expected)
            self.assertTrue(
                (Path(tmp) / "metrics" / "by-machine" / mc._machine_id()
                 / "contract-eval.jsonl").exists())

    def _fake_run_writing(self, lines):
        """伪造 contract-eval 子进程：不真正执行，仅向审计文件追加 lines，
        并输出真实形态的人读行（完成性门需要非空 stdout）。"""

        def fake_run(argv, **kwargs):
            ws = Path(argv[argv.index("--workspace") + 1])
            target = (ws / "metrics" / "by-machine" / mc._machine_id()
                      / "contract-eval.jsonl")
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "a", encoding="utf-8") as fh:
                for ln in lines:
                    fh.write(ln + "\n")
            return subprocess.CompletedProcess(
                argv, 1,
                stdout=b"[UNDETERMINED] develop Phase 4: linkage-test\n",
                stderr=b"")

        return fake_run

    def test_audit_missing_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(mc.subprocess, "run",
                                   return_value=subprocess.CompletedProcess([], 1)):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-missing")
        _assert_no_success(result)

    def test_audit_corrupt_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(mc.subprocess, "run",
                                   side_effect=self._fake_run_writing(
                                       ["not-a-json-line"])):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-corrupt")
        _assert_no_success(result)

    def test_audit_missing_required_field_fail_closed(self):
        record = json.dumps({"verdict": "completed", "ts": "t"})  # 缺 execution_id
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(mc.subprocess, "run",
                                   side_effect=self._fake_run_writing([record])):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-corrupt")
        self.assertIn("execution_id", result["diagnostics"]["missing_fields"])
        _assert_no_success(result)

    def test_audit_mismatch_fail_closed(self):
        record = json.dumps({"verdict": "completed", "execution_id": "x", "ts": "t",
                             "project": "other", "change": "c", "task": "T-1",
                             "phase": "4", "workflow": "develop"})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(mc.subprocess, "run",
                                   side_effect=self._fake_run_writing([record])):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-mismatch")
        self.assertIn("project", result["diagnostics"]["mismatched_fields"])
        _assert_no_success(result)

    def test_audit_ambiguous_fail_closed(self):
        good = json.dumps({"verdict": "completed", "execution_id": "x", "ts": "t",
                           "project": "demo", "change": "c", "task": "T-1",
                           "phase": "4", "workflow": "develop"})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(mc.subprocess, "run",
                                   side_effect=self._fake_run_writing([good, good])):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-ambiguous")
        _assert_no_success(result)

    def test_same_context_concurrent_interleave_fail_closed(self):
        """用户裁定场景（2026-10-23）：同上下文并发追加 —— 外来记录与本执行
        记录交错落窗 → 新增段 ≥2 → ambiguous，**不得把外来记录判为本执行
        成功**（execution_id 为上下文确定性，内容不可区分，唯歧义即败）。"""
        record = json.dumps({"verdict": "completed", "execution_id": "x", "ts": "t",
                             "project": "demo", "change": "c", "task": "T-1",
                             "phase": "4", "workflow": "develop"})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(mc.subprocess, "run",
                                   side_effect=self._fake_run_writing(
                                       [record, record])):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-ambiguous")
        _assert_no_success(result)

    def test_tool_incomplete_foreign_record_fail_closed(self):
        """完成性门：工具未走完 finalize（stdout 空）+ 窗内外来记录 →
        eval-evidence-missing，不得认领外来记录。"""
        record = json.dumps({"verdict": "completed", "execution_id": "x", "ts": "t",
                             "project": "demo", "change": "c", "task": "T-1",
                             "phase": "4", "workflow": "develop"})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(
                    mc.subprocess, "run",
                    side_effect=self._fake_run_writing_stdin_empty([record])):
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
        self.assertEqual(result["classification"], "eval-evidence-missing")
        self.assertEqual(result["diagnostics"]["reason"], "tool-did-not-complete")
        _assert_no_success(result)

    def _fake_run_writing_stdin_empty(self, lines):
        """同 _fake_run_writing，但 stdout 为空 —— 工具未走完 finalize 的形态。"""

        def fake_run(argv, **kwargs):
            ws = Path(argv[argv.index("--workspace") + 1])
            target = (ws / "metrics" / "by-machine" / mc._machine_id()
                      / "contract-eval.jsonl")
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "a", encoding="utf-8") as fh:
                for ln in lines:
                    fh.write(ln + "\n")
            return subprocess.CompletedProcess(argv, 1, stdout=b"", stderr=b"")

        return fake_run

    def test_threads_same_context_no_cross_adoption(self):
        """进程内并发（同上下文）：_EVAL_LOCK 串行化后各线程只认领自己的
        记录 —— 两个不同 verdict 不会被交叉采纳。

        注意：mock 只在**单一外层** patch（跨线程重叠 patch 同一全局目标
        会破坏还原状态，污染后续真实 spawn 用例）；线程间串行化由被测模块
        的 _EVAL_LOCK 保证，这也是本测试的对象。"""
        import threading

        records = [
            json.dumps({"verdict": "completed", "execution_id": "a", "ts": "t1",
                        "project": "demo", "change": "c", "task": "T-1",
                        "phase": "4", "workflow": "develop"}),
            json.dumps({"verdict": "not-satisfied", "execution_id": "b", "ts": "t2",
                        "project": "demo", "change": "c", "task": "T-1",
                        "phase": "4", "workflow": "develop"}),
        ]
        results = []
        results_lock = threading.Lock()

        def fake_run(argv, **kwargs):
            line = records.pop(0)
            ws = Path(argv[argv.index("--workspace") + 1])
            target = (ws / "metrics" / "by-machine" / mc._machine_id()
                      / "contract-eval.jsonl")
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
            verdict = json.loads(line)["verdict"]
            return subprocess.CompletedProcess(
                argv, 0 if verdict == "completed" else 1,
                stdout=b"[UNDETERMINED] develop Phase 4: linkage-test\n",
                stderr=b"")

        def worker():
            with tempfile.TemporaryDirectory() as tmp:
                result = mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
            with results_lock:
                results.append((result["classification"],
                                result["audit"]["verdict"]))

        with mock.patch.object(mc.subprocess, "run", side_effect=fake_run):
            threads = [threading.Thread(target=worker) for _ in range(2)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

        self.assertEqual(len(results), 2)
        # 无交叉采纳：每个线程的分类与其认领记录的 verdict 一一对应，
        # 且两个不同 verdict 各被认领一次（串行化下无丢失、无重复）。
        self.assertEqual(sorted(results),
                         [("eval-completed", "completed"),
                          ("eval-not-satisfied", "not-satisfied")])


class TestNoPersistenceSideEffects(unittest.TestCase):
    """Spec §1.1：不落盘判据的可验证断言。"""

    def test_rejection_creates_no_temp_file(self):
        with mock.patch.object(mc.tempfile, "mkstemp",
                               side_effect=AssertionError("mkstemp must not run")):
            result = mc.invoke_gate_runner("nonexistent-set")
        self.assertEqual(result["classification"], "rejected-pre-spawn")

    def test_request_tempfile_zero_residue(self):
        created = []
        real_mkstemp = mc.tempfile.mkstemp

        def recording_mkstemp(*a, **kw):
            fd, name = real_mkstemp(*a, **kw)
            created.append(name)
            return fd, name

        with mock.patch.object(mc.tempfile, "mkstemp", side_effect=recording_mkstemp):
            result = mc.invoke_gate_runner("develop", not_participating=dict(_SKIP_ALL))
        self.assertEqual(result["classification"], "runner-error")
        self.assertTrue(created)
        for name in created:
            self.assertFalse(os.path.exists(name), f"tempfile residue: {name}")

    def test_contract_eval_only_writes_its_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            def snapshot():
                return {str(p) for p in Path(tmp).rglob("*") if p.is_file()}

            before = snapshot()
            result = mc.invoke_contract_eval(
                "demo", "202699-nonexistent", "T-999",
                "develop", "4", workspace=tmp)
            new_files = snapshot() - before
            allowed = {str(Path(tmp) / "metrics" / "by-machine" / mc._machine_id()
                           / "contract-eval.jsonl")}
            self.assertEqual(new_files, allowed)
            self.assertEqual(result["classification"], "eval-undetermined")

    def test_invocation_is_read_only_on_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            _seed(tmp, [])
            audit = (Path(tmp) / "metrics" / "by-machine" / mc._machine_id()
                     / "contract-eval.jsonl")
            before = audit.read_text(encoding="utf-8")
            with mock.patch.object(mc.subprocess, "run",
                                   return_value=subprocess.CompletedProcess([], 1)):
                mc.invoke_contract_eval(
                    "demo", "c", "T-1", "develop", "4", workspace=tmp)
            self.assertEqual(audit.read_text(encoding="utf-8"), before)


class TestRealSuccessPath(unittest.TestCase):
    """验收③补验（用户裁定 2026-10-23）：真实 exit-0 成功路径。

    车辆 = 真实 develop registry、真实 spawn：inputs.src 指向空目录 →
    format-check（非 optional，实际执行，FAIL=0 仅 --check-commit 环境级
    WARN）与 comment-lint（非 optional，实际执行并通过）真实跑完 →
    decision=pass / exit 0；format-jdt-c2（optional）以合法理由未参与。
    participation-denied 车辆（TestByteIdentity）只证该路径确定性，不替代
    本类 —— 两者并存。
    执行发生的证据（非仅输出内容推断）：Runner Result 的
    execution_status="executed"（P79 契约级机器记录）+ duration_ms > 0 +
    与手工运行逐字节一致（含环境衍生诊断——伪造输出无法复现 git 失败
    细节）。
    """

    def test_real_executed_gates_byte_identity_and_exit0(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            request = {"gate_set": "develop", "inputs": {"src": str(src)},
                       "not_participating": {
                           "format-jdt-c2": "p1-spec: optional gate skipped "
                                            "for success-path vehicle"}}
            request_path = Path(tmp) / "request.json"
            request_path.write_text(json.dumps(request, ensure_ascii=False),
                                    encoding="utf-8")
            manual = subprocess.run(
                [sys.executable, str(mc.GATE_RUNNER), str(request_path)],
                capture_output=True)

            result = mc.invoke_gate_runner(
                "develop", inputs={"src": str(src)},
                not_participating={
                    "format-jdt-c2": "p1-spec: optional gate skipped "
                                     "for success-path vehicle"})

        # 真实成功路径：exit 0 + decision pass（非 participation-denied 语义）
        self.assertEqual(manual.returncode, 0)
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["classification"], "passed")
        self.assertEqual(result["parsed"]["decision"], "pass")
        # 逐字节一致（含环境衍生诊断，伪造输出无法复现）
        self.assertEqual(result["stdout_raw"],
                         manual.stdout.decode("utf-8"))
        # 执行确实发生：两个非 optional 门禁 executed（Runner 契约级记录）
        statuses = {g["gate"]: g["execution_status"]
                    for g in result["parsed"]["gates"]}
        self.assertEqual(statuses.get("format-check"), "executed")
        self.assertEqual(statuses.get("comment-lint"), "executed")
        self.assertEqual(statuses.get("format-jdt-c2"), "not-participating")
        self.assertGreater(result["duration_ms"], 0)
        # format-check 真实跑完且无 FAIL（warned = --check-commit 环境级 WARN）
        fmt = [g for g in result["parsed"]["gates"]
               if g["gate"] == "format-check"][0]
        self.assertEqual(fmt["result"]["facts"]["FAIL"], 0)


if __name__ == "__main__":
    unittest.main()
