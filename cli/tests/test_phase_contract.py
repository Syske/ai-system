#!/usr/bin/env python3
"""Phase Contract gate tests (check.py item 16, P76).

Every gate ships with a **negative test**: a fixture that violates it and
asserts the gate fires. A gate that cannot be proven to fail may silently
stop working — this repository has hit that class of defect three times in
2026-09 alone:

- P74 S2 regressions: proposal-audit must retain nested proposals, and path-audit must check local Markdown references inside `reports/`
- `check_outputs_consistency` returning early when `rt_items` is empty

Covers:
- C1 activation references an undeclared phase
- C2 `phase("X").passed` where X has no pass_criterion (ERROR)
- C2 a Phase without pass_criterion that nobody references (one aggregated
  INFO line, not one WARN per Phase)
- C3 a Phase declares an artifact absent from `## Outputs`
- C4 a workflow Output declared by no Phase → NOT reported
- C5 contract ids != runtime Phase heading ids (both directions)
- C6 duplicate id / empty name
- C7 activation not parseable (natural language, unknown mode key)
- C9 a Phase named Invoke/Execute without pass_criterion (WARN)
- C10 a Phase declaring `skills` without a `verify` command (ERROR)
- C11 a Review/Verify Phase whose evidence is only the executor self-report /
  session memory (WARN)
- C12 a `loops` re-entry point with an undeclared phase id / forward target
  (ERROR), unknown key or bad `reason_required` (WARN)
- dup_rules cross-file rule duplication (WARN + whitelist)
- real repository has zero findings

Run:
    python -m unittest cli.tests.test_phase_contract
"""

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(REPO_ROOT))

from checks.base import Checker  # noqa: E402
from checks.dup_rules import check_dup_rules  # noqa: E402
from checks.phase_contract import check_phase_contract  # noqa: E402

RUNTIME_HEAD = """# Runtime: Demo

Extends:

- runtime-base.md

---

## Purpose

Demo runtime for the phase-contract gate tests.

# Phase 1 — First
Do the first thing.

# Phase 2 — Second
Do the second thing.
"""


def _workflow(phases_yaml, outputs, runtime="templates/runtime/runtime-demo.md"):
    return f"""---
name: demo
description: Demo workflow.
workflow:
  inputs:
    required: []
{phases_yaml}  outputs:
    base: "outputs/demo/{{yyMMdd}}-x/"
---
# Workflow: Demo

## Purpose

Demo.

## Runtime

- {runtime}

## Outputs

{outputs}

## Exit Criteria

Success:

- done

## Next

- None
"""


class PhaseContractFixture(unittest.TestCase):
    """Build a throwaway repo root with one workflow + its runtime."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        (self.root / "workflows").mkdir()
        (self.root / "templates" / "runtime").mkdir(parents=True)
        (self.root / "config" / "workflows").mkdir(parents=True)
        (self.root / "templates" / "runtime" / "runtime-demo.md").write_text(
            RUNTIME_HEAD, encoding="utf-8"
        )
        (self.root / "config" / "workflows" / "demo.yaml").write_text(
            "version: 1\nname: demo\n"
            "workflow: workflows/demo.md\n"
            "runtime: templates/runtime/runtime-demo.md\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self._td.cleanup()

    def run_gate(self):
        c = Checker()
        check_phase_contract(c, root=self.root)
        return c

    def write(self, phases_yaml, outputs="- report.md"):
        (self.root / "workflows" / "demo.md").write_text(
            _workflow(phases_yaml, outputs), encoding="utf-8"
        )


class TestBaseline(PhaseContractFixture):
    def test_valid_contract_passes(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN mode.phases ∋ second"\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)

    def test_real_repo_is_clean(self):
        """Real repository currently satisfies the contract."""
        c = Checker()
        check_phase_contract(c, root=REPO_ROOT)
        self.assertEqual(c.errors, [], f"真实仓库不应有 phase 契约错误: {c.errors}")


class TestC1UnknownPhaseRef(PhaseContractFixture):
    def test_reference_to_undeclared_phase_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN phase(\\"9.9\\").completed"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("9.9" in e and "not declared" in e for e in c.errors),
            c.errors,
        )


class TestC2PassedRequiresCriterion(PhaseContractFixture):
    def test_passed_without_pass_criterion_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN phase(\\"1\\").passed"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("pass_criterion" in e for e in c.errors), c.errors
        )
        # 被 .passed 引用的 phase 不得降级成 C2 的 WARN 档。
        self.assertFalse(
            any("'1'" in w and "§8 C2" in w for w in c.warnings), c.warnings
        )

    def test_passed_with_pass_criterion_passes(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '      pass_criterion: "Status = PASS"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN phase(\\"1\\").passed"\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)


class TestC3WildArtifact(PhaseContractFixture):
    def test_declared_artifact_outside_outputs_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '      declares: ["wild-artifact.md"]\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("wild-artifact" in e for e in c.errors), c.errors
        )

    def test_declared_artifact_inside_outputs_passes(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '      declares: ["report.md"]\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)


class TestC4ReverseNotChecked(PhaseContractFixture):
    def test_output_declared_by_no_phase_is_not_an_error(self):
        """Many workflows are 'many Phases -> few Outputs'; the reverse
        direction is intentionally unchecked (policy §5.2)."""
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n',
            outputs="- report.md\n- extra-summary.md",
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)


class TestC5IdSetMismatch(PhaseContractFixture):
    def test_runtime_phase_missing_from_contract_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("'2'" in e and "missing from the frontmatter" in e
                for e in c.errors),
            c.errors,
        )

    def test_contract_phase_missing_from_runtime_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '    - id: "7"\n      name: "Ghost"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("'7'" in e and "do not exist in runtime" in e
                for e in c.errors),
            c.errors,
        )


class TestC6IdUniqueness(PhaseContractFixture):
    def test_duplicate_id_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "1"\n      name: "First Again"\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("duplicate phase id" in e for e in c.errors), c.errors
        )

    def test_empty_name_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: ""\n'
        )
        c = self.run_gate()
        self.assertTrue(any("empty name" in e for e in c.errors), c.errors)


class TestC7UnparseableActivation(PhaseContractFixture):
    def test_natural_language_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN MR is enabled and the branch was committed'
            ' in Phase 1"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("not parseable" in e or "must be" in e for e in c.errors),
            c.errors,
        )

    def test_unknown_mode_key_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN mode.no_such_key"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("unknown mode key" in e for e in c.errors), c.errors
        )

    def test_conjunction_of_two_atoms_passes(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      activation: "WHEN mode.phases ∋ second ∧'
            ' phase(\\"1\\").completed"\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)


class TestC2MissingCriterionInfo(PhaseContractFixture):
    """C2 has two tiers: ERROR when a `.passed` reference depends on the
    criterion; otherwise ONE aggregated INFO line (policy §8 C2)."""

    def test_unreferenced_phases_report_one_aggregated_info(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c = self.run_gate()
        out = buf.getvalue()
        self.assertEqual(c.errors, [], c.errors)
        # 聚合后不再有逐条 C2 WARN。
        self.assertFalse(any("§8 C2" in w for w in c.warnings), c.warnings)
        info = [ln for ln in out.splitlines() if "[INFO] phase-contract" in ln]
        self.assertEqual(len(info), 1, out)
        self.assertIn("2 phase(s) in 1 workflow(s) lack pass_criterion", info[0])
        self.assertIn("demo 2", info[0])
        self.assertIn("policy §8 C2", info[0])

    def test_no_info_when_every_phase_has_criterion(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)
        self.assertNotIn("[INFO] phase-contract", buf.getvalue())


class TestC9InvokeNeedsCriterion(PhaseContractFixture):
    def test_invoke_phase_without_criterion_warns(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "Invoke Build Skill"\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("§8 C9" in w and "'1'" in w for w in c.warnings), c.warnings
        )
        self.assertEqual(c.errors, [], c.errors)

    def test_execute_phase_with_criterion_is_quiet(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "Execute Build"\n'
            '      pass_criterion: "cmd: pytest -q"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
        )
        c = self.run_gate()
        self.assertFalse(any("§8 C9" in w for w in c.warnings), c.warnings)


class TestC10SkillsNeedVerify(PhaseContractFixture):
    def test_skills_without_verify_errors(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
            "      skills: [implement]\n"
            '    - id: "2"\n      name: "Second"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("§8 C10" in e and "'1'" in e for e in c.errors), c.errors
        )

    def test_skills_with_verify_passes(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
            "      skills: [implement, review]\n"
            '      verify: "python3 ai-system/tools/aic-invoke.py'
            ' --capability skill-artifact --skill implement'
            ' --path report.md"\n'
            '    - id: "2"\n      name: "Second"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)


class TestC11SelfReportOnly(PhaseContractFixture):
    """C11: a Review/Verify Phase must not accept only a self-report as evidence."""

    def test_self_report_only_warns(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "Review Report"\n'
            '      pass_criterion: "executor self-report accepted"\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("§8 C11" in w and "'1'" in w for w in c.warnings), c.warnings
        )
        self.assertEqual(c.errors, [], c.errors)

    def test_external_evidence_is_quiet(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "Review Report"\n'
            '      pass_criterion: "artifact_exists: report.md"\n'
            '      verify: "cmd: git diff --stat"\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertFalse(any("§8 C11" in w for w in c.warnings), c.warnings)

    def test_artifact_with_only_session_memory_warns(self):
        (self.root / "report.md").write_text(
            "Session memory: I ran the tests and they passed.\n",
            encoding="utf-8",
        )
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "Review Report"\n'
            '      declares: ["report.md"]\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("§8 C11" in w and "'1'" in w for w in c.warnings), c.warnings
        )

    def test_non_review_phase_is_not_checked(self):
        self.write(
            "  phases:\n"
            '    - id: "1"\n      name: "Implementation"\n'
            '      pass_criterion: "executor self-report"\n'
            '    - id: "2"\n      name: "Second"\n'
        )
        c = self.run_gate()
        self.assertFalse(any("§8 C11" in w for w in c.warnings), c.warnings)


class TestC12Loops(PhaseContractFixture):
    """C12: `workflow.loops` declares re-entry points as data."""

    def write_loops(self, loops_yaml):
        self.write(
            loops_yaml
            + "  phases:\n"
            '    - id: "1"\n      name: "First"\n'
            '    - id: "2"\n      name: "Second"\n'
        )

    def test_backward_loop_is_clean(self):
        self.write_loops(
            "  loops:\n"
            '    - from: "2"\n      to: "1"\n      reason_required: true\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)
        self.assertEqual(c.warnings, [], c.warnings)

    def test_undeclared_phase_id_errors(self):
        self.write_loops(
            "  loops:\n"
            '    - from: "9"\n      to: "1"\n      reason_required: true\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("§8 C12" in e and "9" in e for e in c.errors), c.errors
        )

    def test_forward_target_errors(self):
        self.write_loops(
            "  loops:\n"
            '    - from: "1"\n      to: "2"\n      reason_required: true\n'
        )
        c = self.run_gate()
        self.assertTrue(
            any("§8 C12" in e and "earlier phase" in e for e in c.errors),
            c.errors,
        )

    def test_missing_to_errors(self):
        self.write_loops(
            "  loops:\n"
            '    - from: "2"\n      reason_required: true\n'
        )
        c = self.run_gate()
        self.assertTrue(any("§8 C12" in e for e in c.errors), c.errors)

    def test_unknown_loop_key_warns(self):
        self.write_loops(
            "  loops:\n"
            '    - from: "2"\n      to: "1"\n      why: "x"\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)
        self.assertTrue(
            any("§8 C12" in w and "unknown key" in w for w in c.warnings),
            c.warnings,
        )

    def test_bad_reason_required_warns(self):
        self.write_loops(
            "  loops:\n"
            '    - from: "2"\n      to: "1"\n      reason_required: maybe\n'
        )
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)
        self.assertTrue(
            any("§8 C12" in w and "reason_required" in w for w in c.warnings),
            c.warnings,
        )


class DupRulesFixture(unittest.TestCase):
    """Throwaway repo root holding only the active-rule surface."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_gate(self):
        c = Checker()
        check_dup_rules(c, root=self.root)
        return c


class TestDupRules(DupRulesFixture):
    def test_same_rule_in_three_files_warns(self):
        for name in ("a", "b", "c"):
            self.write(f"governance/{name}.md", "# X\n\nOne Decision Per Turn.\n")
        c = self.run_gate()
        self.assertEqual(c.errors, [], c.errors)
        self.assertTrue(
            any(w.startswith("dup-rules D4:") for w in c.warnings), c.warnings
        )

    def test_two_files_are_below_threshold(self):
        for name in ("a", "b"):
            self.write(f"governance/{name}.md", "# X\n\nOne Decision Per Turn.\n")
        c = self.run_gate()
        self.assertEqual(c.warnings, [], c.warnings)

    def test_whitelist_star_suppresses_group(self):
        for name in ("a", "b", "c"):
            self.write(f"governance/{name}.md", "# X\n\nOne Decision Per Turn.\n")
        self.write(
            "config/dup-rules-allow.yaml",
            'version: 1\nallow:\n  - id: D4\n    files: ["*"]\n'
            '    why: "test"\n',
        )
        c = self.run_gate()
        self.assertEqual(c.warnings, [], c.warnings)

    def test_whitelist_drops_files_from_count(self):
        for name in ("a", "b", "c"):
            self.write(f"governance/{name}.md", "# X\n\nOne Decision Per Turn.\n")
        self.write(
            "config/dup-rules-allow.yaml",
            'version: 1\nallow:\n  - id: D4\n'
            '    files: ["governance/a.md", "governance/b.md"]\n'
            '    why: "test"\n',
        )
        c = self.run_gate()
        self.assertEqual(c.warnings, [], c.warnings)

    def test_real_repo_hits_at_least_five_groups(self):
        """04 报告共 8 组重复；判据须命中 ≥5 组（P0-6 验收）。"""
        c = Checker()
        check_dup_rules(c, root=REPO_ROOT)
        self.assertEqual(c.errors, [], c.errors)
        gids = {
            w.split(":")[0].split()[1]
            for w in c.warnings
            if w.startswith("dup-rules ")
        }
        self.assertGreaterEqual(len(gids), 5, c.warnings)


if __name__ == "__main__":
    unittest.main()
