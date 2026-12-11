#!/usr/bin/env python3
"""P1-5 / F07 —— run_logs 检查的正/负例。

覆盖：
- 主链 run 日志缺必填节 → 一条聚合 WARN（含命中数），**不得**产生 ERROR；
- 必填节齐全 → 无 WARN；
- `logs/` 目录不存在 → skip（不误报、不计 error/warn）；
- 非主链前缀（如 aic-explore）与 `.detail.md` 旁注 → 忽略，不参与统计。
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks.base import Checker  # noqa: E402
from checks.run_logs import (  # noqa: E402
    check_run_logs,
    scan_run_logs,
    MAIN_CHAIN_PREFIXES,
)
from cli.services.run_log import REQUIRED_SECTIONS  # noqa: E402


def _complete_log(prefix="develop", ts="20260101-000000"):
    body = "\n".join(f"{sec}\n（内容）" for sec in REQUIRED_SECTIONS)
    return f"# {prefix} 运行诊断 — {ts}\n\n{body}\n"


class RunLogsCheckTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.root = self.base / "ai-system"
        self.root.mkdir()
        self.logs = self.base / "logs"
        self.logs.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name, text):
        (self.logs / name).write_text(text, encoding="utf-8")

    def test_missing_sections_warns_aggregate_without_error(self):
        self._write("develop-20260101-000000.md", _complete_log("develop"))
        # 只含「运行对象」，缺其余 8 节
        self._write(
            "review-20260102-000000.md",
            "# review 运行诊断\n\n## 运行对象\nworkflow: review\n",
        )
        c = Checker()
        check_run_logs(c, root=self.root)
        self.assertEqual([], c.errors, "run_logs 必须只 WARN，绝不 ERROR")
        self.assertEqual(1, len(c.warnings), "应为一条聚合 WARN")
        msg = c.warnings[0]
        self.assertIn("run_logs", msg)
        self.assertIn("1/2", msg, "命中数应为 1/2")
        self.assertIn("## 偏差 (L1/L2)", msg, "应报出高频缺失节")
        self.assertIn("review-20260102-000000.md", msg, "应给出示例文件名")

    def test_complete_logs_are_clean(self):
        self._write("develop-20260101-000000.md", _complete_log("develop"))
        self._write("prepare-20260101-000001.md", _complete_log("prepare"))
        c = Checker()
        check_run_logs(c, root=self.root)
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)

    def test_missing_logs_dir_is_skip_not_warning(self):
        # 其父目录下没有 logs/（模拟干净 clone，区别于「logs 存在但无主链日志」）
        empty_root = self.base / "clone" / "ai-system"
        empty_root.mkdir(parents=True)
        c = Checker()
        check_run_logs(c, root=empty_root)
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.skips))
        self.assertEqual("run_logs", c.skips[0][0])
        self.assertIn("no diagnostic log dir", c.skips[0][1])

    def test_non_main_chain_and_detail_files_ignored(self):
        self._write("develop-20260101-000000.md", _complete_log("develop"))
        # 非主链前缀：缺节但不得计入
        self._write("aic-explore-20260101-000002.md", "# 缺一切\n")
        # .detail.md 旁注：缺节但不得计入
        self._write("develop-20260101-000000.detail.md", "# 缺一切\n")
        c = Checker()
        check_run_logs(c, root=self.root)
        self.assertEqual([], c.warnings, "仅 1 份完整主链日志，应无 WARN")

    def test_scan_counts_missing_sections(self):
        self._write("develop-20260101-000000.md", _complete_log("develop"))
        self._write("bugfix-20260101-000003.md", "# bugfix\n\n## 运行对象\n")
        self._write("spec-20260101-000004.md", "# spec\n\n## 运行对象\n## 结果\n")
        files, incomplete, miss = scan_run_logs(self.logs)
        self.assertEqual(3, len(files))
        self.assertEqual(2, len(incomplete))
        # bugfix 缺 8 节、spec 缺 7 节 → 缺「## 偏差 (L1/L2)」共 2 次
        self.assertEqual(2, miss["## 偏差 (L1/L2)"])
        self.assertNotIn("## 运行对象", miss, "两份都含运行对象，不应计入缺失")

    def test_main_chain_prefixes_cover_six_flows(self):
        self.assertEqual(
            {"develop", "review", "spec", "verify", "prepare", "bugfix"},
            set(MAIN_CHAIN_PREFIXES),
        )


if __name__ == "__main__":
    unittest.main()


class RunLogGateEventTest(unittest.TestCase):
    """t96：语言门禁事件留痕（run-log gate / 启动器 env 注入）。"""

    def setUp(self):
        from cli.services import run_log

        self.run_log = run_log
        self._tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _start(self, task_id=None):
        return self.run_log.start_run(
            "command",
            "t96-gate",
            self.workspace,
            REPO,
            task_id=task_id,
        )

    def _gate(self, run, payload, *extra):
        env = dict(os.environ)
        env.pop("AIC_RUN_JSONL", None)
        env.pop("AIC_TASK_ID", None)
        if run is not None:
            env["AIC_RUN_JSONL"] = str(run.jsonl_path)
        return subprocess.run(
            [sys.executable, str(REPO / "tools" / "run-log.py"), "gate", *extra],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            cwd=str(REPO),
            env=env,
        )

    def _events(self, run):
        return self.run_log.read_events(run.jsonl_path.parent)

    def test_gate_appends_diagnostic_checked_event(self):
        run = self._start(task_id="T-96")
        result = self._gate(
            run,
            {
                "verdict": "PASS",
                "cjk_ratio": 0.91,
                "file": "reports/demo.md",
                "skipped": False,
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        event = self._events(run)[-1]
        self.assertEqual(event["type"], "diagnostic_checked")
        self.assertEqual(event["payload"]["gate"], "language-gate")
        self.assertEqual(event["payload"]["verdict"], "PASS")
        self.assertEqual(event["payload"]["cjk_ratio"], 0.91)
        self.assertEqual(event["payload"]["task_id"], "T-96")

    def test_gate_reads_json_file(self):
        run = self._start()
        source = self.workspace / "gate.json"
        source.write_text(
            json.dumps({"verdict": "SKIP", "cjk_ratio": 0.0,
                        "file": "workspace.yaml", "skipped": True}),
            encoding="utf-8",
        )
        result = self._gate(run, {}, "--json", str(source))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = self._events(run)[-1]["payload"]
        self.assertEqual(payload["verdict"], "SKIP")
        self.assertTrue(payload["skipped"])

    def test_gate_requires_run_jsonl(self):
        result = self._gate(
            None,
            {"verdict": "PASS", "cjk_ratio": 1.0, "file": None,
             "skipped": False},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("AIC_RUN_JSONL", result.stderr)

    def test_launch_injects_run_env_without_global_pollution(self):
        from cli.main import _launch, _launch_env

        run = self._start()
        self.assertIsNone(_launch_env(None))
        with mock.patch("cli.main.subprocess.call", return_value=0) as call:
            _launch(
                "true",
                self.workspace,
                run=run,
                name="develop",
                ai_system_root=REPO,
            )
        env = call.call_args.kwargs["env"]
        self.assertEqual(env["AIC_RUN_JSONL"], str(run.jsonl_path))
        self.assertEqual(env["AIC_RUN_ID"], run.run_id)
        self.assertNotIn("AIC_RUN_JSONL", os.environ)
        self.assertNotIn("AIC_RUN_ID", os.environ)
