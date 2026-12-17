---
name: develop
description: Implement one task.
workflow:
  inputs:
    required: []
    optional:
      - name: Project ID     # auto-derived (wizard-selected project)
      - name: Task ID        # auto-derived (read from Task Card)
      - name: Related Issue
  next: [review]
  outputs:
    base: "workspaces/<project-id>/"
  # Re-entry points (policy §8 C12): an unmet Completion gate returns to the
  # implementation phase and must record why (reason_required).
  loops:
    - from: "4"
      to: "3"
      reason_required: true
  phases:
    - id: "1"
      name: "Resolve Development Context"
      # No pass_criterion on purpose (MVP-0 / A2, 2026-11-02): Phase 1 produces no
      # artifact and has no observable completion fact — it is a read-only context
      # load plus three STOP gates (plan gate / contradiction stop / investigation
      # discipline). Inventing an artifact for it would fabricate a deliverable;
      # its exit is a declaration the user confirms, not a machine fact.
      # Recorded as a known gap, not silently omitted.
    - id: "2"
      name: "Planning"
      # The approved plan is persisted before Phase 3 (see runtime Phase 2).
      # Registry-keyed criterion (Option B, t26): this text is byte-identical to
      # `PLAN_CRITERION` in `tools/contract-eval.py` `_CRITERIA`
      # ("artifact-exists", "plan"). contract-eval resolves it by exact lookup,
      # so it is NOT re-prefixed with artifact_exists:/cmd:; see "## Phase Exemptions".
      pass_criterion: "Plan for <task> exists (workspaces/<project>/openspec/changes/<change>/tasks/plans/<task>-plan.md)"
    - id: "3"
      name: "Invoke Implement Skill"
      # P0-1 conjunction: the phase is done only when BOTH observable facts hold.
      #   1. gate-set-clean — the Registry gate set passes for every resolved
      #      source root (`src` comes from Context, never the worktree root).
      #   2. skill-run-recorded(implement) — the run log for this run carries an
      #      `agent_launched` event that includes the `implement` skill, checked
      #      by `tools/run-log.py check` (P0-3). A model that merely says it ran
      #      the skill does not satisfy this leg.
      # `&&` is the documented conjunction form for `cmd:` criteria.
      # The second leg names `implement` explicitly instead of relying on the
      # workflow's `skills` field: `implement` produces code, so a
      # `skill-artifact --path` probe would be rejected (code skills need
      # --workdir); `run-log.py check --skill implement` is the correct
      # machine fact for this phase.
      pass_criterion: "cmd: python3 ai-system/tools/aic-invoke.py --capability gate-set --request workspaces/<project-id>/temp/gate.json && python3 ai-system/tools/run-log.py check workspaces/<project-id>/runs --skill implement"
      # P2-6 F1：phase 真正调用 implement skill，声明出来供 PreToolUse 守卫校验；
      # verify 用 run-log check（code skill 不能走 skill-artifact --path，见上方注释）。
      skills: [implement]
      verify: "python3 ai-system/tools/run-log.py check workspaces/<project-id>/runs --skill implement"
    - id: "4"
      name: "Completion"
      # SSOT for "what satisfies this Phase" (P76 schema: criterion lives in
      # workflow frontmatter, never in the runtime).
      #
      # States observable facts, not an engineering result (P79 §8.1):
      # "generated successfully" is excluded because `successfully` is a
      # semantic judgement no deterministic evaluator can make.
      #
      # MVP-0 / A2 (2026-11-02) widened this from "Completion Report exists" to a
      # three-legged conjunction. Reason (ISSUE-20261030-01): a report alone was
      # claimable without any completion having happened — a run declared eight
      # cards done with 0 checkboxes ticked, no report directory and no judgment
      # record, and nothing detected it. Task completion therefore requires the
      # report, a fully-checked Task Card, AND passing gates.
      #
      # Mapping is <task-id> verbatim — real Task IDs come in two shapes (`T-001`
      # 116×, `2.1` 18×), so no `T-` prefix may be assumed (P79 §5, §12).
      #
      # Strict match on purpose: loose matching (`*<task>*report*.md`) would
      # violate the Deterministic criterion. A non-conforming filename yields
      # a false negative — disclosed in P79 §9.2, not worked around here.
      # Registry-keyed criterion (Option B, t26): this text is byte-identical to
      # `COMPLETION_CRITERION` in `tools/contract-eval.py` `_CRITERIA`
      # ("completion-evidence", None) — evaluated by contract-eval, not re-prefixed
      # with artifact_exists:/cmd:; see "## Phase Exemptions".
      pass_criterion: "Completion evidence for <task> is complete: Completion Report exists (workspaces/<project>/openspec/changes/<change>/completion-reports/<task>-completion-report.md) AND Task Card has no unchecked Code Work item (workspaces/<project>/openspec/changes/<change>/tasks/cards/<task>.md) AND develop gate set passes for the task's source roots (config/main-chain-capabilities.yaml -> gates.develop)"
---
# Workflow: Develop

## Purpose

Implement exactly one task.

## Runtime

- templates/runtime/runtime-develop.md

## Phases

Phase contract comes from the workflow configuration; it MUST match the Runtime Phase structure.

## Phase Exemptions

Phase 2/4 = `PLAN_CRITERION`/`COMPLETION_CRITERION` (`contract-eval.py`), non-two-form.

## Preconditions

- Dev Setup done (Context available)
- Task Card exists, not completed
- Spec and Contracts exist for the task

Missing Dev Setup → run `dev-setup` first; never fabricate context or skip a stage.

## Inputs

Required:

(none — all derived from main-chain context)

Optional:

- Project ID
- Task ID
- Related Issue

## Context

Load in order: Task Card → Spec → Contracts → Standards → related modules/tests.

Read the Task Card's **In Scope** and **Verify** first; edit only within In Scope ∪
Out of Scope (scope_guard flags others).

## Outputs

- Implementation changes (code and documentation)
- Test results
- Updated Task Card (Completion Definition + Code Quality Checks + Acceptance Criteria all [x])
- Updated Workspace Context
- Completion Report
- **Location**: code → `projects/<service-id>/`; Completion Report + Test results →
  `workspaces/<project-id>/openspec/changes/<change-id>/completion-reports/`;
  Workspace Context → `workspaces/<project-id>/contexts/`;
  Task Card → `workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/<task-id>.md`

## Exit Criteria

Success:

- Task Card fully checked
- Completion Report generated
- Every `Verify` command run and recorded; scope_guard WARNs explained or reverted

Stop:

- Plan not approved → wait
- L2 change (approach) → stop, report, wait for confirmation
- L3 change (spec/contract/scope) → stop; route prepare (scoped) → spec
- Optional: reusable lesson? → `memory-capture` skill; else skip

Change levels: governance/AI_OPERATING_RULES.md.
## Next

- review
