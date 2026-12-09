#!/usr/bin/env python3
"""MVP-0 / A2 acceptance — completion is machine-decidable.

The case this suite exists for is ISSUE-20261030-01: a develop run declared
eight Task Cards complete with every checkbox unticked, no completion-report
directory and no judgment record — and nothing noticed. The detector was a
human running a check by hand.

So the central test here is a **counter-example**, and it is written the way
the incident happened: the agent's claim is a string on disk, the evidence is
absent, and the verdict must not be `completed`.

| Scenario | Expected |
|---|---|
| normal completion (report + checked card + green gates) | `completed` |
| report missing | `not-satisfied` / `report-missing` |
| card not fully checked | `not-satisfied` / `card-incomplete` |
| gate evidence missing (blocked) | `not-satisfied` / `gate-blocked` |
| gate evidence missing (no `--src`) | `undetermined` / `source-scope-unresolved` |
| gate machinery failed | `undetermined` / `gate-not-executed` |
| card has no Code Work axis (historical card) | `undetermined` / `card-undetermined` |
| evidence inconsistent (claim names another task) | never `completed` |
| illegal gate_set | `undetermined`, never `completed` |

Run:
    python3 -m unittest cli.tests.test_completion_evidence
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]

_spec = importlib.util.spec_from_file_location(
    "contract_eval", REPO_ROOT / "tools" / "contract-eval.py"
)
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)

PROJ, CHG, TASK = "proj", "chg", "T-001"

CARD_DONE = (
    "**完成定义**（**Code Work 轴**）：\n"
    "- [x] implement\n"
    "- [x] test\n"
    "\n**外部动作**（**External Work 轴**）：\n"
    "- [ ] deploy\n"
)
CARD_OPEN = CARD_DONE.replace("- [x] test", "- [ ] test")
CARD_NO_AXIS = "## 完成定义\n- [x] implement\n- [x] test\n"

# 真实卡片的真实形状（T-030）：Code Work 轴**内部**用子标题分组。
# `_stops()` 把标题当终止边界时会截断轴段落 → 子标题之后的未勾选条目不可见
# → 假通过。
CARD_SUBHEADED_OPEN = (
    "**完成定义**（**Code Work 轴**）:\n"
    "\n### service-a\n"
    "- [x] done item\n"
    "\n### service-b\n"
    "- [ ] unfinished item\n"
    "\n**外部动作**（**External Work 轴**）:\n"
    "- [x] deploy\n"
)
CARD_SUBHEADED_DONE = CARD_SUBHEADED_OPEN.replace("- [ ] unfinished item",
                                                  "- [x] finished item")
CARD_AXIS_EMPTY = (
    "**完成定义**（**Code Work 轴**）:\n"
    "\n**外部动作**（**External Work 轴**）:\n"
    "- [x] deploy\n"
)


def gate_passed(**_kw):
    return {"classification": "passed", "parsed": {"decision": "pass"}, "diagnostics": {}}


def gate_blocked(**_kw):
    return {"classification": "blocked", "parsed": {"decision": "block"}, "diagnostics": {}}


def gate_failed(**_kw):
    return {"classification": "runner-error", "parsed": None,
            "diagnostics": {"reason": "E1"}}


class Tree:
    """A minimal change tree under `workspaces/<proj>/openspec/changes/<chg>`."""

    def __init__(self, root):
        self.ws = Path(root)
        self.base = self.ws / "workspaces" / PROJ / "openspec" / "changes" / CHG
        for sub in ("tasks/cards", "tasks/plans", "completion-reports"):
            (self.base / sub).mkdir(parents=True, exist_ok=True)
        self.src = self.ws / "src"
        self.src.mkdir()

    def card(self, text=CARD_DONE, task=TASK):
        (self.base / "tasks" / "cards" / f"{task}.md").write_text(text, encoding="utf-8")
        return self

    def report(self, task=TASK):
        (self.base / "completion-reports" /
         f"{task}-completion-report.md").write_text("# report\n", encoding="utf-8")
        return self

    def plan(self, task=TASK):
        (self.base / "tasks" / "plans" / f"{task}-plan.md").write_text("# plan\n",
                                                                     encoding="utf-8")
        return self

    def run(self, gate=gate_passed, srcs=True, shape="completion-evidence",
            kind=None, phase="4", task=TASK):
        ws, failure = ce.resolve_inputs(self.ws, PROJ, CHG, task)
        if failure is not None:
            return failure
        with mock.patch("cli.services.machine_calls.invoke_gate_runner", gate):
            return ce.evaluate(shape, kind, ws, PROJ, CHG, task,
                               [str(self.src)] if srcs else None)


class NormalCompletionTests(unittest.TestCase):

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tree = Tree(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def test_all_evidence_present_is_completed(self):
        res = self.tree.card().report().run()
        self.assertEqual(res["verdict"], "completed")
        self.assertEqual(res["evidence"][-1]["type"], "completion-evidence-found")

    def test_external_work_items_do_not_block(self):
        """External Work 未完成不影响完成判定（与 checks/task_card.py 判定模型一致）。"""
        res = self.tree.card().report().run()
        self.assertEqual(res["verdict"], "completed")


class CounterExampleTests(unittest.TestCase):
    """The mandated negative case: the agent claims completion, evidence is absent."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tree = Tree(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def test_claim_with_no_evidence_at_all_is_not_completed(self):
        """ISSUE-20261030-01 replayed: a card exists and says done, nothing else does."""
        self.tree.card(CARD_OPEN)
        res = self.tree.run()
        self.assertNotEqual(res["verdict"], "completed")

    def test_missing_completion_report_is_not_completed(self):
        self.tree.card()
        res = self.tree.run()
        self.assertEqual(res["verdict"], "not-satisfied")
        self.assertEqual(res["evidence"][-1]["type"], "report-missing")

    def test_unchecked_card_is_not_completed(self):
        self.tree.card(CARD_OPEN).report()
        res = self.tree.run()
        self.assertEqual(res["verdict"], "not-satisfied")
        self.assertEqual(res["evidence"][-1]["type"], "card-incomplete")
        self.assertEqual(res["evidence"][-1]["pending"], 1)

    def test_blocked_gates_are_not_completed(self):
        self.tree.card().report()
        res = self.tree.run(gate=gate_blocked)
        self.assertEqual(res["verdict"], "not-satisfied")
        self.assertEqual(res["evidence"][-1]["type"], "gate-blocked")

    def test_absent_gate_evidence_is_not_completed(self):
        """No `--src` is not "assume fine": it is `undetermined`."""
        self.tree.card().report()
        res = self.tree.run(srcs=False)
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "source-scope-unresolved")

    def test_failed_gate_machinery_is_not_completed(self):
        self.tree.card().report()
        res = self.tree.run(gate=gate_failed)
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "gate-not-executed")

    def test_illegal_gate_set_is_not_completed(self):
        """The registry rejects the set pre-spawn → no pass can be manufactured."""
        self.tree.card().report()

        def rejected(**_kw):
            return {"classification": "rejected-pre-spawn", "parsed": None,
                    "diagnostics": {"reason": "unknown-gate-set"}}

        res = self.tree.run(gate=rejected)
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "gate-not-executed")

    def test_legacy_card_all_checked_is_completed_with_weaker_evidence(self):
        """无轴标记但全卡无待办 → 完成（弱证据 `all-checkboxes`）。

        实测依据：真实仓 180 张活卡中仅 3 张带轴标记，103 张「全已勾选但无标记」。
        一律 `undetermined` 等于对这 103 张永久拒绝放行 —— 假阴性，不是严谨。
        """
        self.tree.card(CARD_NO_AXIS).report()
        res = self.tree.run()
        self.assertEqual(res["verdict"], "completed")
        self.assertEqual(res["evidence"][-1]["card_scope"], "all-checkboxes")

    def test_legacy_card_with_pending_is_never_completed(self):
        """无轴标记且有未勾选项 → 无法区分两轴 → `undetermined`，绝不 completed。"""
        self.tree.card(CARD_NO_AXIS + "- [ ] deploy\n").report()
        res = self.tree.run()
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "card-undetermined")

    def test_axis_card_reports_its_scope(self):
        """带轴标记时审计可见用的是强证据 `code-work-axis`。"""
        self.tree.card().report()
        res = self.tree.run()
        self.assertEqual(res["evidence"][-1]["card_scope"], "code-work-axis")

    def test_claim_for_another_task_does_not_transfer(self):
        """Evidence inconsistency: T-002's artifacts must not satisfy T-001."""
        self.tree.card(task="T-002").report(task="T-002")
        res = self.tree.run(task="T-001")
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "task-card-missing")


class CardBoundaryTests(unittest.TestCase):
    """子标题不得截断轴段落，空轴不得当作完成。

    实测根因：`checks/task_card._stops()` 把 Markdown 标题当终止边界，而真实
    卡片的 Code Work 轴**内部**就用子标题分组（T-030 有 `### knowledge-api` /
    `### resource-manager`）。对「具备 develop 资格」那是保守；对完成判定却是
    假通过 —— 子标题之后的未勾选条目会变得不可见。
    """

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tree = Tree(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def test_pending_after_subheading_is_not_a_false_pass(self):
        self.tree.card(CARD_SUBHEADED_OPEN).report()
        res = self.tree.run()
        self.assertEqual(res["verdict"], "not-satisfied")
        self.assertEqual(res["evidence"][-1]["type"], "card-incomplete")
        self.assertEqual(res["evidence"][-1]["pending"], 1)

    def test_all_checked_across_subheadings_is_completed(self):
        self.tree.card(CARD_SUBHEADED_DONE).report()
        self.assertEqual(self.tree.run()["verdict"], "completed")

    def test_empty_axis_is_not_completion_evidence(self):
        """轴存在但一条条目都没有：空段落不是完成的证据。"""
        self.tree.card(CARD_AXIS_EMPTY).report()
        res = self.tree.run()
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "card-undetermined")

    def test_axis_counts_ignore_external_items(self):
        """Code Work 全勾时 External Work 未完成不得阻断（与 task_card 判定模型一致）。"""
        self.tree.card(CARD_DONE).report()
        self.assertEqual(self.tree.run()["verdict"], "completed")


class CriterionShapeTests(unittest.TestCase):
    """Each of the three shapes, and the Criterion→Evidence mapping."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tree = Tree(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def test_plan_criterion(self):
        self.tree.card()
        self.assertEqual(self.tree.run(shape="artifact-exists", kind="plan")
                         ["evidence"][-1]["type"], "plan-missing")
        self.tree.plan()
        self.assertEqual(self.tree.run(shape="artifact-exists", kind="plan")
                         ["evidence"][-1]["type"], "plan-found")

    def test_gate_criterion(self):
        self.tree.card()
        res = self.tree.run(shape="gate-set-clean")
        self.assertEqual(res["verdict"], "completed")
        self.assertIn(res["evidence"][-1]["type"], ("gate-passed",))

    def test_criterion_to_evidence_mapping_is_complete(self):
        """Every registered criterion names the evidence a consumer will see.

        Guards the paper trail: if a criterion is added without a shape, or a
        shape emits an undeclared type, this fails.
        """
        mapping = {
            ce.REPORT_CRITERION: ("artifact-exists", "report"),
            ce.PLAN_CRITERION: ("artifact-exists", "plan"),
            ce.GATE_CRITERION: ("gate-set-clean", None),
            ce.COMPLETION_CRITERION: ("completion-evidence", None),
        }
        self.assertEqual(ce._CRITERIA, mapping)
        for _text, (shape, _kind) in mapping.items():
            self.assertIn(shape, {"artifact-exists", "gate-set-clean",
                                  "completion-evidence"})

    def test_three_shapes_are_the_authorized_set(self):
        shapes = {shape for shape, _kind in ce._CRITERIA.values()}
        self.assertEqual(shapes,
                         {"artifact-exists", "gate-set-clean", "completion-evidence"})


class ArtifactContentTests(unittest.TestCase):
    """t46：Completion Report 为空/纯空白时不得作为完成证据。"""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tree = Tree(self._t.name)
        self.report = (self.tree.base / "completion-reports" /
                       f"{TASK}-completion-report.md")

    def tearDown(self):
        self._t.cleanup()

    def test_empty_report_is_artifact_empty_not_satisfied(self):
        self.tree.card().report()
        self.report.write_text("", encoding="utf-8")
        res = self.tree.run()
        self.assertEqual(res["verdict"], "not-satisfied")
        self.assertEqual(res["evidence"][-1]["type"], "artifact-empty")

    def test_whitespace_only_report_is_artifact_empty(self):
        self.tree.card().report()
        self.report.write_text("   \n\t\n", encoding="utf-8")
        res = self.tree.run()
        self.assertEqual(res["verdict"], "not-satisfied")
        self.assertEqual(res["evidence"][-1]["type"], "artifact-empty")

    def test_unreadable_report_is_undetermined(self):
        self.tree.card().report()
        original = Path.read_text

        def guarded(path, *args, **kwargs):
            if path == self.report:
                raise OSError("simulated unreadable report")
            return original(path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", guarded):
            res = self.tree.run()
        self.assertEqual(res["verdict"], "undetermined")
        self.assertEqual(res["evidence"][-1]["type"], "artifact-unreadable")


class ProcessTests(unittest.TestCase):
    """End-to-end: exit code + durable audit record, through the real CLI."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tree = Tree(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def _main(self, *extra):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf), mock.patch(
                "cli.services.machine_calls.invoke_gate_runner", gate_passed):
            code = ce.main(["--workspace", self._t.name, "--project", PROJ,
                            "--change", CHG, "--task", TASK, "--src",
                            str(self.tree.src)] + list(extra))
        return code, buf.getvalue()

    def test_completed_exits_zero_and_records(self):
        self.tree.card().report()
        code, out = self._main()
        self.assertEqual(code, 0)
        self.assertIn("[PASSED]", out)
        rec = json.loads(ce.record_path(self.tree.ws, ce.machine_id())
                         .read_text(encoding="utf-8").strip().splitlines()[-1])
        self.assertEqual(rec["verdict"], "completed")
        self.assertEqual(rec["task"], TASK)

    def test_not_completed_exits_one_and_still_records(self):
        """A refused completion must leave the same audit trail as an accepted one."""
        self.tree.card(CARD_OPEN)
        code, out = self._main()
        self.assertEqual(code, 1)
        self.assertIn("[NOT-SATISFIED]", out)
        rec = json.loads(ce.record_path(self.tree.ws, ce.machine_id())
                         .read_text(encoding="utf-8").strip().splitlines()[-1])
        self.assertEqual(rec["verdict"], "not-satisfied")

    def test_phase_1_is_undetermined(self):
        """Phase 1 has no criterion — declared, not invented."""
        self.tree.card().report()
        code, _out = self._main("--phase", "1")
        self.assertEqual(code, 1)

    def test_rejects_caller_supplied_criterion(self):
        """No flag exists to pass a criterion in (SSOT guard)."""
        with self.assertRaises(SystemExit):
            ce.main(["--criterion", "always true"])


if __name__ == "__main__":
    unittest.main()
