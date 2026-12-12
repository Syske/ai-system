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


# ---------------------------------------------------------------------------
# AIC 第 47 项：completion_evidence 检查器（卡上「证据」的机械校验，report-only）
#
# 与上面 contract-eval 的完成判定互补：contract-eval 判「结果与标准对不对得上」，
# 本检查器判「结果是否真有证据」——空 evidence、退出码自相矛盾、产物路径不存在
# 都是假完成，必须留下带 `卡:行` 的 WARN，而**不带**证据字段的历史卡安静跳过。
# ---------------------------------------------------------------------------

AI_SYSTEM = REPO_ROOT  # 本文件的 REPO_ROOT 就是 ai-system/
for _path in (str(AI_SYSTEM / "tools"), str(AI_SYSTEM / "cli" / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from check_registry import assert_registry_consistent  # noqa: E402
from checks import CHANGE_CHECK_NAMES, Checker, _entries  # noqa: E402
from checks.completion_evidence import check_completion_evidence  # noqa: E402


class CardTree:
    """临时 workspace：`workspaces/<proj>/openspec/changes/<chg>/tasks/cards/`。"""

    def __init__(self, tmp):
        self.root = Path(tmp)
        self.repo_root = self.root / "ai-system"
        self.repo_root.mkdir(parents=True, exist_ok=True)
        self.ws = self.root / "workspaces" / "proj"
        self.cards = self.ws / "openspec" / "changes" / "chg" / "tasks" / "cards"
        self.cards.mkdir(parents=True, exist_ok=True)

    def sidecar(self, name, payload):
        """md 卡 + `<stem>.card.json` 旁车（生产同一张卡的两种落盘形态）。"""
        (self.cards / (name + ".md")).write_text("# 卡\n", encoding="utf-8")
        target = self.cards / (name + ".card.json")
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    def native(self, name, payload):
        target = self.cards / (name + ".json")
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    def md(self, name, text):
        target = self.cards / (name + ".md")
        target.write_text(text, encoding="utf-8")
        return target

    def artifact(self, rel):
        target = self.ws / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("done\n", encoding="utf-8")
        return target

    def run(self):
        checker = Checker()
        check_completion_evidence(checker, root=str(self.repo_root))
        return checker


class CompletionEvidenceRegistrationTests(unittest.TestCase):
    """第 47 项必须作为 change 档 repo 条目注册（计数全部派生，不写死）。"""

    def test_registered_as_change_profile_repo_item(self):
        entries = dict(_entries({}, {}))
        self.assertIn("completion_evidence", entries)
        self.assertEqual({"repo"}, set(entries["completion_evidence"]))
        self.assertIn("completion_evidence", CHANGE_CHECK_NAMES)
        assert_registry_consistent(self)

    def test_entry_table_docstring_is_not_a_magic_count(self):
        source = (AI_SYSTEM / "tools" / "checks" / "__init__.py").read_text(encoding="utf-8")
        self.assertNotIn("39 条检查", source)

    def test_real_tree_has_zero_warnings(self):
        """正例：当前树的卡都不带证据字段 → 0 WARN，只留一条 INFO 汇总。"""
        checker = Checker()
        check_completion_evidence(checker, root=str(AI_SYSTEM))
        self.assertEqual([], checker.errors, checker.errors)
        self.assertEqual([], [w for w in checker.warnings if "completion_evidence" in w])


class CompletionEvidenceNegativeTests(unittest.TestCase):
    """三类负例：各恰 1 条 WARN，且必须带 `卡:行`。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tree = CardTree(tmp.name)

    def test_passed_without_evidence_warns_once_with_card_and_line(self):
        self.tree.sidecar("T-901", {"acceptance_results": [
            {"criterion": "单测通过", "status": "passed", "evidence": ""},
        ]})
        checker = self.tree.run()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warn = checker.warnings[0]
        self.assertIn("T-901.md:", warn)
        self.assertIn("单测通过", warn)
        self.assertIn("evidence 为空", warn)

    def test_passed_command_with_nonzero_exit_code_warns_once(self):
        target = self.tree.sidecar("T-902", {"commands_run": [
            {"command": "pytest -q", "status": "passed", "exitCode": 3},
        ]})
        checker = self.tree.run()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warn = checker.warnings[0]
        self.assertIn("T-902.md:", warn)
        self.assertIn("exitCode=3", warn)
        self.assertIn("自相矛盾", warn)

    def test_missing_artifact_path_warns_once_and_names_the_path(self):
        self.tree.sidecar("T-903", {"acceptance_results": [
            {"criterion": "报告落盘", "status": "passed", "evidence": "release/report.md"},
        ]})
        checker = self.tree.run()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warn = checker.warnings[0]
        self.assertIn("T-903.md:", warn)
        self.assertIn("release/report.md", warn)
        self.assertIn("不存在", warn)

    def test_md_card_field_form_is_checked_too(self):
        """md 卡（无旁车）走 render-card 解析：同样的负例照样被抓住，行号对齐原文。"""
        self.tree.md("T-904", """# T-904

**验收结果**:
- 单测通过 — passed；证据：release/fine.md
- 报告落盘 — passed；证据：release/gone.md
""")
        self.tree.artifact("release/fine.md")
        checker = self.tree.run()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        warn = checker.warnings[0]
        self.assertIn("T-904.md:5", warn)
        self.assertIn("release/gone.md", warn)

    def test_native_json_card_is_checked(self):
        self.tree.native("T-905", {"acceptance_results": [
            {"criterion": "产物存在", "status": "failed", "evidence": "release/report.md"},
        ]})
        checker = self.tree.run()
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("T-905.json:", checker.warnings[0])
        self.assertIn("不存在", checker.warnings[0])


class CompletionEvidenceSkipTests(unittest.TestCase):
    """不带证据字段 / 坏源 / 无 workspace 的卡：安静跳过，绝不 error、绝不崩。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tree = CardTree(tmp.name)

    def test_card_without_evidence_fields_is_info_skipped(self):
        self.tree.sidecar("T-910", {"title": "无证据字段的历史卡", "status": "completed"})
        checker = self.tree.run()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertEqual(1, len(checker.infos), checker.infos)
        self.assertIn("无证据字段跳过", checker.infos[0])

    def test_broken_json_source_warns_but_never_errors(self):
        self.tree.md("T-911", "# 卡\n")
        (self.tree.cards / "T-911.card.json").write_text("{not json", encoding="utf-8")
        checker = self.tree.run()
        self.assertEqual([], checker.errors, checker.errors)
        self.assertEqual(1, len(checker.warnings), checker.warnings)
        self.assertIn("解析失败", checker.warnings[0])

    def test_no_workspace_is_a_skip(self):
        empty = Path(tempfile.mkdtemp()) / "ai-system"
        empty.mkdir(parents=True)
        checker = Checker()
        check_completion_evidence(checker, root=str(empty))
        self.assertEqual([], checker.warnings)
        self.assertEqual(1, len(checker.skips))
        self.assertIn("no workspaces/", checker.skips[0][1] if isinstance(checker.skips[0], tuple) else checker.skips[0])

    def test_clean_card_passes_with_info_summary(self):
        self.tree.artifact("release/report.md")
        self.tree.sidecar("T-912", {
            "acceptance_results": [
                {"criterion": "报告落盘", "status": "passed", "evidence": "release/report.md"},
            ],
            "commands_run": [
                {"command": "pytest -q", "status": "passed", "exitCode": 0},
            ],
        })
        checker = self.tree.run()
        self.assertEqual([], checker.warnings, checker.warnings)
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn("已校验 1 张", checker.infos[0])


if __name__ == "__main__":
    unittest.main()
