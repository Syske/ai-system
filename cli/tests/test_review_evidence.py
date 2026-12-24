#!/usr/bin/env python3
"""`review_completed` 事件与「review 必须独立」门禁的契约测试（t8）。

覆盖：
- 状态机：只有 `passed` 允许进入下一步；`needs_revision` 回到修复且
  `round+1`，不得 completed；轮次上限 2，超限升级用户；`rejected` 停止升级；
  `pending` / `in_progress` 不得完成或继续；
- payload 七字段校验：缺字段 / 非法 review_state / 非法 round / 非法
  reviewed_paths / 非 bool independence 均抛错；independence=false 不得 passed
  （禁止自审）；
- 追加：恰好 1 条、单行追加不改写既有内容、七字段 schema 完整；
  重复调用（同一 reviewer/task/round）不重复写；不同 round 各自记录；
- 坏路径：append 抛 OSError；CLI 只写 stderr、exit 2、无 traceback；
- 损坏行 fail-loud（P102 P2）：写入前严格读取，遇坏行抛错并指出 file:line，
  零写入（文件字节不变）；verdict 写入端按封闭枚举 pass/changes_required/reject 校验；
- env-gated：`AIC_RUN_JSONL` + `AIC_RUN_ID` 都在才写；缺失时零写入、exit 0；
- reviewer_run_id 缺省时从 run_started 事件补齐；
- `--help` 暴露 review-completed 子命令与关键参数。

所有用例只用 tempfile 夹具构造 jsonl，绝不写真实 workspaces。
"""
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
TOOLS = REPO / "tools"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(TOOLS))

RUN_LOG_TOOL = TOOLS / "run-log.py"


def _tool():
    """加载 tools/run-log.py（文件名非模块名，按路径导入）。"""
    spec = importlib.util.spec_from_file_location("aic_run_log_t8", RUN_LOG_TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _started(run_id="run-abc", root="."):
    return {
        "type": "run_started",
        "ts": "2026-01-01T00:00:00+00:00",
        "run_id": run_id,
        "certainty": "machine",
        "payload": {
            "workspace_root": root,
            "ai_system_root": root,
            "kind": "command",
            "name": "review",
        },
    }


def _payload(**overrides):
    payload = {
        "reviewer_run_id": "run-reviewer",
        "reviewed_task_id": "T-1",
        "verdict": "pass",
        "review_state": "passed",
        "round": 0,
        "independence": True,
        "reviewed_paths": ["a.py"],
    }
    payload.update(overrides)
    return payload


class _RunFile:
    """临时 run JSONL 夹具。"""

    def __init__(self, tmp):
        self.path = pathlib.Path(tmp) / "run.jsonl"
        self.path.write_text(
            json.dumps(_started(), ensure_ascii=False) + "\n", encoding="utf-8"
        )

    def lines(self):
        return self.path.read_text(encoding="utf-8").splitlines()

    def events(self, kind=None):
        out = []
        for line in self.lines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue  # 坏行由容忍读取路径覆盖，这里只数能解析的事件
            if kind is None or event.get("type") == kind:
                out.append(event)
        return out


class _Cli:
    """以子进程方式运行 run-log.py（干净的 env，避免串入宿主变量）。"""

    def __init__(self, tmp):
        self.env_base = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("AIC_")
        }
        self.env_base["PYTHONPATH"] = str(REPO)
        self.tmp = pathlib.Path(tmp)

    def run(self, *args, env=None):
        return subprocess.run(
            [sys.executable, str(RUN_LOG_TOOL), *args],
            cwd=str(REPO),
            env=env or dict(self.env_base),
            capture_output=True,
            text=True,
        )

    def review(self, run_path, run_id="run-abc", **kwargs):
        env = dict(self.env_base)
        for key, value in kwargs.pop("extra_env", {}).items():
            env[key] = value
        if run_path is not None:
            env["AIC_RUN_JSONL"] = str(run_path)
        if run_id is not None:
            env["AIC_RUN_ID"] = run_id
        args = ["review-completed"]
        for key, value in kwargs.items():
            flag = "--" + key.replace("_", "-")
            if value is True:
                args.append(flag)
            elif value is not None:
                args.extend([flag, str(value)])
        return self.run(*args, env=env)


class TestStateMachine(unittest.TestCase):
    """Rule 3：只有 passed 进入下一步；needs_revision 回修复；超限升级。"""

    def setUp(self):
        self.tool = _tool()

    def test_passed_is_the_only_state_that_advances(self):
        self.assertEqual(self.tool.next_action("passed", 0), "advance")
        self.assertTrue(self.tool.can_advance("passed"))
        for state in ("pending", "in_progress", "needs_revision", "rejected"):
            self.assertFalse(
                self.tool.can_advance(state), f"{state} must not advance"
            )

    def test_needs_revision_returns_to_fix_and_forbids_completion(self):
        # needs_revision 后不得 completed：动作只能是 fix，且 can_advance 为 False。
        self.assertEqual(self.tool.next_action("needs_revision", 0), "fix")
        self.assertEqual(self.tool.next_action("needs_revision", 1), "fix")
        self.assertFalse(self.tool.can_advance("needs_revision"))

    def test_needs_revision_over_round_cap_escalates(self):
        self.assertEqual(self.tool.MAX_REVISION_ROUNDS, 2)
        self.assertEqual(self.tool.next_action("needs_revision", 2), "escalate")
        self.assertEqual(self.tool.next_action("needs_revision", 3), "escalate")

    def test_rejected_stops_and_escalates(self):
        self.assertEqual(self.tool.next_action("rejected", 0), "escalate")
        self.assertFalse(self.tool.can_advance("rejected"))

    def test_pending_and_in_progress_cannot_advance(self):
        self.assertEqual(self.tool.next_action("pending", 0), "stop")
        self.assertEqual(self.tool.next_action("in_progress", 0), "stop")
        self.assertFalse(self.tool.can_advance("pending"))
        self.assertFalse(self.tool.can_advance("in_progress"))

    def test_invalid_state_raises(self):
        with self.assertRaises(ValueError):
            self.tool.next_action("approved", 0)
        with self.assertRaises(ValueError):
            self.tool.can_advance("approved")


class TestPayloadValidation(unittest.TestCase):

    def setUp(self):
        self.tool = _tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.run_file = _RunFile(self._tmp.name)

    def _append(self, payload):
        return self.tool.append_review_completed(
            self.run_file.path, "run-abc", payload
        )

    def test_missing_field_rejected(self):
        for key in self.tool.REVIEW_PAYLOAD_KEYS:
            payload = _payload()
            payload.pop(key)
            with self.assertRaises(ValueError, msg=key):
                self._append(payload)

    def test_invalid_review_state_rejected(self):
        with self.assertRaises(ValueError):
            self._append(_payload(review_state="approved"))

    def test_verdict_must_be_closed_enum(self):
        for bad in ("needs_revision", "changes_requested", "", "   ", "PASS"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self._append(_payload(verdict=bad))

    def test_verdict_enum_accepts_the_three_values(self):
        for verdict, state in (
            ("pass", "passed"),
            ("changes_required", "needs_revision"),
            ("reject", "rejected"),
        ):
            payload = _payload(
                verdict=verdict, review_state=state, round=len(verdict)
            )
            event = self._append(payload)
            self.assertEqual(event["payload"]["verdict"], verdict)

    def test_round_must_be_non_negative_int(self):
        for bad in (-1, "1", 1.5, True):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self._append(_payload(round=bad))

    def test_reviewed_paths_must_be_non_empty_strings(self):
        for bad in ("a.py", [""], [1], None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self._append(_payload(reviewed_paths=bad))

    def test_reopen_reason_is_optional_and_kept(self):
        event = self._append(
            _payload(
                verdict="changes_required",
                review_state="needs_revision",
                round=1,
                reopen_reason="  审查结论 needs_revision，回到编码  ",
            )
        )
        self.assertEqual(
            "审查结论 needs_revision，回到编码",
            event["payload"]["reopen_reason"],
        )

    def test_absent_reopen_reason_is_not_recorded(self):
        event = self._append(_payload())
        self.assertNotIn("reopen_reason", event["payload"])

    def test_reopen_reason_must_be_non_empty_string(self):
        for bad in ("", "   ", 1, ["x"]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self._append(_payload(reopen_reason=bad))

    def test_independence_must_be_bool(self):
        with self.assertRaises(ValueError):
            self._append(_payload(independence="yes"))

    def test_non_independent_review_cannot_pass(self):
        """禁止自审：independence=false 的 passed 直接被拒（零写入）。"""
        before = len(self.run_file.lines())
        with self.assertRaises(ValueError) as ctx:
            self._append(_payload(independence=False))
        self.assertIn("independence", str(ctx.exception))
        self.assertEqual(len(self.run_file.lines()), before)

    def test_needs_revision_may_be_non_independent(self):
        # 非独立 run 可以诚实记录 needs_revision（只是不能 pass）。
        event = self._append(
            _payload(independence=False, verdict="changes_required",
                     review_state="needs_revision", round=1)
        )
        self.assertIsNotNone(event)

    def test_non_dict_payload_rejected(self):
        with self.assertRaises(TypeError):
            self._append(["not", "a", "dict"])

    def test_empty_run_id_rejected(self):
        with self.assertRaises(ValueError):
            self.tool.append_review_completed(
                self.run_file.path, "", _payload()
            )


class TestAppendReviewCompleted(unittest.TestCase):

    def setUp(self):
        self.tool = _tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.run_file = _RunFile(self._tmp.name)

    def test_appends_exactly_one_event_with_full_schema(self):
        before = len(self.run_file.lines())
        event = self.tool.append_review_completed(
            self.run_file.path, "run-abc",
            _payload(reviewed_paths=["a.py", "b.py"]),
        )
        self.assertIsNotNone(event)
        self.assertEqual(len(self.run_file.lines()), before + 1)
        stored = self.run_file.events("review_completed")
        self.assertEqual(len(stored), 1)
        self.assertEqual(
            set(stored[0]), {"type", "ts", "run_id", "certainty", "payload"}
        )
        self.assertEqual(stored[0]["run_id"], "run-abc")
        self.assertEqual(stored[0]["certainty"], "machine")
        self.assertEqual(
            set(stored[0]["payload"]), set(self.tool.REVIEW_PAYLOAD_KEYS)
        )
        self.assertEqual(
            stored[0]["payload"]["reviewed_paths"], ["a.py", "b.py"]
        )

    def test_duplicate_call_does_not_write_twice(self):
        first = self.tool.append_review_completed(
            self.run_file.path, "run-abc", _payload()
        )
        self.assertIsNotNone(first)
        count = len(self.run_file.lines())
        second = self.tool.append_review_completed(
            self.run_file.path, "run-abc", _payload()
        )
        self.assertIsNone(second)
        self.assertEqual(len(self.run_file.lines()), count)

    def test_different_round_is_recorded_separately(self):
        self.tool.append_review_completed(
            self.run_file.path, "run-abc",
            _payload(review_state="needs_revision", round=1),
        )
        self.tool.append_review_completed(
            self.run_file.path, "run-abc",
            _payload(review_state="passed", round=2),
        )
        events = self.run_file.events("review_completed")
        self.assertEqual([e["payload"]["round"] for e in events], [1, 2])

    def test_different_task_is_recorded_separately(self):
        self.tool.append_review_completed(
            self.run_file.path, "run-abc", _payload()
        )
        self.tool.append_review_completed(
            self.run_file.path, "run-abc", _payload(reviewed_task_id="T-2")
        )
        self.assertEqual(len(self.run_file.events("review_completed")), 2)

    def test_corrupt_lines_fail_loud_and_zero_write(self):
        with self.run_file.path.open("a", encoding="utf-8") as handle:
            handle.write("{not json\n")
            handle.write('{"type":"review_completed","ts":"x"}\n')
        before_bytes = self.run_file.path.read_bytes()
        before_lines = len(self.run_file.lines())
        with self.assertRaises(ValueError) as ctx:
            self.tool.append_review_completed(
                self.run_file.path, "run-abc", _payload()
            )
        message = str(ctx.exception)
        self.assertIn("run.jsonl:", message)
        self.assertIn("invalid JSON", message)
        self.assertEqual(self.run_file.path.read_bytes(), before_bytes)
        self.assertEqual(len(self.run_file.lines()), before_lines)

    def test_unwritable_path_raises_oserror(self):
        bad = pathlib.Path(self._tmp.name) / "missing-dir" / "run.jsonl"
        with self.assertRaises(OSError):
            self.tool.append_review_completed(bad, "run-abc", _payload())

    def test_existing_content_is_not_rewritten(self):
        original = self.run_file.path.read_text(encoding="utf-8")
        self.tool.append_review_completed(
            self.run_file.path, "run-abc", _payload()
        )
        text = self.run_file.path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(original))


class TestReviewTarget(unittest.TestCase):

    def setUp(self):
        self.tool = _tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.run_file = _RunFile(self._tmp.name)

    def test_no_env_returns_none(self):
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("AIC_RUN_JSONL", "AIC_RUN_ID")
        }
        import unittest.mock as mock
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertIsNone(self.tool.review_target())

    def test_env_path_and_run_id(self):
        env = {"AIC_RUN_JSONL": str(self.run_file.path), "AIC_RUN_ID": "run-x"}
        import unittest.mock as mock
        with mock.patch.dict(os.environ, env, clear=True):
            target = self.tool.review_target()
        self.assertEqual(target, (self.run_file.path, "run-x"))

    def test_run_argument_overrides_env(self):
        target = self.tool.review_target(str(self.run_file.path))
        self.assertEqual(target[0], self.run_file.path)


class TestCli(unittest.TestCase):
    """env-gated 写入：有 env 恰好 1 条；无 env 零写入；坏路径不崩。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.run_file = _RunFile(self._tmp.name)
        self.cli = _Cli(self._tmp.name)

    def test_with_env_appends_exactly_one(self):
        proc = self.cli.review(
            self.run_file.path,
            reviewed_task_id="T-1",
            verdict="pass",
            review_state="passed",
            round=0,
            independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("next=unverifiable", proc.stdout)
        self.assertEqual(len(self.run_file.events("review_completed")), 1)

    def _start_run(self, **scope):
        from cli.services.run_log import start_run

        workspace = pathlib.Path(self._tmp.name)
        return start_run("workflow", "review", workspace, workspace / "ai-system", **scope)

    def test_scoped_review_inherits_task_scope_and_rejects_conflicts(self):
        run = self._start_run(project_id="demo", change_id="first", task_id="T-1")
        args = dict(reviewed_task_id="T-1", verdict="pass", review_state="passed", round=0,
                    independence=True)
        saved = self.cli.review(run.jsonl_path, run_id=run.run_id, **args)
        self.assertEqual(0, saved.returncode, saved.stderr)
        self.assertIn("next=advance", saved.stdout)
        lines = run.jsonl_path.read_text(encoding="utf-8").splitlines()
        event = json.loads(lines[-1])
        self.assertEqual("demo", event["payload"]["reviewed_project_id"])
        self.assertEqual("first", event["payload"]["reviewed_change_id"])
        for mismatch in ({"reviewed_change_id": "other"}, {"reviewed_project_id": "other"},
                         {"reviewed_task_id": "T-2"}, {"run_id": "wrong"}):
            with self.subTest(mismatch=mismatch):
                proc = self.cli.review(run.jsonl_path, **{**args, "run_id": run.run_id, **mismatch})
                self.assertEqual(2, proc.returncode, proc.stderr)
        self.assertEqual(lines, run.jsonl_path.read_text(encoding="utf-8").splitlines())

    def test_independent_review_accepts_explicit_scope_and_deduplicates_within_it(self):
        run = self._start_run()
        args = dict(run_id=run.run_id, reviewed_task_id="T-1", verdict="pass", review_state="passed",
                    round=0, independence=True, reviewed_commit="abc1234")
        for project, change in (("demo", "first"), ("demo", "second"), ("other", "first"),
                                ("demo", "first")):
            proc = self.cli.review(run.jsonl_path, **args, reviewed_project_id=project,
                                   reviewed_change_id=change)
            self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("不重复写", proc.stdout)
        events = [json.loads(line) for line in run.jsonl_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([("demo", "first"), ("demo", "second"), ("other", "first")], [
            (event["payload"]["reviewed_project_id"], event["payload"]["reviewed_change_id"])
            for event in events[1:]
        ])

    def test_repeat_call_does_not_write_twice(self):
        kwargs = dict(
            reviewed_task_id="T-1", verdict="pass",
            review_state="passed", round=0, independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(self.cli.review(self.run_file.path, **kwargs).returncode, 0)
        second = self.cli.review(self.run_file.path, **kwargs)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("不重复写", second.stdout)
        self.assertEqual(len(self.run_file.events("review_completed")), 1)

    def test_no_env_writes_nothing(self):
        before = self.run_file.path.read_text(encoding="utf-8")
        proc = self.cli.review(
            None, run_id=None,
            reviewed_task_id="T-1", verdict="pass",
            review_state="passed", round=0, independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("未记录", proc.stderr)
        self.assertEqual(self.run_file.path.read_text(encoding="utf-8"), before)

    def test_self_review_cannot_pass(self):
        before = self.run_file.path.read_text(encoding="utf-8")
        proc = self.cli.review(
            self.run_file.path,
            reviewed_task_id="T-1", verdict="pass",
            review_state="passed", round=0, self_review=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("independence", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(self.run_file.path.read_text(encoding="utf-8"), before)

    def test_bad_path_fails_cleanly_without_traceback(self):
        bad = pathlib.Path(self._tmp.name) / "nope" / "run.jsonl"
        proc = self.cli.review(
            bad,
            reviewed_task_id="T-1", verdict="changes_required",
            review_state="needs_revision", round=1, independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("ERROR", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertFalse(bad.exists())

    def test_reviewer_run_id_falls_back_to_run_started(self):
        proc = self.cli.review(
            self.run_file.path, run_id=None,
            reviewed_task_id="T-1", verdict="pass",
            review_state="passed", round=0, independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        event = self.run_file.events("review_completed")[0]
        self.assertEqual(event["payload"]["reviewer_run_id"], "run-abc")

    def test_explicit_reviewer_run_id_is_used(self):
        proc = self.cli.review(
            self.run_file.path, run_id="run-outer",
            reviewer_run_id="run-reviewer-7",
            reviewed_task_id="T-1", verdict="pass",
            review_state="passed", round=0, independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        event = self.run_file.events("review_completed")[0]
        self.assertEqual(event["payload"]["reviewer_run_id"], "run-reviewer-7")
        self.assertEqual(event["run_id"], "run-outer")

    def test_round_cap_reported_as_escalate(self):
        run = self._start_run(project_id="demo", change_id="first", task_id="T-1")
        proc = self.cli.review(
            run.jsonl_path, run_id=run.run_id,
            reviewed_task_id="T-1", verdict="changes_required",
            review_state="needs_revision", round=2, independence=True,
            reviewed_path=["a.py"],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("next=escalate", proc.stdout)

    def test_help_lists_review_completed(self):
        proc = self.cli.run("--help")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("review-completed", proc.stdout)
        sub = self.cli.run("review-completed", "--help")
        self.assertEqual(sub.returncode, 0, sub.stderr)
        for flag in ("--reviewed-task-id", "--review-state", "--round",
                     "--independence", "--reviewed-path", "--self-review"):
            self.assertIn(flag, sub.stdout)

    def test_state_gate_semantics_are_importable(self):
        tool = _tool()
        self.assertEqual(tool.next_action("passed", 0), "advance")
        self.assertEqual(tool.next_action("needs_revision", 2), "escalate")


if __name__ == "__main__":
    unittest.main()
