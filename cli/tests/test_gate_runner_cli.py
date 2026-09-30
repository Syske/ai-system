#!/usr/bin/env python3
"""Runner **进程级**契约（审计 C2）。

⑬ 的 exit / 单行 JSON 验收此前只在**库层**成立（直接调 `run()` / `render()`）。
本文件补上进程层：**真正以子进程调用 `gate-runner.py`**，验证

    进程 exit 0 / 1 / 2
    stdout 恰好一行 JSON
    --json 不是受支持的参数

**只调真进程，不 import。**
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNNER = REPO / "tools" / "gate-runner.py"


class ProcessContractTestBase(unittest.TestCase):

    def _src(self, td, content="class A {\n}\n"):
        src = Path(td) / "src"
        src.mkdir(exist_ok=True)
        (src / "A.java").write_text(content, encoding="utf-8")
        return src

    def _request(self, **kw):
        d = {"gate_set": "develop", "inputs": {}, "options": {},
             "not_participating": {}}
        d.update(kw)
        fd = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(d, fd)
        fd.close()
        self.addCleanup(Path(fd.name).unlink)
        return fd.name

    def _invoke(self, request_file, extra=()):
        proc = subprocess.run([sys.executable, str(RUNNER), request_file, *extra],
                              capture_output=True, text=True, timeout=300, cwd=str(REPO.parent))
        return proc


class TestProcessExitAndOutput(ProcessContractTestBase):

    def _assert_single_line_json(self, proc):
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 1,
                         f"stdout 必须恰好一行 JSON，实得 {len(lines)}：{proc.stdout!r}")
        return json.loads(lines[0])

    def test_exit_0_and_single_line_json(self):
        with tempfile.TemporaryDirectory() as td:
            src = self._src(td)
            proc = self._invoke(self._request(
                inputs={"src": str(src)}, options={"skip": True}))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = self._assert_single_line_json(proc)
        self.assertEqual(result["decision"], "pass")
        self.assertEqual(set(result), {"runner", "decision", "gates", "diagnostics"})

    def test_exit_1_and_single_line_json_on_block(self):
        with tempfile.TemporaryDirectory() as td:
            src = self._src(td, "class A {\n    // 获取用户\n    User u = s.get(id);\n}\n")
            proc = self._invoke(self._request(
                inputs={"src": str(src)}, options={"skip": True}))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        result = self._assert_single_line_json(proc)
        self.assertEqual(result["decision"], "block")

    def test_exit_2_and_single_line_json_on_execution_failure(self):
        with tempfile.TemporaryDirectory() as td:
            # 必填 input 缺失 -> E3 -> Runner 自身失败
            proc = self._invoke(self._request(inputs={}))
        self.assertEqual(proc.returncode, 2, proc.stderr)
        result = self._assert_single_line_json(proc)
        self.assertEqual(result["decision"], "error")
        self.assertEqual(result["gates"][0]["diagnostics"]["error"], "E3")
        self.assertNotIn("result", result["gates"][0])

    def test_exit_2_on_missing_request_file(self):
        proc = self._invoke("/nonexistent/request.json")
        self.assertEqual(proc.returncode, 2)
        result = self._assert_single_line_json(proc)
        self.assertEqual(result["diagnostics"]["error"], "E3")

    def test_exit_2_on_unparseable_request_file(self):
        fd = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        fd.write("{not json")
        fd.close()
        self.addCleanup(Path(fd.name).unlink)
        proc = self._invoke(fd.name)
        self.assertEqual(proc.returncode, 2)
        result = self._assert_single_line_json(proc)
        self.assertEqual(result["diagnostics"]["error"], "E5")

    def test_json_flag_is_not_a_supported_parameter(self):
        # 附八 4.3：Runner 不提供 --json 开关，输出本身就是 Runner Result。
        # 多传的 --json 不得被静默接受（否则等于凭空多出第二套输出协议）。
        with tempfile.TemporaryDirectory() as td:
            src = self._src(td)
            proc = self._invoke(self._request(inputs={"src": str(src)}), extra=["--json"])
        self.assertNotEqual(proc.returncode, 0,
                            "--json 不应被当作受支持参数而静默成功")

    def test_help_does_not_emit_json_on_stdout(self):
        proc = subprocess.run([sys.executable, str(RUNNER), "--help"],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.stdout.strip(), "",
                         "help 应走 stderr，保持 stdout 恒为 Result JSON")
        self.assertIn("gate-runner.py", proc.stderr)

    def test_all_real_gates_executed_and_result_verbatim(self):
        with tempfile.TemporaryDirectory() as td:
            src = self._src(td)
            proc = self._invoke(self._request(
                inputs={"src": str(src)}, options={"skip": True}))
        self.assertIn(proc.returncode, (0, 1))
        result = self._assert_single_line_json(proc)
        self.assertEqual(len(result["gates"]), 3)
        for g in result["gates"]:
            self.assertEqual(g["execution_status"], "executed", g)
            self.assertEqual(set(g["result"]),
                             {"gate", "stage", "outcome", "facts", "diagnostics"})


if __name__ == "__main__":
    unittest.main()
