#!/usr/bin/env python3
"""`check.py --stats` 与 `check_run` 埋点的契约测试。

覆盖：
- 事件聚合：runs_seen / fired / warnings / errors / last_fired_at 的语义；
- 同一 run 的重复事件按 (run_id, name) 去重，不重复计 run；
- 坏行 / 坏事件（非法 JSON、非对象、缺 run_id、per_check 非 dict）只计数不抛错；
- 非 check_run 事件被忽略；文件不可读只算坏行；
- never_fired = registry − 出现过的名字（排序、条数由注册表派生，不硬编码）；
  unknown = 历史里已不在 registry 的名字；
- 空历史：明确提示、exit 0、JSON 带 empty 标记；
- 最吵 top N 的排序与截断；
- 追加恰好 1 行、五字段 schema、单行追加不改写既有内容、失败抛 OSError；
- 埋点 env-gated：两个 env 都在才写 1 条；缺任一变量零写入且输出不变；
- 埋点失败只 stderr，退出码不变；run_all 调用签名与历史一致；
- `make_finding` 包装在异常路径也会还原；
- `--stats` 不执行任何检查（不触碰 run_all）；
- 无幻影事件（T11）：full/change 带 env 各恰好 1 条、write-baseline 两档 0 条、
  cli_tests 子进程剥离埋点 env、嵌套标记（AIC_CHECK_INSTRUMENTED）抑制重复埋点。

所有聚合用例只用 tempfile 夹具构造 jsonl，绝不写真实 workspaces。
"""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import check as check_entry  # noqa: E402
import checks as checks_module  # noqa: E402


def _run_log_tool():
    return check_entry._run_log_tool()


def _event(run_id, per_check, ts="2026-01-01T00:00:00+00:00", kind="check_run"):
    return {
        "type": kind,
        "ts": ts,
        "run_id": run_id,
        "certainty": "machine",
        "payload": {"per_check": per_check},
    }


class _Workspace:
    """临时 workspace 根：写 workspaces/<project>/runs/*.jsonl 夹具。"""

    def __init__(self, tmp):
        self.root = pathlib.Path(tmp)
        self.runs = self.root / "workspaces" / "demo" / "runs"
        self.runs.mkdir(parents=True)

    def write(self, name, lines):
        path = self.runs / name
        with path.open("w", encoding="utf-8") as handle:
            for line in lines:
                handle.write(line if isinstance(line, str) else json.dumps(line))
                handle.write("\n")
        return path


class TestAggregation(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ws = _Workspace(self._tmp.name)
        self.tool = _run_log_tool()

    def test_runs_fired_and_totals(self):
        self.ws.write("a.jsonl", [
            _event("run-1", {"alpha": {"warn": 1, "error": 0},
                             "beta": {"warn": 0, "error": 0}},
                   ts="2026-01-01T00:00:00+00:00"),
        ])
        self.ws.write("b.jsonl", [
            _event("run-2", {"alpha": {"warn": 0, "error": 2}},
                   ts="2026-01-02T00:00:00+00:00"),
        ])
        per_check, meta = self.tool.aggregate_check_runs(
            sorted(self.ws.runs.glob("*.jsonl"))
        )
        self.assertEqual(2, meta["files"])
        self.assertEqual(2, meta["events"])
        self.assertEqual(2, meta["runs"])
        self.assertEqual(0, meta["bad_lines"])
        self.assertEqual(
            {"runs_seen": 2, "fired": 2, "warnings": 1, "errors": 2,
             "last_fired_at": "2026-01-02T00:00:00+00:00"},
            per_check["alpha"],
        )
        self.assertEqual(1, per_check["beta"]["runs_seen"])
        self.assertEqual(0, per_check["beta"]["fired"])
        self.assertIsNone(per_check["beta"]["last_fired_at"])

    def test_same_run_duplicate_is_deduplicated(self):
        # 同一个 run 写了两次（重试/重放）：run 只算一次，计数取较新的一条。
        self.ws.write("a.jsonl", [
            _event("run-1", {"alpha": {"warn": 3, "error": 1}},
                   ts="2026-01-01T00:00:00+00:00"),
            _event("run-1", {"alpha": {"warn": 0, "error": 0}},
                   ts="2026-01-01T00:00:05+00:00"),
        ])
        per_check, meta = self.tool.aggregate_check_runs(
            sorted(self.ws.runs.glob("*.jsonl"))
        )
        self.assertEqual(1, meta["runs"])
        self.assertEqual(2, meta["events"])
        self.assertEqual(1, per_check["alpha"]["runs_seen"])
        self.assertEqual(0, per_check["alpha"]["fired"])
        self.assertEqual(0, per_check["alpha"]["warnings"])

    def test_older_duplicate_does_not_override(self):
        self.ws.write("a.jsonl", [
            _event("run-1", {"alpha": {"warn": 0, "error": 0}},
                   ts="2026-01-01T00:00:05+00:00"),
            _event("run-1", {"alpha": {"warn": 2, "error": 0}},
                   ts="2026-01-01T00:00:00+00:00"),
        ])
        per_check, _meta = self.tool.aggregate_check_runs(
            sorted(self.ws.runs.glob("*.jsonl"))
        )
        self.assertEqual(0, per_check["alpha"]["warnings"])

    def test_bad_lines_and_payloads_are_counted_not_fatal(self):
        self.ws.write("mixed.jsonl", [
            "{not json",
            "[]",
            json.dumps({"type": "check_run", "payload": {"per_check": {}}}),
            json.dumps({"type": "check_run", "run_id": "run-9",
                        "payload": {"per_check": "nope"}}),
            json.dumps(_event("run-1", {"alpha": {"warn": 1, "error": 0}})),
        ])
        per_check, meta = self.tool.aggregate_check_runs(
            sorted(self.ws.runs.glob("*.jsonl"))
        )
        self.assertEqual(4, meta["bad_lines"])
        self.assertEqual(1, meta["events"])
        self.assertEqual(1, per_check["alpha"]["warnings"])

    def test_other_event_types_are_ignored(self):
        self.ws.write("a.jsonl", [
            _event("run-1", {"alpha": {"warn": 9, "error": 9}},
                   kind="run_started"),
        ])
        per_check, meta = self.tool.aggregate_check_runs(
            sorted(self.ws.runs.glob("*.jsonl"))
        )
        self.assertEqual({}, per_check)
        self.assertEqual(0, meta["events"])
        self.assertEqual(0, meta["bad_lines"])

    def test_unreadable_file_counts_as_bad_line(self):
        missing = self.ws.runs / "nope.jsonl"
        per_check, meta = self.tool.aggregate_check_runs([missing])
        self.assertEqual({}, per_check)
        self.assertEqual(1, meta["files"])
        self.assertEqual(1, meta["bad_lines"])

    def test_counts_must_be_non_negative_ints(self):
        # 脏计数（字符串 / 负数 / bool）按 0 处理，不让统计崩掉。
        self.ws.write("a.jsonl", [
            _event("run-1", {"alpha": {"warn": "3", "error": -2}}),
            _event("run-2", {"alpha": {"warn": True, "error": 1}}),
        ])
        per_check, _meta = self.tool.aggregate_check_runs(
            sorted(self.ws.runs.glob("*.jsonl"))
        )
        self.assertEqual(0, per_check["alpha"]["warnings"])
        self.assertEqual(1, per_check["alpha"]["errors"])


class TestCollectStats(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ws = _Workspace(self._tmp.name)

    def _stats(self, top=5):
        return check_entry.collect_stats(workspace_root=self.ws.root, top=top)

    def test_never_fired_is_registry_minus_seen(self):
        registry = check_entry.registry_names()
        self.assertTrue(registry, "registry 不应为空")
        seen = registry[0]
        self.ws.write("a.jsonl", [_event("run-1", {seen: {"warn": 1, "error": 0}})])
        stats = self._stats()
        self.assertEqual([seen], list(stats["checks"]))
        self.assertEqual(
            sorted(n for n in registry if n != seen), stats["never_fired"]
        )
        self.assertEqual(len(registry) - 1, len(stats["never_fired"]))
        self.assertEqual([], stats["unknown"])

    def test_unknown_names_are_reported(self):
        self.ws.write("a.jsonl", [_event("run-1", {"gone_check": {"warn": 1, "error": 0}})])
        stats = self._stats()
        self.assertEqual(["gone_check"], stats["unknown"])
        self.assertNotIn("gone_check", stats["never_fired"])

    def test_empty_history_is_empty_and_explicit(self):
        empty_root = self.ws.root / "empty"
        empty_root.mkdir()
        stats = check_entry.collect_stats(workspace_root=empty_root)
        self.assertTrue(stats["empty"])
        self.assertEqual(0, stats["files"])
        self.assertEqual(0, stats["events"])
        self.assertEqual(len(check_entry.registry_names()), len(stats["never_fired"]))
        text = check_entry.render_human(stats)
        self.assertIn("尚无历史", text)
        self.assertIn("AIC_RUN_JSONL", text)

    def test_noisiest_ordering_filter_and_top(self):
        self.ws.write("a.jsonl", [
            _event("run-1", {"loud": {"warn": 5, "error": 0},
                             "louder": {"warn": 0, "error": 9},
                             "quiet": {"warn": 0, "error": 0}}),
        ])
        stats = self._stats(top=1)
        self.assertEqual(["louder"], stats["noisiest"])
        stats = self._stats(top=5)
        self.assertEqual(["louder", "loud"], stats["noisiest"])

    def test_json_render_is_parseable_and_sorted(self):
        self.ws.write("a.jsonl", [_event("run-1", {"b_check": {"warn": 1, "error": 0},
                                                  "a_check": {"warn": 0, "error": 1}})])
        payload = json.loads(check_entry.render_json(self._stats()))
        self.assertEqual(1, payload["version"])
        self.assertEqual(["a_check", "b_check"], sorted(payload["checks"]))
        self.assertEqual(1, payload["runs"])

    def test_human_table_has_expected_columns(self):
        self.ws.write("a.jsonl", [_event("run-1", {"alpha": {"warn": 2, "error": 1}},
                                         ts="2026-02-03T04:05:06+00:00")])
        text = check_entry.render_human(self._stats())
        for column in ("check", "runs", "fired", "warn", "error", "last_fired_at"):
            self.assertIn(column, text)
        self.assertIn("alpha", text)
        self.assertIn("2026-02-03T04:05:06+00:00", text)


class TestAppendCheckRun(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name)
        self.tool = _run_log_tool()

    def test_appends_one_single_line_event(self):
        path = self.root / "run.jsonl"
        path.write_text('{"type":"run_started"}\n', encoding="utf-8")
        event = self.tool.append_check_run(
            path, "run-1", {"per_check": {"alpha": {"warn": 1, "error": 0}}}
        )
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(2, len(lines), "只能追加 1 行，且不改写既有内容")
        self.assertEqual('{"type":"run_started"}', lines[0])
        parsed = json.loads(lines[1])
        self.assertEqual(
            {"type", "ts", "run_id", "certainty", "payload"}, set(parsed)
        )
        self.assertEqual("check_run", parsed["type"])
        self.assertEqual("machine", parsed["certainty"])
        self.assertEqual("run-1", parsed["run_id"])
        self.assertEqual(event, parsed)
        self.assertEqual("alpha", list(parsed["payload"]["per_check"])[0])

    def test_append_rejects_bad_input(self):
        path = self.root / "run.jsonl"
        with self.assertRaises(TypeError):
            self.tool.append_check_run(path, "run-1", ["not", "a", "dict"])
        with self.assertRaises(ValueError):
            self.tool.append_check_run(path, "", {"per_check": {}})
        with self.assertRaises(ValueError):
            self.tool.append_check_run(path, "  ", {"per_check": {}})

    def test_append_to_missing_directory_raises_oserror(self):
        with self.assertRaises(OSError):
            self.tool.append_check_run(
                self.root / "nope" / "run.jsonl", "run-1", {"per_check": {}}
            )

    def test_aggregation_reads_back_what_append_wrote(self):
        path = self.root / "run.jsonl"
        self.tool.append_check_run(path, "run-1", {"per_check": {"alpha": {"warn": 1, "error": 2}}})
        per_check, meta = self.tool.aggregate_check_runs([path])
        self.assertEqual(1, meta["runs"])
        self.assertEqual(2, per_check["alpha"]["errors"])


class _EnvGuard:
    """临时设置/清除埋点环境变量。"""

    def __init__(self, **values):
        self.values = values
        self._patch = None

    def __enter__(self):
        for key in ("AIC_RUN_JSONL", "AIC_RUN_ID", "AIC_CHECK_INSTRUMENTED"):
            os.environ.pop(key, None)
        if self.values:
            self._patch = mock.patch.dict(os.environ, self.values)
            self._patch.__enter__()
        return self

    def __exit__(self, *exc):
        if self._patch is not None:
            self._patch.__exit__(*exc)
        for key in ("AIC_RUN_JSONL", "AIC_RUN_ID", "AIC_CHECK_INSTRUMENTED"):
            os.environ.pop(key, None)
        return False


def _fake_run_all(findings=(), code=0):
    """构造会把 findings 送进 make_finding 的 run_all 替身。"""

    def run_all(**kwargs):  # noqa: ARG001 - 签名需与真 run_all 兼容
        for rule, level in findings:
            checks_module.make_finding(rule, level, "boom")
        return code

    return run_all


class TestInstrumentation(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name)
        self.jsonl = self.root / "run.jsonl"
        self.tool = _run_log_tool()

    def _main(self, argv=None):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = check_entry.main(argv or ["--profile=change"])
        return code, buf.getvalue()

    def test_env_gated_appends_exactly_one_event(self):
        fake = _fake_run_all([("fake_check", "warning"), ("fake_check", "error")])
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "run_all", fake):
                code, _out = self._main()
        self.assertEqual(0, code)
        lines = self.jsonl.read_text(encoding="utf-8").splitlines()
        self.assertEqual(1, len(lines), "一次 check 恰好 1 条 check_run")
        payload = json.loads(lines[0])["payload"]
        self.assertEqual("change", payload["profile"])
        self.assertEqual("repo", payload["scope"])
        self.assertEqual({"fake_check": {"warn": 1, "error": 1}}, payload["per_check"])
        self.assertEqual(1, payload["errors"])
        self.assertEqual(1, payload["warnings"])
        self.assertEqual(1, payload["fired"])
        self.assertGreaterEqual(payload["duration_ms"], 0)
        self.assertEqual(
            check_entry.scheduled_items("change", "repo"), payload["items"]
        )

    def test_no_env_means_no_write_and_unchanged_output(self):
        fake = _fake_run_all([("fake_check", "warning")])
        with _EnvGuard():
            with mock.patch.object(check_entry, "run_all", fake):
                first, out_first = self._main()
                second, out_second = self._main()
        self.assertEqual((0, 0), (first, second))
        self.assertFalse(self.jsonl.exists(), "无 env 必须零写入")
        self.assertEqual(out_first, out_second, "输出必须逐字节一致")
        self.assertNotIn("check_run", out_first)

    def test_env_without_run_id_is_not_instrumented(self):
        fake = _fake_run_all([("fake_check", "warning")])
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl)):
            with mock.patch.object(check_entry, "run_all", fake):
                code, _out = self._main()
        self.assertEqual(0, code)
        self.assertFalse(self.jsonl.exists(), "只有 jsonl 路径时不应写入")

    def test_append_failure_keeps_exit_code(self):
        fake = _fake_run_all([("fake_check", "error")], code=1)
        err = io.StringIO()
        with _EnvGuard(AIC_RUN_JSONL=str(self.root / "missing" / "run.jsonl"),
                       AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "run_all", fake):
                with contextlib.redirect_stderr(err):
                    code, _out = self._main()
        self.assertEqual(1, code, "埋点失败不得改变退出码")
        self.assertIn("check_run 未记录", err.getvalue())

    def test_run_all_call_signature_is_unchanged(self):
        with _EnvGuard():
            with mock.patch.object(check_entry, "run_all", return_value=0) as run:
                self.assertEqual(0, check_entry.main([]))
        run.assert_called_once_with(scope="all", profile="full")

    def test_ratchet_call_signature_is_unchanged(self):
        with _EnvGuard():
            with mock.patch.object(check_entry, "run_all", return_value=0) as run:
                with mock.patch.object(
                    check_entry, "load_baseline", return_value={"fingerprints": []}
                ):
                    check_entry.main(["--baseline", "config/check-baseline.yaml"])
        run.assert_called_once_with(
            scope="all", profile="full",
            baseline=[], baseline_path="config/check-baseline.yaml",
            ratchet_files=None, git_ref=None,
        )

    def test_make_finding_is_restored_after_run(self):
        original = checks_module.make_finding
        fake = _fake_run_all([("fake_check", "warning")])
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "run_all", fake):
                self._main()
        self.assertIs(original, checks_module.make_finding)

    def test_make_finding_is_restored_when_run_all_raises(self):
        original = checks_module.make_finding

        def boom(**_kwargs):
            raise RuntimeError("boom")

        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "run_all", boom):
                with self.assertRaises(RuntimeError):
                    self._main()
        self.assertIs(original, checks_module.make_finding)
        self.assertFalse(self.jsonl.exists(), "异常路径不应留下事件")


class TestNoPhantomEvents(unittest.TestCase):
    """T11：命中率只统计真实运行——基线运行与嵌套运行不得追加 check_run。

    幻影事件来源：`check_cli_tests` 在 env 里 `AIC_RUN_JSONL` 存在时会拉起
    `cli/tests` 子进程，其中的 `check_entry.main()` 调用若继承 env，就会被
    外层埋点当成"又一次真实 check"追加空事件（per_check={}、duration≈0）。
    三重防护：子进程剥离 env（misc._nested_test_env）+ 嵌套标记
    （AIC_CHECK_INSTRUMENTED）+ 直接调用 main 的兼容测试清 env。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name)
        self.jsonl = self.root / "run.jsonl"
        self.tool = _run_log_tool()

    def _main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = check_entry.main(argv)
        return code, buf.getvalue()

    def test_full_profile_with_env_appends_exactly_one_event(self):
        fake = _fake_run_all([("fake_check", "warning")])
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "run_all", fake):
                code, _out = self._main(["--profile=full"])
        self.assertEqual(0, code)
        lines = self.jsonl.read_text(encoding="utf-8").splitlines()
        self.assertEqual(1, len(lines), "full 档一次 check 恰好 1 条")
        payload = json.loads(lines[0])["payload"]
        self.assertEqual(("full", "all"), (payload["profile"], payload["scope"]))
        self.assertEqual(
            check_entry.scheduled_items("full", "all"), payload["items"]
        )

    def test_write_baseline_appends_nothing_for_both_profiles(self):
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "collect_findings", return_value=[]):
                with mock.patch.object(check_entry, "save_baseline", return_value=0):
                    for argv in (
                        ["--write-baseline", str(self.root / "b.yaml")],
                        ["--write-baseline", str(self.root / "b.yaml"),
                         "--profile=change"],
                    ):
                        code, _out = self._main(argv)
                        self.assertEqual(0, code)
        self.assertFalse(self.jsonl.exists(), "基线运行不进入命中率统计（两档均 0 条）")

    def test_nested_run_with_marker_writes_nothing(self):
        fake = _fake_run_all([("fake_check", "error")])
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1",
                       AIC_CHECK_INSTRUMENTED="1"):
            with mock.patch.object(check_entry, "run_all", fake):
                code, _out = self._main(["--profile=change"])
        self.assertEqual(0, code)
        self.assertFalse(self.jsonl.exists(), "嵌套运行不得重复埋点")

    def test_outer_run_exposes_marker_to_children_then_restores(self):
        seen = []

        def fake(**_kwargs):
            seen.append(os.environ.get(check_entry.INSTRUMENTED_ENV))
            return 0

        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            with mock.patch.object(check_entry, "run_all", side_effect=fake):
                self._main(["--profile=change"])
        self.assertEqual(["1"], seen, "外层运行期间标记对子进程可见")
        self.assertNotIn(check_entry.INSTRUMENTED_ENV, os.environ)

    def test_cli_tests_child_env_drops_instrumentation(self):
        from checks import misc

        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            env = misc._nested_test_env()
            self.assertEqual("run-1", os.environ["AIC_RUN_ID"])
        self.assertNotIn("AIC_RUN_JSONL", env)
        self.assertNotIn("AIC_RUN_ID", env)
        self.assertNotIn(check_entry.INSTRUMENTED_ENV, env)

    def test_nested_unittest_run_writes_no_events(self):
        # verifier 的最小复现：直接以埋点 env 跑 test_check_scopes，不得追加事件。
        with _EnvGuard(AIC_RUN_JSONL=str(self.jsonl), AIC_RUN_ID="run-1"):
            out = subprocess.run(
                [sys.executable, "-m", "unittest", "cli.tests.test_check_scopes"],
                cwd=str(REPO), capture_output=True, text=True, timeout=300,
            )
        self.assertEqual(0, out.returncode, out.stderr[-800:])
        self.assertFalse(self.jsonl.exists(), "嵌套测试不得追加幻影 check_run")


class TestStatsCli(unittest.TestCase):

    def test_stats_mode_never_runs_checks(self):
        with mock.patch.object(
            check_entry, "run_all", side_effect=AssertionError("must not run")
        ):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, check_entry.main(["--stats"]))

    def test_stats_wins_over_profile_validation(self):
        # --stats 是独立只读模式：不因无关的 profile/scope 组合而报参数错误。
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(
                0, check_entry.main(["--stats", "--profile=change",
                                     "--scope=environment"])
            )

    def test_stats_json_subprocess_is_read_only(self):
        out = subprocess.run(
            [sys.executable, str(REPO / "tools" / "check.py"), "--stats", "--json"],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(0, out.returncode, out.stderr[-400:])
        payload = json.loads(out.stdout)
        self.assertEqual(1, payload["version"])
        self.assertIsInstance(payload["never_fired"], list)
        self.assertIsInstance(payload["unknown"], list)
        self.assertIsInstance(payload["empty"], bool)

    def test_stats_documented_in_help(self):
        out = subprocess.run(
            [sys.executable, str(REPO / "tools" / "check.py"), "--help"],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(0, out.returncode)
        self.assertIn("--stats", out.stdout)
        self.assertIn("--json", out.stdout)


if __name__ == "__main__":
    unittest.main()