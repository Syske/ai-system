"""Completion-delivery regression (H1 / B1: Q1 + Q2).

The completion condition and the completion-judgment step already existed
before this change — in `workflows/develop.md` frontmatter (`pass_criterion`)
and in `templates/runtime/runtime-develop.md` Phase 4 — but neither reliably
reached the assembled prompt:

- `_strip_frontmatter` drops `pass_criterion`, and the Phase Contract table had
  no column for it → the condition was invisible.
- `_skeletonize_runtime` keeps only heading + first requirement line → the
  judgment step was invisible unless the agent chose to open the template.

These tests assert the **assembled prompt** (what the agent actually receives),
never the source files: a source-level `grep` would reproduce the very defect
being fixed.

Ownership boundaries kept by these tests (do not relax them):
- The criterion value is rendered verbatim — no derivation, no rewrite, no
  default. A workflow without one renders `—`.
- P79 verdict semantics stay the single source; the prompt must *point*, not
  restate them.
"""

import re
import unittest
from pathlib import Path

import yaml

from cli.services.prompt_builder import PromptBuilder

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO_ROOT / "workflows"


def _declared_phases(workflow):
    """Independently parse a workflow's declared phases (PyYAML, not the
    prompt's own line-oriented reader). Using the same reader as the code
    under test would only prove self-consistency, not fidelity."""
    text = (WORKFLOWS / f"{workflow}.md").read_text(encoding="utf-8")
    fm = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S).group(1)
    phases = yaml.safe_load(fm)["workflow"]["phases"] or []
    out = {}
    for entry in phases:
        out[str(entry.get("id", ""))] = " ".join(
            str(entry.get("pass_criterion", "")).split()
        )
    return out


def _criterion_cells(prompt):
    """phase id → Criterion cell of the Phase Contract table."""
    row = re.compile(r"^\| *([^|]+?) *\|[^|]*\|[^|]*\|[^|]*\|(.*?) *\|$")
    cells = {}
    in_table = False
    for line in prompt.splitlines():
        if line.startswith("| # | Phase |"):
            in_table = True
            continue
        if in_table:
            if not line.startswith("|"):
                break
            if set(line) <= set("|- "):
                continue
            m = row.match(line)
            if m:
                cells[m.group(1)] = m.group(2).strip().replace("\\|", "|")
    return cells


class TestCriterionColumn(unittest.TestCase):
    """Q1: the declared completion condition reaches the Phase Contract table."""

    @classmethod
    def setUpClass(cls):
        cls.builder = PromptBuilder()
        cls.prompts = {
            wf: cls.builder.build(wf, {})
            for wf in ("develop", "bugfix", "review", "release", "code-review")
        }

    def test_develop_criterion_rendered_verbatim(self):
        declared = _declared_phases("develop")["4"]
        self.assertTrue(declared, "develop Phase 4 应声明 pass_criterion")
        self.assertEqual(_criterion_cells(self.prompts["develop"])["4"], declared)

    def test_bugfix_criterion_rendered_on_declaring_phase_only(self):
        declared = _declared_phases("bugfix")
        cells = _criterion_cells(self.prompts["bugfix"])
        self.assertEqual(cells["6"], declared["6"])
        self.assertTrue(declared["6"])
        for pid, value in declared.items():
            if pid != "6":
                self.assertEqual(cells[pid], "—", f"phase {pid} 无判据却出现文本")

    def test_workflow_without_criterion_renders_dash_only(self):
        # code-review 是真实存在、6 个 phase 均未声明 pass_criterion 的 workflow，
        # 用它验证「无判据 → —」的渲染，而不是依赖某个 workflow 恰好暂无判据。
        cells = _criterion_cells(self.prompts["code-review"])
        self.assertTrue(cells, "code-review 的 Phase Contract 表应存在")
        self.assertEqual(set(cells.values()), {"—"}, cells)

    def test_no_fabricated_criterion_across_all_workflows(self):
        """Every row of every workflow must match its frontmatter exactly."""
        for path in sorted(WORKFLOWS.glob("*.md")):
            wf = path.stem
            if wf == "README":
                continue
            declared = _declared_phases(wf)
            if not declared:
                continue
            prompt = self.builder.build(wf, {})
            cells = _criterion_cells(prompt)
            for pid, value in declared.items():
                expected = value if value else "—"
                self.assertEqual(
                    cells.get(pid), expected,
                    f"{wf} phase {pid}: 表格判据与 frontmatter 不一致（不得推导/改写）",
                )

    def test_caption_states_dash_means_absent(self):
        caption = next(
            l for l in self.prompts["develop"].splitlines()
            if l.startswith("Execution map.")
        )
        self.assertIn("Criterion", caption)
        self.assertIn("—` = none declared", caption)
        self.assertIn("do not infer one", caption)


class TestCompletionJudgmentDelivery(unittest.TestCase):
    """Q2: the judgment step survives skeletoning, so the agent sees it."""

    @classmethod
    def setUpClass(cls):
        cls.prompt = PromptBuilder().build("develop", {})

    def _phase4_block(self):
        start = self.prompt.find("## Phase 4 — Completion")
        self.assertNotEqual(start, -1, "提示词缺少 Phase 4")
        end = self.prompt.find("Full runtime template:", start)
        self.assertNotEqual(end, -1)
        return self.prompt[start:end]

    def test_contract_eval_execution_required(self):
        block = self._phase4_block()
        self.assertIn("tools/aic-invoke.py --capability contract-eval", block)
        self.assertIn("Before reporting completion", block)

    def test_arguments_must_come_from_artifacts(self):
        self.assertIn("never invent ids or paths", self._phase4_block())

    def test_completion_report_must_record_command_and_verdict(self):
        block = self._phase4_block()
        self.assertIn("Record the exact command and the resulting verdict", block)
        self.assertIn("Completion Report", block)

    def test_non_completed_states_never_reported_as_completed(self):
        block = self._phase4_block()
        for state in ("not run", "failed", "missing evidence", "undetermined"):
            self.assertIn(state, block, f"未声明 {state} ≠ completed")
        self.assertIn("must never be reported as `completed`", block)

    def test_p79_named_as_single_source(self):
        block = self._phase4_block()
        self.assertIn("P79 Result Contract V1", block)
        self.assertIn("never restate or reinterpret", block)

    def test_judgment_lines_sit_in_skeleton_not_only_in_template(self):
        """They must appear before the on-demand file pointer and before the
        Phase Contract — i.e. inside the always-delivered skeleton, not only
        in the template the agent may or may not open."""
        delivered = self.prompt.find("Before reporting completion")
        self.assertNotEqual(delivered, -1)
        self.assertLess(delivered, self.prompt.find("Full runtime template:"))
        self.assertLess(delivered, self.prompt.find("## Phase Contract"))

    def test_no_keep_marker_leaks(self):
        self.assertNotIn("<!-- @keep -->", self.prompt)

    def test_other_workflows_do_not_inherit_the_judgment(self):
        """Q2 is scoped to develop; review/spec must not grow the same lines."""
        for wf in ("review", "spec"):
            other = PromptBuilder().build(wf, {})
            self.assertNotIn("Before reporting completion", other, wf)
            self.assertNotIn("contract-eval.py", other, wf)

    def test_prompt_is_deterministic(self):
        again = PromptBuilder().build("develop", {})
        self.assertEqual(again, self.prompt)


if __name__ == "__main__":
    unittest.main()
