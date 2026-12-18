#!/usr/bin/env python3
"""review_completed 快照绑定 + 机器裁决（§3.1/3.3/3.4）的契约测试。

覆盖：
- 绑定字段写入：reviewed_commit / card_sha256 / spec_sha256 / evidence_refs /
  parent_run_id / provenance（含 actor/role/parent_run_id）可随 review_completed
  事件落盘，坏值（sha 格式/类型）抛错；
- 唯一性键 (task_id, reviewed_commit, round)：同键不同 reviewer 的第二次写入
  返回 None（不重复写）；不同 commit 或不同 round 各自可写；
- adjudicate_review_verdict：七条规则逐条——有效/缺字段 invalid/commit 或 round
  过期 stale/card、spec sha 不一致 invalid/evidence 路径不在 review/<task>/<round>/
  下 invalid/blocker 未关闭 invalid；
- CLI：--reviewed-commit / --card-sha256 / --spec-sha256 / --evidence-ref /
  --parent-run-id 进入 payload（含 provenance）。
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
RUN_LOG_TOOL = TOOLS / "run-log.py"

SHA_A = "a" * 64
SHA_B = "b" * 64


def _tool():
    spec = importlib.util.spec_from_file_location("aic_run_log_review_binding", RUN_LOG_TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _payload(**overrides):
    payload = {
        "reviewer_run_id": "run-reviewer",
        "reviewed_task_id": "T-1",
        "verdict": "pass",
        "review_state": "passed",
        "round": 0,
        "independence": True,
        "reviewed_paths": ["a.py"],
        "reviewed_commit": "abc1234",
        "card_sha256": SHA_A,
        "spec_sha256": SHA_B,
        "evidence_refs": ["review/T-1/0/code-review.md"],
        "parent_run_id": "workflow-review-1",
        "provenance": {
            "actor": "reviewer-a",
            "role": "reviewer",
            "parent_run_id": "workflow-review-1",
        },
    }
    payload.update(overrides)
    return payload


class TestBindingFields(unittest.TestCase):
    def setUp(self):
        self.tool = _tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = pathlib.Path(self._tmp.name) / "run.jsonl"
        self.path.write_text("", encoding="utf-8")

    def _append(self, payload, run_id="run-reviewer"):
        return self.tool.append_review_completed(self.path, run_id, payload)

    def test_binding_fields_are_stored(self):
        event = self._append(_payload())
        self.assertIsNotNone(event)
        stored = event["payload"]
        self.assertEqual(stored["reviewed_commit"], "abc1234")
        self.assertEqual(stored["card_sha256"], SHA_A)
        self.assertEqual(stored["spec_sha256"], SHA_B)
        self.assertEqual(stored["evidence_refs"], ["review/T-1/0/code-review.md"])
        self.assertEqual(stored["parent_run_id"], "workflow-review-1")
        self.assertEqual(stored["provenance"]["role"], "reviewer")

    def test_bad_sha_rejected(self):
        for key in ("card_sha256", "spec_sha256"):
            with self.assertRaises(ValueError, msg=key):
                self._append(_payload(**{key: "not-a-sha"}))

    def test_bad_evidence_refs_rejected(self):
        with self.assertRaises(ValueError):
            self._append(_payload(evidence_refs=[""]))

    def test_bad_provenance_rejected(self):
        with self.assertRaises(ValueError):
            self._append(_payload(provenance={"actor": "x"}))

    def test_uniqueness_key_is_task_commit_round(self):
        self.assertIsNotNone(self._append(_payload()))
        # 同 (task, commit, round) 换一个 reviewer run 也不能再写（§3.1 唯一性键）。
        dup = self._append(_payload(reviewer_run_id="run-reviewer-2"), run_id="run-reviewer-2")
        self.assertIsNone(dup)
        # 不同 commit / 不同 round 可以各自记录。
        other_commit = self._append(_payload(reviewed_commit="def5678"))
        self.assertIsNotNone(other_commit)
        other_round = self._append(_payload(round=1, reviewer_run_id="run-reviewer-3"), run_id="run-reviewer-3")
        self.assertIsNotNone(other_round)


class TestAdjudicate(unittest.TestCase):
    def setUp(self):
        self.tool = _tool()

    def test_valid_verdict(self):
        status, reasons = self.tool.adjudicate_review_verdict(
            _payload(reviewed_project_id="demo", reviewed_change_id="chg"),
            expected_reviewer="run-reviewer",
            expected_task_key=("demo", "chg", "t-1"),
            parent_run_id="workflow-review-1",
            current_commit="abc1234",
            card_sha256=SHA_A,
            spec_sha256=SHA_B,
            latest_round=0,
            blockers_closed=True,
        )
        self.assertEqual(status, "valid", reasons)
        self.assertEqual(reasons, [])

    def test_scope_must_be_known_on_both_sides_and_match(self):
        status, reasons = self.tool.adjudicate_review_verdict(_payload())
        self.assertEqual("invalid", status)
        self.assertTrue(any("任务范围" in reason for reason in reasons))
        for expected in (None, ("other", "chg", "t-1"), ("demo", "other", "t-1")):
            with self.subTest(expected=expected):
                status, reasons = self.tool.adjudicate_review_verdict(
                    _payload(reviewed_project_id="demo", reviewed_change_id="chg"),
                    expected_task_key=expected,
                )
                self.assertEqual("invalid", status)
                self.assertTrue(any("待验收任务" in reason for reason in reasons))

    def test_missing_binding_is_invalid(self):
        broken = _payload()
        broken.pop("reviewed_commit")
        status, reasons = self.tool.adjudicate_review_verdict(broken)
        self.assertEqual(status, "invalid")
        self.assertTrue(any("reviewed_commit" in r for r in reasons))

    def test_wrong_commit_is_stale(self):
        status, _ = self.tool.adjudicate_review_verdict(
            _payload(), current_commit="different"
        )
        self.assertEqual(status, "stale")

    def test_old_round_is_stale(self):
        status, _ = self.tool.adjudicate_review_verdict(_payload(), latest_round=2)
        self.assertEqual(status, "stale")

    def test_hash_mismatch_is_invalid(self):
        status, reasons = self.tool.adjudicate_review_verdict(
            _payload(), card_sha256="c" * 64
        )
        self.assertEqual(status, "invalid")
        self.assertTrue(any("card_sha256" in r for r in reasons))

    def test_evidence_outside_review_dir_is_invalid(self):
        status, reasons = self.tool.adjudicate_review_verdict(
            _payload(evidence_refs=["tmp/report.md"])
        )
        self.assertEqual(status, "invalid")
        self.assertTrue(any("review/T-1/0/" in r for r in reasons))

    def test_blocker_not_closed_is_invalid(self):
        status, _ = self.tool.adjudicate_review_verdict(
            _payload(), blockers_closed=False
        )
        self.assertEqual(status, "invalid")

    def test_non_passed_is_not_accepted(self):
        status, _ = self.tool.adjudicate_review_verdict(
            _payload(verdict="changes_required", review_state="needs_revision")
        )
        self.assertNotEqual(status, "valid")


class TestCliBindingFlags(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = pathlib.Path(self._tmp.name) / "run.jsonl"
        self.path.write_text(
            json.dumps({"type": "run_started", "run_id": "run-abc", "payload": {}}) + "\n",
            encoding="utf-8",
        )

    def test_cli_records_binding_fields(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIC_")}
        env["AIC_RUN_JSONL"] = str(self.path)
        env["AIC_RUN_ID"] = "run-abc"
        proc = subprocess.run(
            [
                sys.executable, str(RUN_LOG_TOOL), "review-completed",
                "--reviewed-task-id", "T-1", "--verdict", "pass",
                "--review-state", "passed", "--round", "0", "--independence",
                "--reviewed-path", "a.py",
                "--reviewed-commit", "abc1234",
                "--card-sha256", SHA_A,
                "--spec-sha256", SHA_B,
                "--evidence-ref", "review/T-1/0/code-review.md",
                "--parent-run-id", "workflow-review-1",
                "--provenance-actor", "reviewer-a",
            ],
            cwd=str(REPO), env=env, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        events = [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]
        review = [e for e in events if e.get("type") == "review_completed"][-1]
        payload = review["payload"]
        self.assertEqual(payload["reviewed_commit"], "abc1234")
        self.assertEqual(payload["card_sha256"], SHA_A)
        self.assertEqual(payload["evidence_refs"], ["review/T-1/0/code-review.md"])
        self.assertEqual(payload["provenance"]["parent_run_id"], "workflow-review-1")


if __name__ == "__main__":
    unittest.main()
