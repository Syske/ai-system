#!/usr/bin/env python3
"""第 48 项 review_independence 契约测试（自审/伪独立 review 机检）。

覆盖：
- 独立 review（reviewer 是 verifier 的独立 run、pass、有 task）→ 0 WARN 0 error；
- 三类伪独立各恰 1 条 WARN 且含 `run 文件:行`：缺 reviewer_run_id、reviewer 就是
  实现者（executor）的 run、verdict=pass 但没有被审 task_id；
- 状态门禁：最新 needs_revision/rejected + 卡 done/completed → ERROR（点名任务/卡/最后一条
  review 位置）；最新 passed → 0；卡不存在 → 不误报；
- 去重：同一 (task, reviewer, round) 多处只报 1 条；
- 判定字段不得兜底转正（P102 P2 / G1）：review_state 缺失/非法判「不可判定」，
  不得按 verdict 映射；已归属 scope 最新不可判定 → ERROR 阻断（不自动回退旧合法状态）；
  无归属（unbound）历史记录仅 WARN，门禁水位保持 PASS；
- 无 review 事件但存在 run 文件 → 1 条 WARN（adoption），`AIC_REVIEW_INDEPENDENCE_GATE=1`
  升级为 ERROR；无 runs/ → SKIP；
- 坏行/坏 JSON/非对象 payload 不崩；事件 schema 与 `tools/run-log.py` 对齐（不建第二套）。

所有夹具都在 tmp 目录里造，不写真实 `workspaces/`。
"""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.review_independence import (  # noqa: E402
    ADOPTION_GATE_ENV,
    check_review_independence,
)
from checks.workflow import discover  # noqa: E402

TS = "2026-12-12T09:00:00+08:00"


def _started(run_id, task=None, role="verifier", *, change="chg", project=None):
    payload = {
        "kind": "workflow",
        "name": "review",
        "provenance": {"actor": "cli", "role": role, "parent_run_id": None},
    }
    if task:
        payload["task_id"] = task
    if change is not _DROP:
        payload["change_id"] = change
    if project is not None:
        payload["project_id"] = project
    return {
        "type": "run_started",
        "ts": TS,
        "run_id": run_id,
        "certainty": "machine",
        "payload": payload,
    }


def _review(*, event_run_id="rev-1", ts=TS, **overrides):
    payload = {
        "reviewer_run_id": "rev-1",
        "reviewed_task_id": "T-001",
        "verdict": "pass",
        "review_state": "passed",
        "round": 0,
        "independence": True,
        "reviewed_paths": ["tools/x.py"],
    }
    for key, value in overrides.items():
        if value is _DROP:
            payload.pop(key, None)
        else:
            payload[key] = value
    return {
        "type": "review_completed",
        "ts": ts,
        "run_id": event_run_id,
        "certainty": "machine",
        "payload": payload,
    }


_DROP = object()


class Fixture:
    """tmp 工作区：workspace = root.parent，runs 与卡都按真实布局摆。"""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self._tmp.name)
        self.root = self.dir / "ai-system"
        self.root.mkdir()
        self.workspace = self.dir

    def runs(self, filename, *events, project="demo"):
        path = self.workspace / "workspaces" / project / "runs" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(event, ensure_ascii=False) for event in events]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def raw_runs(self, filename, text, project="demo"):
        path = self.workspace / "workspaces" / project / "runs" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def card(self, card_id, status="ready", project="demo", change="chg"):
        path = (
            self.workspace / "workspaces" / project / "openspec" / "changes"
            / change / "tasks" / "cards" / f"{card_id}.md"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"# Task Card: {card_id} — 夹具\n\n- **Status**: {status}\n",
            encoding="utf-8",
        )
        return path

    def check(self):
        checker = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_review_independence(checker, root=self.root)
        return checker, buf.getvalue()

    def close(self):
        self._tmp.cleanup()


class ReviewIndependenceCase(unittest.TestCase):

    def setUp(self):
        self.fx = Fixture()
        self.addCleanup(self.fx.close)

    # ---- 正例 -------------------------------------------------------------

    def test_independent_review_is_clean(self):
        self.fx.runs("impl-1.jsonl", _started("impl-1", "T-001", role="executor"))
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001", role="verifier"),
            _review(),
        )
        self.fx.card("T-001", status="ready")
        checker, out = self.fx.check()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn("review_events=1", out)
        self.assertIn("flagged=0", out)

    def test_gate_passed_is_clean(self):
        self.fx.runs(
            "rev-1.jsonl", _started("rev-1", "T-001"), _review(review_state="passed")
        )
        self.fx.card("T-001", status="done")
        checker, _out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)

    # ---- 三类伪独立 -------------------------------------------------------

    def test_missing_reviewer_run_id_warns(self):
        self.fx.runs("rev-1.jsonl", _review(reviewer_run_id=_DROP))
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warning = checker.warnings[0]
        self.assertIn("workspaces/demo/runs/rev-1.jsonl:1", warning)
        self.assertIn("reviewer_run_id", warning)

    def test_self_review_same_executor_run_warns(self):
        # 实现者自己的 run（executor）写 review_completed，reviewer 就是它自己
        self.fx.runs(
            "impl-1.jsonl",
            _started("impl-1", "T-001", role="executor"),
            _review(reviewer_run_id="impl-1", event_run_id="impl-1"),
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("自审冒充独立 review", checker.warnings[0])
        self.assertIn("impl-1", checker.warnings[0])

    def test_false_independence_with_passed_warns(self):
        self.fx.runs("rev-1.jsonl", _review(independence=False))
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("independence=false", checker.warnings[0])

    def test_pass_without_reviewed_task_id_warns(self):
        self.fx.runs("rev-1.jsonl", _review(reviewed_task_id=_DROP))
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("没有 reviewed_task_id", checker.warnings[0])

    def test_payload_not_object_warns(self):
        self.fx.raw_runs(
            "rev-1.jsonl",
            json.dumps({"type": "review_completed", "run_id": "rev-1", "payload": "x"})
            + "\n",
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("payload 不是对象", checker.warnings[0])

    # ---- 去重 / 映射 ------------------------------------------------------

    def test_duplicate_same_key_reported_once(self):
        # 同一 (reviewed_task_id, reviewer_run_id, round) 出现在两个 run 文件 → 只报 1 条。
        event = _review(reviewer_run_id=_DROP)
        self.fx.runs("rev-1.jsonl", _started("rev-1", "T-001"), event)
        self.fx.runs("rev-2.jsonl", _started("rev-1", "T-001"), event)
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("共 2 处", checker.warnings[0])
        self.assertIn("rev-1.jsonl:2", checker.warnings[0])

    def test_missing_review_state_is_indeterminate_not_mapped(self):
        self.fx.runs("rev-1.jsonl", _review(review_state=_DROP))
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("缺 review_state", checker.warnings[0])
        self.assertIn("不可判定/阻断", checker.warnings[0])
        self.assertNotIn("映射为", checker.warnings[0])
        self.assertEqual([], checker.errors, checker.errors)

    def test_missing_review_state_does_not_map_non_pass_to_needs_revision(self):
        self.fx.runs(
            "rev-1.jsonl", _review(review_state=_DROP, verdict="changes_required")
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("缺 review_state", checker.warnings[0])
        self.assertIn("不可判定/阻断", checker.warnings[0])
        self.assertNotIn("映射为", checker.warnings[0])

    def test_invalid_review_state_value_is_named_as_invalid(self):
        self.fx.runs(
            "rev-1.jsonl", _review(review_state="changes_required")
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("非法值", checker.warnings[0])
        self.assertIn("changes_required", checker.warnings[0])
        self.assertIn("不可判定/阻断", checker.warnings[0])
        self.assertIn("不得按 verdict 兜底", checker.warnings[0])
        self.assertNotIn("缺 review_state", checker.warnings[0])

    # ---- G1 判定字段不得兜底转正（P102 P2）--------------------------------

    def test_bound_invalid_review_state_blocks_scope(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="pass", verdict="pass"),
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        error = checker.errors[0]
        self.assertIn("不可判定", error)
        self.assertIn("t-001", error)
        self.assertIn("rev-1.jsonl:2", error)
        self.assertNotIn("passed", error)
        self.assertEqual(1, len(checker.warnings), checker.warnings)

    def test_bound_missing_review_state_blocks_scope(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state=_DROP),
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("不可判定", checker.errors[0])

    def test_latest_indeterminate_does_not_fall_back_to_earlier_passed(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="passed", verdict="pass", round=0,
                    ts="2026-12-12T09:00:00+08:00"),
            _review(review_state="approved", verdict="pass", round=1,
                    ts="2026-12-12T10:00:00+08:00"),
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("不可判定", checker.errors[0])
        self.assertIn("阻断", checker.errors[0])
        self.assertNotIn("passed", checker.errors[0])

    def test_state_wins_over_verdict_when_gating(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="needs_revision", verdict="pass"),
        )
        self.fx.card("T-001", status="done")
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("needs_revision", checker.errors[0])
        self.assertNotIn("不可判定", checker.errors[0])

    def test_pending_review_state_is_not_treated_as_passed(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="pending", verdict="pass"),
        )
        self.fx.card("T-001", status="done")
        checker, _out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)
        self.assertEqual([], checker.warnings, checker.warnings)

    def test_real_tree_historical_invalid_states_are_warn_only(self):
        checker = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_review_independence(checker)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertTrue(
            any("不可判定" in warning for warning in checker.warnings),
            checker.warnings,
        )
        self.assertFalse(
            any("映射为" in warning for warning in checker.warnings),
            checker.warnings,
        )

    # ---- 状态门禁 ---------------------------------------------------------

    def test_gate_needs_revision_on_done_card_errors(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="needs_revision", verdict="changes_required"),
        )
        self.fx.card("T-001", status="done")
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertEqual([], checker.warnings, checker.warnings)
        error = checker.errors[0]
        self.assertIn("T-001", error)
        self.assertIn("tasks/cards/T-001.md", error)
        self.assertIn("rev-1.jsonl:2", error)
        self.assertIn("needs_revision", error)

    def test_gate_rejected_on_completed_card_errors(self):
        self.fx.runs("rev-1.jsonl", _started("rev-1", "T-001"),
                     _review(review_state="rejected", verdict="reject"))
        self.fx.card("T-001", status="completed")
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("rejected", checker.errors[0])

    def test_gate_latest_passed_wins_over_earlier_needs_revision(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="needs_revision", verdict="changes_required", round=0,
                    ts="2026-12-12T09:00:00+08:00"),
            _review(review_state="passed", verdict="pass", round=1,
                    ts="2026-12-12T10:00:00+08:00"),
        )
        self.fx.card("T-001", status="done")
        checker, _out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)

    def test_other_project_rejection_does_not_block_done_card(self):
        self.fx.card("T-001", status="done")
        self.fx.card("T-001", project="other")
        self.fx.runs("rev-1.jsonl", _started("rev-1", "T-001", project="other"),
                     _review(review_state="needs_revision"), project="other")
        checker, out = self.fx.check()
        self.assertEqual([], checker.errors)
        self.assertIn("unbound=0", out)

    def test_other_change_rejection_does_not_block_done_card(self):
        self.fx.card("T-001", status="done")
        self.fx.card("T-001", change="other-change")
        self.fx.runs("rev-1.jsonl", _started("rev-1", "T-001", change="other-change"),
                     _review(review_state="needs_revision"))
        checker, out = self.fx.check()
        self.assertEqual([], checker.errors)
        self.assertIn("unbound=0", out)

    def test_later_pass_in_another_scope_does_not_mask_own_rejection(self):
        self.fx.card("T-001", status="done")
        self.fx.runs("rev-1.jsonl", _started("rev-1", "T-001"),
                     _review(review_state="rejected"))
        for index, project, change in [(2, "other", "chg"), (3, "demo", "other-change")]:
            run_id = f"rev-{index}"
            self.fx.runs(f"{run_id}.jsonl", _started(run_id, "T-001", change=change, project=project),
                         _review(event_run_id=run_id, round=1, ts="2026-12-13T09:00:00+08:00"),
                         project=project)
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors))
        self.assertIn("rev-1.jsonl:2", checker.errors[0])
        self.assertIn("changes/chg/tasks/cards/T-001.md", checker.errors[0])

    def test_review_diagnostics_do_not_deduplicate_across_scopes(self):
        for index, project, change in [(1, "demo", "chg"), (2, "other", "chg"),
                                       (3, "demo", "other-change")]:
            self.fx.runs(f"copy-{index}.jsonl", _started("rev-1", "T-001", change=change),
                         _review(review_state=_DROP), project=project)
        checker, _out = self.fx.check()
        self.assertEqual(3, len(checker.warnings), checker.warnings)

    def test_implementer_in_another_scope_is_not_the_tasks_implementer(self):
        self.fx.runs("impl.jsonl", _started("impl-1", "T-001", role="executor"))
        self.fx.runs("rev-1.jsonl", _started("rev-1", "T-001"),
                     _review(reviewer_run_id="impl-1"), project="other")
        self.fx.runs("rev-2.jsonl", _started("rev-2", "T-001", change="other-change"),
                     _review(event_run_id="rev-2", reviewer_run_id="impl-1"))
        checker, _out = self.fx.check()
        self.assertEqual([], checker.warnings)

    def test_missing_or_conflicting_scope_never_drives_card_state(self):
        self.fx.card("T-001", status="done")
        event = _review(review_state="rejected")
        self.fx.runs("historical.jsonl", _started("rev-1", "T-001", change=_DROP), event)
        self.fx.runs("directory-conflict.jsonl", _started("rev-1", "T-001", project="other"), event)
        self.fx.runs("event-conflict.jsonl", _started("rev-1", "T-001"),
                     _review(review_state="rejected", reviewed_change_id="other-change"))
        self.fx.runs("envelope-conflict.jsonl", _started("other-run", "T-001"), event)
        checker, out = self.fx.check()
        self.assertEqual([], checker.errors)
        self.assertIn("unbound=4", out)

    def test_gate_without_matching_card_does_not_error(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="needs_revision", verdict="changes_required"),
        )
        checker, _out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)

    def test_gate_ignores_in_progress_card(self):
        self.fx.runs(
            "rev-1.jsonl",
            _started("rev-1", "T-001"),
            _review(review_state="needs_revision", verdict="changes_required"),
        )
        self.fx.card("T-001", status="in_progress")
        checker, _out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)

    # ---- adoption / SKIP / 坏数据 -----------------------------------------

    def test_runs_without_review_events_warns_adoption(self):
        self.fx.runs("impl-1.jsonl", _started("impl-1", "T-001", role="executor"))
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("没有任何 review_completed 事件", checker.warnings[0])

    def test_runs_without_task_ids_only_info(self):
        # 任务都不挂的 run 历史没有 review 可核对 → 只 INFO，不凭空告警。
        self.fx.runs("impl-1.jsonl", _started("impl-1", role="executor"))
        checker, out = self.fx.check()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn("都未声明 task_id", out)

    def test_adoption_gate_env_escalates_to_error(self):
        self.fx.runs("impl-1.jsonl", _started("impl-1", "T-001", role="executor"))
        with mock.patch.dict(os.environ, {ADOPTION_GATE_ENV: "1"}):
            checker, _out = self.fx.check()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn(ADOPTION_GATE_ENV, checker.errors[0])

    def test_no_runs_skips(self):
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.skips), checker.skips)
        self.assertIn("review_independence", checker.skips[0][0])
        self.assertEqual([], checker.warnings)
        self.assertEqual([], checker.errors)

    def test_bad_lines_do_not_crash(self):
        self.fx.raw_runs(
            "rev-1.jsonl",
            "not json\n"
            + json.dumps(["not", "a", "dict"]) + "\n"
            + "\n"
            + json.dumps(_review(reviewer_run_id=_DROP)) + "\n",
        )
        checker, out = self.fx.check()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("rev-1.jsonl:", checker.warnings[0])
        self.assertIn("bad_lines=2", out)

    # ---- 注册 -------------------------------------------------------------

    def test_registered_as_change_profile_repo_leg(self):
        workflows, commands = discover()
        entries = dict(_entries(workflows, commands))
        self.assertIn("review_independence", entries)
        self.assertEqual({"repo"}, set(entries["review_independence"]))
        self.assertIn("review_independence", CHANGE_CHECK_NAMES)

    def test_real_tree_has_no_errors(self):
        checker = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_review_independence(checker)
        self.assertEqual([], checker.errors, checker.errors)


if __name__ == "__main__":
    unittest.main()
