#!/usr/bin/env python3
"""P115-P4 — 强制反例：没有机器结论，就没有「完成」。

本模块不是再加几个正例，而是钉死一条反面不变量：

    交付物缺失 → not-satisfied
    判定不了（缺输入 / 取证失败）→ undetermined
    两者都**不得**出现 status=completed，也不得携带任何成功语义字段。

反例走真实子进程调用 `tools/aic-invoke.py`，不 mock `machine_calls`，
因此 envelope 映射与 contract-eval 三态语义同时被钉住：任何一侧把失败
「优化」成完成，这里都会红。

（对应提案 §5.5 永久反例 4/5，Validation Plan V5。）
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ENTRY = REPO_ROOT / "tools" / "aic-invoke.py"

PROJECT = "p115-probe"
CHANGE = "completion-probe"
TASK = "T-901"

CARD_TEXT = """# {task}: P115 强制反例用任务卡

**完成定义**（**Code Work 轴**）:
- [x] 条目一：已勾选，仅用于让 card-complete 腿通过
- [x] 条目二：同上
""".format(task=TASK)

REPORT_NAME = "%s-completion-report.md" % TASK


def _run(entry_argv, timeout=300):
    proc = subprocess.run([sys.executable, str(ENTRY)] + entry_argv,
                          capture_output=True, timeout=timeout)
    stdout = proc.stdout.decode("utf-8", errors="replace").strip()
    envelope = json.loads(stdout) if stdout else {}
    return proc.returncode, envelope


def _parser_dests():
    """入口接受的命令行字段集合（导入模块而非重抄一份参数表）。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location("aic_invoke_probe", ENTRY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return {action.dest for action in module._build_parser()._actions}


def _eval_argv(workspace, extra=()):
    return ["--capability", "contract-eval",
            "--project", PROJECT, "--change", CHANGE, "--task", TASK,
            "--workflow", "develop", "--phase", "4",
            "--workspace", str(workspace)] + list(extra)


def _success_keys(payload):
    """递归找出信封里带成功语义的键名（值不论）。"""
    found = set()
    stack = [payload]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("passed", "decision", "completed"):
                    found.add(key)
                stack.append(value)
        elif isinstance(node, list):
            stack.extend(node)
    return found


class CompletionEnvelopeCounterExample(unittest.TestCase):
    """强制反例本体：产物缺失必须是 not-satisfied，绝不是 completed。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)
        base = self.ws / "workspaces" / PROJECT / "openspec" / "changes" / CHANGE
        self.card = base / "tasks" / "cards" / ("%s.md" % TASK)
        self.report = base / "completion-reports" / REPORT_NAME
        self.card.parent.mkdir(parents=True, exist_ok=True)
        self.card.write_text(CARD_TEXT, encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_missing_report_cannot_be_completed(self):
        # 卡片全部勾选（card 腿通过），但完成报告不存在。
        code, payload = _run(_eval_argv(self.ws, ["--src", str(self.ws)]))

        self.assertEqual(payload.get("status"), "not-satisfied",
                         "产物缺失被判定为完成：机器结论被旁路")
        self.assertEqual(payload.get("classification"), "eval-not-satisfied")
        self.assertEqual(code, 1)
        self.assertEqual(payload.get("exit_code"), 1)
        self.assertEqual(payload.get("result", {}).get("verdict"), "not-satisfied")
        self.assertEqual(payload.get("result", {}).get("evidence", [{}])[0].get("type"),
                         "report-missing")
        self.assertEqual(_success_keys(payload), set(),
                         "失败信封里出现成功语义字段（passed/decision/completed）")

    def test_unjudgeable_is_not_completed(self):
        # 报告补上，但不给 --src：判不了 ≠ 完成。
        self.report.parent.mkdir(parents=True, exist_ok=True)
        self.report.write_text("# 报告\n\n占位。\n", encoding="utf-8")

        code, payload = _run(_eval_argv(self.ws))

        self.assertEqual(payload.get("status"), "undetermined",
                         "判据无法执行时应为 undetermined，且不得顶替完成")
        self.assertEqual(code, 1)
        self.assertEqual(payload.get("result", {}).get("evidence", [{}])[0].get("type"),
                         "source-scope-unresolved")
        self.assertEqual(_success_keys(payload), set())


class NoBypassInDocumentedPath(unittest.TestCase):
    """旁路 = 另一种「没有信封的完成」，同样不得出现在文档化路径上。"""

    LEGACY_COMMAND = r"python3\s+\S*tools/(?:gate-runner|contract-eval)\.py"

    def test_develop_runtime_has_no_legacy_command(self):
        import re

        text = (REPO_ROOT / "templates" / "runtime" / "runtime-develop.md").read_text(
            encoding="utf-8")
        hits = re.findall(self.LEGACY_COMMAND, text)
        self.assertEqual(hits, [],
                         "develop runtime 仍文档化直调旧入口：%s" % hits)


class CompletedRequiresMachineStanding(unittest.TestCase):
    """正例方向的结构不变量：completed 必须带机器站位，否则不可采信。"""

    def test_certainty_is_written_by_code_not_by_caller(self):
        # 站位由入口代码写入：命令行没有任何参数可以声明 certainty，
        # 因此 Agent 无法在信封里自述「我是机器结论」。
        parser_args = _parser_dests()
        self.assertNotIn("certainty", parser_args,
                         "入口不得接受调用方自述 certainty")
        self.assertIn('"certainty": "machine"', ENTRY.read_text(encoding="utf-8"),
                      "信封的 machine 站位必须由入口代码写入")


if __name__ == "__main__":
    unittest.main()
